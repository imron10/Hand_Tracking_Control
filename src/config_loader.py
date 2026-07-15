"""
ConfigLoader — reads, validates, and writes the application configuration.

Loads AppConfig from a JSON file, coerces out-of-range values to defaults
(issuing a ConfigValidationWarning per invalid field), and writes a new
default config file when the specified path does not exist.
"""

from __future__ import annotations

import json
import logging
import warnings
from dataclasses import asdict
from datetime import datetime, timezone

from src.exceptions import ConfigValidationWarning
from src.models import AppConfig

# Valid values for constrained fields
_VALID_RESOLUTIONS = {"640x480", "1280x720", "1920x1080"}

logger = logging.getLogger("ConfigLoader")


def _iso_now() -> str:
    """Return the current time as an ISO 8601 string with milliseconds."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


class _ISOFormatter(logging.Formatter):
    """Formats log records as: <ISO8601> [<LEVEL>] [ConfigLoader] <message>."""

    def format(self, record: logging.LogRecord) -> str:
        return (
            f"{_iso_now()} [{record.levelname}] [ConfigLoader] {record.getMessage()}"
        )


def _ensure_handler() -> None:
    """Attach a stderr handler with ISO format if the logger has none yet."""
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(_ISOFormatter())
        logger.addHandler(handler)
    if logger.level == logging.NOTSET:
        logger.setLevel(logging.DEBUG)


class ConfigLoader:
    """Reads, validates, and persists the application configuration."""

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def load(self, path: str) -> AppConfig:
        """
        Load AppConfig from *path*.

        Behaviour:
        - File not found   → log WARNING, use all defaults, write default file.
        - Malformed JSON   → log ERROR,   use all defaults.
        - Valid JSON       → call _validate_and_coerce(raw) to build AppConfig.

        Returns an AppConfig instance (never raises).
        """
        _ensure_handler()

        try:
            with open(path, "r", encoding="utf-8") as fh:
                raw: dict = json.load(fh)
        except FileNotFoundError:
            logger.warning(
                "Config file not found at '%s'. Using defaults and creating a new file.",
                path,
            )
            default_cfg = AppConfig()
            self._write_config(default_cfg, path)
            return default_cfg
        except json.JSONDecodeError as exc:
            logger.error(
                "Config file at '%s' contains invalid JSON (%s). Using all defaults.",
                path,
                exc,
            )
            return AppConfig()

        return self._validate_and_coerce(raw)

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _validate_and_coerce(self, raw: dict) -> AppConfig:
        """
        Build an AppConfig from *raw*, replacing invalid values with defaults.

        For each field that is out of range or the wrong type, a WARNING is
        logged (naming the parameter and the bad value) and
        ConfigValidationWarning is issued via warnings.warn().
        Valid fields in *raw* are used as-is; missing fields fall back to
        AppConfig defaults.
        """
        _ensure_handler()
        defaults = AppConfig()
        kwargs: dict = {}

        # --- confidence_threshold ----------------------------------------
        ct = raw.get("confidence_threshold", defaults.confidence_threshold)
        if not isinstance(ct, (int, float)) or not (0.0 <= float(ct) <= 1.0):
            self._warn("confidence_threshold", ct, defaults.confidence_threshold)
            kwargs["confidence_threshold"] = defaults.confidence_threshold
        else:
            kwargs["confidence_threshold"] = float(ct)

        # --- max_hands ---------------------------------------------------
        mh = raw.get("max_hands", defaults.max_hands)
        if not isinstance(mh, int) or isinstance(mh, bool) or mh not in (1, 2):
            self._warn("max_hands", mh, defaults.max_hands)
            kwargs["max_hands"] = defaults.max_hands
        else:
            kwargs["max_hands"] = mh

        # --- camera_resolution -------------------------------------------
        cr = raw.get("camera_resolution", defaults.camera_resolution)
        if cr not in _VALID_RESOLUTIONS:
            self._warn("camera_resolution", cr, defaults.camera_resolution)
            kwargs["camera_resolution"] = defaults.camera_resolution
        else:
            kwargs["camera_resolution"] = cr

        # --- camera_index ------------------------------------------------
        ci = raw.get("camera_index", defaults.camera_index)
        if not isinstance(ci, int) or isinstance(ci, bool) or ci < 0:
            self._warn("camera_index", ci, defaults.camera_index)
            kwargs["camera_index"] = defaults.camera_index
        else:
            kwargs["camera_index"] = ci

        # --- gesture_customization_enabled --------------------------------
        gce = raw.get(
            "gesture_customization_enabled", defaults.gesture_customization_enabled
        )
        if not isinstance(gce, bool):
            self._warn(
                "gesture_customization_enabled", gce, defaults.gesture_customization_enabled
            )
            kwargs["gesture_customization_enabled"] = defaults.gesture_customization_enabled
        else:
            kwargs["gesture_customization_enabled"] = gce

        # --- gesture_action_map ------------------------------------------
        gam = raw.get("gesture_action_map", defaults.gesture_action_map)
        if not isinstance(gam, dict):
            self._warn("gesture_action_map", gam, defaults.gesture_action_map)
            kwargs["gesture_action_map"] = dict(defaults.gesture_action_map)
        else:
            # Accept the dict as-is; GestureRecognizer handles entry validation.
            kwargs["gesture_action_map"] = dict(gam)

        # --- dead_zone_radius --------------------------------------------
        dzr = raw.get("dead_zone_radius", defaults.dead_zone_radius)
        if not isinstance(dzr, int) or isinstance(dzr, bool) or dzr <= 0:
            self._warn("dead_zone_radius", dzr, defaults.dead_zone_radius)
            kwargs["dead_zone_radius"] = defaults.dead_zone_radius
        else:
            kwargs["dead_zone_radius"] = dzr

        # --- log_file_path -----------------------------------------------
        lfp = raw.get("log_file_path", defaults.log_file_path)
        if not isinstance(lfp, str) or not lfp.strip():
            self._warn("log_file_path", lfp, defaults.log_file_path)
            kwargs["log_file_path"] = defaults.log_file_path
        else:
            kwargs["log_file_path"] = lfp

        return AppConfig(**kwargs)

    # ------------------------------------------------------------------
    # Utility
    # ------------------------------------------------------------------

    @staticmethod
    def _warn(param: str, invalid_value: object, default_value: object) -> None:
        """Log a WARNING and issue ConfigValidationWarning for *param*."""
        msg = (
            f"Invalid value for '{param}': {invalid_value!r}. "
            f"Using default: {default_value!r}."
        )
        logger.warning(msg)
        warnings.warn(msg, ConfigValidationWarning, stacklevel=4)

    @staticmethod
    def _write_config(cfg: AppConfig, path: str) -> None:
        """Serialise *cfg* to JSON and write it to *path*."""
        try:
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(asdict(cfg), fh, indent=2)
        except OSError as exc:
            logger.error("Failed to write default config to '%s': %s", path, exc)

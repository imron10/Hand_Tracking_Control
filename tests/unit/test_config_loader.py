"""
Unit tests for ConfigLoader.

Covers concrete examples, edge cases, and all error-handling paths
defined in Requirements 6.1–6.3 and the design's error-handling table.
"""

from __future__ import annotations

import json
import os
import warnings

import pytest

from src.config_loader import ConfigLoader
from src.exceptions import ConfigValidationWarning
from src.models import AppConfig


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def write_json(path: str, data: dict) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh)


# ---------------------------------------------------------------------------
# Req 6.1 — reads config from JSON
# ---------------------------------------------------------------------------


class TestLoad:
    def test_load_valid_config(self, tmp_path):
        """All fields present and valid → returned as-is."""
        cfg_file = tmp_path / "config.json"
        data = {
            "confidence_threshold": 0.5,
            "max_hands": 1,
            "camera_resolution": "1280x720",
            "camera_index": 1,
            "gesture_customization_enabled": True,
            "gesture_action_map": {"pinch": "click"},
            "dead_zone_radius": 20,
            "log_file_path": "logs/test.log",
        }
        write_json(str(cfg_file), data)

        loader = ConfigLoader()
        cfg = loader.load(str(cfg_file))

        assert cfg.confidence_threshold == 0.5
        assert cfg.max_hands == 1
        assert cfg.camera_resolution == "1280x720"
        assert cfg.camera_index == 1
        assert cfg.gesture_customization_enabled is True
        assert cfg.gesture_action_map == {"pinch": "click"}
        assert cfg.dead_zone_radius == 20
        assert cfg.log_file_path == "logs/test.log"

    def test_load_partial_config_fills_defaults(self, tmp_path):
        """Fields missing from file fall back to AppConfig defaults."""
        cfg_file = tmp_path / "partial.json"
        write_json(str(cfg_file), {"max_hands": 1})

        loader = ConfigLoader()
        cfg = loader.load(str(cfg_file))

        assert cfg.max_hands == 1
        # All other fields are defaults
        defaults = AppConfig()
        assert cfg.confidence_threshold == defaults.confidence_threshold
        assert cfg.camera_resolution == defaults.camera_resolution

    def test_load_empty_json_object_uses_all_defaults(self, tmp_path):
        """Empty JSON object {} → all values are defaults."""
        cfg_file = tmp_path / "empty.json"
        write_json(str(cfg_file), {})

        cfg = ConfigLoader().load(str(cfg_file))
        assert cfg == AppConfig()


# ---------------------------------------------------------------------------
# Req 6.2 — file not found → create with defaults
# ---------------------------------------------------------------------------


class TestFileNotFound:
    def test_missing_file_returns_defaults(self, tmp_path):
        """Non-existent path → AppConfig with all defaults returned."""
        missing = str(tmp_path / "nonexistent.json")
        cfg = ConfigLoader().load(missing)
        assert cfg == AppConfig()

    def test_missing_file_creates_new_file(self, tmp_path):
        """Non-existent path → a new config.json is written at that path."""
        missing = str(tmp_path / "new_config.json")
        assert not os.path.exists(missing)
        ConfigLoader().load(missing)
        assert os.path.exists(missing)

    def test_created_file_is_valid_json_with_defaults(self, tmp_path):
        """The auto-created file contains valid JSON matching AppConfig defaults."""
        missing = str(tmp_path / "auto.json")
        ConfigLoader().load(missing)

        with open(missing, "r", encoding="utf-8") as fh:
            data = json.load(fh)

        defaults = AppConfig()
        assert data["confidence_threshold"] == defaults.confidence_threshold
        assert data["max_hands"] == defaults.max_hands
        assert data["camera_resolution"] == defaults.camera_resolution

    def test_created_file_is_loadable_again(self, tmp_path):
        """Round-trip: load missing → file created → load again → same defaults."""
        path = str(tmp_path / "roundtrip.json")
        loader = ConfigLoader()
        cfg1 = loader.load(path)
        cfg2 = loader.load(path)
        assert cfg1 == cfg2 == AppConfig()


# ---------------------------------------------------------------------------
# Req 6.2 — malformed JSON → all defaults, no crash
# ---------------------------------------------------------------------------


class TestMalformedJSON:
    def test_malformed_json_returns_defaults(self, tmp_path):
        cfg_file = tmp_path / "bad.json"
        cfg_file.write_text("{ not valid json !!!", encoding="utf-8")

        cfg = ConfigLoader().load(str(cfg_file))
        assert cfg == AppConfig()

    def test_malformed_json_does_not_raise(self, tmp_path):
        cfg_file = tmp_path / "bad2.json"
        cfg_file.write_text("[[[", encoding="utf-8")

        try:
            ConfigLoader().load(str(cfg_file))
        except Exception as exc:  # noqa: BLE001
            pytest.fail(f"load() raised unexpectedly: {exc}")


# ---------------------------------------------------------------------------
# Req 6.3 — invalid values → WARNING log + ConfigValidationWarning + default
# ---------------------------------------------------------------------------


class TestValidateAndCoerce:
    # confidence_threshold
    def test_confidence_above_1_uses_default(self, tmp_path):
        path = str(tmp_path / "cfg.json")
        write_json(path, {"confidence_threshold": 1.5})
        cfg = ConfigLoader().load(path)
        assert cfg.confidence_threshold == AppConfig().confidence_threshold

    def test_confidence_below_0_uses_default(self, tmp_path):
        path = str(tmp_path / "cfg.json")
        write_json(path, {"confidence_threshold": -0.1})
        cfg = ConfigLoader().load(path)
        assert cfg.confidence_threshold == AppConfig().confidence_threshold

    def test_confidence_boundary_0_is_valid(self, tmp_path):
        path = str(tmp_path / "cfg.json")
        write_json(path, {"confidence_threshold": 0.0})
        cfg = ConfigLoader().load(path)
        assert cfg.confidence_threshold == 0.0

    def test_confidence_boundary_1_is_valid(self, tmp_path):
        path = str(tmp_path / "cfg.json")
        write_json(path, {"confidence_threshold": 1.0})
        cfg = ConfigLoader().load(path)
        assert cfg.confidence_threshold == 1.0

    # max_hands
    def test_max_hands_0_uses_default(self, tmp_path):
        path = str(tmp_path / "cfg.json")
        write_json(path, {"max_hands": 0})
        cfg = ConfigLoader().load(path)
        assert cfg.max_hands == AppConfig().max_hands

    def test_max_hands_3_uses_default(self, tmp_path):
        path = str(tmp_path / "cfg.json")
        write_json(path, {"max_hands": 3})
        cfg = ConfigLoader().load(path)
        assert cfg.max_hands == AppConfig().max_hands

    def test_max_hands_float_uses_default(self, tmp_path):
        path = str(tmp_path / "cfg.json")
        write_json(path, {"max_hands": 1.5})
        cfg = ConfigLoader().load(path)
        assert cfg.max_hands == AppConfig().max_hands

    # camera_resolution
    def test_invalid_resolution_uses_default(self, tmp_path):
        path = str(tmp_path / "cfg.json")
        write_json(path, {"camera_resolution": "800x600"})
        cfg = ConfigLoader().load(path)
        assert cfg.camera_resolution == AppConfig().camera_resolution

    def test_valid_resolution_1920x1080(self, tmp_path):
        path = str(tmp_path / "cfg.json")
        write_json(path, {"camera_resolution": "1920x1080"})
        cfg = ConfigLoader().load(path)
        assert cfg.camera_resolution == "1920x1080"

    # camera_index
    def test_negative_camera_index_uses_default(self, tmp_path):
        path = str(tmp_path / "cfg.json")
        write_json(path, {"camera_index": -1})
        cfg = ConfigLoader().load(path)
        assert cfg.camera_index == AppConfig().camera_index

    def test_camera_index_zero_is_valid(self, tmp_path):
        path = str(tmp_path / "cfg.json")
        write_json(path, {"camera_index": 0})
        cfg = ConfigLoader().load(path)
        assert cfg.camera_index == 0

    def test_camera_index_large_positive_is_valid(self, tmp_path):
        path = str(tmp_path / "cfg.json")
        write_json(path, {"camera_index": 99})
        cfg = ConfigLoader().load(path)
        assert cfg.camera_index == 99

    # dead_zone_radius
    def test_dead_zone_zero_uses_default(self, tmp_path):
        path = str(tmp_path / "cfg.json")
        write_json(path, {"dead_zone_radius": 0})
        cfg = ConfigLoader().load(path)
        assert cfg.dead_zone_radius == AppConfig().dead_zone_radius

    def test_dead_zone_negative_uses_default(self, tmp_path):
        path = str(tmp_path / "cfg.json")
        write_json(path, {"dead_zone_radius": -5})
        cfg = ConfigLoader().load(path)
        assert cfg.dead_zone_radius == AppConfig().dead_zone_radius

    def test_dead_zone_positive_is_valid(self, tmp_path):
        path = str(tmp_path / "cfg.json")
        write_json(path, {"dead_zone_radius": 25})
        cfg = ConfigLoader().load(path)
        assert cfg.dead_zone_radius == 25

    # gesture_customization_enabled
    def test_non_bool_gesture_enabled_uses_default(self, tmp_path):
        path = str(tmp_path / "cfg.json")
        write_json(path, {"gesture_customization_enabled": 1})
        cfg = ConfigLoader().load(path)
        assert cfg.gesture_customization_enabled == AppConfig().gesture_customization_enabled

    # log_file_path
    def test_empty_log_path_uses_default(self, tmp_path):
        path = str(tmp_path / "cfg.json")
        write_json(path, {"log_file_path": ""})
        cfg = ConfigLoader().load(path)
        assert cfg.log_file_path == AppConfig().log_file_path

    def test_whitespace_log_path_uses_default(self, tmp_path):
        path = str(tmp_path / "cfg.json")
        write_json(path, {"log_file_path": "   "})
        cfg = ConfigLoader().load(path)
        assert cfg.log_file_path == AppConfig().log_file_path

    # Only invalid field is replaced; valid fields are kept
    def test_only_invalid_field_replaced(self, tmp_path):
        """Valid fields survive; only the out-of-range field gets the default."""
        path = str(tmp_path / "cfg.json")
        write_json(path, {"confidence_threshold": 2.0, "max_hands": 1})
        cfg = ConfigLoader().load(path)
        assert cfg.confidence_threshold == AppConfig().confidence_threshold  # replaced
        assert cfg.max_hands == 1  # kept

    # ConfigValidationWarning is issued for invalid values
    def test_invalid_value_issues_config_validation_warning(self, tmp_path):
        path = str(tmp_path / "cfg.json")
        write_json(path, {"confidence_threshold": 99.9})
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            ConfigLoader().load(path)

        assert any(issubclass(w.category, ConfigValidationWarning) for w in caught)

    def test_warning_message_names_parameter_and_value(self, tmp_path):
        path = str(tmp_path / "cfg.json")
        write_json(path, {"max_hands": 5})
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            ConfigLoader().load(path)

        messages = [str(w.message) for w in caught if issubclass(w.category, ConfigValidationWarning)]
        assert any("max_hands" in m and "5" in m for m in messages)

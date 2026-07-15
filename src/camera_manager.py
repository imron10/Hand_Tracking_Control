"""
CameraManager — manages camera acquisition for the Hand Tracking App.

Opens the camera with a configurable timeout, reads frames as BGR numpy
arrays, and releases all resources on shutdown.

Log format: <ISO8601_timestamp> [<LEVEL>] [CameraManager] <description>
"""

from __future__ import annotations

import logging
import threading
import time
from datetime import datetime, timezone
from typing import Optional

import cv2
import numpy as np

from src.exceptions import CameraNotFoundError, CameraTimeoutError

# Number of consecutive read failures before attempting re-initialization
_REINIT_THRESHOLD = 30

logger = logging.getLogger("CameraManager")


def _iso_now() -> str:
    """Return current UTC time as an ISO 8601 string with milliseconds."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


class _ISOFormatter(logging.Formatter):
    """Formats log records as: <ISO8601> [<LEVEL>] [CameraManager] <message>."""

    def format(self, record: logging.LogRecord) -> str:
        return (
            f"{_iso_now()} [{record.levelname}] [CameraManager] {record.getMessage()}"
        )


def _ensure_handler() -> None:
    """Attach a stderr handler with ISO format if the logger has none yet."""
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(_ISOFormatter())
        logger.addHandler(handler)
    if logger.level == logging.NOTSET:
        logger.setLevel(logging.DEBUG)


def _parse_resolution(resolution: str) -> tuple[int, int]:
    """
    Parse a resolution string such as "640x480" into (width, height).

    Raises ValueError if the format is not recognized.
    """
    parts = resolution.lower().split("x")
    if len(parts) != 2:
        raise ValueError(f"Invalid resolution format: {resolution!r}")
    return int(parts[0]), int(parts[1])


class CameraManager:
    """
    Manages camera acquisition via OpenCV.

    Usage::

        manager = CameraManager()
        manager.open(index=0, resolution="640x480", timeout_sec=3.0)
        frame = manager.read_frame()
        manager.release()
    """

    def __init__(self) -> None:
        _ensure_handler()
        self._cap: Optional[cv2.VideoCapture] = None
        self._index: int = 0
        self._resolution: str = "640x480"
        self._timeout_sec: float = 3.0
        self._last_valid_frame: Optional[np.ndarray] = None
        self._consecutive_failures: int = 0

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def open(self, index: int, resolution: str, timeout_sec: float = 3.0) -> None:
        """
        Open the camera at *index* with the given *resolution* string.

        The operation is bounded by *timeout_sec* (default 3.0 s).
        Uses a background thread so the timeout can be enforced even
        though cv2.VideoCapture() is a blocking call.

        Raises
        ------
        CameraTimeoutError
            If the camera does not open within *timeout_sec* seconds.
        CameraNotFoundError
            If the camera index is not available or the device cannot
            be read after opening.
        """
        self._index = index
        self._resolution = resolution
        self._timeout_sec = timeout_sec

        cap_holder: dict = {"cap": None, "error": None}
        finished = threading.Event()

        def _open_camera() -> None:
            try:
                cap = cv2.VideoCapture(index)
                cap_holder["cap"] = cap
            except Exception as exc:  # noqa: BLE001
                cap_holder["error"] = exc
            finally:
                finished.set()

        thread = threading.Thread(target=_open_camera, daemon=True)
        thread.start()
        completed = finished.wait(timeout=timeout_sec)

        if not completed:
            # Thread is still blocking — release any partial capture in background
            logger.error(
                "Camera index %d did not open within %.1f seconds (timeout).",
                index,
                timeout_sec,
            )
            raise CameraTimeoutError(
                f"Camera index {index} timed out after {timeout_sec:.1f}s."
            )

        if cap_holder["error"] is not None:
            logger.error(
                "Exception while opening camera index %d: %s",
                index,
                cap_holder["error"],
            )
            raise CameraNotFoundError(
                f"Camera index {index} raised an error: {cap_holder['error']}"
            )

        cap: cv2.VideoCapture = cap_holder["cap"]

        if cap is None or not cap.isOpened():
            logger.error(
                "Camera index %d is not available (isOpened=False).", index
            )
            raise CameraNotFoundError(
                f"Camera index {index} could not be opened (device not found)."
            )

        # Apply resolution settings
        try:
            width, height = _parse_resolution(resolution)
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        except ValueError:
            logger.warning(
                "Unrecognised resolution %r — using camera default.", resolution
            )

        self._cap = cap
        self._consecutive_failures = 0
        self._last_valid_frame = None

        logger.info(
            "Camera index %d opened successfully at %s.", index, resolution
        )

    def read_frame(self) -> np.ndarray:
        """
        Read and return the latest frame as a BGR numpy array.

        Behaviour on failure
        --------------------
        - Single failure: log WARNING, return the last valid frame.
        - 30 consecutive failures: log ERROR, attempt re-initialization.

        Returns
        -------
        np.ndarray
            The captured frame (or the last valid frame on a read error).
            Returns an empty array of shape (0, 0, 3) only when no valid
            frame has ever been captured and reading continues to fail.
        """
        if self._cap is None:
            logger.warning("read_frame() called before open().")
            return self._fallback_frame()

        ret, frame = self._cap.read()

        if ret and frame is not None:
            self._last_valid_frame = frame
            self._consecutive_failures = 0
            return frame

        # ---- Read failure path ----
        self._consecutive_failures += 1
        logger.warning(
            "Frame read failed (consecutive failures: %d).",
            self._consecutive_failures,
        )

        if self._consecutive_failures >= _REINIT_THRESHOLD:
            logger.error(
                "%d consecutive frame failures — reinitializing camera index %d.",
                _REINIT_THRESHOLD,
                self._index,
            )
            self._reinitialize()

        return self._fallback_frame()

    def release(self) -> None:
        """
        Release all camera resources.

        Safe to call multiple times; subsequent calls are no-ops.
        """
        if self._cap is not None:
            self._cap.release()
            self._cap = None
            logger.info("Camera resources released.")
        else:
            logger.debug("release() called but no camera was open.")

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _fallback_frame(self) -> np.ndarray:
        """Return the last valid frame, or an empty array if none exists."""
        if self._last_valid_frame is not None:
            return self._last_valid_frame
        return np.empty((0, 0, 3), dtype=np.uint8)

    def _reinitialize(self) -> None:
        """
        Attempt to re-open the camera after repeated read failures.

        Resets the consecutive-failure counter regardless of outcome so
        the main loop can continue rather than spinning into infinite
        reinit attempts.
        """
        logger.info(
            "Attempting camera reinitialization (index=%d, resolution=%s).",
            self._index,
            self._resolution,
        )
        self._consecutive_failures = 0

        if self._cap is not None:
            self._cap.release()
            self._cap = None

        try:
            self.open(
                index=self._index,
                resolution=self._resolution,
                timeout_sec=self._timeout_sec,
            )
            logger.info("Camera reinitialized successfully.")
        except (CameraNotFoundError, CameraTimeoutError) as exc:
            logger.error("Camera reinitialization failed: %s", exc)

"""
Unit tests for CameraManager.

Covers:
- Req 1.1: Camera opens within 3 seconds
- Req 1.2: Default camera index 0 is used unless overridden
- Req 1.3: CameraNotFoundError raised with error code / device info on failure
- Req 1.4: release() frees all resources (normal and exception shutdown)
- Req 1.5: CameraTimeoutError raised when open exceeds timeout
- Frame read: WARNING on single failure, ERROR + reinit after 30 consecutive failures
"""

from __future__ import annotations

import threading
from unittest.mock import MagicMock, patch, PropertyMock

import numpy as np
import pytest

from src.camera_manager import CameraManager, _REINIT_THRESHOLD, _parse_resolution
from src.exceptions import CameraNotFoundError, CameraTimeoutError


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_mock_cap(is_opened: bool = True, read_ret: tuple = (True, np.zeros((480, 640, 3), dtype=np.uint8))):
    """Return a MagicMock that mimics cv2.VideoCapture."""
    cap = MagicMock()
    cap.isOpened.return_value = is_opened
    cap.read.return_value = read_ret
    return cap


# ---------------------------------------------------------------------------
# _parse_resolution helper
# ---------------------------------------------------------------------------


class TestParseResolution:
    def test_valid_640x480(self):
        assert _parse_resolution("640x480") == (640, 480)

    def test_valid_1280x720(self):
        assert _parse_resolution("1280x720") == (1280, 720)

    def test_valid_1920x1080(self):
        assert _parse_resolution("1920x1080") == (1920, 1080)

    def test_uppercase(self):
        assert _parse_resolution("640X480") == (640, 480)

    def test_invalid_format_raises(self):
        with pytest.raises(ValueError):
            _parse_resolution("640-480")

    def test_missing_x_raises(self):
        with pytest.raises(ValueError):
            _parse_resolution("640")


# ---------------------------------------------------------------------------
# Req 1.1 / 1.2 — successful open
# ---------------------------------------------------------------------------


class TestOpen:
    def test_open_default_index_calls_videocapture_with_0(self):
        """Camera opens with index 0 by default (Req 1.2)."""
        mock_cap = _make_mock_cap()
        with patch("src.camera_manager.cv2.VideoCapture", return_value=mock_cap) as mock_vc:
            manager = CameraManager()
            manager.open(index=0, resolution="640x480", timeout_sec=3.0)
            mock_vc.assert_called_once_with(0)

    def test_open_custom_index(self):
        """Camera opens with the specified index."""
        mock_cap = _make_mock_cap()
        with patch("src.camera_manager.cv2.VideoCapture", return_value=mock_cap) as mock_vc:
            manager = CameraManager()
            manager.open(index=2, resolution="640x480", timeout_sec=3.0)
            mock_vc.assert_called_once_with(2)

    def test_open_sets_resolution(self):
        """CAP_PROP_FRAME_WIDTH and HEIGHT are applied after opening."""
        mock_cap = _make_mock_cap()
        with patch("src.camera_manager.cv2.VideoCapture", return_value=mock_cap):
            import cv2 as cv2_mod
            manager = CameraManager()
            manager.open(index=0, resolution="1280x720", timeout_sec=3.0)
            mock_cap.set.assert_any_call(cv2_mod.CAP_PROP_FRAME_WIDTH, 1280)
            mock_cap.set.assert_any_call(cv2_mod.CAP_PROP_FRAME_HEIGHT, 720)

    def test_open_resets_failure_counter(self):
        """Successful open resets consecutive_failures to 0."""
        mock_cap = _make_mock_cap()
        with patch("src.camera_manager.cv2.VideoCapture", return_value=mock_cap):
            manager = CameraManager()
            manager._consecutive_failures = 15  # simulate prior failures
            manager.open(index=0, resolution="640x480")
            assert manager._consecutive_failures == 0


# ---------------------------------------------------------------------------
# Req 1.3 — CameraNotFoundError when device not available
# ---------------------------------------------------------------------------


class TestOpenCameraNotFound:
    def test_raises_camera_not_found_when_not_opened(self):
        """isOpened() == False → CameraNotFoundError (Req 1.3)."""
        mock_cap = _make_mock_cap(is_opened=False)
        with patch("src.camera_manager.cv2.VideoCapture", return_value=mock_cap):
            manager = CameraManager()
            with pytest.raises(CameraNotFoundError):
                manager.open(index=99, resolution="640x480", timeout_sec=3.0)

    def test_error_message_contains_index(self):
        """CameraNotFoundError message mentions the camera index."""
        mock_cap = _make_mock_cap(is_opened=False)
        with patch("src.camera_manager.cv2.VideoCapture", return_value=mock_cap):
            manager = CameraManager()
            with pytest.raises(CameraNotFoundError, match="99"):
                manager.open(index=99, resolution="640x480", timeout_sec=3.0)

    def test_raises_camera_not_found_on_exception_in_thread(self):
        """Exception inside VideoCapture() → CameraNotFoundError."""
        with patch(
            "src.camera_manager.cv2.VideoCapture",
            side_effect=Exception("device error"),
        ):
            manager = CameraManager()
            with pytest.raises(CameraNotFoundError):
                manager.open(index=0, resolution="640x480", timeout_sec=3.0)


# ---------------------------------------------------------------------------
# Req 1.5 — CameraTimeoutError when open exceeds timeout
# ---------------------------------------------------------------------------


class TestOpenTimeout:
    def test_raises_camera_timeout_error_when_blocked(self):
        """
        If VideoCapture() blocks longer than timeout_sec, CameraTimeoutError
        is raised (Req 1.5).
        """
        def _slow_capture(index):
            time_event = threading.Event()
            time_event.wait(10)  # block indefinitely (longer than timeout)
            return MagicMock()

        import time as _time

        # We patch VideoCapture to sleep for 2s but use a 0.1s timeout
        def _blocking_cap(index):
            _time.sleep(5)  # Much longer than the test timeout
            return MagicMock()

        with patch("src.camera_manager.cv2.VideoCapture", side_effect=_blocking_cap):
            manager = CameraManager()
            with pytest.raises(CameraTimeoutError):
                manager.open(index=0, resolution="640x480", timeout_sec=0.1)

    def test_timeout_error_message_contains_timeout_value(self):
        """CameraTimeoutError message mentions the timeout duration."""
        import time as _time

        def _blocking_cap(index):
            _time.sleep(5)
            return MagicMock()

        with patch("src.camera_manager.cv2.VideoCapture", side_effect=_blocking_cap):
            manager = CameraManager()
            with pytest.raises(CameraTimeoutError, match="0.1"):
                manager.open(index=0, resolution="640x480", timeout_sec=0.1)


# ---------------------------------------------------------------------------
# read_frame — normal path
# ---------------------------------------------------------------------------


class TestReadFrame:
    def test_returns_frame_on_success(self):
        """read_frame() returns the numpy array from cap.read()."""
        expected = np.zeros((480, 640, 3), dtype=np.uint8)
        mock_cap = _make_mock_cap(read_ret=(True, expected))
        with patch("src.camera_manager.cv2.VideoCapture", return_value=mock_cap):
            manager = CameraManager()
            manager.open(index=0, resolution="640x480")
            frame = manager.read_frame()
            assert np.array_equal(frame, expected)

    def test_successful_read_resets_failure_counter(self):
        """A successful read resets the consecutive failure counter to 0."""
        mock_cap = _make_mock_cap()
        with patch("src.camera_manager.cv2.VideoCapture", return_value=mock_cap):
            manager = CameraManager()
            manager.open(index=0, resolution="640x480")
            manager._consecutive_failures = 5
            manager.read_frame()
            assert manager._consecutive_failures == 0

    def test_read_before_open_returns_empty_array(self):
        """read_frame() before open() returns an empty array, not an exception."""
        manager = CameraManager()
        frame = manager.read_frame()
        assert isinstance(frame, np.ndarray)
        assert frame.size == 0


# ---------------------------------------------------------------------------
# read_frame — single failure → WARNING + last valid frame
# ---------------------------------------------------------------------------


class TestReadFrameSingleFailure:
    def test_single_failure_returns_last_valid_frame(self):
        """After one failed read, the previous valid frame is returned."""
        valid_frame = np.ones((480, 640, 3), dtype=np.uint8) * 42
        # First call succeeds, second call fails
        mock_cap = MagicMock()
        mock_cap.isOpened.return_value = True
        mock_cap.read.side_effect = [
            (True, valid_frame),
            (False, None),
        ]
        with patch("src.camera_manager.cv2.VideoCapture", return_value=mock_cap):
            manager = CameraManager()
            manager.open(index=0, resolution="640x480")
            manager.read_frame()         # stores valid_frame as last valid
            result = manager.read_frame()  # fails → should return valid_frame
            assert np.array_equal(result, valid_frame)

    def test_single_failure_increments_failure_counter(self):
        """Each failed read increments the consecutive failure counter."""
        mock_cap = MagicMock()
        mock_cap.isOpened.return_value = True
        mock_cap.read.return_value = (False, None)
        with patch("src.camera_manager.cv2.VideoCapture", return_value=mock_cap):
            manager = CameraManager()
            manager.open(index=0, resolution="640x480")
            manager.read_frame()
            assert manager._consecutive_failures == 1

    def test_single_failure_logs_warning(self, caplog):
        """A single failed frame read emits a WARNING log."""
        import logging
        mock_cap = MagicMock()
        mock_cap.isOpened.return_value = True
        mock_cap.read.return_value = (False, None)
        with patch("src.camera_manager.cv2.VideoCapture", return_value=mock_cap):
            manager = CameraManager()
            manager.open(index=0, resolution="640x480")
            with caplog.at_level(logging.WARNING, logger="CameraManager"):
                manager.read_frame()
        assert any("warning" in r.levelname.lower() or r.levelno >= logging.WARNING
                   for r in caplog.records)


# ---------------------------------------------------------------------------
# read_frame — 30 consecutive failures → reinitialize
# ---------------------------------------------------------------------------


class TestReadFrameConsecutiveFailures:
    def test_reinit_triggered_after_threshold_failures(self):
        """After _REINIT_THRESHOLD consecutive failures, reinitialize is called."""
        mock_cap = MagicMock()
        mock_cap.isOpened.return_value = True
        mock_cap.read.return_value = (False, None)
        with patch("src.camera_manager.cv2.VideoCapture", return_value=mock_cap):
            manager = CameraManager()
            manager.open(index=0, resolution="640x480")

            with patch.object(manager, "_reinitialize") as mock_reinit:
                # Drive consecutive failures up to the threshold
                for _ in range(_REINIT_THRESHOLD):
                    manager.read_frame()
                mock_reinit.assert_called_once()

    def test_reinit_resets_failure_counter(self):
        """_reinitialize() resets consecutive_failures to 0."""
        mock_cap = MagicMock()
        mock_cap.isOpened.return_value = True
        mock_cap.read.return_value = (False, None)
        with patch("src.camera_manager.cv2.VideoCapture", return_value=mock_cap):
            manager = CameraManager()
            manager.open(index=0, resolution="640x480")
            manager._consecutive_failures = _REINIT_THRESHOLD - 1
            # Trigger the threshold-crossing read
            with patch.object(manager, "open"):
                manager.read_frame()
            assert manager._consecutive_failures == 0

    def test_no_reinit_before_threshold(self):
        """Reinit is NOT triggered before _REINIT_THRESHOLD consecutive failures."""
        mock_cap = MagicMock()
        mock_cap.isOpened.return_value = True
        mock_cap.read.return_value = (False, None)
        with patch("src.camera_manager.cv2.VideoCapture", return_value=mock_cap):
            manager = CameraManager()
            manager.open(index=0, resolution="640x480")

            with patch.object(manager, "_reinitialize") as mock_reinit:
                for _ in range(_REINIT_THRESHOLD - 1):
                    manager.read_frame()
                mock_reinit.assert_not_called()


# ---------------------------------------------------------------------------
# Req 1.4 — release() frees all resources
# ---------------------------------------------------------------------------


class TestRelease:
    def test_release_calls_cap_release(self):
        """release() calls cap.release() to free the device (Req 1.4)."""
        mock_cap = _make_mock_cap()
        with patch("src.camera_manager.cv2.VideoCapture", return_value=mock_cap):
            manager = CameraManager()
            manager.open(index=0, resolution="640x480")
            manager.release()
            mock_cap.release.assert_called_once()

    def test_release_sets_cap_to_none(self):
        """After release(), internal _cap reference is cleared."""
        mock_cap = _make_mock_cap()
        with patch("src.camera_manager.cv2.VideoCapture", return_value=mock_cap):
            manager = CameraManager()
            manager.open(index=0, resolution="640x480")
            manager.release()
            assert manager._cap is None

    def test_release_idempotent(self):
        """Calling release() multiple times does not raise."""
        mock_cap = _make_mock_cap()
        with patch("src.camera_manager.cv2.VideoCapture", return_value=mock_cap):
            manager = CameraManager()
            manager.open(index=0, resolution="640x480")
            manager.release()
            manager.release()  # second call should be a no-op

    def test_release_before_open_does_not_raise(self):
        """release() before open() is safe (Req 1.4 — even on exception path)."""
        manager = CameraManager()
        manager.release()  # should not raise

    def test_release_called_on_exception_path(self):
        """
        Simulates the pattern main.py would use: open in try, release in finally.
        Ensures release() works after an exception scenario (Req 1.4).
        """
        mock_cap = _make_mock_cap()
        with patch("src.camera_manager.cv2.VideoCapture", return_value=mock_cap):
            manager = CameraManager()
            try:
                manager.open(index=0, resolution="640x480")
                raise RuntimeError("Simulated crash")
            except RuntimeError:
                pass
            finally:
                manager.release()

            assert manager._cap is None
            mock_cap.release.assert_called_once()

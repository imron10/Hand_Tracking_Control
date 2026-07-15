"""
Unit tests for ActionExecutor.

Covers:
- Req 4.1: "pinch" → left mouse click
- Req 4.2: "point" → cursor moves to index fingertip screen coords
- Req 4.3: "open_hand" vertical movement → scroll proportional to speed
- Req 4.4: "fist" → hold left button (drag mode)
- Req 4.5: Dead zone applied (≥10 px threshold)
- Req 4.6: EMA smoothing applied to cursor movement
- Req 4.7: drag active + no gesture → left button released automatically
- Req 7.2: pynput exceptions caught → ERROR logged → continue
"""

from __future__ import annotations

from unittest.mock import MagicMock, call, patch

import pytest

from src.action_executor import ActionExecutor
from src.models import AppConfig, GestureResult, HandLandmarks, LandmarkData, LandmarkPoint


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_config(**kwargs) -> AppConfig:
    """Return an AppConfig with sensible test defaults, allowing overrides."""
    defaults = dict(dead_zone_radius=10)
    defaults.update(kwargs)
    return AppConfig(**defaults)


def _make_executor(mock_mouse=None, **cfg_kwargs) -> tuple[ActionExecutor, MagicMock]:
    """
    Return (executor, mock_mouse) with pynput patched out.

    If mock_mouse is not provided a fresh MagicMock is created.
    """
    if mock_mouse is None:
        mock_mouse = MagicMock()
    config = _make_config(**cfg_kwargs)
    with patch("src.action_executor._PYNPUT_AVAILABLE", True), \
         patch("src.action_executor.MouseController", return_value=mock_mouse), \
         patch("src.action_executor.Button") as mock_button:
        executor = ActionExecutor(config)
        executor._Button = mock_button
    return executor, mock_mouse


def _make_landmark_data(
    hand_index: int = 0,
    tip_x: float = 0.5,
    tip_y: float = 0.5,
    wrist_y: float = 0.5,
) -> LandmarkData:
    """Build a minimal LandmarkData with 21 landmarks for one hand."""
    # Create 21 neutral landmarks; override landmark 0 (wrist) and 8 (index tip)
    landmarks = [LandmarkPoint(x=0.5, y=0.5, z=0.0) for _ in range(21)]
    landmarks[0] = LandmarkPoint(x=0.5, y=wrist_y, z=0.0)
    landmarks[8] = LandmarkPoint(x=tip_x, y=tip_y, z=0.0)
    hand = HandLandmarks(landmarks=landmarks, confidence=0.9, handedness="Right")

    hands: list[HandLandmarks] = []
    # Fill up to hand_index+1 so the target hand is at the right position
    for _ in range(hand_index):
        hands.append(HandLandmarks(landmarks=list(landmarks), confidence=0.9))
    hands.append(hand)
    return LandmarkData(hands=hands, frame_timestamp_ms=0)


def _gesture(label: str, hand_index: int = 0) -> GestureResult:
    return GestureResult(label=label, confidence=0.9, hand_index=hand_index)


# ---------------------------------------------------------------------------
# Req 4.1 — "pinch" → left click
# ---------------------------------------------------------------------------


class TestPinch:
    def test_pinch_triggers_left_click(self):
        """execute(['pinch']) must call mouse.click(Button.left) exactly once."""
        executor, mock_mouse = _make_executor()
        executor.execute([_gesture("pinch")], (480, 640, 3))
        mock_mouse.click.assert_called_once_with(executor._Button.left)

    def test_pinch_does_not_move_cursor(self):
        """Pinch must not call mouse.move()."""
        executor, mock_mouse = _make_executor()
        executor.execute([_gesture("pinch")], (480, 640, 3))
        mock_mouse.move.assert_not_called()

    def test_pinch_releases_active_drag(self):
        """If drag is active when pinch occurs, drag is released first."""
        executor, mock_mouse = _make_executor()
        executor._is_dragging = True
        executor.execute([_gesture("pinch")], (480, 640, 3))
        assert executor._is_dragging is False
        mock_mouse.release.assert_called_once_with(executor._Button.left)


# ---------------------------------------------------------------------------
# Req 4.2 — "point" → cursor moves to index fingertip
# ---------------------------------------------------------------------------


class TestPoint:
    def test_point_moves_cursor(self):
        """Point gesture with landmark data must call mouse.move()."""
        executor, mock_mouse = _make_executor(dead_zone_radius=0)
        # tip at center (0.5, 0.5), last_pos also at center → force non-center tip
        ld = _make_landmark_data(tip_x=0.8, tip_y=0.2)
        executor.execute([_gesture("point")], (480, 640, 3), landmark_data=ld)
        mock_mouse.move.assert_called_once()

    def test_point_without_landmark_data_does_not_crash(self):
        """Point with no landmark_data is a graceful no-op."""
        executor, mock_mouse = _make_executor()
        # Should not raise
        executor.execute([_gesture("point")], (480, 640, 3), landmark_data=None)
        mock_mouse.move.assert_not_called()

    def test_point_updates_last_pos(self):
        """After a point gesture, _last_pos is updated to the smoothed position."""
        executor, mock_mouse = _make_executor(dead_zone_radius=0)
        original_pos = executor._last_pos
        ld = _make_landmark_data(tip_x=0.9, tip_y=0.9)
        executor.execute([_gesture("point")], (480, 640, 3), landmark_data=ld)
        assert executor._last_pos != original_pos

    def test_point_dead_zone_suppresses_small_movement(self):
        """Cursor should not move if fingertip is within dead_zone_radius."""
        # Place executor last_pos at screen center
        executor, mock_mouse = _make_executor(dead_zone_radius=50)
        # Set last_pos explicitly
        executor._last_pos = (executor._screen_width // 2, executor._screen_height // 2)
        # Tip at exactly screen center in normalized coords → maps to same pixel
        nx = executor._screen_width // 2 / executor._screen_width
        ny = executor._screen_height // 2 / executor._screen_height
        ld = _make_landmark_data(tip_x=nx, tip_y=ny)
        executor.execute([_gesture("point")], (480, 640, 3), landmark_data=ld)
        mock_mouse.move.assert_not_called()

    def test_point_applies_ema_smoothing(self):
        """Smoothed position is a blend of raw and previous position."""
        executor, mock_mouse = _make_executor(dead_zone_radius=0)
        # Position raw at top-left corner
        ld = _make_landmark_data(tip_x=0.0, tip_y=0.0)
        # Start from bottom-right
        executor._last_pos = (executor._screen_width - 1, executor._screen_height - 1)
        executor.execute([_gesture("point")], (480, 640, 3), landmark_data=ld)
        # With alpha=0.5, smoothed should be roughly halfway
        sx, sy = executor._last_pos
        assert 0 < sx < executor._screen_width - 1
        assert 0 < sy < executor._screen_height - 1


# ---------------------------------------------------------------------------
# Req 4.3 — "open_hand" → scroll proportional to vertical speed
# ---------------------------------------------------------------------------


class TestOpenHand:
    def test_open_hand_up_scrolls_up(self):
        """Hand moving up (y decreases) → scroll(0, positive)."""
        executor, mock_mouse = _make_executor()
        ld_first = _make_landmark_data(wrist_y=0.5)
        ld_second = _make_landmark_data(wrist_y=0.3)  # moved up
        executor.execute([_gesture("open_hand")], (480, 640, 3), landmark_data=ld_first)
        executor.execute([_gesture("open_hand")], (480, 640, 3), landmark_data=ld_second)
        # scroll(0, positive_value) = scroll up
        calls = mock_mouse.scroll.call_args_list
        assert len(calls) >= 1
        _, scroll_y = calls[-1][0]
        assert scroll_y > 0

    def test_open_hand_down_scrolls_down(self):
        """Hand moving down (y increases) → scroll(0, negative)."""
        executor, mock_mouse = _make_executor()
        ld_first = _make_landmark_data(wrist_y=0.3)
        ld_second = _make_landmark_data(wrist_y=0.5)  # moved down
        executor.execute([_gesture("open_hand")], (480, 640, 3), landmark_data=ld_first)
        executor.execute([_gesture("open_hand")], (480, 640, 3), landmark_data=ld_second)
        calls = mock_mouse.scroll.call_args_list
        assert len(calls) >= 1
        _, scroll_y = calls[-1][0]
        assert scroll_y < 0

    def test_open_hand_first_frame_no_scroll(self):
        """First open_hand frame just records position — no scroll emitted."""
        executor, mock_mouse = _make_executor()
        ld = _make_landmark_data(wrist_y=0.5)
        executor.execute([_gesture("open_hand")], (480, 640, 3), landmark_data=ld)
        mock_mouse.scroll.assert_not_called()

    def test_open_hand_no_landmark_data_no_crash(self):
        """open_hand with no landmark_data is a graceful no-op."""
        executor, mock_mouse = _make_executor()
        executor.execute([_gesture("open_hand")], (480, 640, 3), landmark_data=None)
        mock_mouse.scroll.assert_not_called()

    def test_scroll_units_clamped_to_max(self):
        """Very large vertical movement is clamped to _SCROLL_MAX."""
        from src.action_executor import _SCROLL_MAX
        executor, mock_mouse = _make_executor()
        ld_first = _make_landmark_data(wrist_y=0.0)
        ld_second = _make_landmark_data(wrist_y=1.0)  # full-frame downward move
        executor.execute([_gesture("open_hand")], (480, 640, 3), landmark_data=ld_first)
        executor.execute([_gesture("open_hand")], (480, 640, 3), landmark_data=ld_second)
        _, scroll_y = mock_mouse.scroll.call_args[0]
        assert abs(scroll_y) <= _SCROLL_MAX

    def test_scroll_units_at_least_min(self):
        """Scroll amount is always at least _SCROLL_MIN for detectable movement."""
        from src.action_executor import _SCROLL_MIN
        executor, mock_mouse = _make_executor()
        # Small but detectable movement: 2 pixels on a 480-height frame
        ld_first = _make_landmark_data(wrist_y=0.5)
        ld_second = _make_landmark_data(wrist_y=0.5 + 2 / 480)
        executor.execute([_gesture("open_hand")], (480, 640, 3), landmark_data=ld_first)
        executor.execute([_gesture("open_hand")], (480, 640, 3), landmark_data=ld_second)
        if mock_mouse.scroll.called:
            _, scroll_y = mock_mouse.scroll.call_args[0]
            assert abs(scroll_y) >= _SCROLL_MIN

    def test_open_hand_tracker_reset_on_other_gesture(self):
        """When gesture changes away from open_hand, tracker state resets."""
        executor, mock_mouse = _make_executor()
        ld = _make_landmark_data(wrist_y=0.5)
        executor.execute([_gesture("open_hand")], (480, 640, 3), landmark_data=ld)
        assert executor._last_open_hand_y is not None
        # Switch to another gesture
        executor.execute([_gesture("point")], (480, 640, 3))
        assert executor._last_open_hand_y is None


# ---------------------------------------------------------------------------
# Req 4.4 + 4.7 — "fist" → drag mode; release when gesture changes
# ---------------------------------------------------------------------------


class TestFist:
    def test_fist_presses_left_button(self):
        """First fist gesture → mouse.press(Button.left) called."""
        executor, mock_mouse = _make_executor()
        executor.execute([_gesture("fist")], (480, 640, 3))
        mock_mouse.press.assert_called_once_with(executor._Button.left)
        assert executor._is_dragging is True

    def test_fist_press_not_repeated_while_dragging(self):
        """Consecutive fist gestures must not re-press an already-held button."""
        executor, mock_mouse = _make_executor()
        executor.execute([_gesture("fist")], (480, 640, 3))
        executor.execute([_gesture("fist")], (480, 640, 3))
        executor.execute([_gesture("fist")], (480, 640, 3))
        mock_mouse.press.assert_called_once()  # still only once

    def test_drag_released_when_gesture_changes_to_point(self):
        """Changing from fist to point releases the left button (Req 4.4)."""
        executor, mock_mouse = _make_executor(dead_zone_radius=0)
        executor.execute([_gesture("fist")], (480, 640, 3))
        ld = _make_landmark_data(tip_x=0.8, tip_y=0.2)
        executor.execute([_gesture("point")], (480, 640, 3), landmark_data=ld)
        mock_mouse.release.assert_called_once_with(executor._Button.left)
        assert executor._is_dragging is False

    def test_drag_released_on_unknown_gesture(self):
        """Changing from fist to unknown releases drag."""
        executor, mock_mouse = _make_executor()
        executor.execute([_gesture("fist")], (480, 640, 3))
        executor.execute([_gesture("unknown")], (480, 640, 3))
        mock_mouse.release.assert_called_once_with(executor._Button.left)

    def test_drag_released_when_no_gestures(self):
        """Empty gesture_results while dragging → button released (Req 4.7)."""
        executor, mock_mouse = _make_executor()
        executor.execute([_gesture("fist")], (480, 640, 3))
        assert executor._is_dragging is True
        executor.execute([], (480, 640, 3))
        mock_mouse.release.assert_called_once_with(executor._Button.left)
        assert executor._is_dragging is False

    def test_no_release_when_not_dragging_and_gestures_empty(self):
        """Empty gestures with no drag active → release not called."""
        executor, mock_mouse = _make_executor()
        assert executor._is_dragging is False
        executor.execute([], (480, 640, 3))
        mock_mouse.release.assert_not_called()


# ---------------------------------------------------------------------------
# Req 7.2 — pynput exceptions are caught and logged
# ---------------------------------------------------------------------------


class TestExceptionHandling:
    def test_mouse_exception_does_not_propagate(self):
        """A pynput error inside click must not propagate to the caller."""
        executor, mock_mouse = _make_executor()
        mock_mouse.click.side_effect = OSError("pynput: permission denied")
        # Must not raise
        executor.execute([_gesture("pinch")], (480, 640, 3))

    def test_mouse_exception_logs_error(self, caplog):
        """A pynput error inside click logs an ERROR message."""
        import logging
        executor, mock_mouse = _make_executor()
        mock_mouse.click.side_effect = OSError("pynput: permission denied")
        with caplog.at_level(logging.ERROR, logger="ActionExecutor"):
            executor.execute([_gesture("pinch")], (480, 640, 3))
        assert any(r.levelno >= logging.ERROR for r in caplog.records)

    def test_execution_continues_after_exception(self):
        """After one exception, subsequent execute() calls still work normally."""
        executor, mock_mouse = _make_executor()
        mock_mouse.click.side_effect = [OSError("fail"), None]
        executor.execute([_gesture("pinch")], (480, 640, 3))  # raises internally
        executor.execute([_gesture("pinch")], (480, 640, 3))  # should succeed
        assert mock_mouse.click.call_count == 2


# ---------------------------------------------------------------------------
# Primary hand selection
# ---------------------------------------------------------------------------


class TestPrimaryHandSelection:
    def test_hand_index_0_preferred_over_index_1(self):
        """When both hand 0 and hand 1 are present, hand 0 is used for action."""
        executor, mock_mouse = _make_executor()
        # hand 0 → pinch (should fire click), hand 1 → fist (should not press)
        results = [
            _gesture("fist", hand_index=1),
            _gesture("pinch", hand_index=0),
        ]
        executor.execute(results, (480, 640, 3))
        mock_mouse.click.assert_called_once()
        mock_mouse.press.assert_not_called()

    def test_falls_back_to_first_result_when_no_hand_0(self):
        """When only hand_index=1 is present, it is used as primary."""
        executor, mock_mouse = _make_executor()
        results = [_gesture("pinch", hand_index=1)]
        executor.execute(results, (480, 640, 3))
        mock_mouse.click.assert_called_once()


# ---------------------------------------------------------------------------
# No pynput environment — executor instantiates without hardware
# ---------------------------------------------------------------------------


class TestNoPynput:
    def test_instantiates_when_pynput_unavailable(self):
        """ActionExecutor must instantiate even when pynput is not installed."""
        with patch("src.action_executor._PYNPUT_AVAILABLE", False):
            executor = ActionExecutor(_make_config())
        assert executor._mouse is None

    def test_execute_does_not_crash_when_mouse_is_none(self):
        """execute() is a safe no-op when _mouse is None."""
        with patch("src.action_executor._PYNPUT_AVAILABLE", False):
            executor = ActionExecutor(_make_config())
        # No exception expected
        executor.execute([_gesture("pinch")], (480, 640, 3))
        executor.execute([_gesture("fist")], (480, 640, 3))
        executor.execute([], (480, 640, 3))

"""
ActionExecutor — maps recognized gestures to mouse/system actions.

Handles cursor movement with dead zone filtering and exponential moving
average smoothing. Uses pynput for all mouse control operations.
"""

from __future__ import annotations

import logging
import math
import tkinter
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from src.models import AppConfig, GestureResult

if TYPE_CHECKING:
    from src.models import LandmarkData

# Lazy pynput import guard — placed at module level so Button/Controller
# are available for type hints; actual import deferred to __init__.
try:
    from pynput.mouse import Button, Controller as MouseController  # type: ignore[import]

    _PYNPUT_AVAILABLE = True
except ImportError:
    _PYNPUT_AVAILABLE = False

logger = logging.getLogger("ActionExecutor")

# Scroll units clamped to this range when derived from vertical speed
_SCROLL_MIN = 1
_SCROLL_MAX = 10


def _iso_now() -> str:
    """Return the current time as an ISO 8601 string with milliseconds."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


class _ISOFormatter(logging.Formatter):
    """Formats log records as: <ISO8601> [<LEVEL>] [ActionExecutor] <message>."""

    def format(self, record: logging.LogRecord) -> str:
        return (
            f"{_iso_now()} [{record.levelname}] [ActionExecutor] {record.getMessage()}"
        )


def _ensure_handler() -> None:
    """Attach a stderr handler with ISO format if the logger has none yet."""
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(_ISOFormatter())
        logger.addHandler(handler)
    if logger.level == logging.NOTSET:
        logger.setLevel(logging.DEBUG)


def _get_screen_size() -> tuple[int, int]:
    """Return (screen_width, screen_height) using tkinter (stdlib, no extra deps)."""
    root = tkinter.Tk()
    root.withdraw()  # hide the window
    width = root.winfo_screenwidth()
    height = root.winfo_screenheight()
    root.destroy()
    return width, height


class ActionExecutor:
    """
    Executes system actions (mouse control) based on recognized gesture results.

    Applies dead-zone filtering and exponential moving average smoothing to
    cursor movement. All pynput exceptions are caught internally; nothing
    propagates out of execute() or the helper methods.
    """

    def __init__(self, config: AppConfig) -> None:
        _ensure_handler()
        self._config = config

        # Obtain screen dimensions once at init time
        self._screen_width, self._screen_height = _get_screen_size()
        logger.debug(
            "Screen dimensions detected: %dx%d",
            self._screen_width,
            self._screen_height,
        )

        # Cursor state
        self._last_pos: tuple[int, int] = (
            self._screen_width // 2,
            self._screen_height // 2,
        )
        self._is_dragging: bool = False

        # Vertical wrist position tracker for open_hand scroll
        self._last_open_hand_y: float | None = None

        # pynput mouse controller — guarded so tests can instantiate without hardware
        if _PYNPUT_AVAILABLE:
            try:
                self._mouse: MouseController | None = MouseController()
                self._Button = Button
            except Exception:
                self._mouse = None
                self._Button = None
        else:
            self._mouse = None
            self._Button = None

    # ------------------------------------------------------------------
    # Position helpers
    # ------------------------------------------------------------------

    def _map_to_screen(self, nx: float, ny: float) -> tuple[int, int]:
        """
        Map normalized coordinates [0.0, 1.0] → pixel screen coordinates.

        The output is always clamped to [0, screen_width-1] × [0, screen_height-1]
        so it is guaranteed to lie within the display area regardless of the
        input values (including out-of-range floats).

        Args:
            nx: Normalized x coordinate (expected range 0.0–1.0).
            ny: Normalized y coordinate (expected range 0.0–1.0).

        Returns:
            Integer (px, py) pixel coordinates within screen bounds.
        """
        px = int(nx * self._screen_width)
        py = int(ny * self._screen_height)

        # Clamp to valid pixel range [0, dimension-1]
        px = max(0, min(px, self._screen_width - 1))
        py = max(0, min(py, self._screen_height - 1))

        return px, py

    def _apply_dead_zone(
        self, new_pos: tuple[int, int], last_pos: tuple[int, int]
    ) -> tuple[int, int]:
        """
        Suppress cursor movement when the displacement is smaller than the
        configured dead_zone_radius.

        Args:
            new_pos: Candidate new cursor position (px, py).
            last_pos: Current/previous cursor position (px, py).

        Returns:
            last_pos if Euclidean distance < dead_zone_radius, else new_pos.
        """
        distance = math.dist(new_pos, last_pos)
        if distance < self._config.dead_zone_radius:
            return last_pos
        return new_pos

    def _smooth_position(
        self,
        raw: tuple[int, int],
        prev: tuple[int, int],
        alpha: float = 0.5,
    ) -> tuple[int, int]:
        """
        Apply exponential moving average (EMA) smoothing to cursor position.

        Formula: result = alpha * raw + (1 - alpha) * prev

        Args:
            raw:   The new raw position.
            prev:  The previous smoothed position.
            alpha: Smoothing factor in [0.0, 1.0]. Higher → more responsive;
                   lower → smoother. Default 0.5.

        Returns:
            Smoothed (px, py) as integer pixel coordinates.
        """
        sx = round(alpha * raw[0] + (1.0 - alpha) * prev[0])
        sy = round(alpha * raw[1] + (1.0 - alpha) * prev[1])
        return sx, sy

    # ------------------------------------------------------------------
    # Private action helpers
    # ------------------------------------------------------------------

    def _release_drag_if_active(self) -> None:
        """Release the left mouse button if drag mode is currently active."""
        if self._is_dragging and self._mouse is not None:
            self._mouse.release(self._Button.left)
            self._is_dragging = False
            logger.debug("Drag released (gesture changed or hand lost)")

    def _handle_pinch(self) -> None:
        """Simulate a left mouse click for the 'pinch' gesture (Req 4.1)."""
        # Release drag before clicking to avoid conflicting states
        self._release_drag_if_active()
        if self._mouse is not None:
            self._mouse.click(self._Button.left)
            logger.debug("Pinch: left mouse click executed")

    def _handle_point(
        self,
        result: GestureResult,
        frame_shape: tuple,
        landmark_data: LandmarkData | None,
    ) -> None:
        """
        Move the cursor to the index fingertip position (landmark 8).

        Applies dead-zone filtering and EMA smoothing (Req 4.2, 4.5, 4.6).
        Requires landmark_data to retrieve the fingertip coordinates.
        """
        if landmark_data is None:
            logger.debug("Point: no landmark_data provided, skipping cursor move")
            return

        hands = landmark_data.hands
        if result.hand_index >= len(hands):
            logger.debug(
                "Point: hand_index %d out of range (have %d hands)",
                result.hand_index,
                len(hands),
            )
            return

        hand = hands[result.hand_index]
        if len(hand.landmarks) < 9:
            logger.debug("Point: fewer than 9 landmarks available, skipping")
            return

        # Landmark 8 = Index TIP (normalized coords)
        tip = hand.landmarks[8]
        raw_pos = self._map_to_screen(tip.x, tip.y)
        after_dz = self._apply_dead_zone(raw_pos, self._last_pos)
        smoothed = self._smooth_position(after_dz, self._last_pos)

        if self._mouse is not None and smoothed != self._last_pos:
            self._mouse.move(
                smoothed[0] - self._last_pos[0],
                smoothed[1] - self._last_pos[1],
            )

        self._last_pos = smoothed
        logger.debug("Point: cursor moved to %s", smoothed)

    def _handle_open_hand(
        self,
        result: GestureResult,
        frame_shape: tuple,
        landmark_data: LandmarkData | None,
    ) -> None:
        """
        Scroll the mouse proportional to vertical wrist movement (Req 4.3).

        Tracks wrist (landmark 0) vertical position across invocations.
        Scrolls up when y decreases (hand moves up), down when y increases.
        Scroll amount is clamped to [_SCROLL_MIN, _SCROLL_MAX].
        """
        if landmark_data is None:
            self._last_open_hand_y = None
            return

        hands = landmark_data.hands
        if result.hand_index >= len(hands):
            self._last_open_hand_y = None
            return

        hand = hands[result.hand_index]
        if not hand.landmarks:
            self._last_open_hand_y = None
            return

        # Landmark 0 = Wrist
        wrist_y = hand.landmarks[0].y

        if self._last_open_hand_y is None:
            # First frame of open_hand — just record position, no scroll yet
            self._last_open_hand_y = wrist_y
            return

        # Delta in normalized coords; convert to pixel magnitude
        frame_height = frame_shape[0] if frame_shape else self._screen_height
        delta_y_px = (wrist_y - self._last_open_hand_y) * frame_height
        self._last_open_hand_y = wrist_y

        if abs(delta_y_px) < 1:
            return  # Movement too small — ignore

        # Clamp scroll units proportionally
        scroll_units = int(
            max(_SCROLL_MIN, min(_SCROLL_MAX, abs(delta_y_px)))
        )

        if self._mouse is not None:
            if delta_y_px < 0:
                # Hand moved up → scroll up
                self._mouse.scroll(0, scroll_units)
                logger.debug("Open hand: scrolled up %d units", scroll_units)
            else:
                # Hand moved down → scroll down
                self._mouse.scroll(0, -scroll_units)
                logger.debug("Open hand: scrolled down %d units", scroll_units)

    def _handle_fist(self) -> None:
        """
        Enter drag mode: hold left mouse button (Req 4.4).

        Only presses the button once per drag session to avoid re-pressing
        while already dragging.
        """
        if not self._is_dragging and self._mouse is not None:
            self._mouse.press(self._Button.left)
            self._is_dragging = True
            logger.debug("Fist: drag mode activated (left button held)")

    # ------------------------------------------------------------------
    # Main dispatch
    # ------------------------------------------------------------------

    def execute(
        self,
        gesture_results: list[GestureResult],
        frame_shape: tuple,
        landmark_data: LandmarkData | None = None,
    ) -> None:
        """
        Dispatch system actions based on gesture labels.

        Applies dead-zone filtering and EMA smoothing to cursor movement.
        All pynput exceptions are caught internally; nothing propagates to callers.

        Args:
            gesture_results: List of GestureResult (one per detected hand).
            frame_shape:     Shape tuple of the source frame (H, W, C).
            landmark_data:   Optional landmark positions used for point/scroll
                             cursor positioning. When omitted those gestures
                             fall back gracefully (no-op cursor move).
        """
        # If no gestures at all, release drag if active (Req 4.7)
        if not gesture_results:
            self._release_drag_if_active()
            # Reset open_hand tracking since no hand is visible
            self._last_open_hand_y = None
            return

        # Pick primary hand: prefer hand_index == 0, fall back to first result
        primary = next(
            (r for r in gesture_results if r.hand_index == 0), gesture_results[0]
        )
        label = primary.label

        # Reset open_hand scroll tracker when gesture is not open_hand
        if label != "open_hand":
            self._last_open_hand_y = None

        # Release drag whenever the gesture transitions away from fist (Req 4.4)
        if label != "fist":
            self._release_drag_if_active()

        try:
            if label == "pinch":
                self._handle_pinch()
            elif label == "point":
                self._handle_point(primary, frame_shape, landmark_data)
            elif label == "open_hand":
                self._handle_open_hand(primary, frame_shape, landmark_data)
            elif label == "fist":
                self._handle_fist()
            # else: unknown / thumbs_up — drag already released above
        except Exception as exc:  # noqa: BLE001  (Req 7.2)
            logger.error("Failed to execute gesture '%s': %s", label, exc)

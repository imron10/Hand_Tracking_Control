"""
Overlay — draws landmarks, gesture labels, confidence scores, and status
messages onto a video frame using OpenCV.

All drawing is performed on a copy of the input frame so the original
numpy array is never mutated.

Log format: <ISO8601_timestamp> [<LEVEL>] [Overlay] <description>
"""

from __future__ import annotations

import logging

import cv2
import numpy as np

from src.models import GestureResult, LandmarkData

logger = logging.getLogger("Overlay")

# ---------------------------------------------------------------------------
# MediaPipe hand connection pairs (landmark index pairs to draw as lines).
# Covers all 21 landmark indices (0–20).
# ---------------------------------------------------------------------------

_HAND_CONNECTIONS: list[tuple[int, int]] = [
    # Thumb
    (0, 1), (1, 2), (2, 3), (3, 4),
    # Index finger
    (0, 5), (5, 6), (6, 7), (7, 8),
    # Middle finger
    (0, 9), (9, 10), (10, 11), (11, 12),
    # Ring finger
    (0, 13), (13, 14), (14, 15), (15, 16),
    # Pinky
    (0, 17), (17, 18), (18, 19), (19, 20),
    # Palm cross-connections
    (5, 9), (9, 13), (13, 17),
]

# ---------------------------------------------------------------------------
# Drawing constants — colours in BGR (OpenCV convention)
# ---------------------------------------------------------------------------

# Landmark point colour: cyan
_LANDMARK_COLOUR: tuple[int, int, int] = (255, 255, 0)
# Connection line colour: white
_CONNECTION_COLOUR: tuple[int, int, int] = (255, 255, 255)
# Gesture label text colour: bright green
_LABEL_COLOUR: tuple[int, int, int] = (0, 255, 0)
# "Unknown" gesture label colour: yellow
_UNKNOWN_LABEL_COLOUR: tuple[int, int, int] = (0, 255, 255)
# Status message colour: orange-red
_STATUS_COLOUR: tuple[int, int, int] = (0, 100, 255)

# Radius of the filled circle drawn for each landmark point
_LANDMARK_RADIUS: int = 5
# Thickness of connection lines
_CONNECTION_THICKNESS: int = 2

# Font used for all overlay text
_FONT = cv2.FONT_HERSHEY_SIMPLEX
_LABEL_FONT_SCALE: float = 1.0
_LABEL_FONT_THICKNESS: int = 2
_STATUS_FONT_SCALE: float = 0.8
_STATUS_FONT_THICKNESS: int = 2

# Minimum confidence threshold for displaying a gesture label (Req 5.3)
_CONFIDENCE_THRESHOLD: float = 0.75

# Duration after which the no-hand message is shown, in milliseconds (Req 5.5)
_NO_HAND_TIMEOUT_MS: int = 2000


class Overlay:
    """
    Renders hand tracking feedback on top of video frames.

    All drawing is performed with OpenCV (cv2) on a copy of the input
    frame.  The original frame is never modified.

    Requirements covered:
        5.1 — Real-time video feed with minimal latency (render ≤ 100ms, caller's responsibility)
        5.2 — Draw all 21 landmarks as points and connection lines
        5.3 — Display gesture label when confidence ≥ 0.75; remove when below
        5.4 — Confidence score updated every render call (within 100ms loop)
        5.5 — Show "Tangan tidak terdeteksi" when no_hand_duration_ms > 2000
        5.6 — Show "unknown" label when hand detected but no gesture meets threshold
    """

    def render(
        self,
        frame: np.ndarray,
        landmark_data: LandmarkData,
        gesture_results: list[GestureResult],
        no_hand_duration_ms: int,
    ) -> np.ndarray:
        """
        Draw landmarks, connection lines, gesture labels, confidence scores,
        and status messages onto a copy of *frame*.

        Parameters
        ----------
        frame:
            Source video frame as a numpy array (H × W × 3, BGR uint8).
        landmark_data:
            Detected hand landmarks for this frame.  When hands is empty,
            no landmarks are drawn.
        gesture_results:
            Gesture recognition results for this frame (one per hand).
        no_hand_duration_ms:
            Milliseconds elapsed since the last frame that contained a hand.
            Passed directly from the main loop timer.

        Returns
        -------
        np.ndarray
            Annotated frame (same shape and dtype as *frame*).
        """
        # Work on a copy so the caller's frame is never mutated (Req 5.1 / design)
        annotated = frame.copy()

        height, width = annotated.shape[:2]

        # ------------------------------------------------------------------
        # 1. Draw landmark points and connection lines (Req 5.2)
        # ------------------------------------------------------------------
        for hand in landmark_data.hands:
            lms = hand.landmarks
            if len(lms) < 21:
                logger.warning(
                    "Expected 21 landmarks for hand rendering, got %d. Skipping.",
                    len(lms),
                )
                continue

            # Convert normalised [0,1] coords to pixel coords once
            pts: list[tuple[int, int]] = [
                (int(lp.x * width), int(lp.y * height)) for lp in lms
            ]

            # Draw connection lines first (so points are drawn on top)
            for start_idx, end_idx in _HAND_CONNECTIONS:
                cv2.line(
                    annotated,
                    pts[start_idx],
                    pts[end_idx],
                    _CONNECTION_COLOUR,
                    _CONNECTION_THICKNESS,
                )

            # Draw landmark points as filled circles
            for pt in pts:
                cv2.circle(
                    annotated,
                    pt,
                    _LANDMARK_RADIUS,
                    _LANDMARK_COLOUR,
                    -1,  # filled circle
                )

        # ------------------------------------------------------------------
        # 2. Display gesture label(s) and confidence score(s) (Req 5.3, 5.4, 5.6)
        #
        # The label is drawn in the top 10% of the frame height.
        # • confidence ≥ 0.75  → show the gesture label + score
        # • any hand detected but all confidence < 0.75 → show "unknown"
        # • no hands detected  → no gesture label (only status message applies)
        # ------------------------------------------------------------------
        top_10_pct_y = max(1, int(height * 0.10))

        hands_detected = len(landmark_data.hands) > 0

        if hands_detected:
            # Gather results with confidence ≥ threshold
            high_conf_results = [
                r for r in gesture_results if r.confidence >= _CONFIDENCE_THRESHOLD
            ]

            if high_conf_results:
                # One label per hand with qualifying confidence — stack vertically
                y_cursor = max(40, top_10_pct_y)
                for result in high_conf_results:
                    label_text = result.label
                    conf_text = f"{label_text}  {result.confidence:.2f}"

                    # Draw a dark semi-transparent background for readability
                    (text_w, text_h), baseline = cv2.getTextSize(
                        conf_text, _FONT, _LABEL_FONT_SCALE, _LABEL_FONT_THICKNESS
                    )
                    bg_x1, bg_y1 = 8, y_cursor - text_h - baseline
                    bg_x2, bg_y2 = 8 + text_w + 4, y_cursor + baseline
                    cv2.rectangle(annotated, (bg_x1, bg_y1), (bg_x2, bg_y2), (0, 0, 0), -1)

                    cv2.putText(
                        annotated,
                        conf_text,
                        (10, y_cursor),
                        _FONT,
                        _LABEL_FONT_SCALE,
                        _LABEL_COLOUR,
                        _LABEL_FONT_THICKNESS,
                        cv2.LINE_AA,
                    )
                    y_cursor += text_h + baseline + 8
            else:
                # Hand detected but no gesture meets threshold → "unknown" (Req 5.6)
                unknown_text = "unknown"
                (text_w, text_h), baseline = cv2.getTextSize(
                    unknown_text, _FONT, _LABEL_FONT_SCALE, _LABEL_FONT_THICKNESS
                )
                y_pos = max(40, top_10_pct_y)
                bg_x1, bg_y1 = 8, y_pos - text_h - baseline
                bg_x2, bg_y2 = 8 + text_w + 4, y_pos + baseline
                cv2.rectangle(annotated, (bg_x1, bg_y1), (bg_x2, bg_y2), (0, 0, 0), -1)

                cv2.putText(
                    annotated,
                    unknown_text,
                    (10, y_pos),
                    _FONT,
                    _LABEL_FONT_SCALE,
                    _UNKNOWN_LABEL_COLOUR,
                    _LABEL_FONT_THICKNESS,
                    cv2.LINE_AA,
                )

        # ------------------------------------------------------------------
        # 3. "Tangan tidak terdeteksi" status message (Req 5.5)
        #
        # Shown only when no_hand_duration_ms > 2000 AND no hands are
        # currently detected.  Removed automatically when a hand appears
        # (landmark_data.hands is non-empty).
        # ------------------------------------------------------------------
        if no_hand_duration_ms > _NO_HAND_TIMEOUT_MS:
            status_text = "Tangan tidak terdeteksi"
            (text_w, text_h), baseline = cv2.getTextSize(
                status_text, _FONT, _STATUS_FONT_SCALE, _STATUS_FONT_THICKNESS
            )
            # Centre the text horizontally, place at ~55% of height
            x_pos = (width - text_w) // 2
            y_pos = int(height * 0.55)

            # Dark background rectangle for visibility
            pad = 10
            cv2.rectangle(
                annotated,
                (x_pos - pad, y_pos - text_h - pad),
                (x_pos + text_w + pad, y_pos + baseline + pad),
                (0, 0, 0),
                -1,
            )
            cv2.putText(
                annotated,
                status_text,
                (x_pos, y_pos),
                _FONT,
                _STATUS_FONT_SCALE,
                _STATUS_COLOUR,
                _STATUS_FONT_THICKNESS,
                cv2.LINE_AA,
            )

        return annotated

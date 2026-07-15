"""
GestureRecognizer — interprets hand landmark positions into gesture labels.

Evaluates five gestures using geometric thresholds on normalized landmark
coordinates (x, y in [0.0, 1.0]):

    - pinch       : thumb tip close to index tip (< PINCH_DISTANCE_THRESHOLD)
    - fist        : all four non-thumb fingers folded (fold ratio > 0.5)
    - open_hand   : all five fingers extended (extension ratio > 0.8)
    - point       : only index finger extended (> 0.8), others folded (< 0.4)
    - thumbs_up   : only thumb extended vertically (> 0.7), fingers folded (< 0.4)

Each private evaluator returns a confidence score in [0.0, 1.0].
Task 8.2 adds the public recognize() method on top of these evaluators.

Log format: <ISO8601_timestamp> [<LEVEL>] [GestureRecognizer] <description>
"""

from __future__ import annotations

import logging
import math

from src.models import AppConfig, GestureResult, LandmarkData, LandmarkPoint

# ---------------------------------------------------------------------------
# Thresholds — no magic numbers in component code; all configurable as defaults
# ---------------------------------------------------------------------------

# Pinch: Euclidean distance in normalized [0,1] space between thumb tip and
# index tip. 40px on a 640-wide frame → 40/640 = 0.0625.
PINCH_DISTANCE_THRESHOLD: float = 0.0625

# Fist: a non-thumb finger is considered "folded" when its fold ratio exceeds
# this value (fold ratio > 0.5 means tip is significantly closer to palm).
FIST_FOLD_THRESHOLD: float = 0.5

# Open hand: all five fingers must have extension ratio above this value.
OPEN_HAND_EXTENSION_THRESHOLD: float = 0.8

# Point: index must be extended above this value; all others below the fold
# cutoff (POINT_OTHER_FOLD_THRESHOLD).
POINT_INDEX_EXTENSION_THRESHOLD: float = 0.8
POINT_OTHER_FOLD_THRESHOLD: float = 0.4

# Thumbs-up: thumb vertical extension ratio must exceed this value; all four
# non-thumb fingers must be folded below THUMBS_UP_FINGER_FOLD_THRESHOLD.
THUMBS_UP_THUMB_THRESHOLD: float = 0.7
THUMBS_UP_FINGER_FOLD_THRESHOLD: float = 0.4

# Minimum confidence for a gesture label to be reported; below this the label
# is coerced to "unknown".  Requirement 3.4 fixes this at 0.75.
GESTURE_CONFIDENCE_THRESHOLD: float = 0.75

# ---------------------------------------------------------------------------
# MediaPipe landmark indices (21 points, 0-indexed)
# ---------------------------------------------------------------------------

# Wrist
_WRIST = 0

# Thumb: CMC=1, MCP=2, IP=3 (equivalent to PIP for other fingers), TIP=4
_THUMB_CMC, _THUMB_MCP, _THUMB_IP, _THUMB_TIP = 1, 2, 3, 4
_THUMB_PIP = _THUMB_IP  # alias: thumb has IP instead of PIP

# Index finger: MCP=5, PIP=6, DIP=7, TIP=8
_INDEX_MCP, _INDEX_PIP, _INDEX_DIP, _INDEX_TIP = 5, 6, 7, 8

# Middle finger: MCP=9, PIP=10, DIP=11, TIP=12  (design table has a typo at 10)
_MIDDLE_MCP, _MIDDLE_PIP, _MIDDLE_DIP, _MIDDLE_TIP = 9, 10, 11, 12

# Ring finger: MCP=13, PIP=14, DIP=15, TIP=16
_RING_MCP, _RING_PIP, _RING_DIP, _RING_TIP = 13, 14, 15, 16

# Pinky finger: MCP=17, PIP=18, DIP=19, TIP=20
_PINKY_MCP, _PINKY_PIP, _PINKY_DIP, _PINKY_TIP = 17, 18, 19, 20

logger = logging.getLogger("GestureRecognizer")


# ---------------------------------------------------------------------------
# Internal geometry helpers
# ---------------------------------------------------------------------------

def _dist(a: LandmarkPoint, b: LandmarkPoint) -> float:
    """Euclidean distance between two landmark points in (x, y) space."""
    return math.sqrt((a.x - b.x) ** 2 + (a.y - b.y) ** 2)


def _finger_extension_ratio(
    tip: LandmarkPoint,
    mcp: LandmarkPoint,
    wrist: LandmarkPoint,
) -> float:
    """
    Return a value in [0.0, 1.0] representing how extended a finger is.

    Strategy: compare the distance from TIP to WRIST against the distance
    from MCP to WRIST.  When the finger is fully extended, TIP is farther
    from the wrist than MCP.  When fully folded, TIP is roughly at the same
    distance as MCP (or closer).

    Ratio = dist(TIP, WRIST) / (dist(MCP, WRIST) + ε)

    A ratio > 1.0 indicates extension; the value is clamped to [0.0, 1.0]
    using a sigmoid-like linear scale anchored at:
        - 0.0  when TIP is at the wrist (ratio ≈ 0)
        - 0.5  when TIP is at the MCP distance (ratio ≈ 1.0, just straightened)
        - 1.0  when TIP is ≈ 1.8× the MCP distance (clearly extended)

    This gives smooth confidence scores across the full gesture spectrum.
    """
    tip_wrist = _dist(tip, wrist)
    mcp_wrist = _dist(mcp, wrist)

    if mcp_wrist < 1e-6:
        return 0.0

    raw = tip_wrist / mcp_wrist
    # Map raw ratio to [0, 1]: 0→0, 1→0.5, 1.8→1.0
    # Linear: score = raw / 1.8, clamped
    score = raw / 1.8
    return max(0.0, min(1.0, score))


def _finger_fold_ratio(
    tip: LandmarkPoint,
    pip: LandmarkPoint,
    mcp: LandmarkPoint,
    wrist: LandmarkPoint,
) -> float:
    """
    Return a value in [0.0, 1.0] representing how folded (curled) a finger is.

    Strategy: folded = 1.0 - extension_ratio.  Uses the same geometry as
    _finger_extension_ratio so both functions are consistent.
    """
    return 1.0 - _finger_extension_ratio(tip, mcp, wrist)


def _thumb_vertical_extension_ratio(
    thumb_tip: LandmarkPoint,
    thumb_ip: LandmarkPoint,
    thumb_mcp: LandmarkPoint,
    wrist: LandmarkPoint,
) -> float:
    """
    Return a value in [0.0, 1.0] representing how much the thumb points
    upward (toward the top of the frame, i.e., lower y values in normalized
    coordinates where y=0 is the top).

    A "thumbs-up" means the thumb TIP has a significantly smaller y value
    than the wrist.  We measure the vertical displacement from wrist to tip
    relative to the hand height (MCP-to-wrist distance).

    vertical_lift = (wrist.y - thumb_tip.y)         # positive when TIP is above wrist
    hand_height   = max(wrist.y - thumb_mcp.y, ε)   # approximate hand scale

    ratio = vertical_lift / (hand_height * 2.0), clamped to [0, 1].
    A score of 1.0 means the thumb is lifted at least 2× the MCP-wrist gap.
    """
    vertical_lift = wrist.y - thumb_tip.y  # positive = tip is above wrist
    hand_ref = abs(wrist.y - thumb_mcp.y)

    if hand_ref < 1e-6:
        # Fall back to absolute y displacement from top of frame
        hand_ref = 0.3  # reasonable estimate for a normalized hand

    ratio = vertical_lift / (hand_ref * 2.0)
    return max(0.0, min(1.0, ratio))


# ---------------------------------------------------------------------------
# GestureRecognizer class — evaluators only (Task 8.1)
# recognize() is added in Task 8.2
# ---------------------------------------------------------------------------

class GestureRecognizer:
    """
    Evaluates hand landmark positions to produce per-gesture confidence scores.

    This class exposes five private evaluator methods (Task 8.1).  The public
    recognize() method (Task 8.2) calls these evaluators and returns a
    GestureResult per detected hand.

    All evaluators accept a list of exactly 21 LandmarkPoints and return a
    float confidence in [0.0, 1.0].

    Task 8.3 adds optional custom gesture-to-action mapping loaded from
    AppConfig when gesture_customization_enabled is True.
    """

    # Known gesture labels — only these are valid keys in gesture_action_map.
    KNOWN_GESTURES: frozenset[str] = frozenset(
        {"pinch", "fist", "open_hand", "point", "thumbs_up"}
    )

    # Maximum number of custom gesture-to-action mappings to load (Req 6.4).
    MAX_CUSTOM_MAPPINGS: int = 50

    def __init__(
        self,
        pinch_distance_threshold: float = PINCH_DISTANCE_THRESHOLD,
        fist_fold_threshold: float = FIST_FOLD_THRESHOLD,
        open_hand_extension_threshold: float = OPEN_HAND_EXTENSION_THRESHOLD,
        point_index_extension_threshold: float = POINT_INDEX_EXTENSION_THRESHOLD,
        point_other_fold_threshold: float = POINT_OTHER_FOLD_THRESHOLD,
        thumbs_up_thumb_threshold: float = THUMBS_UP_THUMB_THRESHOLD,
        thumbs_up_finger_fold_threshold: float = THUMBS_UP_FINGER_FOLD_THRESHOLD,
        config: AppConfig | None = None,
    ) -> None:
        """
        Initialise GestureRecognizer with configurable geometric thresholds
        and an optional AppConfig for custom gesture mapping (Task 8.3).

        All threshold parameters default to the values derived from
        Requirement 3.2.  Pass custom values to tune gesture sensitivity
        without changing code.

        If *config* is provided and config.gesture_customization_enabled is
        True, the custom gesture-to-action map is loaded from
        config.gesture_action_map.  Unrecognised gesture names are skipped
        with a WARNING log entry; at most MAX_CUSTOM_MAPPINGS valid entries
        are loaded (Req 6.4, 6.5).
        """
        self._pinch_distance_threshold = pinch_distance_threshold
        self._fist_fold_threshold = fist_fold_threshold
        self._open_hand_extension_threshold = open_hand_extension_threshold
        self._point_index_extension_threshold = point_index_extension_threshold
        self._point_other_fold_threshold = point_other_fold_threshold
        self._thumbs_up_thumb_threshold = thumbs_up_thumb_threshold
        self._thumbs_up_finger_fold_threshold = thumbs_up_finger_fold_threshold

        # Task 8.3 — custom gesture mapping state
        self._gesture_action_map: dict[str, str] = {}
        self._gesture_customization_enabled: bool = False

        if config is not None and config.gesture_customization_enabled:
            self._gesture_customization_enabled = True
            self._load_custom_gesture_map(config.gesture_action_map)

        logger.debug("GestureRecognizer initialised with threshold parameters.")

    # ------------------------------------------------------------------
    # Task 8.3 — Custom gesture map loading
    # ------------------------------------------------------------------

    def _load_custom_gesture_map(self, raw_map: dict[str, str]) -> None:
        """
        Load custom gesture-to-action mappings from the raw config dict.

        Rules (Req 6.4, 6.5):
          - Skip any entry whose gesture name is NOT in KNOWN_GESTURES and
            emit one WARNING log per skipped entry.
          - Load at most MAX_CUSTOM_MAPPINGS (50) valid entries.
          - If the number of valid entries exceeds the cap, emit a WARNING
            before truncating.

        Parameters
        ----------
        raw_map:
            The gesture_action_map dict from AppConfig (gesture → action).
        """
        valid: dict[str, str] = {}

        for gesture, action in raw_map.items():
            if gesture not in self.KNOWN_GESTURES:
                logger.warning(
                    "Nama gesture tidak dikenali dalam pemetaan kustom: '%s'. "
                    "Entri ini diabaikan. Gesture yang dikenali: %s.",
                    gesture,
                    sorted(self.KNOWN_GESTURES),
                )
                continue

            valid[gesture] = action

        if len(valid) > self.MAX_CUSTOM_MAPPINGS:
            logger.warning(
                "Jumlah pemetaan gesture kustom yang valid (%d) melebihi batas "
                "maksimal %d. Entri yang melebihi batas akan dipotong.",
                len(valid),
                self.MAX_CUSTOM_MAPPINGS,
            )
            # Keep only the first MAX_CUSTOM_MAPPINGS entries (insertion order,
            # guaranteed in Python 3.7+).
            valid = dict(list(valid.items())[: self.MAX_CUSTOM_MAPPINGS])

        self._gesture_action_map = valid
        logger.debug(
            "Memuat %d pemetaan gesture kustom.", len(self._gesture_action_map)
        )

    # ------------------------------------------------------------------
    # Task 8.3 — Public accessor for mapped action
    # ------------------------------------------------------------------

    def get_action_for_gesture(self, gesture_label: str) -> str | None:
        """
        Return the custom action string mapped to *gesture_label*, or None.

        Returns a non-None value only when:
          1. gesture_customization_enabled is True, AND
          2. gesture_label is present in the loaded _gesture_action_map.

        Parameters
        ----------
        gesture_label:
            The recognised gesture label (e.g. "pinch", "fist").

        Returns
        -------
        str | None
            The mapped action string, or None if no mapping exists or
            customisation is disabled.
        """
        if not self._gesture_customization_enabled:
            return None
        return self._gesture_action_map.get(gesture_label)

    # ------------------------------------------------------------------
    # Private evaluators — each returns a float confidence in [0.0, 1.0]
    # ------------------------------------------------------------------

    def _evaluate_pinch(self, lm: list[LandmarkPoint]) -> float:
        """
        Evaluate the "pinch" gesture: thumb tip close to index finger tip.

        Requirement 3.2: distance between thumb tip and index tip < 40px
        (normalised: < 40/640 ≈ 0.0625).

        Confidence increases linearly as distance decreases below the threshold:
            - confidence = 1.0  when distance == 0
            - confidence = 0.0  when distance >= threshold
            - interpolated linearly between those extremes

        Parameters
        ----------
        lm:
            List of exactly 21 LandmarkPoints in MediaPipe index order.

        Returns
        -------
        float
            Confidence score in [0.0, 1.0].
        """
        thumb_tip = lm[_THUMB_TIP]
        index_tip = lm[_INDEX_TIP]

        distance = _dist(thumb_tip, index_tip)

        if distance >= self._pinch_distance_threshold:
            return 0.0

        # Linear interpolation: 0 → 1.0, threshold → 0.0
        confidence = 1.0 - (distance / self._pinch_distance_threshold)
        return max(0.0, min(1.0, confidence))

    def _evaluate_fist(self, lm: list[LandmarkPoint]) -> float:
        """
        Evaluate the "fist" gesture: all four non-thumb fingers folded.

        Requirement 3.2: all 4 non-thumb fingers with fold ratio > 0.5.

        Confidence is the mean fold ratio of the four fingers, but only
        if *all four* exceed the fold threshold.  If any finger is extended
        above the complement of the threshold, confidence is penalised.

        Specifically:
            - Compute fold_ratio for each of the 4 fingers.
            - If all fold_ratios >= fist_fold_threshold: confidence = mean(fold_ratios)
            - Otherwise: confidence = mean(fold_ratios) * (n_folded / 4)
              giving partial credit only when most fingers are folded.

        Parameters
        ----------
        lm:
            List of exactly 21 LandmarkPoints.

        Returns
        -------
        float
            Confidence score in [0.0, 1.0].
        """
        wrist = lm[_WRIST]

        # (tip_idx, pip_idx, mcp_idx)
        fingers = [
            (lm[_INDEX_TIP],  lm[_INDEX_PIP],  lm[_INDEX_MCP]),
            (lm[_MIDDLE_TIP], lm[_MIDDLE_PIP], lm[_MIDDLE_MCP]),
            (lm[_RING_TIP],   lm[_RING_PIP],   lm[_RING_MCP]),
            (lm[_PINKY_TIP],  lm[_PINKY_PIP],  lm[_PINKY_MCP]),
        ]

        fold_ratios = [
            _finger_fold_ratio(tip, pip, mcp, wrist)
            for tip, pip, mcp in fingers
        ]

        n_folded = sum(1 for r in fold_ratios if r >= self._fist_fold_threshold)
        mean_fold = sum(fold_ratios) / len(fold_ratios)

        if n_folded == 4:
            return max(0.0, min(1.0, mean_fold))

        # Partial confidence: penalised for each unfolded finger
        return max(0.0, min(1.0, mean_fold * (n_folded / 4.0)))

    def _evaluate_open_hand(self, lm: list[LandmarkPoint]) -> float:
        """
        Evaluate the "open_hand" gesture: all five fingers extended.

        Requirement 3.2: all 5 fingers with extension ratio > 0.8.

        Confidence is the mean extension ratio of all five fingers, gated by
        whether *all five* exceed the extension threshold.  Partial credit is
        applied when fewer than five fingers are extended.

        The thumb uses the same distance-from-wrist strategy as the other
        fingers (TIP vs CMC for the reference joint).

        Parameters
        ----------
        lm:
            List of exactly 21 LandmarkPoints.

        Returns
        -------
        float
            Confidence score in [0.0, 1.0].
        """
        wrist = lm[_WRIST]

        # Thumb uses CMC as the "base" joint equivalent to MCP for other fingers
        thumb_ext = _finger_extension_ratio(lm[_THUMB_TIP], lm[_THUMB_CMC], wrist)

        other_fingers = [
            (lm[_INDEX_TIP],  lm[_INDEX_MCP]),
            (lm[_MIDDLE_TIP], lm[_MIDDLE_MCP]),
            (lm[_RING_TIP],   lm[_RING_MCP]),
            (lm[_PINKY_TIP],  lm[_PINKY_MCP]),
        ]

        ext_ratios = [thumb_ext] + [
            _finger_extension_ratio(tip, mcp, wrist) for tip, mcp in other_fingers
        ]

        n_extended = sum(
            1 for r in ext_ratios if r >= self._open_hand_extension_threshold
        )
        mean_ext = sum(ext_ratios) / len(ext_ratios)

        if n_extended == 5:
            return max(0.0, min(1.0, mean_ext))

        return max(0.0, min(1.0, mean_ext * (n_extended / 5.0)))

    def _evaluate_point(self, lm: list[LandmarkPoint]) -> float:
        """
        Evaluate the "point" gesture: only index finger extended, others folded.

        Requirement 3.2:
            - Index finger extension ratio > 0.8
            - All other fingers (thumb, middle, ring, pinky) fold ratio < 0.4
              (i.e., extension ratio > 0.6, meaning they are NOT extended)

        Wait — the requirement states fold ratio < 0.4 for others, meaning
        other fingers must be well-folded (fold_ratio >= 0.6, extension <= 0.4).

        Confidence is composed of:
            - index_score  : how strongly the index is extended
            - others_score : mean fold score of the four non-index fingers
        Both components must individually exceed their thresholds for a high
        confidence.  The combined score is the geometric mean.

        Parameters
        ----------
        lm:
            List of exactly 21 LandmarkPoints.

        Returns
        -------
        float
            Confidence score in [0.0, 1.0].
        """
        wrist = lm[_WRIST]

        # Index extension
        index_ext = _finger_extension_ratio(lm[_INDEX_TIP], lm[_INDEX_MCP], wrist)

        # Other fingers fold ratios (we want them folded, i.e. fold_ratio high)
        # Requirement says extension < 0.4, which means fold_ratio > 0.6
        # We use fold_ratio directly and check against (1 - point_other_fold_threshold)
        thumb_fold = _finger_fold_ratio(
            lm[_THUMB_TIP], lm[_THUMB_PIP], lm[_THUMB_MCP], wrist
        )
        middle_fold = _finger_fold_ratio(
            lm[_MIDDLE_TIP], lm[_MIDDLE_PIP], lm[_MIDDLE_MCP], wrist
        )
        ring_fold = _finger_fold_ratio(
            lm[_RING_TIP], lm[_RING_PIP], lm[_RING_MCP], wrist
        )
        pinky_fold = _finger_fold_ratio(
            lm[_PINKY_TIP], lm[_PINKY_PIP], lm[_PINKY_MCP], wrist
        )

        # Index must be extended above threshold
        if index_ext < self._point_index_extension_threshold:
            # Partial score — index not strongly enough extended
            index_score = index_ext / self._point_index_extension_threshold
        else:
            index_score = min(1.0, index_ext)

        # The threshold from requirements: "jari lain < 0.4" means extension < 0.4
        # Fold ratio threshold for others = 1.0 - 0.4 = 0.6
        other_fold_threshold = 1.0 - self._point_other_fold_threshold
        other_folds = [thumb_fold, middle_fold, ring_fold, pinky_fold]
        others_score = sum(min(1.0, f / other_fold_threshold) for f in other_folds) / 4.0

        # Geometric mean ensures both conditions must be satisfied for high confidence
        confidence = math.sqrt(index_score * others_score)
        return max(0.0, min(1.0, confidence))

    def _evaluate_thumbs_up(self, lm: list[LandmarkPoint]) -> float:
        """
        Evaluate the "thumbs_up" gesture: thumb pointing up, other fingers folded.

        Requirement 3.2:
            - Thumb vertical extension ratio > 0.7 (tip is clearly above wrist)
            - All four non-thumb fingers fold ratio < 0.4 (they are folded)

        Confidence is the geometric mean of:
            - thumb_score  : how strongly the thumb points upward
            - fingers_score: mean fold score of the four non-thumb fingers

        Parameters
        ----------
        lm:
            List of exactly 21 LandmarkPoints.

        Returns
        -------
        float
            Confidence score in [0.0, 1.0].
        """
        wrist = lm[_WRIST]

        # Thumb vertical lift score
        thumb_vert = _thumb_vertical_extension_ratio(
            lm[_THUMB_TIP], lm[_THUMB_IP], lm[_THUMB_MCP], wrist
        )

        if thumb_vert < self._thumbs_up_thumb_threshold:
            thumb_score = thumb_vert / self._thumbs_up_thumb_threshold
        else:
            thumb_score = min(1.0, thumb_vert)

        # Non-thumb fingers — must all be folded (extension < 0.4 → fold > 0.6)
        other_fold_threshold = 1.0 - self._thumbs_up_finger_fold_threshold
        finger_fold_ratios = [
            _finger_fold_ratio(lm[_INDEX_TIP],  lm[_INDEX_PIP],  lm[_INDEX_MCP],  wrist),
            _finger_fold_ratio(lm[_MIDDLE_TIP], lm[_MIDDLE_PIP], lm[_MIDDLE_MCP], wrist),
            _finger_fold_ratio(lm[_RING_TIP],   lm[_RING_PIP],   lm[_RING_MCP],   wrist),
            _finger_fold_ratio(lm[_PINKY_TIP],  lm[_PINKY_PIP],  lm[_PINKY_MCP],  wrist),
        ]

        fingers_score = sum(
            min(1.0, f / other_fold_threshold) for f in finger_fold_ratios
        ) / 4.0

        # Geometric mean: both thumb and folded fingers must score well
        confidence = math.sqrt(thumb_score * fingers_score)
        return max(0.0, min(1.0, confidence))

    # ------------------------------------------------------------------
    # Public API — Task 8.2
    # ------------------------------------------------------------------

    def recognize(self, landmark_data: LandmarkData) -> list[GestureResult]:
        """
        Evaluate landmark data and return one GestureResult per detected hand.

        For each HandLandmarks in landmark_data.hands:
          1. Validate: must have exactly 21 points, all x/y in [0.0, 1.0].
             Invalid data → GestureResult(label="unknown", confidence=0.0, …)
             with a WARNING log entry.
          2. Call all five private evaluators and pick the winner by highest
             confidence score.
          3. If the winner confidence < GESTURE_CONFIDENCE_THRESHOLD (0.75),
             set label = "unknown" but keep the raw confidence value.

        Parameters
        ----------
        landmark_data:
            LandmarkData produced by HandTracker for one frame.

        Returns
        -------
        list[GestureResult]
            Exactly one GestureResult per hand in landmark_data.hands.
            Returns an empty list when no hands were detected.
        """
        results: list[GestureResult] = []

        for hand_index, hand in enumerate(landmark_data.hands):
            timestamp_ms = landmark_data.frame_timestamp_ms

            # -------------------------------------------------------
            # Req 3.6 — Input validation
            # -------------------------------------------------------
            if len(hand.landmarks) < 21:
                logger.warning(
                    "Landmark data tidak lengkap untuk tangan index %d: "
                    "hanya %d titik diterima, diharapkan 21.",
                    hand_index,
                    len(hand.landmarks),
                )
                results.append(
                    GestureResult(
                        label="unknown",
                        confidence=0.0,
                        hand_index=hand_index,
                        timestamp_ms=timestamp_ms,
                    )
                )
                continue

            invalid_points = [
                i
                for i, lp in enumerate(hand.landmarks)
                if not (0.0 <= lp.x <= 1.0 and 0.0 <= lp.y <= 1.0)
            ]
            if invalid_points:
                logger.warning(
                    "Nilai landmark di luar rentang [0.0, 1.0] untuk tangan index %d: "
                    "titik %s mengandung nilai tidak valid.",
                    hand_index,
                    invalid_points,
                )
                results.append(
                    GestureResult(
                        label="unknown",
                        confidence=0.0,
                        hand_index=hand_index,
                        timestamp_ms=timestamp_ms,
                    )
                )
                continue

            # -------------------------------------------------------
            # Req 3.1, 3.2 — Evaluate all gestures; pick the winner
            # -------------------------------------------------------
            lm = hand.landmarks

            candidates: dict[str, float] = {
                "pinch":      self._evaluate_pinch(lm),
                "fist":       self._evaluate_fist(lm),
                "open_hand":  self._evaluate_open_hand(lm),
                "point":      self._evaluate_point(lm),
                "thumbs_up":  self._evaluate_thumbs_up(lm),
            }

            winner_label = max(candidates, key=lambda k: candidates[k])
            winner_confidence = candidates[winner_label]

            # Req 3.3 — confidence is always in [0.0, 1.0] (already guaranteed
            # by individual evaluators, but clamp defensively).
            winner_confidence = max(0.0, min(1.0, winner_confidence))

            # Req 3.4 — coerce label to "unknown" when below threshold
            if winner_confidence < GESTURE_CONFIDENCE_THRESHOLD:
                winner_label = "unknown"

            results.append(
                GestureResult(
                    label=winner_label,
                    confidence=winner_confidence,
                    hand_index=hand_index,
                    timestamp_ms=timestamp_ms,
                )
            )

        return results

"""
Data model dataclasses for the Hand Tracking App.

These dataclasses are the typed data containers that flow between
pipeline components. All inter-component communication uses these
types rather than raw dicts or tuples.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class AppConfig:
    """
    Application configuration loaded from config.json.

    All fields have sensible defaults. Values outside their valid ranges
    are replaced with defaults by ConfigLoader, which issues a
    ConfigValidationWarning for each replaced field.
    """

    # Minimum confidence score for hand detection (range: 0.0–1.0)
    confidence_threshold: float = 0.7

    # Maximum number of hands to track simultaneously (range: 1–2)
    max_hands: int = 2

    # Camera capture resolution as "WIDTHxHEIGHT"
    # Valid values: "640x480", "1280x720", "1920x1080"
    camera_resolution: str = "640x480"

    # Index of the camera device to use (0 = default system camera)
    camera_index: int = 0

    # Whether user-defined gesture-to-action mappings are active
    gesture_customization_enabled: bool = False

    # Mapping of gesture labels to action identifiers (max 50 entries)
    gesture_action_map: dict[str, str] = field(default_factory=dict)

    # Minimum cursor displacement in pixels before a move is registered
    dead_zone_radius: int = 10

    # Path to the rotating log file
    log_file_path: str = "logs/app.log"


@dataclass
class LandmarkPoint:
    """
    A single hand landmark in normalized frame coordinates.

    Coordinates x and y are normalized to [0.0, 1.0] relative to the
    frame dimensions. z is a relative depth estimate provided by
    MediaPipe (not normalized to the same range).
    """

    x: float  # Horizontal position, 0.0 = left edge, 1.0 = right edge
    y: float  # Vertical position,   0.0 = top edge,  1.0 = bottom edge
    z: float  # Relative depth from MediaPipe (optional; may be 0.0)


@dataclass
class HandLandmarks:
    """
    All landmark data for one detected hand in a single frame.

    The landmarks list always contains exactly 21 LandmarkPoints
    following the MediaPipe Hands index convention (0 = Wrist,
    4 = Thumb TIP, 8 = Index TIP, …, 20 = Pinky TIP).
    """

    # Exactly 21 landmark points for this hand
    landmarks: list[LandmarkPoint] = field(default_factory=list)

    # Detection confidence score in [0.0, 1.0]
    confidence: float = 0.0

    # Which hand: "Left" or "Right" (from MediaPipe handedness)
    handedness: str = "Right"


@dataclass
class LandmarkData:
    """
    Aggregated landmark output for one processed frame.

    Contains landmark data for all detected hands (0–2) along with
    the frame timestamp. An empty hands list signals that no hands
    were detected in this frame ("no hand" signal).
    """

    # Detected hands; empty list means no hand detected
    hands: list[HandLandmarks] = field(default_factory=list)

    # Timestamp of the source frame in milliseconds
    frame_timestamp_ms: int = 0


@dataclass
class GestureResult:
    """
    The recognized gesture for one hand in one frame.

    One GestureResult is produced per detected hand by GestureRecognizer.
    If confidence is below 0.75, label is always "unknown".

    Valid labels: "pinch", "fist", "open_hand", "point", "thumbs_up", "unknown"
    """

    # Recognized gesture label
    label: str = "unknown"

    # Recognition confidence in [0.0, 1.0]
    confidence: float = 0.0

    # Index of the source hand in LandmarkData.hands (0 or 1)
    hand_index: int = 0

    # Timestamp of the source frame in milliseconds
    timestamp_ms: int = 0

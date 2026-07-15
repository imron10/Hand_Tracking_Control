"""
HandTracker — MediaPipe-based hand landmark detection for the Hand Tracking App.

Processes video frames to produce LandmarkData containing up to max_hands detected
hands, each with exactly 21 normalized landmark points.

Uses the MediaPipe Tasks HandLandmarker API (mediapipe >= 0.10).

Features:
- Confidence filtering (ignores detections below threshold)
- Timeout guard (100ms per frame; returns empty LandmarkData on timeout)
- Exception safety (catches all errors; returns empty LandmarkData)
- Adaptive resolution via adapt_resolution(scale_factor)
- CPU monitoring: reduces resolution when CPU > 85% for > 5s;
  restores it when CPU < 70% for > 5s after a reduction

Log format: <ISO8601_timestamp> [<LEVEL>] [HandTracker] <description>
"""

from __future__ import annotations

import logging
import os
import time
import urllib.request
from typing import Optional

import cv2
import mediapipe as mp
import numpy as np
import psutil
from mediapipe.tasks.python.core.base_options import BaseOptions
from mediapipe.tasks.python.vision import (
    HandLandmarker,
    HandLandmarkerOptions,
    RunningMode,
)

from src.models import AppConfig, HandLandmarks, LandmarkData, LandmarkPoint

# ---------------------------------------------------------------------------
# Constants — no magic numbers in component code
# ---------------------------------------------------------------------------

# CPU thresholds and timing (seconds / percent)
_CPU_HIGH_THRESHOLD: float = 85.0      # % — trigger resolution reduction
_CPU_LOW_THRESHOLD: float = 70.0       # % — trigger resolution restoration
_CPU_SUSTAINED_SECONDS: float = 5.0    # seconds CPU must stay in zone
_PROCESS_TIMEOUT_SEC: float = 0.100    # 100 ms per-frame budget
_REDUCED_SCALE: float = 0.75           # scale factor when CPU is high
_ORIGINAL_SCALE: float = 1.0           # restored scale factor

# MediaPipe model
_MODEL_FILENAME: str = "hand_landmarker.task"
_MODEL_DOWNLOAD_URL: str = (
    "https://storage.googleapis.com/mediapipe-models/"
    "hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"
)

logger = logging.getLogger("HandTracker")


# ---------------------------------------------------------------------------
# Module-level helper
# ---------------------------------------------------------------------------

def _resolve_model_path() -> str:
    """
    Return the local path to the HandLandmarker model file.

    Search order:
    1. ``MEDIAPIPE_MODEL_PATH`` environment variable (allows test injection).
    2. ``models/<filename>`` relative to this file's parent directory.
    3. Download from the official Google CDN into the ``models/`` directory.

    Raises RuntimeError if the file cannot be found or downloaded.
    """
    # Allow tests / CI to inject a path without downloading
    env_path = os.environ.get("MEDIAPIPE_MODEL_PATH", "")
    if env_path and os.path.isfile(env_path):
        return env_path

    # Canonical location: <project_root>/models/hand_landmarker.task
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    model_dir = os.path.join(project_root, "models")
    model_path = os.path.join(model_dir, _MODEL_FILENAME)

    if os.path.isfile(model_path):
        return model_path

    # Download if not present
    logger.info(
        "Model file not found at '%s'. Downloading from CDN…", model_path
    )
    os.makedirs(model_dir, exist_ok=True)
    try:
        urllib.request.urlretrieve(_MODEL_DOWNLOAD_URL, model_path)
        logger.info("Model downloaded successfully to '%s'.", model_path)
    except Exception as exc:
        raise RuntimeError(
            f"Failed to download HandLandmarker model: {exc}"
        ) from exc

    return model_path


# ---------------------------------------------------------------------------
# HandTracker
# ---------------------------------------------------------------------------

class HandTracker:
    """
    Detects hand landmarks in a video frame using MediaPipe HandLandmarker.

    Usage::

        tracker = HandTracker(config)
        landmark_data = tracker.process(frame)
        tracker.release()
    """

    def __init__(self, config: AppConfig) -> None:
        """
        Initialise HandTracker from AppConfig.

        Parameters
        ----------
        config:
            Validated application configuration.  The following fields are used:
            - confidence_threshold: minimum detection confidence to keep a hand
            - max_hands: maximum number of hands to detect (1 or 2)
            - camera_resolution: "WIDTHxHEIGHT" string (stored for reference)
        """
        self._confidence_threshold: float = config.confidence_threshold
        self._max_hands: int = config.max_hands
        self._camera_resolution: str = config.camera_resolution

        # Adaptive resolution state
        self._scale_factor: float = _ORIGINAL_SCALE

        # CPU monitoring state
        # Timestamps when CPU first entered the current high/low zone,
        # or None when not currently in that zone.
        self._cpu_high_since: Optional[float] = None
        self._cpu_low_since: Optional[float] = None
        # Guards: prevent repeated triggers after resolution was already changed
        self._resolution_reduced: bool = False

        # Build the MediaPipe HandLandmarker
        model_path = _resolve_model_path()
        options = HandLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=model_path),
            running_mode=RunningMode.IMAGE,
            num_hands=self._max_hands,
            min_hand_detection_confidence=self._confidence_threshold,
            min_hand_presence_confidence=self._confidence_threshold,
            min_tracking_confidence=self._confidence_threshold,
        )
        self._landmarker: HandLandmarker = HandLandmarker.create_from_options(
            options
        )

        logger.debug(
            "HandTracker initialised (confidence_threshold=%.2f, max_hands=%d).",
            self._confidence_threshold,
            self._max_hands,
        )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def process(self, frame: np.ndarray) -> LandmarkData:
        """
        Process *frame* and return landmark data for all detected hands.

        Steps:
        1. Resize frame by current scale_factor (if != 1.0).
        2. Run MediaPipe HandLandmarker on the (possibly scaled) frame.
        3. Filter out any hand whose confidence < confidence_threshold.
        4. Return LandmarkData with up to max_hands HandLandmarks, each
           containing exactly 21 LandmarkPoints with x,y in [0.0, 1.0].

        On timeout (> 100ms) or any exception: log and return empty
        LandmarkData.  CPU monitoring is triggered after each call.

        Parameters
        ----------
        frame:
            BGR numpy array from CameraManager.read_frame().

        Returns
        -------
        LandmarkData
            Detected hand landmarks, or empty (hands=[]) on failure /
            no detection / timeout.
        """
        timestamp_ms = int(time.time() * 1000)

        try:
            # --- Optional downscale for adaptive resolution ---
            processing_frame = self._maybe_resize(frame)

            # Convert BGR → RGB for MediaPipe
            rgb_frame = cv2.cvtColor(processing_frame, cv2.COLOR_BGR2RGB)
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)

            # --- Timed MediaPipe call ---
            t_start = time.time()
            result = self._landmarker.detect(mp_image)
            elapsed = time.time() - t_start

            if elapsed > _PROCESS_TIMEOUT_SEC:
                logger.warning(
                    "Frame processing exceeded %.0fms timeout (took %.1fms); "
                    "returning empty LandmarkData.",
                    _PROCESS_TIMEOUT_SEC * 1000,
                    elapsed * 1000,
                )
                return LandmarkData(hands=[], frame_timestamp_ms=int(time.time() * 1000))

            # --- Build LandmarkData from MediaPipe result ---
            landmark_data = self._build_landmark_data(result, timestamp_ms)

        except Exception as exc:  # noqa: BLE001
            logger.error(
                "Exception during frame processing: %s — returning empty LandmarkData.",
                exc,
            )
            return LandmarkData(hands=[], frame_timestamp_ms=int(time.time() * 1000))

        # --- CPU monitoring (non-critical; swallow errors) ---
        try:
            self._check_cpu_usage()
        except Exception as exc:  # noqa: BLE001
            logger.warning("CPU monitoring error (ignored): %s", exc)

        return landmark_data

    def adapt_resolution(self, scale_factor: float) -> None:
        """
        Change the processing resolution scale for subsequent frames.

        Parameters
        ----------
        scale_factor:
            Multiplier applied to each frame dimension before processing.
            0.75 reduces by 25%; 1.0 restores full resolution.
        """
        old = self._scale_factor
        self._scale_factor = scale_factor
        logger.info(
            "Processing resolution scale changed: %.2f → %.2f.",
            old,
            scale_factor,
        )

    def release(self) -> None:
        """Release the MediaPipe HandLandmarker instance and its resources."""
        self._landmarker.close()
        logger.info("HandTracker resources released.")

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _maybe_resize(self, frame: np.ndarray) -> np.ndarray:
        """
        Return *frame* resized by the current scale_factor, or the
        original frame unchanged if scale_factor == 1.0.
        """
        if self._scale_factor == _ORIGINAL_SCALE or frame.size == 0:
            return frame

        h, w = frame.shape[:2]
        new_w = max(1, int(w * self._scale_factor))
        new_h = max(1, int(h * self._scale_factor))
        return cv2.resize(frame, (new_w, new_h), interpolation=cv2.INTER_AREA)

    def _build_landmark_data(self, result: object, timestamp_ms: int) -> LandmarkData:
        """
        Convert a HandLandmarkerResult into a LandmarkData instance.

        Each hand in the result is matched with its handedness classification.
        Hands with confidence below the threshold are silently filtered out.
        The returned list contains at most max_hands HandLandmarks.

        The Tasks API result fields used:
        - result.hand_landmarks  : list[list[NormalizedLandmark]]
        - result.handedness      : list[list[Category]]
          where Category.score = confidence and Category.category_name = "Left"/"Right"
        """
        hands: list[HandLandmarks] = []

        if not result.hand_landmarks or not result.handedness:
            return LandmarkData(hands=[], frame_timestamp_ms=timestamp_ms)

        for mp_landmarks, handedness_list in zip(
            result.hand_landmarks,
            result.handedness,
            strict=False,
        ):
            # Each handedness entry is a list with one Category element
            category = handedness_list[0]
            confidence: float = float(category.score)
            handedness_label: str = category.category_name  # "Left" or "Right"

            # Filter by confidence threshold
            if confidence < self._confidence_threshold:
                logger.debug(
                    "Hand ignored: confidence %.3f < threshold %.3f.",
                    confidence,
                    self._confidence_threshold,
                )
                continue

            # Build exactly 21 LandmarkPoints (MediaPipe guarantees 21)
            landmark_points: list[LandmarkPoint] = [
                LandmarkPoint(x=lm.x, y=lm.y, z=lm.z)
                for lm in mp_landmarks
            ]

            hands.append(
                HandLandmarks(
                    landmarks=landmark_points,
                    confidence=confidence,
                    handedness=handedness_label,
                )
            )

            # Respect max_hands limit
            if len(hands) >= self._max_hands:
                break

        return LandmarkData(hands=hands, frame_timestamp_ms=timestamp_ms)

    def _check_cpu_usage(self) -> None:
        """
        Sample current CPU utilisation and apply adaptive resolution logic.

        Rules (Requirements 7.3 and 7.4):
        - If CPU > 85% continuously for > 5 s AND resolution not yet reduced:
              log WARNING, call adapt_resolution(0.75).
        - If CPU < 70% continuously for > 5 s AND resolution was reduced:
              log INFO, call adapt_resolution(1.0).

        Uses psutil.cpu_percent(interval=None) for a non-blocking sample.
        """
        cpu: float = psutil.cpu_percent(interval=None)
        now: float = time.time()

        # --- High CPU path ---
        if cpu > _CPU_HIGH_THRESHOLD:
            # Start or continue tracking how long CPU has been high
            if self._cpu_high_since is None:
                self._cpu_high_since = now

            sustained = now - self._cpu_high_since
            if not self._resolution_reduced and sustained > _CPU_SUSTAINED_SECONDS:
                logger.warning(
                    "CPU usage %.1f%% exceeded %.0f%% for more than %.0f seconds; "
                    "reducing processing resolution to %.0f%%.",
                    cpu,
                    _CPU_HIGH_THRESHOLD,
                    _CPU_SUSTAINED_SECONDS,
                    _REDUCED_SCALE * 100,
                )
                self.adapt_resolution(_REDUCED_SCALE)
                self._resolution_reduced = True
                self._cpu_high_since = None  # reset so we don't trigger again immediately

            # While CPU is high, low-CPU recovery timer must not accumulate
            self._cpu_low_since = None

        else:
            # CPU dropped out of the high zone — reset high timer
            self._cpu_high_since = None

        # --- Low CPU path (recovery after a reduction) ---
        if cpu < _CPU_LOW_THRESHOLD:
            if self._cpu_low_since is None:
                self._cpu_low_since = now

            sustained = now - self._cpu_low_since
            if self._resolution_reduced and sustained > _CPU_SUSTAINED_SECONDS:
                logger.info(
                    "CPU usage %.1f%% below %.0f%% for more than %.0f seconds; "
                    "restoring processing resolution to full scale.",
                    cpu,
                    _CPU_LOW_THRESHOLD,
                    _CPU_SUSTAINED_SECONDS,
                )
                self.adapt_resolution(_ORIGINAL_SCALE)
                self._resolution_reduced = False
                self._cpu_low_since = None  # reset so we don't trigger again immediately

        else:
            # CPU is at or above the low threshold — reset low timer
            self._cpu_low_since = None

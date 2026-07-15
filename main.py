"""
main.py — Entry point for the Hand Tracking App.

Initializes all pipeline components and runs the main processing loop:
    read_frame → process → recognize → execute → render → cv2.imshow

Requirements covered:
    1.1 — Camera opened automatically on startup
    1.2 — Default camera index from config
    1.4 — Camera resources released on shutdown (normal or exception)
    2.1 — Hand tracking processes every frame in real-time
    2.6 — Pipeline maintains ≥ 30 FPS throughput
"""

from __future__ import annotations

import logging
import sys
import time

import cv2

from src.action_executor import ActionExecutor
from src.camera_manager import CameraManager
from src.config_loader import ConfigLoader
from src.exceptions import CameraNotFoundError, CameraTimeoutError
from src.gesture_recognizer import GestureRecognizer
from src.hand_tracker import HandTracker
from src.logger import AppLogger
from src.models import LandmarkData
from src.overlay import Overlay

# Window title shown by cv2.imshow
_WINDOW_TITLE = "Hand Tracking App"

logger = logging.getLogger("Main")


def main() -> int:
    """
    Application entry point.

    Returns
    -------
    int
        Exit code: 0 on clean shutdown, 1 on fatal error.
    """
    # ------------------------------------------------------------------
    # 1. Bootstrap logger (minimal stderr output until log_path is known)
    # ------------------------------------------------------------------
    app_logger = AppLogger()

    # ------------------------------------------------------------------
    # 2. Load configuration
    # ------------------------------------------------------------------
    config = ConfigLoader().load("config.json")

    # Now that we have config, configure the rotating file logger
    app_logger.setup(
        log_path=config.log_file_path,
        max_size_bytes=10 * 1024 * 1024,  # 10 MB (Req 7.5)
    )

    logger.info("Application starting up.")
    logger.info(
        "Config loaded: camera_index=%d, resolution=%s, max_hands=%d, "
        "confidence_threshold=%.2f",
        config.camera_index,
        config.camera_resolution,
        config.max_hands,
        config.confidence_threshold,
    )

    # ------------------------------------------------------------------
    # 3. Open camera (Req 1.1, 1.2, 1.5)
    # ------------------------------------------------------------------
    camera_manager = CameraManager()
    try:
        camera_manager.open(
            index=config.camera_index,
            resolution=config.camera_resolution,
            timeout_sec=3.0,
        )
    except CameraNotFoundError as exc:
        logger.error("Camera not found: %s", exc)
        sys.exit(1)
    except CameraTimeoutError as exc:
        logger.error("Camera initialization timed out: %s", exc)
        sys.exit(1)

    # ------------------------------------------------------------------
    # 4. Initialize pipeline components
    # ------------------------------------------------------------------
    hand_tracker = HandTracker(config)
    gesture_recognizer = GestureRecognizer(config=config)
    action_executor = ActionExecutor(config)
    overlay = Overlay()

    logger.info("All pipeline components initialized. Starting main loop.")

    # ------------------------------------------------------------------
    # 5. Main loop
    # ------------------------------------------------------------------
    # Tracks the last time a hand was detected (for no_hand_duration_ms).
    last_hand_seen_ms: float = time.time() * 1000

    try:
        while True:
            # --- 5.1 Capture frame ---
            frame = camera_manager.read_frame()

            # Skip empty frames (e.g. camera not yet ready)
            if frame.size == 0:
                continue

            # --- 5.2 Detect landmarks ---
            landmark_data: LandmarkData = hand_tracker.process(frame)

            # --- 5.3 Update no-hand timer ---
            now_ms: float = time.time() * 1000
            if landmark_data.hands:
                last_hand_seen_ms = now_ms

            no_hand_duration_ms: int = int(now_ms - last_hand_seen_ms)

            # --- 5.4 Recognize gestures ---
            gesture_results = gesture_recognizer.recognize(landmark_data)

            # --- 5.5 Execute system actions ---
            action_executor.execute(
                gesture_results=gesture_results,
                frame_shape=frame.shape,
                landmark_data=landmark_data,
            )

            # --- 5.6 Render overlay ---
            annotated_frame = overlay.render(
                frame=frame,
                landmark_data=landmark_data,
                gesture_results=gesture_results,
                no_hand_duration_ms=no_hand_duration_ms,
            )

            # --- 5.7 Display frame ---
            cv2.imshow(_WINDOW_TITLE, annotated_frame)

            # Exit on 'q' key press
            if cv2.waitKey(1) & 0xFF == ord("q"):
                logger.info("Exit key pressed. Shutting down.")
                break

    except KeyboardInterrupt:
        # Graceful shutdown on Ctrl-C (Req 1.4)
        logger.info("KeyboardInterrupt received. Shutting down gracefully.")

    except Exception as exc:
        # Fatal exception — log and exit with non-zero code (Req 1.3, 1.4)
        logger.error("Fatal exception in main loop: %s", exc, exc_info=True)
        camera_manager.release()
        cv2.destroyAllWindows()
        return 1

    finally:
        # Always release camera resources (Req 1.4)
        camera_manager.release()
        cv2.destroyAllWindows()
        logger.info("Application shut down cleanly.")

    return 0


if __name__ == "__main__":
    sys.exit(main())

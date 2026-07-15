# Project Structure

```
hand-tracking-app/
├── main.py                  # Entry point — initializes all components and runs the main loop
├── config.json              # Runtime configuration (created automatically if missing)
├── requirements.txt         # Python dependencies
├── pyproject.toml           # Pytest configuration (markers, etc.)
├── logs/
│   └── app.log              # Rotating log file (max 10 MB, then renamed)
├── src/
│   ├── models.py            # Dataclasses: AppConfig, LandmarkPoint, HandLandmarks, LandmarkData, GestureResult
│   ├── exceptions.py        # Custom exceptions: HandTrackingError, CameraNotFoundError, CameraTimeoutError, ConfigValidationWarning
│   ├── config_loader.py     # ConfigLoader — reads, validates, and writes config.json
│   ├── logger.py            # AppLogger — sets up RotatingFileHandler
│   ├── camera_manager.py    # CameraManager — opens camera, reads frames, releases resources
│   ├── hand_tracker.py      # HandTracker — MediaPipe landmark detection, adaptive resolution
│   ├── gesture_recognizer.py# GestureRecognizer — evaluates landmarks into gesture labels
│   ├── action_executor.py   # ActionExecutor — maps gestures to mouse actions via pynput
│   └── overlay.py           # Overlay — draws landmarks and status text onto frames with cv2
└── tests/
    ├── unit/                # Example-based tests for concrete inputs and edge cases
    │   ├── test_config_loader.py
    │   ├── test_camera_manager.py
    │   ├── test_hand_tracker.py
    │   ├── test_gesture_recognizer.py
    │   ├── test_action_executor.py
    │   └── test_overlay.py
    ├── property/            # Hypothesis property-based tests (19 properties total)
    │   ├── test_properties_hand_tracker.py       # Properties 1–2
    │   ├── test_properties_gesture_recognizer.py # Properties 3–6
    │   ├── test_properties_action_executor.py    # Properties 7–10
    │   ├── test_properties_overlay.py            # Properties 11–12
    │   ├── test_properties_config_loader.py      # Properties 13–16
    │   └── test_properties_error_handling.py     # Properties 17–19
    └── integration/         # Hardware-dependent tests (marker: @pytest.mark.integration)
        ├── test_camera_integration.py
        ├── test_pipeline_performance.py
        └── test_gesture_accuracy.py
```

## Architecture Pattern

Linear pipeline executed once per frame on the main thread:

```
Camera_Manager → Hand_Tracker → Gesture_Recognizer → Action_Executor
                      ↓
                   Overlay → cv2.imshow
```

All inter-component communication is synchronous function calls — no threads, queues, or async.

## Key Conventions

- All source modules live in `src/`; import as `from src.models import ...`
- Data flows as typed dataclasses (`LandmarkData`, `GestureResult`) — avoid passing raw dicts between components
- Every component catches its own exceptions internally; nothing propagates to `main.py` except `CameraNotFoundError` / `CameraTimeoutError` on startup
- Log format: `<ISO8601_timestamp> [<LEVEL>] [<ComponentName>] <description>`
- Property tests must include a comment: `# Feature: hand-tracking-app, Property N: <description>`
- `config.json` is the single source of truth for tunable parameters — no hardcoded magic numbers in component code

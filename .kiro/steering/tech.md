# Tech Stack

## Language
- Python 3.10+

## Core Libraries

| Purpose | Library |
|---|---|
| Hand landmark detection | `mediapipe` |
| Camera capture & rendering | `opencv-python` (`cv2`) |
| Mouse/system control | `pynput` |
| Configuration | `json` (stdlib) |
| Logging | `logging` + `RotatingFileHandler` (stdlib) |

## Testing Libraries

| Purpose | Library |
|---|---|
| Test runner | `pytest` |
| Property-based testing | `hypothesis` (`@settings(max_examples=100)` minimum) |
| Mocking | `pytest-mock` / `unittest.mock` |
| Benchmarking | `pytest-benchmark` |

## Configuration
- Config file: `config.json` at project root
- Format: JSON with fields `confidence_threshold`, `max_hands`, `camera_resolution`, `camera_index`, `gesture_customization_enabled`, `gesture_action_map`, `dead_zone_radius`, `log_file_path`
- Missing or invalid values fall back to defaults silently (with a WARNING log)

## Common Commands

```bash
# Install dependencies
pip install -r requirements.txt

# Run all unit and property tests
pytest tests/unit/ tests/property/

# Run a specific test file
pytest tests/unit/test_config_loader.py

# Run only integration tests (requires camera hardware)
pytest tests/integration/ -m integration

# Run tests with benchmark output
pytest tests/ --benchmark-only

# Run the app
python main.py
```

## Test Markers
- `@pytest.mark.integration` — tests that require real camera hardware; excluded from CI runs
- Property tests use `@settings(max_examples=100)` as the minimum; increase for critical properties

## Performance Targets
- Hand tracking: ≤ 100ms per frame, ≥ 30 FPS sustained
- Gesture recognition: ≤ 30ms per evaluation
- Overlay render: ≤ 100ms latency, ≥ 24 FPS display
- Camera init: ≤ 3 seconds

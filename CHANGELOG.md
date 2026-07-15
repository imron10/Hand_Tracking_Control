# Changelog

All notable changes to Hand Tracking Control will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2024-07-15

### Added
- Real-time hand tracking dengan MediaPipe (21 landmark points per tangan)
- 5 gesture recognition: point, pinch, fist, open_hand, thumbs_up
- Mouse control penuh: klik kiri, gerak kursor, scroll vertikal, drag mode
- Adaptive performance monitoring dengan CPU usage detection
- JSON configuration system dengan validasi dan fallback ke default
- Visual overlay menampilkan landmarks, gesture labels, dan confidence scores
- Structured logging dengan rotasi file otomatis (10MB threshold)
- Comprehensive test suite: unit tests + property-based testing dengan Hypothesis
- Dead zone filtering dan exponential moving average untuk smooth cursor movement
- Error recovery dan graceful degradation untuk stabilitas sistem
- Multi-platform support (macOS, Linux, Windows)

### Tech Stack
- Python 3.10+ sebagai bahasa utama
- MediaPipe 0.10.35 untuk hand landmark detection
- OpenCV 4.10.0.84 untuk video capture dan rendering
- pynput 1.7.7 untuk system control (mouse actions)
- Hypothesis 6.112.2 untuk property-based testing
- pytest 8.3.3 sebagai test runner utama

### Documentation  
- README.md dengan panduan instalasi dan penggunaan lengkap
- PANDUAN_PENGGUNAAN.md dengan tutorial step-by-step untuk end users
- Complete specification documents dalam .kiro/specs/
- Inline code documentation dan type hints

### Performance Targets
- Hand tracking: ≤ 100ms per frame, ≥ 30 FPS sustained throughput
- Gesture recognition: ≤ 30ms per evaluation cycle  
- Overlay rendering: ≤ 100ms latency, ≥ 24 FPS display rate
- Camera initialization: ≤ 3 seconds timeout

### Architecture
- Linear pipeline pattern: Camera → HandTracker → GestureRecognizer → ActionExecutor
- Synchronous execution model pada main thread untuk simplicità
- Component-based design dengan clear separation of concerns
- Configuration-driven behavior dengan runtime parameter tuning
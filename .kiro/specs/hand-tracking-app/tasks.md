# Implementation Plan: Hand Tracking App

## Overview

Implementasi dilakukan secara incremental mengikuti alur pipeline: setup proyek → ConfigLoader → Logger → CameraManager → HandTracker → GestureRecognizer → ActionExecutor → Overlay → integrasi main loop. Setiap komponen diimplementasikan beserta unit test dan property test terkait sebelum melanjutkan ke komponen berikutnya.

Bahasa pemrograman: **Python 3.10+**

---

## Tasks

- [x] 1. Setup struktur proyek dan dependensi
  - Buat struktur direktori: `src/`, `tests/unit/`, `tests/property/`, `tests/integration/`, `logs/`
  - Buat `requirements.txt` dengan dependensi: `mediapipe`, `opencv-python`, `pynput`, `hypothesis`, `pytest`, `pytest-mock`, `pytest-benchmark`
  - Buat `pyproject.toml` atau `setup.cfg` untuk konfigurasi pytest (markers: `integration`)
  - Buat file `config.json` default di root proyek
  - _Requirements: 6.1, 6.2_

- [x] 2. Implementasi ConfigLoader dan exception kustom
  - [x] 2.1 Implementasi hierarki exception kustom dan `AppConfig` dataclass
    - Buat `src/exceptions.py` dengan `HandTrackingError`, `CameraNotFoundError`, `CameraTimeoutError`, `ConfigValidationWarning`
    - Buat `src/models.py` dengan dataclass `AppConfig`, `LandmarkPoint`, `HandLandmarks`, `LandmarkData`, `GestureResult`
    - _Requirements: 6.1_

  - [x] 2.2 Implementasi `ConfigLoader` di `src/config_loader.py`
    - Implementasi `load(path)`: baca JSON, validasi tiap field, tulis file baru jika tidak ditemukan
    - Implementasi `_validate_and_coerce(raw)`: ganti nilai di luar range dengan default, log WARNING per parameter invalid
    - _Requirements: 6.1, 6.2, 6.3_

  - [ ]* 2.3 Tulis property test untuk ConfigLoader
    - **Property 13: Round-Trip Konfigurasi JSON**
    - **Validates: Requirements 6.1**
    - **Property 14: Fallback ke Default untuk Nilai Konfigurasi Invalid**
    - **Validates: Requirements 6.3**
    - Buat `tests/property/test_properties_config_loader.py`

  - [ ]* 2.4 Tulis unit test untuk ConfigLoader
    - Test: file tidak ditemukan → buat file default (Req 6.2)
    - Test: JSON malformed → gunakan semua default
    - Test: nilai invalid → log WARNING dengan nama parameter
    - Buat `tests/unit/test_config_loader.py`

- [x] 3. Implementasi Logger
  - [x] 3.1 Implementasi `AppLogger` di `src/logger.py`
    - Implementasi `setup(log_path, max_size_bytes)` dengan `RotatingFileHandler`
    - Format log: `<ISO8601_timestamp> [<LEVEL>] [<Komponen>] <Deskripsi>`
    - Rotasi otomatis saat log mencapai 10 MB
    - _Requirements: 7.5_

  - [ ]* 3.2 Tulis property test untuk Logger
    - **Property 18: Format Log Entry Selalu Lengkap**
    - **Validates: Requirements 7.5**
    - Buat `tests/property/test_properties_error_handling.py` (bagian format log)

  - [ ]* 3.3 Tulis unit test untuk Logger
    - Test: rotasi file saat mencapai batas ukuran
    - Test: format log entry mengandung semua elemen yang diperlukan
    - Buat `tests/unit/test_logger.py` (opsional, dapat digabung dengan komponen lain)

- [x] 4. Checkpoint — Pastikan semua test ConfigLoader dan Logger lolos
  - Jalankan `pytest tests/unit/test_config_loader.py tests/property/test_properties_config_loader.py`
  - Tanyakan kepada pengguna jika ada pertanyaan sebelum melanjutkan.

- [x] 5. Implementasi CameraManager
  - [x] 5.1 Implementasi `CameraManager` di `src/camera_manager.py`
    - Implementasi `open(index, resolution, timeout_sec)`: buka kamera dengan timeout 3 detik, lempar `CameraNotFoundError` atau `CameraTimeoutError` sesuai kondisi
    - Implementasi `read_frame()`: kembalikan frame numpy array BGR, log WARNING saat frame gagal, reinitialize setelah 30 kegagalan berturut-turut
    - Implementasi `release()`: bebaskan semua sumber daya kamera
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5_

  - [ ]* 5.2 Tulis unit test untuk CameraManager
    - Test: shutdown normal dan via exception memanggil `release()` (Req 1.4)
    - Test: timeout inisialisasi melempar `CameraTimeoutError` (Req 1.5)
    - Test: kamera tidak ditemukan melempar `CameraNotFoundError` dengan kode error (Req 1.3)
    - Test: frame gagal berturut-turut memicu reinitialize
    - Buat `tests/unit/test_camera_manager.py`

- [x] 6. Implementasi HandTracker
  - [x] 6.1 Implementasi `HandTracker` di `src/hand_tracker.py`
    - Implementasi `process(frame)`: panggil MediaPipe, filter confidence < threshold, kembalikan `LandmarkData`; pada exception atau timeout > 100ms, log dan kembalikan `LandmarkData` kosong
    - Implementasi `adapt_resolution(scale_factor)`: ubah skala resolusi pemrosesan
    - Monitor CPU usage: jika > 85% selama > 5 detik, panggil `adapt_resolution(0.75)`; pulihkan resolusi saat CPU < 70% selama > 5 detik
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 7.1, 7.3, 7.4_

  - [ ]* 6.2 Tulis property test untuk HandTracker
    - **Property 1: Invariant Output Hand_Tracker** (tepat 21 landmark, x/y ∈ [0,1], jumlah tangan ≤ max_hands)
    - **Validates: Requirements 2.2, 2.3**
    - **Property 2: Filtering Confidence Threshold Hand_Tracker** (output confidence ≥ threshold)
    - **Validates: Requirements 2.4**
    - Buat `tests/property/test_properties_hand_tracker.py`

  - [ ]* 6.3 Tulis unit test untuk HandTracker
    - Test: frame kosong/hitam menghasilkan `LandmarkData.hands = []` (Req 2.5)
    - Test: CPU > 85% memicu `adapt_resolution(0.75)` (Req 7.3)
    - Test: exception dari MediaPipe tidak propagate keluar (Req 7.1)
    - Buat `tests/unit/test_hand_tracker.py`

  - [ ]* 6.4 Tulis property test error recovery
    - **Property 17: Error Recovery Komponen Pipeline** (exception tidak propagate, log tercatat, pemrosesan lanjut)
    - **Validates: Requirements 7.1, 7.2**
    - Tambahkan ke `tests/property/test_properties_error_handling.py`

  - [ ]* 6.5 Tulis property test resolusi adaptif
    - **Property 19: Round-Trip Resolusi Adaptif** (resolusi kembali ke semula setelah fase recovery)
    - **Validates: Requirements 7.3, 7.4**
    - Tambahkan ke `tests/property/test_properties_error_handling.py`

- [ ] 7. Checkpoint — Pastikan semua test CameraManager dan HandTracker lolos
  - Jalankan `pytest tests/unit/test_camera_manager.py tests/unit/test_hand_tracker.py tests/property/test_properties_hand_tracker.py`
  - Tanyakan kepada pengguna jika ada pertanyaan sebelum melanjutkan.

- [x] 8. Implementasi GestureRecognizer
  - [x] 8.1 Implementasi evaluator gesture di `src/gesture_recognizer.py`
    - Implementasi method private: `_evaluate_pinch`, `_evaluate_fist`, `_evaluate_open_hand`, `_evaluate_point`, `_evaluate_thumbs_up` dengan threshold geometris sesuai requirements
    - Setiap evaluator mengembalikan confidence score 0.0–1.0
    - _Requirements: 3.2_

  - [x] 8.2 Implementasi `GestureRecognizer.recognize`
    - Implementasi `recognize(landmark_data)`: evaluasi semua gesture per tangan, kembalikan satu `GestureResult` per tangan
    - Validasi input: tolak `HandLandmarks` dengan < 21 titik atau nilai x/y di luar [0,1], kembalikan `label="unknown"` dengan log WARNING
    - Jika confidence < 0.75, set `label="unknown"`
    - _Requirements: 3.1, 3.3, 3.4, 3.6_

  - [x] 8.3 Implementasi pemuatan gesture kustom dari konfigurasi
    - Baca `gesture_action_map` dari `AppConfig` jika `gesture_customization_enabled=True`
    - Filter gesture tidak dikenali: log WARNING per entri invalid, muat maksimal 50 pemetaan
    - _Requirements: 6.4, 6.5_

  - [ ]* 8.4 Tulis property test untuk GestureRecognizer
    - **Property 3: Satu GestureResult per Tangan** (output length = N tangan input)
    - **Validates: Requirements 3.1**
    - **Property 4: Confidence Score Selalu Dalam Rentang Valid** (confidence ∈ [0,1])
    - **Validates: Requirements 3.3**
    - **Property 5: Label "unknown" Saat Confidence Rendah** (confidence < 0.75 → label="unknown")
    - **Validates: Requirements 3.4**
    - **Property 6: Penolakan Data Landmark Tidak Valid** (landmark tidak valid → label="unknown")
    - **Validates: Requirements 3.6**
    - Buat `tests/property/test_properties_gesture_recognizer.py`

  - [ ]* 8.5 Tulis property test gesture kustom
    - **Property 15: Batasan Jumlah Pemetaan Gesture Kustom** (muat ≤ 50 pemetaan)
    - **Validates: Requirements 6.4**
    - **Property 16: Filtering Gesture Tidak Dikenali dalam Pemetaan Kustom**
    - **Validates: Requirements 6.5**
    - Tambahkan ke `tests/property/test_properties_config_loader.py`

  - [ ]* 8.6 Tulis unit test untuk GestureRecognizer
    - Test: konfigurasi default digunakan saat file tidak ditemukan (Req 6.2)
    - Test: setiap gesture yang didefinisikan dapat dikenali dengan input landmark valid
    - Buat `tests/unit/test_gesture_recognizer.py`

- [ ] 9. Checkpoint — Pastikan semua test GestureRecognizer lolos
  - Jalankan `pytest tests/unit/test_gesture_recognizer.py tests/property/test_properties_gesture_recognizer.py`
  - Tanyakan kepada pengguna jika ada pertanyaan sebelum melanjutkan.

- [x] 10. Implementasi ActionExecutor
  - [x] 10.1 Implementasi helper posisi di `src/action_executor.py`
    - Implementasi `_map_to_screen(nx, ny)`: pemetaan koordinat normalized [0,1] → koordinat piksel layar; pastikan output selalu dalam batas [0, screen_width) dan [0, screen_height)
    - Implementasi `_apply_dead_zone(new_pos, last_pos)`: kembalikan `last_pos` jika jarak Euclidean < `dead_zone_radius`, kembalikan `new_pos` jika ≥ radius
    - Implementasi `_smooth_position(raw, prev, alpha=0.5)`: exponential moving average
    - _Requirements: 4.2, 4.5, 4.6_

  - [ ]* 10.2 Tulis property test untuk helper posisi
    - **Property 7: Pemetaan Koordinat Selalu Dalam Batas Layar** (output ∈ [0, screen_w) × [0, screen_h))
    - **Validates: Requirements 4.2**
    - **Property 8: Dead Zone Mempertahankan Posisi untuk Gerakan Kecil** (jarak < radius → kembalikan last_pos)
    - **Validates: Requirements 4.5**
    - **Property 9: Smoothing Konvergen ke Posisi Target** (setelah N iterasi, konvergen ke target)
    - **Validates: Requirements 4.6**
    - Buat `tests/property/test_properties_action_executor.py`

  - [x] 10.3 Implementasi `ActionExecutor.execute` dengan dispatch gesture
    - Implementasi `execute(gesture_results, frame_shape)`: dispatch ke aksi mouse berdasarkan label gesture menggunakan `pynput`
    - "pinch" → `mouse.click()` kiri
    - "point" → gerakkan kursor dengan dead zone + smoothing
    - "open_hand" + gerakan vertikal → scroll
    - "fist" → tahan tombol kiri (drag mode); lepas saat gesture berubah atau tangan hilang
    - Tangkap semua `pynput` exception: log ERROR, lanjutkan
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 4.7, 7.2_

  - [ ]* 10.4 Tulis property test drag mode
    - **Property 10: Drag Mode Konsisten dengan Gesture "fist"** (tombol held ↔ gesture terakhir="fist")
    - **Validates: Requirements 4.4, 4.7**
    - Tambahkan ke `tests/property/test_properties_action_executor.py`

  - [ ]* 10.5 Tulis unit test untuk ActionExecutor
    - Test: gesture "pinch" memanggil `mouse.click()` (Req 4.1)
    - Test: gesture "fist" hilang melepas mouse button (Req 4.7)
    - Test: `pynput` exception tidak propagate keluar (Req 7.2)
    - Buat `tests/unit/test_action_executor.py`

- [x] 11. Implementasi Overlay
  - [x] 11.1 Implementasi `Overlay` di `src/overlay.py`
    - Implementasi `render(frame, landmark_data, gesture_results, no_hand_duration_ms)`:
      - Gambar 21 landmark sebagai titik dan garis koneksi tangan di atas frame (Req 5.2)
      - Tampilkan label gesture di area 10% teratas jika confidence ≥ 0.75; tampilkan "unknown" jika semua gesture < 0.75 (Req 5.3, 5.6)
      - Tampilkan confidence score dan perbarui dalam 100ms (Req 5.4)
      - Tampilkan pesan "Tangan tidak terdeteksi" jika `no_hand_duration_ms > 2000` (Req 5.5)
    - Kembalikan frame ter-anotasi (numpy array)
    - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5, 5.6_

  - [ ]* 11.2 Tulis property test untuk Overlay
    - **Property 11: Label Gesture di Overlay Sesuai Confidence** (confidence ≥ 0.75 → tampilkan label; < 0.75 → tampilkan "unknown"/tidak ada label valid)
    - **Validates: Requirements 5.3, 5.6**
    - **Property 12: Pesan No-Hand Sesuai Durasi** (no_hand_duration_ms > 2000 ↔ pesan "Tangan tidak terdeteksi" ada)
    - **Validates: Requirements 5.5**
    - Buat `tests/property/test_properties_overlay.py`

  - [ ]* 11.3 Tulis unit test untuk Overlay
    - Test: frame dengan landmark menghasilkan frame berbeda dari frame original (Req 5.2)
    - Test: render tanpa tangan selama > 2000ms memunculkan pesan status (Req 5.5)
    - Buat `tests/unit/test_overlay.py`

- [ ] 12. Checkpoint — Pastikan semua test ActionExecutor dan Overlay lolos
  - Jalankan `pytest tests/unit/test_action_executor.py tests/unit/test_overlay.py tests/property/test_properties_action_executor.py tests/property/test_properties_overlay.py`
  - Tanyakan kepada pengguna jika ada pertanyaan sebelum melanjutkan.

- [x] 13. Integrasi main loop di `main.py`
  - [x] 13.1 Buat `main.py` sebagai entry point aplikasi
    - Inisialisasi `AppLogger`, `ConfigLoader`, `CameraManager`, `HandTracker`, `GestureRecognizer`, `ActionExecutor`, `Overlay` dengan `AppConfig`
    - Implementasi main loop: `read_frame → process → recognize → execute → render → cv2.imshow`
    - Hitung `no_hand_duration_ms` berdasarkan timestamp frame
    - Tangani `KeyboardInterrupt` dan exception fatal: panggil `camera_manager.release()` sebelum keluar
    - _Requirements: 1.1, 1.2, 1.4, 2.1, 2.6_

  - [x] 13.2 Hubungkan semua komponen dan verifikasi aliran data
    - Pastikan `LandmarkData` dari `HandTracker` diteruskan ke `GestureRecognizer` dan `Overlay`
    - Pastikan `GestureResult` dari `GestureRecognizer` diteruskan ke `ActionExecutor` dan `Overlay`
    - Pastikan `no_hand_duration_ms` dihitung dan diteruskan ke `Overlay`
    - _Requirements: 1.3, 1.4, 4.7_

- [ ] 14. Checkpoint Final — Pastikan seluruh test suite lolos
  - Jalankan `pytest tests/unit/ tests/property/` untuk verifikasi semua unit dan property test
  - Tanyakan kepada pengguna jika ada pertanyaan sebelum menyatakan implementasi selesai.

---

## Notes

- Tugas bertanda `*` bersifat opsional dan dapat dilewati untuk pengembangan MVP yang lebih cepat
- Setiap tugas mereferensikan requirements spesifik untuk keterlacakan
- Property test menggunakan Hypothesis dengan minimal `@settings(max_examples=100)` per property
- Unit test menggunakan `pytest-mock` untuk mock kamera, pynput, dan MediaPipe
- Integration test (di `tests/integration/`) memerlukan hardware kamera dan dijalankan terpisah dengan marker `@pytest.mark.integration`
- Semua property test diberi komentar referensi format: `# Feature: hand-tracking-app, Property N: <teks property>`

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["2.1"] },
    { "id": 1, "tasks": ["2.2", "3.1"] },
    { "id": 2, "tasks": ["2.3", "2.4", "3.2", "3.3", "5.1"] },
    { "id": 3, "tasks": ["5.2", "6.1"] },
    { "id": 4, "tasks": ["6.2", "6.3", "6.4", "6.5", "8.1"] },
    { "id": 5, "tasks": ["8.2"] },
    { "id": 6, "tasks": ["8.3", "8.6"] },
    { "id": 7, "tasks": ["8.4", "8.5", "10.1"] },
    { "id": 8, "tasks": ["10.2", "10.3"] },
    { "id": 9, "tasks": ["10.4", "10.5", "11.1"] },
    { "id": 10, "tasks": ["11.2", "11.3", "13.1"] },
    { "id": 11, "tasks": ["13.2"] }
  ]
}
```

# Hand Tracking Control

[![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![OpenCV](https://img.shields.io/badge/OpenCV-4.10+-green.svg)](https://opencv.org/)
[![MediaPipe](https://img.shields.io/badge/MediaPipe-0.10+-red.svg)](https://mediapipe.dev/)

🖐️ **Kontrol komputer Anda dengan gerakan tangan!**

Aplikasi desktop berbasis Python yang memungkinkan pengguna mengontrol komputer menggunakan gerakan tangan secara real-time melalui kamera. Sistem mendeteksi posisi tangan dan jari, menginterpretasikan gerakan sebagai perintah, dan mengeksekusi aksi sistem seperti klik, scroll, dan drag tanpa memerlukan perangkat input fisik.

## 🎥 Demo

> **Note**: Demo video akan segera ditambahkan. Untuk saat ini, silakan ikuti panduan Quick Start di bawah.

| Gesture | Demo | Fungsi |
|---------|------|--------|
| 👉 Point | *Video coming soon* | Kontrol kursor mouse |
| 🤏 Pinch | *Video coming soon* | Klik kiri |
| ✊ Fist | *Video coming soon* | Drag mode |
| ✋ Open Hand | *Video coming soon* | Scroll vertikal |

---

## 🚀 Quick Start

**1. Install dependensi**

```bash
pip install -r requirements.txt
```

**2. Jalankan aplikasi**

```bash
python main.py
```

**3. Posisikan tangan di depan kamera dan coba gesture ini:**

| Gesture | 🖐️ Cara | Aksi |
|---------|----------|------|
| **Point** 👉 | Telunjuk lurus, jari lain ditekuk | Gerakkan kursor |
| **Pinch** 🤏 | Ibu jari + telunjuk menyentuh | Klik kiri |
| **Fist** ✊ | Semua jari mengepal | Drag (tahan klik) |
| **Open Hand** ✋ | Semua jari terbuka | Scroll (gerak vertikal) |
| **Thumbs Up** 👍 | Ibu jari naik, jari lain ditekuk | *Tidak ada aksi* |

**4. Tekan `q` untuk keluar**

---

## 📋 Panduan Penggunaan

### Persiapan

1. **Pastikan kamera terhubung** dan berfungsi
2. **Pencahayaan cukup** (minimal 100 lux untuk akurasi terbaik)  
3. **Posisi kamera** setinggi mata, jarak 50-100 cm dari tangan
4. **Background kontras** dengan warna kulit untuk deteksi lebih baik

### Cara Menggunakan Gesture

#### 🎯 **Point (Kontrol Kursor)**
- **Cara**: Luruskan telunjuk, tekuk jari lainnya
- **Fungsi**: Kursor mengikuti posisi ujung telunjuk
- **Tips**: Gerakan halus untuk kontrol presisi

#### 🖱️ **Pinch (Klik)**
- **Cara**: Pertemukan ujung ibu jari dan telunjuk
- **Fungsi**: Klik kiri mouse pada posisi kursor saat ini
- **Tips**: Tahan posisi 0.5 detik untuk klik yang stabil

#### 🔒 **Fist (Drag Mode)**
- **Cara**: Kepal semua jari rapat-rapat
- **Fungsi**: Menahan tombol kiri mouse (drag)
- **Tips**: Tetap dalam posisi fist sampai selesai drag, lalu buka tangan

#### 📜 **Open Hand (Scroll)**
- **Cara**: Buka semua jari lebar-lebar
- **Fungsi**: Scroll vertikal sesuai gerakan tangan
- **Tips**: Gerak naik = scroll up, gerak turun = scroll down

### Troubleshooting

❌ **"Tangan tidak terdeteksi"**
- Periksa pencahayaan ruangan
- Pastikan tangan berada dalam frame kamera
- Coba gerakkan tangan perlahan

❌ **Gesture tidak dikenali (label "unknown")**  
- Pastikan gesture dilakukan dengan jelas
- Confidence score harus ≥ 75% (ditampilkan di overlay)
- Coba lakukan gesture lebih lambat dan deliberat

❌ **Kursor bergerak tidak stabil**
- Pegang tangan lebih stabil
- Sesuaikan `dead_zone_radius` di config.json (default: 10 piksel)
- Tutup aplikasi lain yang menggunakan CPU tinggi

❌ **Lag atau frame rate rendah**
- Sistem akan otomatis menurunkan resolusi jika CPU > 85%
- Tutup aplikasi lain yang berat
- Gunakan resolusi kamera lebih rendah di config.json

### Kustomisasi

File `config.json` akan dibuat otomatis saat pertama kali menjalankan aplikasi. Anda dapat mengubah parameter ini:

```json
{
  "confidence_threshold": 0.7,     // Sensitivitas deteksi (0.0 - 1.0)
  "max_hands": 2,                  // Jumlah maks tangan (1-2)  
  "camera_resolution": "640x480",  // Resolusi kamera
  "camera_index": 0,               // Indeks kamera (0 = default)
  "dead_zone_radius": 10           // Dead zone kursor (piksel)
}
```

---

## ✨ Fitur Utama

- 🎯 **5 Gesture Recognition**: Point, Pinch, Fist, Open Hand, Thumbs Up
- 🖱️ **Mouse Control**: Klik, drag, scroll, dan gerakan kursor
- 📊 **Real-time Feedback**: Overlay visual dengan landmark dan confidence score
- ⚡ **Adaptive Performance**: Resolusi otomatis menurun saat CPU tinggi
- 🔧 **Konfigurasi Fleksibel**: JSON config dengan validasi dan fallback
- 📝 **Logging Lengkap**: Rotasi log otomatis untuk debugging

---

## 🛠️ Persyaratan Sistem

- **Python**: 3.10 atau lebih baru
- **Kamera**: Webcam atau kamera USB yang kompatibel
- **OS**: macOS, Linux, atau Windows
- **RAM**: Minimal 4 GB (8 GB direkomendasikan)
- **CPU**: Dual-core atau lebih (untuk real-time processing)

---

## 📥 Instalasi Lengkap

**Opsi 1: Instalasi Cepat**

```bash
pip install -r requirements.txt
python main.py
```

**Opsi 2: Dengan Virtual Environment (Direkomendasikan)**

```bash
# Buat dan aktifkan virtual environment
python -m venv .venv
source .venv/bin/activate        # macOS/Linux
# atau
.venv\Scripts\activate           # Windows

# Install dependensi
pip install -r requirements.txt

# Jalankan aplikasi
python main.py
```

---

## Konfigurasi

Semua parameter dapat disesuaikan melalui file `config.json` di direktori root:

```json
{
  "confidence_threshold": 0.7,
  "max_hands": 2,
  "camera_resolution": "640x480",
  "camera_index": 0,
  "gesture_customization_enabled": false,
  "gesture_action_map": {},
  "dead_zone_radius": 10,
  "log_file_path": "logs/app.log"
}
```

| Parameter                    | Tipe    | Default     | Keterangan                                               |
|------------------------------|---------|-------------|----------------------------------------------------------|
| `confidence_threshold`       | float   | `0.7`       | Ambang batas confidence deteksi tangan (0.0 - 1.0)      |
| `max_hands`                  | int     | `2`         | Jumlah maksimal tangan yang dideteksi (1 - 2)           |
| `camera_resolution`          | string  | `"640x480"` | Resolusi kamera: `"640x480"`, `"1280x720"`, `"1920x1080"` |
| `camera_index`               | int     | `0`         | Indeks kamera yang digunakan                            |
| `gesture_customization_enabled` | bool | `false`     | Aktifkan pemetaan gesture kustom                        |
| `gesture_action_map`         | object  | `{}`        | Pemetaan gesture ke aksi (maks. 50 entri)               |
| `dead_zone_radius`           | int     | `10`        | Radius dead zone kursor dalam piksel                    |
| `log_file_path`              | string  | `"logs/app.log"` | Path file log output                               |

---

## Pengujian

**Jalankan semua unit test dan property test:**

```bash
pytest tests/unit/ tests/property/
```

**Jalankan file test tertentu:**

```bash
pytest tests/unit/test_config_loader.py
```

**Jalankan integration test (memerlukan kamera):**

```bash
pytest tests/integration/ -m integration
```

**Jalankan benchmark:**

```bash
pytest tests/ --benchmark-only
```

---

## Struktur Folder

```
hand-tracking-app/
├── main.py                   # Entry point — inisialisasi komponen dan main loop
├── config.json               # Konfigurasi runtime (dibuat otomatis jika tidak ada)
├── requirements.txt          # Dependensi Python
├── pyproject.toml            # Konfigurasi pytest dan metadata proyek
├── logs/
│   └── app.log               # File log dengan rotasi otomatis (maks. 10 MB)
├── src/
│   ├── models.py             # Dataclass: AppConfig, LandmarkPoint, HandLandmarks, LandmarkData, GestureResult
│   ├── exceptions.py         # Exception kustom: HandTrackingError, CameraNotFoundError, CameraTimeoutError
│   ├── config_loader.py      # ConfigLoader — baca, validasi, dan tulis config.json
│   ├── logger.py             # AppLogger — setup RotatingFileHandler
│   ├── camera_manager.py     # CameraManager — buka kamera, baca frame, lepas sumber daya
│   ├── hand_tracker.py       # HandTracker — deteksi landmark MediaPipe, resolusi adaptif
│   ├── gesture_recognizer.py # GestureRecognizer — evaluasi landmark menjadi label gesture
│   ├── action_executor.py    # ActionExecutor — pemetaan gesture ke aksi mouse via pynput
│   └── overlay.py            # Overlay — gambar landmark dan teks status ke frame dengan cv2
└── tests/
    ├── unit/                 # Unit test berbasis contoh konkret
    │   ├── test_config_loader.py
    │   ├── test_camera_manager.py
    │   ├── test_hand_tracker.py
    │   ├── test_gesture_recognizer.py
    │   ├── test_action_executor.py
    │   └── test_overlay.py
    ├── property/             # Property-based test menggunakan Hypothesis (19 properti)
    │   ├── test_properties_hand_tracker.py
    │   ├── test_properties_gesture_recognizer.py
    │   ├── test_properties_action_executor.py
    │   ├── test_properties_overlay.py
    │   ├── test_properties_config_loader.py
    │   └── test_properties_error_handling.py
    └── integration/          # Integration test yang memerlukan hardware kamera
        ├── test_camera_integration.py
        ├── test_pipeline_performance.py
        └── test_gesture_accuracy.py
```

---

## Arsitektur

Aplikasi mengikuti pola pipeline linear yang dieksekusi sekali per frame pada main thread:

```
Camera_Manager --> Hand_Tracker --> Gesture_Recognizer --> Action_Executor
                        |
                     Overlay --> cv2.imshow
```

Seluruh komunikasi antar komponen bersifat sinkron melalui pemanggilan fungsi langsung — tidak ada thread, queue, atau async.

---

## Teknologi yang Digunakan

| Kategori              | Library / Tool                  | Versi       |
|-----------------------|---------------------------------|-------------|
| Deteksi tangan        | MediaPipe                       | 0.10.35     |
| Akuisisi & rendering video | OpenCV (`cv2`)             | 4.10.0.84   |
| Kontrol sistem (mouse) | pynput                         | 1.7.7       |
| Property-based testing | Hypothesis                     | 6.112.2     |
| Test runner           | pytest                          | 8.3.3       |
| Mocking               | pytest-mock                     | 3.14.0      |
| Benchmarking          | pytest-benchmark                | 4.0.0       |
| Konfigurasi           | json (stdlib)                   | —           |
| Logging               | logging + RotatingFileHandler (stdlib) | —    |
| Bahasa pemrograman    | Python                          | 3.10+       |

---

## Target Performa

| Komponen               | Target                              |
|------------------------|-------------------------------------|
| Hand tracking          | Maks. 100ms per frame, min. 30 FPS  |
| Gesture recognition    | Maks. 30ms per evaluasi             |
| Overlay render         | Maks. 100ms latensi, min. 24 FPS    |
| Inisialisasi kamera    | Maks. 3 detik                       |

---

## Lisensi

Proyek ini didistribusikan untuk keperluan pengembangan dan pengujian internal.

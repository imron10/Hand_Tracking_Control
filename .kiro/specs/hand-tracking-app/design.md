# Design Document — Hand Tracking App

## Overview

Hand Tracking App adalah aplikasi desktop berbasis Python yang memungkinkan pengguna mengontrol antarmuka komputer (kursor, klik, scroll, drag) menggunakan gerakan tangan yang ditangkap melalui kamera secara real-time.

Sistem terdiri dari empat komponen utama yang bekerja dalam pipeline linear:

```
Camera_Manager → Hand_Tracker → Gesture_Recognizer → Action_Executor
                     ↓
                  Overlay
```

Setiap frame video melewati pipeline ini secara berurutan: kamera menangkap frame, Hand_Tracker mendeteksi landmark tangan, Gesture_Recognizer menginterpretasikan landmark menjadi gesture, dan Action_Executor mengeksekusi aksi sistem yang sesuai. Overlay menampilkan feedback visual kepada pengguna sepanjang proses berlangsung.

### Teknologi Utama

| Komponen | Library/Tool |
|---|---|
| Deteksi tangan & landmark | [MediaPipe Hands](https://google.github.io/mediapipe/solutions/hands.html) |
| Akuisisi video | OpenCV (`cv2`) |
| Rendering overlay | OpenCV (`cv2`) |
| Kontrol sistem (mouse) | `pynput` |
| Bahasa pemrograman | Python 3.10+ |
| Konfigurasi | JSON |
| Property-based testing | [Hypothesis](https://hypothesis.readthedocs.io/) |

---

## Architecture

### Gambaran Arsitektur

Aplikasi mengikuti pola **Pipeline + Event Loop**. Loop utama berjalan pada thread utama, memproses satu frame per iterasi. Setiap komponen memiliki tanggung jawab tunggal dan berkomunikasi lewat pemanggilan fungsi sinkron.

```mermaid
flowchart TD
    A[main.py\nEntry Point] --> B[Camera_Manager\ncamera_manager.py]
    B -->|Frame numpy array| C[Hand_Tracker\nhand_tracker.py]
    C -->|LandmarkData / NoHandSignal| D[Gesture_Recognizer\ngesture_recognizer.py]
    D -->|GestureResult| E[Action_Executor\naction_executor.py]
    C -->|LandmarkData| F[Overlay\noverlay.py]
    D -->|GestureResult| F
    G[ConfigLoader\nconfig_loader.py] -->|AppConfig| B
    G -->|AppConfig| C
    G -->|AppConfig| D
    H[Logger\nlogger.py] <-.->|log calls| C
    H <-.->|log calls| D
    H <-.->|log calls| E
```

### Aliran Data Per Frame

```mermaid
sequenceDiagram
    participant Loop as Main Loop
    participant CM as Camera_Manager
    participant HT as Hand_Tracker
    participant GR as Gesture_Recognizer
    participant AE as Action_Executor
    participant OV as Overlay

    Loop->>CM: read_frame()
    CM-->>Loop: Frame (numpy array)
    Loop->>HT: process(frame)
    HT-->>Loop: LandmarkData | NoHandSignal
    Loop->>GR: recognize(landmark_data)
    GR-->>Loop: GestureResult
    Loop->>AE: execute(gesture_result)
    Loop->>OV: render(frame, landmark_data, gesture_result)
    OV-->>Loop: annotated_frame
    Loop->>Loop: cv2.imshow(annotated_frame)
```

### Batasan Latensi Per Komponen

| Komponen | Batas Waktu Maksimal |
|---|---|
| Camera_Manager: buka koneksi | 3.000 ms |
| Hand_Tracker: proses per frame | 100 ms |
| Hand_Tracker: sinyal no-hand | 50 ms |
| Gesture_Recognizer: evaluasi | 30 ms |
| Overlay: render & tampil | 100 ms |
| Throughput keseluruhan | ≥ 30 FPS |

---

## Components and Interfaces

### 1. ConfigLoader

Bertanggung jawab membaca, memvalidasi, dan menyediakan konfigurasi aplikasi.

```python
@dataclass
class AppConfig:
    confidence_threshold: float      # default: 0.7, range: 0.0–1.0
    max_hands: int                   # default: 2, range: 1–2
    camera_resolution: str           # default: "640x480"
    camera_index: int                # default: 0
    gesture_customization_enabled: bool  # default: False
    gesture_action_map: dict[str, str]   # default: {}
    dead_zone_radius: int            # default: 10 (piksel)
    log_file_path: str               # default: "logs/app.log"

class ConfigLoader:
    def load(self, path: str) -> AppConfig:
        """
        Membaca file JSON, memvalidasi tiap field, mengganti nilai invalid
        dengan default, dan menulis ulang file jika tidak ditemukan.
        """
    
    def _validate_and_coerce(self, raw: dict) -> AppConfig:
        """Validasi range per field; gunakan default jika di luar range."""
```

### 2. Camera_Manager

Mengelola akuisisi frame dari kamera.

```python
class CameraManager:
    def open(self, index: int, resolution: str, timeout_sec: float = 3.0) -> None:
        """
        Membuka kamera. Melempar CameraTimeoutError jika melampaui timeout.
        Melempar CameraNotFoundError jika kamera tidak tersedia.
        """

    def read_frame(self) -> np.ndarray:
        """Mengembalikan frame terbaru sebagai array numpy (BGR)."""

    def release(self) -> None:
        """Melepas semua sumber daya kamera."""
```

### 3. Hand_Tracker

Memproses frame dan menghasilkan landmark.

```python
@dataclass
class LandmarkPoint:
    x: float   # 0.0–1.0 (dinormalisasi relatif lebar frame)
    y: float   # 0.0–1.0 (dinormalisasi relatif tinggi frame)
    z: float   # kedalaman relatif (opsional, dari MediaPipe)

@dataclass
class HandLandmarks:
    landmarks: list[LandmarkPoint]   # selalu 21 titik
    confidence: float                # 0.0–1.0
    handedness: str                  # "Left" | "Right"

@dataclass
class LandmarkData:
    hands: list[HandLandmarks]       # 0–2 tangan
    frame_timestamp_ms: int

class HandTracker:
    def process(self, frame: np.ndarray) -> LandmarkData:
        """
        Memproses frame, mengembalikan LandmarkData.
        Mengabaikan deteksi dengan confidence < threshold.
        Pada exception: log, lewati, kembalikan LandmarkData kosong.
        """
    
    def adapt_resolution(self, scale_factor: float) -> None:
        """Mengubah skala resolusi pemrosesan (0.75 untuk kurangi 25%)."""
```

### 4. Gesture_Recognizer

Menginterpretasikan landmark menjadi gesture.

```python
@dataclass
class GestureResult:
    label: str           # "pinch" | "fist" | "open_hand" | "point" | "thumbs_up" | "unknown"
    confidence: float    # 0.0–1.0
    hand_index: int      # indeks tangan sumber (0 atau 1)
    timestamp_ms: int

class GestureRecognizer:
    def recognize(self, landmark_data: LandmarkData) -> list[GestureResult]:
        """
        Mengevaluasi landmark, mengembalikan satu GestureResult per tangan.
        Mengembalikan label "unknown" jika confidence < 0.75 atau data tidak valid.
        """
    
    def _evaluate_pinch(self, lm: list[LandmarkPoint]) -> float: ...
    def _evaluate_fist(self, lm: list[LandmarkPoint]) -> float: ...
    def _evaluate_open_hand(self, lm: list[LandmarkPoint]) -> float: ...
    def _evaluate_point(self, lm: list[LandmarkPoint]) -> float: ...
    def _evaluate_thumbs_up(self, lm: list[LandmarkPoint]) -> float: ...
```

### 5. Action_Executor

Mengeksekusi aksi sistem berdasarkan gesture.

```python
class ActionExecutor:
    def execute(self, gesture_results: list[GestureResult], frame_shape: tuple) -> None:
        """
        Dispatch aksi berdasarkan label gesture.
        Menerapkan dead_zone dan smoothing pada pergerakan kursor.
        Pada exception: log, lanjutkan.
        """
    
    def _map_to_screen(self, nx: float, ny: float) -> tuple[int, int]:
        """Pemetaan koordinat normalized → koordinat layar."""
    
    def _apply_dead_zone(self, new_pos: tuple, last_pos: tuple) -> tuple:
        """Mengembalikan last_pos jika perpindahan < dead_zone_radius."""
    
    def _smooth_position(self, raw: tuple, prev: tuple, alpha: float = 0.5) -> tuple:
        """Exponential moving average untuk menghaluskan posisi."""
```

### 6. Overlay

Menampilkan feedback visual di atas feed kamera.

```python
class Overlay:
    def render(
        self,
        frame: np.ndarray,
        landmark_data: LandmarkData,
        gesture_results: list[GestureResult],
        no_hand_duration_ms: int
    ) -> np.ndarray:
        """
        Menggambar landmark, koneksi, label gesture, confidence score,
        dan pesan status di atas frame.
        Mengembalikan frame ter-anotasi.
        """
```

### 7. Logger

Pengelolaan log terpusat.

```python
class AppLogger:
    def setup(self, log_path: str, max_size_bytes: int = 10 * 1024 * 1024) -> None:
        """
        Konfigurasi RotatingFileHandler Python standar.
        Rotasi otomatis saat ukuran mencapai 10 MB.
        """
```

---

## Data Models

### Struktur Hierarki Data Runtime

```
AppConfig
├── confidence_threshold: float
├── max_hands: int (1–2)
├── camera_resolution: str
├── camera_index: int
├── gesture_customization_enabled: bool
├── gesture_action_map: dict[str, str]
├── dead_zone_radius: int
└── log_file_path: str

LandmarkData
├── frame_timestamp_ms: int
└── hands: List[HandLandmarks]
    ├── confidence: float
    ├── handedness: str
    └── landmarks: List[LandmarkPoint]  (panjang selalu 21)
        ├── x: float  [0.0, 1.0]
        ├── y: float  [0.0, 1.0]
        └── z: float

GestureResult
├── label: str
├── confidence: float  [0.0, 1.0]
├── hand_index: int
└── timestamp_ms: int
```

### Format File Konfigurasi (config.json)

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

### Format Log Entry

```
2024-01-15T14:23:01.123Z [WARNING] [GestureRecognizer] Landmark data tidak lengkap: hanya 18 titik diterima, diharapkan 21.
2024-01-15T14:23:05.456Z [ERROR] [ActionExecutor] Gagal eksekusi mouse click: OSError - permission denied.
```

Format: `<ISO8601_timestamp> [<LEVEL>] [<Komponen>] <Deskripsi>`

### Pemetaan Landmark MediaPipe (21 Titik)

| ID | Nama | ID | Nama |
|---|---|---|---|
| 0 | Wrist | 11 | Middle PIP |
| 1 | Thumb CMC | 12 | Middle DIP |
| 2 | Thumb MCP | 13 | Middle TIP |
| 3 | Thumb IP | 14 | Ring MCP |
| 4 | Thumb TIP | 15 | Ring PIP |
| 5 | Index MCP | 16 | Ring DIP |
| 6 | Index PIP | 17 | Ring TIP |
| 7 | Index DIP | 18 | Pinky MCP |
| 8 | Index TIP | 19 | Pinky PIP |
| 9 | Middle MCP | 20 | Pinky DIP |
| 10 | Middle MCP | 21* | Pinky TIP |

*Catatan: MediaPipe menggunakan index 0–20 (21 titik total).*

---


## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system — essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Analisis Redundansi (Reflection)

Sebelum menulis properties final, berikut adalah tinjauan redundansi dari hasil prework:

- **2.2 dan 2.3** (format landmark & batas jumlah tangan): Dapat digabungkan menjadi satu invariant output Hand_Tracker.
- **3.3 dan 3.4** (confidence range [0,1] dan threshold unknown): 3.4 mengimplikasikan 3.3 secara parsial; keduanya berbeda aspek sehingga dipertahankan terpisah.
- **4.5 dan 4.6** (dead zone dan smoothing): Keduanya adalah fungsi transformasi posisi yang independen; tidak redundan.
- **5.3 dan 5.6** (gesture label dan "unknown"): 5.6 adalah kasus khusus 5.3 — digabungkan menjadi satu property.
- **7.1 dan 7.2** (error recovery): Keduanya adalah property yang sama tetapi untuk komponen berbeda — digabungkan menjadi satu property error recovery.

---

### Property 1: Invariant Output Hand_Tracker

*Untuk sembarang* frame yang diproses Hand_Tracker dan menghasilkan deteksi tangan, setiap `HandLandmarks` dalam output harus memiliki tepat 21 `LandmarkPoint`, setiap nilai `x` dan `y` dalam rentang `[0.0, 1.0]`, dan jumlah total tangan dalam `LandmarkData.hands` tidak melebihi nilai `max_hands` dari konfigurasi.

**Validates: Requirements 2.2, 2.3**

---

### Property 2: Filtering Confidence Threshold Hand_Tracker

*Untuk sembarang* frame yang diproses, setiap `HandLandmarks` yang ada di output `LandmarkData.hands` harus memiliki `confidence >= confidence_threshold` yang dikonfigurasi. Deteksi dengan confidence di bawah threshold tidak boleh ada di output.

**Validates: Requirements 2.4**

---

### Property 3: Satu GestureResult per Tangan

*Untuk sembarang* `LandmarkData` valid yang diterima `Gesture_Recognizer` dengan N tangan (`N` dalam `{0, 1, 2}`), output `list[GestureResult]` harus memiliki panjang tepat N.

**Validates: Requirements 3.1**

---

### Property 4: Confidence Score Selalu Dalam Rentang Valid

*Untuk sembarang* `GestureResult` yang dihasilkan `Gesture_Recognizer`, nilai `confidence` harus selalu berada dalam rentang `[0.0, 1.0]`.

**Validates: Requirements 3.3**

---

### Property 5: Label "unknown" Saat Confidence Rendah

*Untuk sembarang* `GestureResult` yang dihasilkan `Gesture_Recognizer`, jika `confidence < 0.75` maka `label` harus selalu `"unknown"`. Sebaliknya, jika `label` bukan `"unknown"` maka `confidence >= 0.75`.

**Validates: Requirements 3.4**

---

### Property 6: Penolakan Data Landmark Tidak Valid

*Untuk sembarang* `LandmarkData` yang dikirimkan ke `Gesture_Recognizer` yang mengandung `HandLandmarks` dengan jumlah titik kurang dari 21 atau nilai `x`/`y` di luar rentang `[0.0, 1.0]`, setiap `GestureResult` yang dihasilkan untuk tangan tersebut harus memiliki `label = "unknown"`.

**Validates: Requirements 3.6**

---

### Property 7: Pemetaan Koordinat Selalu Dalam Batas Layar

*Untuk sembarang* koordinat normalized `(x, y)` di mana `x ∈ [0.0, 1.0]` dan `y ∈ [0.0, 1.0]`, fungsi `_map_to_screen(x, y)` harus selalu mengembalikan koordinat piksel `(px, py)` di mana `0 ≤ px < screen_width` dan `0 ≤ py < screen_height`.

**Validates: Requirements 4.2**

---

### Property 8: Dead Zone Mempertahankan Posisi untuk Gerakan Kecil

*Untuk sembarang* posisi kursor sebelumnya `last_pos` dan posisi baru `new_pos`, jika jarak Euclidean antara keduanya kurang dari `dead_zone_radius` piksel, maka `_apply_dead_zone(new_pos, last_pos)` harus mengembalikan `last_pos` tanpa perubahan. Jika jarak ≥ `dead_zone_radius`, maka fungsi harus mengembalikan `new_pos`.

**Validates: Requirements 4.5**

---

### Property 9: Smoothing Konvergen ke Posisi Target

*Untuk sembarang* posisi target `target` yang diumpankan secara berulang ke `_smooth_position`, setelah N iterasi yang cukup besar, output harus konvergen mendekati `target` (selisih kurang dari 1 piksel).

**Validates: Requirements 4.6**

---

### Property 10: Drag Mode Konsisten dengan Gesture "fist"

*Untuk sembarang* urutan `GestureResult`, tombol kiri mouse harus dalam keadaan ditekan (held) jika dan hanya jika gesture terakhir yang diproses `Action_Executor` adalah `"fist"`. Transisi ke gesture lain atau `LandmarkData` kosong harus selalu melepaskan tombol.

**Validates: Requirements 4.4, 4.7**

---

### Property 11: Label Gesture di Overlay Sesuai Confidence

*Untuk sembarang* `GestureResult` yang diteruskan ke `Overlay.render`, frame hasil render harus menampilkan teks label gesture jika `confidence >= 0.75` dan harus menampilkan label `"unknown"` atau tidak menampilkan label gesture valid jika `confidence < 0.75`.

**Validates: Requirements 5.3, 5.6**

---

### Property 12: Pesan No-Hand Sesuai Durasi

*Untuk sembarang* nilai `no_hand_duration_ms` yang diberikan ke `Overlay.render`, pesan `"Tangan tidak terdeteksi"` harus ada di frame hasil render jika dan hanya jika `no_hand_duration_ms > 2000`.

**Validates: Requirements 5.5**

---

### Property 13: Round-Trip Konfigurasi JSON

*Untuk sembarang* `AppConfig` dengan semua nilai dalam rentang valid, menyimpannya ke file JSON lalu membacanya kembali dengan `ConfigLoader.load` harus menghasilkan `AppConfig` yang identik dengan nilai aslinya.

**Validates: Requirements 6.1**

---

### Property 14: Fallback ke Default untuk Nilai Konfigurasi Invalid

*Untuk sembarang* file konfigurasi JSON yang mengandung satu atau lebih nilai di luar rentang valid (misalnya `confidence_threshold: 1.5` atau `max_hands: 5`), `ConfigLoader` harus mengganti **hanya** parameter yang invalid dengan nilai defaultnya, sementara parameter valid lainnya tetap dipertahankan.

**Validates: Requirements 6.3**

---

### Property 15: Batasan Jumlah Pemetaan Gesture Kustom

*Untuk sembarang* file konfigurasi dengan `gesture_customization_enabled: true` yang memuat N entri pemetaan gesture-ke-aksi (di mana N bisa lebih dari 50), `Gesture_Recognizer` harus memuat paling banyak 50 pemetaan.

**Validates: Requirements 6.4**

---

### Property 16: Filtering Gesture Tidak Dikenali dalam Pemetaan Kustom

*Untuk sembarang* file konfigurasi dengan pemetaan kustom yang mengandung campuran gesture dikenali dan tidak dikenali, `gesture_action_map` yang aktif hanya boleh mengandung gesture-gesture yang dikenali oleh sistem (subset dari: "pinch", "fist", "open_hand", "point", "thumbs_up").

**Validates: Requirements 6.5**

---

### Property 17: Error Recovery Komponen Pipeline

*Untuk sembarang* exception yang di-inject ke dalam pemrosesan frame oleh `Hand_Tracker`, atau ke dalam eksekusi aksi oleh `Action_Executor`, komponen tersebut tidak boleh melempar exception ke luar (semua exception harus ditangkap internally), harus mencatat pesan ke log, dan harus melanjutkan memproses input berikutnya.

**Validates: Requirements 7.1, 7.2**

---

### Property 18: Format Log Entry Selalu Lengkap

*Untuk sembarang* log entry yang ditulis oleh komponen mana pun dalam sistem, string log harus mengandung keempat elemen: timestamp berformat ISO8601, level kesalahan (ERROR/WARNING/INFO), nama komponen, dan deskripsi kesalahan.

**Validates: Requirements 7.5**

---

### Property 19: Round-Trip Resolusi Adaptif

*Untuk sembarang* sekuens penggunaan CPU di mana fase high (> 85%) diikuti oleh fase low (< 70%), masing-masing selama lebih dari 5 detik, resolusi pemrosesan `Hand_Tracker` harus kembali ke nilai aslinya setelah fase recovery selesai.

**Validates: Requirements 7.3, 7.4**

---

## Error Handling

### Strategi Penanganan Error per Komponen

#### Camera_Manager

| Kondisi | Penanganan |
|---|---|
| Kamera tidak ditemukan | Lempar `CameraNotFoundError` (kode error + nama perangkat) → program keluar dengan kode non-zero |
| Timeout inisialisasi (> 3 detik) | Lempar `CameraTimeoutError` → program keluar bersih |
| Frame gagal dibaca (sekali) | Log WARNING, kembalikan frame terakhir yang valid |
| Frame gagal dibaca (berturut-turut > 30 kali) | Log ERROR, reinitialize kamera |

#### Hand_Tracker

| Kondisi | Penanganan |
|---|---|
| Exception dari MediaPipe | Log ERROR, lewati frame, kembalikan `LandmarkData` kosong |
| Timeout pemrosesan > 100ms | Log WARNING, lewati frame, kembalikan `LandmarkData` kosong |
| CPU > 85% selama > 5 detik | Log WARNING, panggil `adapt_resolution(0.75)` |

#### Gesture_Recognizer

| Kondisi | Penanganan |
|---|---|
| Data landmark tidak lengkap | Log WARNING, kembalikan `GestureResult(label="unknown")` |
| Nilai landmark di luar [0.0, 1.0] | Log WARNING, kembalikan `GestureResult(label="unknown")` |
| Gesture tidak dikenali dalam config kustom | Log WARNING, abaikan entri tersebut |

#### Action_Executor

| Kondisi | Penanganan |
|---|---|
| `pynput` exception | Log ERROR, lanjutkan ke gesture berikutnya (tanpa crash) |
| Drag aktif + tangan hilang | Lepaskan mouse button secara otomatis |

#### ConfigLoader

| Kondisi | Penanganan |
|---|---|
| File tidak ditemukan | Gunakan default, buat file baru |
| Nilai di luar range | Log WARNING (sebutkan nama parameter + nilai invalid), gunakan default |
| File JSON malformed | Log ERROR, gunakan semua nilai default |

### Hirarki Exception Kustom

```python
class HandTrackingError(Exception): pass
class CameraNotFoundError(HandTrackingError): pass
class CameraTimeoutError(HandTrackingError): pass
class ConfigValidationWarning(UserWarning): pass
```

---

## Testing Strategy

### Pendekatan Dual Testing

Pengujian menggunakan dua lapisan yang saling melengkapi:

1. **Unit Test / Example-based**: Memverifikasi contoh konkret, edge case, dan kondisi error.
2. **Property-based Test**: Memverifikasi properti universal pada ribuan input yang di-generate secara otomatis.

### Alat Pengujian

| Alat | Kegunaan |
|---|---|
| `pytest` | Test runner utama |
| `Hypothesis` | Property-based testing (minimal 100 iterasi per property) |
| `pytest-mock` / `unittest.mock` | Mocking kamera, pynput, MediaPipe |
| `pytest-benchmark` | Benchmark latensi dan throughput |

### Unit Tests (Example-based)

Unit tests difokuskan pada contoh spesifik dan kondisi tidak dapat diuji secara property:

- **Camera_Manager**: Shutdown normal dan via exception memanggil `release()` (Req 1.4), timeout inisialisasi (Req 1.5), frame gagal dibaca berturut-turut.
- **Hand_Tracker**: Frame kosong menghasilkan `LandmarkData.hands = []` (Req 2.5), CPU > 85% memicu `adapt_resolution` (Req 7.3).
- **Gesture_Recognizer**: Konfigurasi default digunakan saat file tidak ditemukan (Req 6.2).
- **Action_Executor**: Gesture "pinch" memanggil `mouse.click()` (Req 4.1), gesture "fist" hilang melepas mouse (Req 4.7).
- **Overlay**: Frame render dengan landmark menghasilkan frame yang berbeda dari frame original (Req 5.2).

### Property-based Tests (Hypothesis)

Setiap property dari seksi Correctness Properties di atas diimplementasikan sebagai satu property test dengan tag yang jelas.

**Konfigurasi**: Setiap property test dikonfigurasi untuk menjalankan minimum **100 iterasi** (default Hypothesis: `@settings(max_examples=100)`).

**Format Tag**: Setiap test diberi komentar referensi:
```
# Feature: hand-tracking-app, Property N: <teks property>
```

**Contoh implementasi**:

```python
from hypothesis import given, settings, strategies as st

# Feature: hand-tracking-app, Property 8: Dead Zone mempertahankan posisi untuk gerakan kecil
@given(
    last_pos=st.tuples(st.integers(0, 1920), st.integers(0, 1080)),
    delta=st.tuples(st.integers(-9, 9), st.integers(-9, 9))  # perpindahan < 10 piksel
)
@settings(max_examples=200)
def test_dead_zone_small_movement_preserves_position(last_pos, delta):
    executor = ActionExecutor(dead_zone_radius=10)
    new_pos = (last_pos[0] + delta[0], last_pos[1] + delta[1])
    result = executor._apply_dead_zone(new_pos, last_pos)
    assert result == last_pos
```

### Integration Tests

Integration test dijalankan secara terpisah (marker `@pytest.mark.integration`) dan memerlukan hardware/environment:

- Verifikasi latensi Hand_Tracker < 100ms pada 30 frame nyata
- Verifikasi throughput ≥ 30 FPS pada 100 frame nyata
- Verifikasi akurasi Gesture_Recognizer ≥ 90% pada dataset 1000 sampel
- Verifikasi latensi Overlay render ≤ 100ms

### Struktur Direktori Test

```
tests/
├── unit/
│   ├── test_config_loader.py
│   ├── test_camera_manager.py
│   ├── test_hand_tracker.py
│   ├── test_gesture_recognizer.py
│   ├── test_action_executor.py
│   └── test_overlay.py
├── property/
│   ├── test_properties_hand_tracker.py      # Properties 1, 2
│   ├── test_properties_gesture_recognizer.py # Properties 3–6
│   ├── test_properties_action_executor.py    # Properties 7–10
│   ├── test_properties_overlay.py            # Properties 11–12
│   ├── test_properties_config_loader.py      # Properties 13–16
│   └── test_properties_error_handling.py     # Properties 17–19
└── integration/
    ├── test_camera_integration.py
    ├── test_pipeline_performance.py
    └── test_gesture_accuracy.py
```

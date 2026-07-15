# Requirements Document

## Introduction

Aplikasi Hand Tracking adalah sistem yang memungkinkan pengguna mengontrol antarmuka komputer menggunakan gerakan tangan secara real-time melalui kamera. Sistem mendeteksi posisi dan gerakan jari/tangan, menginterpretasikan gerakan tersebut sebagai perintah (misalnya: klik, scroll, zoom, navigasi), dan menjalankan aksi yang sesuai tanpa memerlukan perangkat input fisik seperti mouse atau keyboard.

## Glossary

- **Hand_Tracker**: Komponen inti yang memproses frame video dan mendeteksi posisi tangan serta titik-titik landmark jari.
- **Gesture_Recognizer**: Komponen yang menginterpretasikan pola posisi landmark menjadi gesture yang terdefinisi.
- **Action_Executor**: Komponen yang mengeksekusi aksi sistem (klik mouse, scroll, dll.) berdasarkan gesture yang dikenali.
- **Camera_Manager**: Komponen yang mengelola akses ke kamera dan aliran frame video.
- **Gesture**: Pola posisi/gerakan tangan yang telah didefinisikan dan terkait dengan sebuah aksi.
- **Landmark**: Titik referensi pada tangan (ujung jari, sendi, pergelangan) yang dideteksi oleh Hand_Tracker.
- **Frame**: Satu gambar tunggal yang diambil dari aliran video kamera.
- **Confidence_Score**: Nilai 0.0–1.0 yang merepresentasikan keyakinan model terhadap deteksi tangan atau gesture.
- **Dead_Zone**: Area toleransi di mana gerakan kecil tidak menghasilkan aksi, untuk mengurangi gemetar/noise.
- **Overlay**: Tampilan visual yang ditampilkan di atas feed kamera, menunjukkan landmark dan status gesture.

---

## Requirements

### Requirement 1: Inisialisasi dan Akses Kamera

**User Story:** Sebagai pengguna, saya ingin aplikasi dapat mengakses kamera secara otomatis saat dijalankan, sehingga saya dapat langsung menggunakan hand tracking tanpa konfigurasi manual yang rumit.

#### Acceptance Criteria

1. WHEN aplikasi dijalankan, THE Camera_Manager SHALL membuka koneksi ke kamera yang tersedia dan memulai aliran video dalam waktu maksimal 3 detik.
2. WHEN lebih dari satu kamera tersedia, THE Camera_Manager SHALL menggunakan kamera default (index 0) kecuali pengguna menentukan kamera lain melalui konfigurasi.
3. IF kamera tidak dapat diakses atau tidak tersedia, THEN THE Camera_Manager SHALL menampilkan pesan kesalahan yang menyertakan kode error dan nama perangkat yang gagal, serta mengembalikan kode keluar non-zero tanpa melempar unhandled exception.
4. WHEN aplikasi dihentikan baik secara normal maupun karena exception yang tidak tertangani, THE Camera_Manager SHALL melepaskan semua sumber daya kamera sehingga kamera dapat digunakan oleh aplikasi lain.
5. IF inisialisasi kamera melampaui batas waktu 3 detik, THEN THE Camera_Manager SHALL membatalkan operasi, menampilkan pesan kesalahan timeout, dan menghentikan proses inisialisasi secara aman.

---

### Requirement 2: Deteksi Tangan Real-Time

**User Story:** Sebagai pengguna, saya ingin aplikasi dapat mendeteksi tangan saya secara real-time dari feed kamera, sehingga gerakan saya dapat direspons tanpa jeda yang terasa.

#### Acceptance Criteria

1. WHILE aplikasi berjalan dan feed kamera aktif, THE Hand_Tracker SHALL memproses setiap Frame dan mendeteksi keberadaan tangan dengan latensi maksimal 100ms per frame.
2. WHEN tangan terdeteksi dalam sebuah Frame, THE Hand_Tracker SHALL menghasilkan posisi 21 Landmark standar untuk setiap tangan yang terdeteksi dalam koordinat yang dinormalisasi antara 0.0 dan 1.0 relatif terhadap dimensi Frame.
3. THE Hand_Tracker SHALL mendukung deteksi hingga 2 tangan secara bersamaan dalam satu Frame.
4. IF Confidence_Score deteksi tangan bernilai kurang dari 0.7, THEN THE Hand_Tracker SHALL mengabaikan deteksi tersebut dan tidak meneruskan data ke Gesture_Recognizer.
5. IF tidak ada tangan yang terdeteksi dalam Frame, THEN THE Hand_Tracker SHALL mengirimkan sinyal "no hand detected" kepada Gesture_Recognizer dalam waktu maksimal 50ms.
6. WHILE aplikasi berjalan dan feed kamera aktif, THE Hand_Tracker SHALL mempertahankan throughput pemrosesan minimal 30 Frame Per Detik secara berkelanjutan.

---

### Requirement 3: Pengenalan Gesture

**User Story:** Sebagai pengguna, saya ingin aplikasi mengenali berbagai gesture tangan yang saya lakukan, sehingga saya dapat menjalankan berbagai perintah berbeda hanya dengan gerakan tangan.

#### Acceptance Criteria

1. WHEN data Landmark diterima dari Hand_Tracker, THE Gesture_Recognizer SHALL mengevaluasi data tersebut terhadap semua Gesture yang terdefinisi dan menghasilkan satu hasil pengenalan dalam waktu maksimal 30ms.
2. THE Gesture_Recognizer SHALL mengenali minimal gesture-gesture berikut dengan ambang batas geometris: "pinch" (jarak ujung ibu jari ke ujung telunjuk < 40px), "fist" (semua 4 jari non-ibu jari dengan rasio lipatan > 0.5), "open_hand" (semua 5 jari dengan rasio ekstensi > 0.8), "point" (hanya telunjuk dengan rasio ekstensi > 0.8, jari lain < 0.4), dan "thumbs_up" (hanya ibu jari dengan rasio ekstensi vertikal > 0.7, jari lain < 0.4).
3. WHEN sebuah Gesture dikenali, THE Gesture_Recognizer SHALL menghasilkan label gesture dan Confidence_Score dalam rentang 0.0 hingga 1.0.
4. IF Confidence_Score pengenalan gesture bernilai kurang dari 0.75, THEN THE Gesture_Recognizer SHALL melaporkan gesture sebagai "unknown" dan tidak meneruskan perintah ke Action_Executor.
5. THE Gesture_Recognizer SHALL mempertahankan akurasi pengenalan gesture minimal 90% yang diukur pada dataset pengujian minimum 1000 sampel per gesture pada kondisi pencahayaan normal (> 100 lux).
6. IF data Landmark yang diterima tidak lengkap (kurang dari 21 titik) atau mengandung nilai di luar rentang [0.0, 1.0], THEN THE Gesture_Recognizer SHALL menolak data tersebut, mencatat peringatan ke log, dan melaporkan gesture sebagai "unknown".

---

### Requirement 4: Eksekusi Aksi Sistem

**User Story:** Sebagai pengguna, saya ingin gerakan tangan saya diterjemahkan menjadi aksi nyata di komputer, sehingga saya dapat mengontrol aplikasi tanpa menyentuh perangkat input fisik.

#### Acceptance Criteria

1. WHEN gesture "pinch" dikenali, THE Action_Executor SHALL mensimulasikan klik kiri mouse pada posisi kursor saat ini.
2. WHEN gesture "point" dikenali dan posisi telunjuk bergerak, THE Action_Executor SHALL menggerakkan kursor mouse mengikuti posisi ujung telunjuk yang telah dipetakan ke koordinat layar.
3. WHEN gesture "open_hand" bergerak ke atas atau ke bawah, THE Action_Executor SHALL mensimulasikan scroll mouse sesuai arah gerakan dengan kecepatan proporsional terhadap kecepatan gerakan tangan dalam satuan piksel per detik.
4. WHEN gesture "fist" dikenali, THE Action_Executor SHALL menahan tombol kiri mouse (drag mode) hingga gesture yang dikenali berubah menjadi gesture selain "fist".
5. THE Action_Executor SHALL menerapkan Dead_Zone dengan radius minimal 10 piksel pada pergerakan kursor sehingga gerakan dengan perpindahan kurang dari 10 piksel dari posisi terakhir tidak menghasilkan perubahan posisi kursor.
6. WHEN koordinat tangan dipetakan ke koordinat layar, THE Action_Executor SHALL menghaluskan posisi kursor sehingga menghasilkan gerakan yang tidak terputus-putus.
7. IF gesture "fist" yang sedang aktif (drag mode) tidak terdeteksi lagi (tangan hilang dari frame), THEN THE Action_Executor SHALL melepaskan tombol kiri mouse secara otomatis untuk mencegah drag yang tidak disengaja.

---

### Requirement 5: Tampilan Visual dan Feedback

**User Story:** Sebagai pengguna, saya ingin melihat visualisasi dari deteksi tangan saya di layar, sehingga saya dapat memahami apakah sistem mendeteksi gerakan saya dengan benar.

#### Acceptance Criteria

1. WHILE aplikasi berjalan, THE Overlay SHALL menampilkan feed video dari kamera secara real-time dengan latensi tampilan maksimal 100ms dan frame rate minimal 24 fps pada resolusi minimal 640x480 piksel.
2. WHEN tangan terdeteksi, THE Overlay SHALL menggambar seluruh 21 Landmark sebagai titik-titik pada video feed beserta garis penghubung antar landmark yang membentuk struktur tangan.
3. WHEN sebuah Gesture dikenali dengan Confidence_Score ≥ 0.75, THE Overlay SHALL menampilkan label nama gesture di area 10% teratas dari tinggi Overlay; IF Confidence_Score kemudian turun di bawah 0.75, THEN label tersebut SHALL dihapus dari tampilan.
4. WHEN Confidence_Score deteksi tangan atau gesture berubah, THE Overlay SHALL memperbarui indikator Confidence_Score yang ditampilkan dalam waktu maksimal 100ms.
5. IF tangan tidak terdeteksi selama lebih dari 2 detik, THEN THE Overlay SHALL menampilkan pesan "Tangan tidak terdeteksi"; WHEN tangan kembali terdeteksi, THE Overlay SHALL menghapus pesan tersebut secara otomatis.
6. IF tangan terdeteksi tetapi tidak ada gesture yang memenuhi Confidence_Score ≥ 0.75, THEN THE Overlay SHALL menampilkan label "unknown" di area 10% teratas dari tinggi Overlay sebagai indikator bahwa gesture tidak dikenali.

---

### Requirement 6: Konfigurasi dan Kustomisasi

**User Story:** Sebagai pengguna, saya ingin dapat mengonfigurasi pengaturan aplikasi, sehingga saya dapat menyesuaikan perilaku hand tracking sesuai dengan kebutuhan dan lingkungan saya.

#### Acceptance Criteria

1. THE Hand_Tracker SHALL membaca konfigurasi dari file JSON yang mendefinisikan: `confidence_threshold` (rentang valid: 0.0–1.0), `max_hands` (rentang valid: 1–2), dan `camera_resolution` (nilai valid: "640x480", "1280x720", "1920x1080").
2. WHEN file konfigurasi tidak ditemukan, THE Hand_Tracker SHALL menggunakan nilai default (`confidence_threshold: 0.7`, `max_hands: 2`, `camera_resolution: "640x480"`) dan membuat file konfigurasi baru dengan nilai default tersebut.
3. IF file konfigurasi berisi nilai yang berada di luar rentang valid yang telah ditentukan, THEN THE Hand_Tracker SHALL mencatat peringatan yang menyebutkan nama parameter dan nilai yang tidak valid, kemudian menggunakan nilai default untuk parameter tersebut.
4. WHERE fitur kustomisasi gesture diaktifkan dalam konfigurasi, THE Gesture_Recognizer SHALL memuat pemetaan gesture-ke-aksi dari file konfigurasi dengan batas maksimal 50 pemetaan, sehingga pengguna dapat mendefinisikan aksi kustom untuk setiap gesture.
5. IF file konfigurasi mengandung nama gesture yang tidak dikenali dalam pemetaan kustom, THEN THE Gesture_Recognizer SHALL mengabaikan entri tersebut, mencatat peringatan yang menyebutkan nama gesture yang tidak valid, dan melanjutkan memuat entri pemetaan yang valid.

---

### Requirement 7: Penanganan Kesalahan dan Ketahanan Sistem

**User Story:** Sebagai pengguna, saya ingin aplikasi tetap berjalan stabil meskipun terjadi kesalahan, sehingga pengalaman penggunaan tidak terganggu oleh error yang tidak terduga.

#### Acceptance Criteria

1. IF pemrosesan sebuah Frame oleh model deteksi tangan menghasilkan exception atau melampaui batas waktu 100ms, THEN THE Hand_Tracker SHALL mencatat kesalahan tersebut ke log, melewati Frame tersebut, dan melanjutkan pemrosesan Frame berikutnya tanpa menghentikan aplikasi.
2. IF Action_Executor gagal mengeksekusi aksi sistem, THEN THE Action_Executor SHALL mencatat kesalahan ke log dan melanjutkan ke gesture berikutnya tanpa menghentikan aplikasi.
3. WHILE aplikasi berjalan, IF penggunaan CPU melebihi 85% selama lebih dari 5 detik secara terus-menerus, THEN THE Hand_Tracker SHALL mengurangi resolusi pemrosesan sebesar 25% untuk menjaga stabilitas sistem.
4. WHEN penggunaan CPU kembali turun di bawah 70% selama lebih dari 5 detik setelah pengurangan resolusi, THE Hand_Tracker SHALL mengembalikan resolusi pemrosesan ke nilai semula secara bertahap.
5. THE Hand_Tracker SHALL menyimpan log kesalahan ke file dengan format yang mencakup timestamp, level kesalahan, komponen yang terlibat, dan deskripsi kesalahan; IF ukuran file log mencapai 10 MB, THEN file log lama SHALL diganti namanya dan file log baru SHALL dibuat.

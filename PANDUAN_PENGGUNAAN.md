# 📖 Panduan Penggunaan Hand Tracking App

## 🚀 Cara Cepat Memulai

1. **Buka terminal di folder aplikasi**
2. **Jalankan perintah**: `python main.py`  
3. **Posisikan tangan di depan kamera**
4. **Coba gesture yang tersedia**
5. **Tekan `q` untuk keluar**

---

## 🖐️ Daftar Gesture & Cara Menggunakan

### 1. 👉 **Point** (Kontrol Kursor)
**Cara melakukan:**
- Luruskan telunjuk ke depan
- Tekuk jari tengah, manis, dan kelingking
- Ibu jari bebas (bisa ditekuk atau tidak)

**Fungsi:** Kursor mengikuti posisi ujung telunjuk Anda

**Tips:**
- Gerakkan tangan perlahan untuk kontrol yang presisi
- Jaga jarak 50-100 cm dari kamera untuk akurasi terbaik

### 2. 🤏 **Pinch** (Klik Mouse)
**Cara melakukan:**
- Pertemukan ujung ibu jari dan telunjuk
- Jari lainnya bebas (bisa ditekuk atau lurus)
- Tahan posisi 0.5-1 detik

**Fungsi:** Klik kiri mouse pada posisi kursor saat ini

**Tips:**
- Pastikan ujung jari benar-benar "menyentuh" (jarak < 40 piksel)
- Lakukan dengan gerakan yang deliberat, bukan cepat

### 3. ✊ **Fist** (Mode Drag)
**Cara melakukan:**
- Kepal semua jari rapat-rapat
- Pastikan semua ujung jari tertutup oleh telapak tangan
- Tahan posisi selama drag

**Fungsi:** Menahan tombol kiri mouse (drag mode)

**Tips:**
- Masuk mode fist → tombol mouse ditekan
- Keluar dari fist → tombol mouse dilepas
- Berguna untuk drag & drop file atau seleksi area

### 4. ✋ **Open Hand** (Scroll)
**Cara melakukan:**
- Buka semua 5 jari lebar-lebar
- Pastikan jari tidak saling menempel
- Gerakkan tangan naik/turun

**Fungsi:** Scroll vertikal mengikuti gerakan tangan

**Tips:**
- Gerak tangan naik = scroll ke atas
- Gerak tangan turun = scroll ke bawah  
- Kecepatan scroll mengikuti kecepatan gerakan tangan

### 5. 👍 **Thumbs Up** (Tidak Ada Aksi)
**Cara melakukan:**
- Acungkan ibu jari ke atas
- Tekuk 4 jari lainnya ke bawah
- Pastikan ibu jari lebih tinggi dari pergelangan

**Fungsi:** Saat ini tidak memicu aksi apapun (reserved untuk fitur masa depan)

---

## 🎯 Tips Penggunaan Optimal

### Posisi dan Pencahayaan
- **Jarak kamera**: 50-100 cm dari tangan
- **Pencahayaan**: Ruangan terang (minimal 100 lux)
- **Background**: Kontras dengan warna kulit 
- **Posisi kamera**: Setinggi mata, menghadap langsung ke tangan

### Teknik Gesture yang Baik
- **Gerak lambat**: Lakukan gesture perlahan dan deliberat
- **Tahan posisi**: Pertahankan gesture 0.5-1 detik untuk deteksi stabil
- **Satu gesture**: Jangan beralih terlalu cepat antar gesture
- **Confidence score**: Pastikan confidence ≥ 75% (terlihat di overlay)

### Mengatasi Masalah Umum

#### "Tangan tidak terdeteksi" 
- ✅ Tambahkan pencahayaan ruangan
- ✅ Gerakkan tangan perlahan dalam frame kamera
- ✅ Pastikan tangan tidak terlalu jauh/dekat dari kamera

#### Gesture tidak dikenali (muncul "unknown")
- ✅ Lakukan gesture lebih jelas dan lambat
- ✅ Periksa confidence score di overlay (harus ≥ 75%)
- ✅ Pastikan posisi jari sesuai dengan deskripsi gesture

#### Kursor bergerak tidak stabil/gemetar
- ✅ Pegang tangan lebih stabil
- ✅ Sesuaikan `dead_zone_radius` di config.json (coba 15-20)
- ✅ Perbaiki pencahayaan untuk deteksi yang lebih akurat

#### Aplikasi lag atau lambat
- ✅ Tutup aplikasi lain yang menggunakan CPU tinggi
- ✅ Sistem akan otomatis menurunkan resolusi jika diperlukan  
- ✅ Ubah `camera_resolution` ke "640x480" di config.json

---

## ⚙️ Konfigurasi Cepat

Edit file `config.json` untuk menyesuaikan pengaturan:

```json
{
  "confidence_threshold": 0.7,     // Sensitivitas: 0.5 (sensitif) - 0.9 (ketat)
  "max_hands": 2,                  // Deteksi 1 atau 2 tangan
  "camera_resolution": "640x480",  // Resolusi: "640x480", "1280x720", "1920x1080" 
  "camera_index": 0,               // Kamera: 0 (default), 1, 2, dst.
  "dead_zone_radius": 10           // Dead zone kursor: 5 (sensitif) - 20 (stabil)
}
```

### Rekomendasi Pengaturan

**Untuk akurasi tinggi:**
```json
{
  "confidence_threshold": 0.8,
  "dead_zone_radius": 5
}
```

**Untuk stabilitas tinggi:**
```json
{  
  "confidence_threshold": 0.6,
  "dead_zone_radius": 15
}
```

**Untuk performa rendah:**
```json
{
  "camera_resolution": "640x480",
  "max_hands": 1
}
```

---

## 🔧 Troubleshooting Lanjutan

### Kamera tidak ditemukan
```
CameraNotFoundError: Camera tidak ditemukan pada index 0
```
**Solusi:**
- Coba ubah `camera_index` ke 1, 2, atau 3 di config.json
- Pastikan kamera tidak digunakan aplikasi lain
- Restart aplikasi setelah mencolokkan kamera USB

### Timeout inisialisasi kamera  
```
CameraTimeoutError: Inisialisasi kamera timeout setelah 3 detik
```
**Solusi:**
- Tunggu beberapa detik lalu coba lagi
- Cabut dan colokkan kembali kamera USB
- Restart komputer jika masalah berlanjut

### Error permission (macOS)
```
Error: Permission denied untuk mengakses kamera
```
**Solusi:**
- Buka System Preferences → Security & Privacy → Camera
- Centang aplikasi Terminal atau Python untuk mengizinkan akses kamera

---

## 🎮 Skenario Penggunaan

### Browsing Web
1. **Point** → gerakkan kursor ke link/tombol
2. **Pinch** → klik link/tombol  
3. **Open Hand + gerak vertikal** → scroll halaman

### Editing Dokumen
1. **Point** → posisikan kursor di text  
2. **Pinch** → klik untuk menempatkan insertion point
3. **Fist + gerak** → seleksi text (drag)
4. **Pinch** → klik di tempat baru (drop)

### Presentasi  
1. **Open Hand + gerak naik** → scroll slide ke atas
2. **Open Hand + gerak bawah** → scroll slide ke bawah
3. **Point + Pinch** → klik tombol next/previous slide

---

## 📊 Monitoring Performa

**Indikator di overlay:**
- **Confidence score**: Angka 0.00-1.00 (target: ≥ 0.75)
- **Label gesture**: Nama gesture yang terdeteksi
- **Landmark points**: 21 titik merah pada tangan
- **Status message**: "Tangan tidak terdeteksi" jika > 2 detik

**Log file**: `logs/app.log`
- Berisi informasi debug, warning, dan error
- Rotasi otomatis setiap 10 MB
- Berguna untuk troubleshooting masalah

---

**Selamat menggunakan Hand Tracking App! 🚀**
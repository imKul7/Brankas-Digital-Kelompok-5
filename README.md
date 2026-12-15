# Brankas Dokumen Digital — Kelompok 5
Proyek Kriptografi | Studi kasus 1 | Versi 2.0 (Premium Secure Workspace)

## Menjalankan di Windows
1. Ekstrak seluruh ZIP ke folder biasa (jangan jalankan dari dalam ZIP).
2. Pastikan Python 3.11/3.12 untuk Windows sudah terpasang, dengan opsi Add Python to PATH dan Tcl/Tk. Jika belum, gunakan https://www.python.org/downloads/.
3. Klik dua kali MULAI.bat. Instalasi pustaka otomatis membutuhkan internet untuk pertama kali. Setelah terpasang, aplikasi tidak membutuhkan internet.
4. Buat master password minimal 12 karakter dan konfirmasi. Gunakan password khusus demo, misalnya Demo-Kelompok5!2026 (jangan gunakan password contoh untuk data nyata).

Alternatif via terminal di folder proyek: `python -m pip install -r requirements.txt` kemudian `python app.py`.

## Alur demo di kelas
1. Klik Tambah dokumen, pilih contoh/Rekam_Medis_Demo.txt. File terenkripsi masuk ke folder brankas/ dengan nama acak dan ekstensi .k5vault. File sumber tidak terhapus otomatis.
2. Pilih dokumen di tabel, klik Lihat ciphertext. Tunjukkan bahwa nama fisik acak dan cuplikan ciphertext tidak berupa isi asli.
3. Klik Buka / simpan salinan. Pilih lokasi baru di luar folder brankas. Buka salinan dengan aplikasi biasa, bandingkan dengan file awal.
4. Klik Kunci brankas. Coba password salah, lalu password benar. Password salah harus ditolak.
5. Untuk demonstrasi manipulasi, gunakan UJI.bat (test_03, test_04, test_05, test_11). Tes mengubah data di memori atau direktori sementara, bukan dokumen yang sedang tersimpan.
6. Klik Cadangkan untuk menyalin berkas terenkripsi dan pemeriksa password ke ZIP berstempel waktu. Simpan di media terpisah. Untuk pemulihan manual: tutup aplikasi, pindahkan folder brankas lama ke lokasi aman, buat folder brankas kosong, ekstrak cadangan yang tepercaya ke dalamnya, lalu jalankan aplikasi dan masukkan password yang sama. Jangan menimpa brankas yang ada tanpa cadangan.

## Cara kerja
Master password + salt acak 16 byte -> Argon2id (64 MiB, 3 iterasi, 4 jalur) -> kunci 32 byte.
Nama asli dan isi file dikemas -> AES-256-GCM dengan nonce acak 12 byte -> ciphertext dan tag 16 byte. Header teknis (versi, parameter, salt, nonce) adalah AAD. Setiap enkripsi memakai salt dan nonce baru. Kunci dan password tidak ditulis ke disk/log oleh aplikasi. Pemeriksa password adalah pesan tetap yang terenkripsi; bukan password itu sendiri. Tag diverifikasi sebelum data dikembalikan oleh pustaka AESGCM.

## Pengujian
Klik UJI.bat setelah MULAI.bat, atau jalankan `python -m unittest -v test_brankas test_ui_regression test_audio`. Skrip `smoke_ui.py` menjalankan uji UI end-to-end dengan dialog simulasi dan mengambil tangkapan layar aktual ke folder `bukti/`. Waktu benchmark mencakup derivasi kunci Argon2id, bukan I/O; hasil pada laptop lain dapat berbeda.

## Fitur UI/UX & Cyber Audio (v2.0)
- **Premium Secure Workspace:** Dibangun dengan CustomTkinter, Light Mode & Dark Mode (toggle matahari/bulan), logo perisai+gembok orisinal, ambient lighting halus pada layar login, animasi berbasis `after()` dengan opsi **Gerak: Minimal** (Reduce Motion), dan pratinjau ciphertext terstruktur (hex + ASCII).
- **Cyber Audio Experience:** Sound effects futuristik ringan dan non-blocking menggunakan `pygame.mixer` (`ui/audio.py`) dengan kontrol speaker ON/OFF dan volume 0–100% (default 28%) pada header. Preferensi audio/tema/gerak disimpan terpisah tanpa pernah menyimpan password. Jika perangkat audio tidak tersedia, aplikasi tetap berjalan normal tanpa suara.
- **Lisensi Aset Audio:** Seluruh 18 file WAV di `assets/sounds/` merupakan sintesis prosedural orisinal berlisensi **CC0 1.0 Universal** (lihat `assets/sounds/LICENSES.md`). Seluruh aset bekerja 100% offline.

## Batasan dan keamanan
- Prototipe untuk demonstrasi akademik, satu brankas dan satu pengguna, maksimal 20 MiB per dokumen. Semua format berkas didukung sebagai byte; untuk membaca PDF/Word, ekspor lalu buka dengan aplikasi yang sesuai.
- Daftar dokumen diverifikasi ulang saat dibuka atau dimuat ulang; banyak dokumen dapat membuat proses lebih lama. Aplikasi mengunci sesi setelah sekitar 5 menit tanpa input.
- Tidak ada reset atau pemulihan password. File asli dan hasil ekspor tetap plaintext di luar brankas. Jaga salinan, media backup, dan layar saat sesi terbuka.
- AES-GCM tidak mencegah penghapusan atau rollback ke versi lama yang sah. Cadangan berversi dan akses terpisah adalah tanggung jawab pengguna. File size dan waktu modifikasi masih dapat terlihat.
- Python tidak menjamin penghapusan aman password/plaintext dari RAM; tidak melindungi dari malware, pencurian sesi aktif, atau kompromi OS. Belum diaudit untuk rekam medis nyata. Gunakan data fiktif saja.

## Struktur
app.py — tampilan desktop v2.0 (CustomTkinter, Light/Dark mode, alur pengguna)
ui/ — token tema, mesin animasi berbasis `after()`, AudioManager (`ui/audio.py`), komponen UI & dialog
assets/sounds/ — 18 sound effects WAV offline (CC0 1.0) & `LICENSES.md`
brankas.py — format, derivasi kunci, enkripsi/dekripsi, penyimpanan (inti kriptografi)
MULAI.bat — peluncur Windows & deteksi dependensi otomatis
UJI.bat / test_brankas.py — 12 uji otomatis kriptografi
test_ui_regression.py / test_audio.py / smoke_ui.py — uji regresi UI, audio, dan smoke test otomatis
hasil_uji.txt / hasil_uji_ui.txt — bukti pengujian
contoh/ — dokumen fiktif
bukti/ — screenshot aplikasi (v1.0 & v2.0 Light/Dark)

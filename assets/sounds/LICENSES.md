# Lisensi & Atribusi Aset Audio — Brankas Dokumen Digital Kelompok 5

Seluruh file audio dalam direktori `assets/sounds/` merupakan **aset sound effect orisinal yang disintesis secara prosedural** (44.1 kHz, 16-bit PCM mono WAV) khusus untuk proyek *Brankas Dokumen Digital Kelompok 5* agar memiliki karakter audio cybersecurity workstation yang konsisten, ringan, bebas ketergantungan pihak ketiga, dan aman didistribusikan ulang secara publik di GitHub.

- **Kreator / Pembuat:** Tim Pengembang Brankas Dokumen Digital Kelompok 5 (sintesis prosedural lokal)
- **Sumber:** Sintesis DSP orisinal lokal (Python `math` + `wave`, tanpa sampel pihak ketiga, tanpa audio dari YouTube, film, game, atau aplikasi komersial)
- **Lisensi:** **CC0 1.0 Universal (Public Domain Dedication)** — https://creativecommons.org/publicdomain/zero/1.0/
- **Atribusi:** Tidak diwajibkan oleh CC0 1.0; bebas digunakan, dimodifikasi, dan didistribusikan ulang secara offline maupun di repository publik.

## Daftar Aset Audio

| File | Interaksi / Kegunaan | Lisensi | Sumber |
| :--- | :--- | :--- | :--- |
| `startup.wav` | Boot chime singkat saat aplikasi dibuka | CC0 1.0 Universal | Sintesis orisinal lokal |
| `hover.wav` | Electronic tick lembut saat hover tombol (debounced) | CC0 1.0 Universal | Sintesis orisinal lokal |
| `click.wav` | Klik tombol interaksi utama | CC0 1.0 Universal | Sintesis orisinal lokal |
| `transition.wav` | Transisi antar halaman (auth ↔ dashboard) | CC0 1.0 Universal | Sintesis orisinal lokal |
| `focus.wav` | Soft digital tap saat fokus input | CC0 1.0 Universal | Sintesis orisinal lokal |
| `unlock_success.wav` | Autentikasi berhasil (sinkron animasi buka gembok) | CC0 1.0 Universal | Sintesis orisinal lokal |
| `access_denied.wav` | Autentikasi gagal / dekripsi ditolak | CC0 1.0 Universal | Sintesis orisinal lokal |
| `encryption_start.wav` | Proses enkripsi AES-256-GCM dimulai | CC0 1.0 Universal | Sintesis orisinal lokal |
| `encryption_success.wav` | Enkripsi dokumen berhasil tersimpan | CC0 1.0 Universal | Sintesis orisinal lokal |
| `decryption_success.wav` | Dekripsi dan ekspor salinan berhasil | CC0 1.0 Universal | Sintesis orisinal lokal |
| `ciphertext_open.wav` | Membuka pratinjau ciphertext (data scan) | CC0 1.0 Universal | Sintesis orisinal lokal |
| `vault_lock.wav` | Penguncian brankas manual (mechanical seal) | CC0 1.0 Universal | Sintesis orisinal lokal |
| `auto_lock.wav` | Penguncian otomatis setelah 5 menit inaktif | CC0 1.0 Universal | Sintesis orisinal lokal |
| `backup_success.wav` | Cadangan ZIP terenkripsi selesai dibuat | CC0 1.0 Universal | Sintesis orisinal lokal |
| `theme_switch.wav` | Pergantian Light / Dark Mode & Reduce Motion | CC0 1.0 Universal | Sintesis orisinal lokal |
| `notification_success.wav` | Toast / konfirmasi berhasil | CC0 1.0 Universal | Sintesis orisinal lokal |
| `notification_warning.wav` | Toast peringatan / dialog konfirmasi | CC0 1.0 Universal | Sintesis orisinal lokal |
| `notification_error.wav` | Toast kesalahan | CC0 1.0 Universal | Sintesis orisinal lokal |

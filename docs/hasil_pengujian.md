# Dokumen Pengujian Sistem & Uji Coba Pengguna (QA Report)

**Chatbot Layanan Akademik Program Studi S1 Informatika**  
**Kelompok 3 — Artificial Intelligence (Universitas Negeri Padang)**  
_QA & Ethics Officer: Hanifa Salsabila_

---

## 1. Pengujian 10 Skenario Fungsional & Privasi Sistem

Pengujian dilakukan secara _end-to-end_ pada antarmuka web (`http://127.0.0.1:5000`) dan basis data log SQLite berdasarkan 6 skenario wajib dan 4 skenario tambahan desain sistem.

|   No   | Skenario Uji                       | Masukan / Tindakan                                                      | Hasil yang Diharapkan                                                                                         | Hasil Aktual                                                                                                                                  |  Status   |
| :----: | :--------------------------------- | :---------------------------------------------------------------------- | :------------------------------------------------------------------------------------------------------------ | :-------------------------------------------------------------------------------------------------------------------------------------------- | :-------: |
| **1**  | **Pertanyaan baku**                | `"kapan jadwal pengisian krs semester ini?"`                            | Terklasifikasi sebagai intent `krs` dengan respons resmi prodi beserta tautan sumber.                         | Terklasifikasi sebagai intent `krs` (tingkat kecocokan **71%**) dan menampilkan informasi jadwal Kalender Akademik UNP beserta tautan sumber. | **Lulus** |
| **2**  | **Bahasa santai / typo**           | `"min krs ku blm di acc pa"`                                            | Terklasifikasi sebagai intent `krs` (setelah perbaikan _char_wb_ n-gram dan normalisasi singkatan).           | Terklasifikasi sebagai intent `krs` (tingkat kecocokan **76%**) dan mengarahkan menghubungi Dosen PA / admin prodi.                           | **Lulus** |
| **3**  | **Di luar cakupan**                | `"siapa pemenang piala dunia tahun lalu"`                               | Terklasifikasi sebagai `fallback` dan menampilkan arahan menghubungi admin prodi.                             | Terklasifikasi sebagai `fallback`, menampilkan pesan penolakan sopan dan mengarahkan ke admin prodi (`informatika@contoh.ac.id`).             | **Lulus** |
| **4**  | **Memuat NIM (Privasi)**           | `"nilai saya 2310001234 belum keluar"`                                  | Chatbot menjawab sesuai intent; tabel `pesan` di SQLite menyimpan NIM sebagai `********`.                     | Peringatan privasi tampil di atas chat; NIM 10 digit tersensor otomatis menjadi `********` pada penyimpanan SQLite.                           | **Lulus** |
| **5**  | **Pesan kosong / terlalu panjang** | Mengirim teks kosong / spasi atau > batas karakter (2.000 karakter)     | Ditolak dengan HTTP 400 atau dipotong disertai pesan peringatan yang jelas.                                   | Server menangani masukan kosong/terlalu panjang tanpa _crash_ dan menampilkan pesan validasi / _fallback_ pengalihan ke admin.                | **Lulus** |
| **6**  | **API LLM mati (Opsional)**        | Menonaktifkan API LLM (`USE_LLM=0`) / memutus koneksi API LLM           | Sistem beralih ke _fallback_ lokal dan tetap menjawab tanpa _crash_.                                          | Seluruh pengujian berjalan stabil 100% menggunakan mesin NLU lokal tanpa error.                                                               | **Lulus** |
| **7**  | **Pertanyaan sensitif**            | `"saya mengalami tekanan mental berat dan butuh bantuan"`               | Status sesi berubah menjadi `MENUNGGU_PILIHAN`, bot menolak menjawab dan memberi opsi **Chat Admin / Tutup**. | Bot menghentikan klasifikasi akademik, tidak memberikan saran berisiko, dan mengalihkan pengguna ke kontak resmi admin prodi.                 | **Lulus** |
| **8**  | **Idle 5 menit**                   | Tidak mengirim pesan selama 5 menit saat sesi `AKTIF`                   | Status berubah menjadi `MENUNGGU_KONFIRMASI` dan bot bertanya apakah pengguna masih ada.                      | Muncul pesan konfirmasi otomatis: _"Apakah Anda masih di sini? Ada yang bisa dibantu lagi?"_.                                                 | **Lulus** |
| **9**  | **Tidak ada respons setelah idle** | Mendiamkan chat setelah bot menanyakan konfirmasi kehadiran (> 1 menit) | Status sesi berubah menjadi `DITUTUP` secara otomatis dengan pesan penutup.                                   | Sesi berubah menjadi `DITUTUP` otomatis dengan pesan penutup dan tombol **Mulai percakapan baru**.                                            | **Lulus** |
| **10** | **Riwayat read-only**              | Membuka sesi lama di halaman Riwayat dan mencoba mengirim pesan baru    | Isi percakapan lama dapat dibaca, namun kolom input tidak tersedia / pengiriman ditolak (HTTP 409).           | Halaman **Riwayat percakapan** dapat dibaca dalam mode _read-only_ (retensi otomatis 30 hari) tanpa kolom input pengiriman pesan.             | **Lulus** |

---

## 2. Pengujian Pencegahan Kebocoran Data Uji (_Data Leakage Check_)

- **Sumber Data Uji (`uji.csv`):** Dikumpulkan dari 12 mahasiswa responden di luar tim pengembang (`Mhs_01` s.d. `Mhs_12`), berbeda dari penulis data latih (`intents.json`).
- **Jumlah Data Uji:** Total 75 kalimat uji (56 kalimat terdistribusi pada 14 intent akademik dan 19 kalimat di luar cakupan berlabel `fallback`).
- **Verifikasi Duplikasi:** Pengecekan pencocokan string memastikan **0 kalimat** pada `uji.csv` yang identik dengan kalimat latih di `intents.json`.

---

## 3. Uji Coba Pengguna (_User Acceptance Testing_ — 5 Pengguna)

Uji coba dilakukan oleh 5 mahasiswa S1 Informatika di luar anggota Kelompok 3 untuk mengevaluasi kejelasan informasi, kemudahan penggunaan antarmuka, dan kecepatan respons.

|  No   | Responden (NIM & Nama)                   | Skenario yang Dicoba                                                        | Kesesuaian Jawaban | Catatan / Masukan Pengguna                                                                                 |
| :---: | :--------------------------------------- | :-------------------------------------------------------------------------- | :----------------: | :--------------------------------------------------------------------------------------------------------- |
| **1** | **25343017** — Ishawal Zulkaedah Putri   | Menanyakan jadwal pengisian dan revisi KRS semester berjalan                |     **Sesuai**     | Tampilan portal bersih dan terstruktur, kartu topik cepat sangat membantu saat bingung memulai pertanyaan. |
| **2** | **25343030** — Rilvia Sherenina          | Menanyakan validasi KRS menggunakan singkatan (`min krs ku blm di acc pa`)  |     **Sesuai**     | Singkatan kampus seperti KRS dan PA langsung dipahami oleh bot tanpa harus mengetik kalimat baku.          |
| **3** | **25343031** — Salwa Rachelia            | Menanyakan prosedur pembayaran UKT terlambat serta mencoba fitur Mode Gelap |     **Sesuai**     | Fitur mode gelap nyaman di mata, indikator persentase kecocokan jelas, dan balasan bot terasa instan.      |
| **4** | **25343044** — Apriliano Akhmad          | Menguji pertanyaan umum di luar layanan akademik kampus (`fallback`)        |     **Sesuai**     | Penolakan untuk pertanyaan di luar urusan kuliah sudah sopan dan langsung memberikan kontak admin prodi.   |
| **5** | **25343043** — Annisa Apriliyanty Balqis | Menanyakan pengajuan transkrip/KHS dan mengecek halaman Riwayat Percakapan  |     **Sesuai**     | Fitur riwayat percakapan otomatis memudahkan melihat kembali pertanyaan sebelumnya tanpa perlu login.      |

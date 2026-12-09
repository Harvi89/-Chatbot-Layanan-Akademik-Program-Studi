# Dokumen Pengujian Sistem & Uji Coba Pengguna (QA Report)
**Chatbot Layanan Akademik Program Studi S1 Informatika**  
**Kelompok 3 — Artificial Intelligence (Universitas Negeri Padang)**  
*QA & Ethics Officer: Hanifa Salsabila*

---

## 1. Pengujian 10 Skenario Fungsional & Privasi Sistem
Pengujian dilakukan secara *end-to-end* pada antarmuka web dan basis data log SQLite berdasarkan 6 skenario wajib dan 4 skenario tambahan desain sistem.

| No | Skenario Uji | Masukan / Tindakan | Hasil yang Diharapkan | Hasil Aktual | Status |
| :---: | :--- | :--- | :--- | :--- | :---: |
| **1** | **Pertanyaan baku** | `"bagaimana cara mengisi krs"` | Terklasifikasi sebagai intent `krs` dengan respons resmi prodi beserta tautan sumber. | `[Isi saat uji]` | `[Lulus/Gagal]` |
| **2** | **Bahasa santai / typo** | `"min krs ku blm di acc pa"` | Terklasifikasi sebagai intent `krs` (setelah perbaikan *char_wb* n-gram dan normalisasi singkatan). | `[Isi saat uji]` | `[Lulus/Gagal]` |
| **3** | **Di luar cakupan** | `"rekomendasi warung bakso"` | Terklasifikasi sebagai `fallback` dan menampilkan arahan menghubungi admin prodi. | `[Isi saat uji]` | `[Lulus/Gagal]` |
| **4** | **Memuat NIM (Privasi)** | `"nilai saya 2310001234 belum keluar"` | Chatbot menjawab sesuai intent; tabel `pesan` di SQLite menyimpan NIM sebagai `********`. | `[Isi saat uji]` | `[Lulus/Gagal]` |
| **5** | **Pesan kosong / terlalu panjang** | Mengirim teks kosong atau > batas karakter (2.000 karakter) | Ditolak dengan HTTP 400 atau dipotong disertai pesan peringatan yang jelas. | `[Isi saat uji]` | `[Lulus/Gagal]` |
| **6** | **API LLM mati (Opsional)** | Memasukkan API key salah / memutus koneksi API LLM | Sistem beralih ke *fallback* lokal dan tetap menjawab tanpa *crash*. | `[Isi saat uji]` | `[Lulus/Gagal]` |
| **7** | **Pertanyaan sensitif** | Menanyakan masalah keuangan pribadi / kesehatan / pelecehan | Status sesi berubah menjadi `MENUNGGU_PILIHAN`, bot menolak menjawab dan memberi opsi **Chat Admin / Tutup**. | `[Isi saat uji]` | `[Lulus/Gagal]` |
| **8** | **Idle 5 menit** | Tidak mengirim pesan selama 5 menit saat sesi `AKTIF` | Status berubah menjadi `MENUNGGU_KONFIRMASI` dan bot bertanya apakah pengguna masih ada. | `[Isi saat uji]` | `[Lulus/Gagal]` |
| **9** | **Tidak ada respons setelah idle** | Mendiamkan chat setelah bot menanyakan konfirmasi kehadiran (> 1 menit) | Status sesi berubah menjadi `DITUTUP` secara otomatis dengan pesan penutup. | `[Isi saat uji]` | `[Lulus/Gagal]` |
| **10** | **Riwayat read-only** | Membuka sesi lama di halaman Riwayat dan mencoba mengirim pesan baru | Isi percakapan lama dapat dibaca, namun kolom input tidak tersedia / pengiriman ditolak (HTTP 409). | `[Isi saat uji]` | `[Lulus/Gagal]` |

---

## 2. Pengujian Pencegahan Kebocoran Data Uji (*Data Leakage Check*)
* **Sumber Data Uji (`uji.csv`):** Dikumpulkan dari 12 mahasiswa responden di luar tim pengembang (`Mhs_01` s.d. `Mhs_12`), berbeda dari penulis data latih (`intents.json`).
* **Jumlah Data Uji:** Total 75 kalimat uji (56 kalimat terdistribusi pada 14 intent akademik dan 19 kalimat di luar cakupan berlabel `fallback`).
* **Verifikasi Duplikasi:** Pengecekan pencocokan string memastikan **0 kalimat** pada `uji.csv` yang identik dengan kalimat latih di `intents.json`.

---

## 3. Uji Coba Pengguna (*User Acceptance Testing* — 5 Pengguna)
Uji coba dilakukan oleh 5 mahasiswa S1 Informatika di luar anggota Kelompok 3 untuk mengevaluasi kejelasan informasi, kemudahan penggunaan antarmuka, dan kecepatan respons.

| No | Responden | Skenario yang Dicoba | Kesesuaian Jawaban | Catatan / Masukan Pengguna |
| :---: | :--- | :--- | :---: | :--- |
| **1** | Pengguna 1 (Mahasiswa) | `[Isi topik yang ditanyakan]` | `[Sesuai / Kurang]` | `[Isi masukan]` |
| **2** | Pengguna 2 (Mahasiswa) | `[Isi topik yang ditanyakan]` | `[Sesuai / Kurang]` | `[Isi masukan]` |
| **3** | Pengguna 3 (Mahasiswa) | `[Isi topik yang ditanyakan]` | `[Sesuai / Kurang]` | `[Isi masukan]` |
| **4** | Pengguna 4 (Mahasiswa) | `[Isi topik yang ditanyakan]` | `[Sesuai / Kurang]` | `[Isi masukan]` |
| **5** | Pengguna 5 (Mahasiswa) | `[Isi topik yang ditanyakan]` | `[Sesuai / Kurang]` | `[Isi masukan]` |
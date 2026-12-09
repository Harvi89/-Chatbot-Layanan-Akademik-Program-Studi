# Model Card: Chatbot Layanan Akademik Program Studi S1 Informatika
**Universitas Negeri Padang — Kelompok 3 (Mata Kuliah Artificial Intelligence)**  
*Versi Dokumen: 1.0 | Desember 2026*

---

## 1. Detail Model
* **Nama Model:** Sistem Klasifikasi *Intent* Layanan Akademik Prodi S1 Informatika
* **Pengembang:** Kelompok 3 AI — S1 Informatika UNP (Dosen Pengampu: Dr. Yeka Hendriyani, S.Kom., M.Kom)
* **Jenis Model:** Klasifikasi Teks Multi-kelas (*Intent Classification*) dengan Deteksi *Out-of-Scope* (`fallback`)
* **Arsitektur & Pendekatan:** *Hybrid NLP Pipeline* (Normalisasi Singkatan Akademik $\rightarrow$ Ekstraksi Fitur TF-IDF Kata & N-gram Karakter `char_wb` $\rightarrow$ *Classifier* Logistic Regression / Cosine Similarity dengan *Thresholding*)
* **Bahasa:** Bahasa Indonesia (mencakup ragam baku, bahasa santai mahasiswa, singkatan akademik, dan *typo* ringan)

---

## 2. Tujuan Penggunaan (*Intended Use*)
* **Penggunaan Utama:** Menjawab pertanyaan rutin mahasiswa S1 Informatika seputar layanan administrasi akademik (jadwal kuliah, KRS, UKT, cuti akademik, skripsi/sempro, beasiswa, transkrip/KHS, kontak admin, wisuda, magang/PKL, surat aktif kuliah, perwalian, salam, dan terima kasih) secara otomatis 24 jam.
* **Pengguna Sasaran:** Mahasiswa Program Studi S1 Informatika dan Admin Program Studi.
* **Di Luar Cakupan (*Out-of-Scope*):**
  * Pertanyaan umum di luar layanan akademik kampus (otomatis dijawab dengan pesan `fallback` dan diarahkan ke admin).
  * Kasus sensitif atau personal seperti masalah keuangan pribadi, kondisi kesehatan, dan laporan pelecehan (otomatis dirutekan ke admin manusia tanpa dijawab oleh bot).
  * Akses ke data nilai pribadi, pengisian KRS langsung, atau database SIAKAD mahasiswa.

---

## 3. Rincian Dataset
### A. Data Latih (*Knowledge Base* — `intents.json`)
* **Cakupan Kelas:** 14 *intent* layanan akademik + kelas `fallback`.
* **Komposisi:** Minimal 8 variasi kalimat latih per *intent* yang disusun oleh *Data Engineer* dan diverifikasi berdasarkan informasi resmi Program Studi S1 Informatika / Universitas Negeri Padang.

### B. Data Uji (*Evaluation Set* — `uji.csv`)
* **Komposisi:** Minimal 60 kalimat uji berlabel, termasuk minimal 12 kalimat di luar cakupan (`fallback`).
* **Pencegahan Kebocoran Data (*Data Leakage*):**
  * Seluruh kalimat uji dikumpulkan oleh *QA & Ethics Officer* dari minimal 10 mahasiswa lain di luar tim pengembang (berbeda dari penulis data latih).
  * Dilakukan pengecekan otomatis untuk memastikan tidak ada kalimat uji yang identik dengan kalimat pada data latih.
  * Data uji hanya digunakan **satu kali** pada tahap evaluasi akhir dan tidak digunakan untuk menyetel ambang batas (*threshold*).

---

## 4. Hasil Evaluasi Kinerja
Metrik utama evaluasi adalah **Macro F1** pada seluruh *intent* (termasuk `fallback`) serta **Precision kelas `fallback`** untuk meminimalkan risiko chatbot memberikan jawaban yang salah/menyesatkan.

| Pendekatan Model | Macro F1 | Precision (`fallback`) | Recall (`fallback`) | Keterangan |
| :--- | :---: | :---: | :---: | :--- |
| **M0:** Baseline (Selalu `fallback`) | `[Isi skor]` | `[Isi skor]` | `[Isi skor]` | Acuan dasar |
| **M1:** Rule-based (*Substring*) | `[Isi skor]` | `[Isi skor]` | `[Isi skor]` | Pencocokan kata persis |
| **M2:** TF-IDF + Cosine Similarity | `[Isi skor]` | `[Isi skor]` | `[Isi skor]` | Dengan ambang skor |
| **M3:** TF-IDF + Logistic Regression (Setelah Perbaikan) | `[Isi skor]` | `[Isi skor]` | `[Isi skor]` | Dengan *char_wb* & normalisasi |

*(Catatan: Angka evaluasi akhir diisi berdasarkan pengujian pada `uji.csv` setelah proses tuning ambang pada data validasi selesai).*

---

## 5. Pertimbangan Etika, Privasi, dan Keterbatasan
1. **Transparansi Bot:** Antarmuka sistem secara eksplisit memberi tahu pengguna di awal sesi bahwa mereka berbicara dengan chatbot otomatis, bukan staf admin.
2. **Perlindungan Privasi (*Data Masking*):** Sistem tidak menggunakan fitur login dan otomatis menyensor NIM (10 digit angka) serta nomor telepon menjadi `********` sebelum log percakapan disimpan ke SQLite. Masa retensi log dibatasi selama 30 hari.
3. **Keterbatasan Model:**
   * Akurasi dapat menurun apabila pengguna menggunakan bahasa daerah yang tidak umum, singkatan baru yang belum terdaftar di kamus normalisasi, atau menggabungkan beberapa pertanyaan berbeda dalam satu kalimat panjang.
   * Jawaban bersifat informatif sesuai tanggal pembaruan dokumen resmi prodi dan tidak menggantikan keputusan resmi dosen Pembimbing Akademik (PA) maupun pimpinan program studi.
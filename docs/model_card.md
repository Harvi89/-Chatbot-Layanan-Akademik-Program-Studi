# Model Card: Chatbot Layanan Akademik Program Studi S1 Informatika

**Universitas Negeri Padang — Kelompok 3 (Mata Kuliah Artificial Intelligence)**  
_Versi Dokumen: 1.0 | Desember 2026_

---

## 1. Detail Model

- **Nama Model:** Sistem Klasifikasi _Intent_ Layanan Akademik Prodi S1 Informatika
- **Pengembang:** Kelompok 3 AI — S1 Informatika UNP (Dosen Pengampu: Dr. Yeka Hendriyani, S.Kom., M.Kom)
- **Jenis Model:** Klasifikasi Teks Multi-kelas (_Intent Classification_) dengan Deteksi _Out-of-Scope_ (`fallback`)
- **Arsitektur & Pendekatan:** _Hybrid NLP Pipeline_ (Normalisasi Singkatan Akademik $\rightarrow$ Ekstraksi Fitur TF-IDF Kata & N-gram Karakter `char_wb` $\rightarrow$ _Classifier_ Logistic Regression `C=10` dengan _Thresholding_ `0.16`)
- **Bahasa:** Bahasa Indonesia (mencakup ragam baku, bahasa santai mahasiswa, singkatan akademik, dan _typo_ ringan)

---

## 2. Tujuan Penggunaan (_Intended Use_)

- **Penggunaan Utama:** Menjawab pertanyaan rutin mahasiswa S1 Informatika seputar layanan administrasi akademik (jadwal kuliah, KRS, UKT, cuti akademik, skripsi/sempro, beasiswa, transkrip/KHS, kontak admin, wisuda, magang/PKL, surat aktif kuliah, perwalian, salam, dan terima kasih) secara otomatis 24 jam.
- **Pengguna Sasaran:** Mahasiswa Program Studi S1 Informatika dan Admin Program Studi.
- **Di Luar Cakupan (_Out-of-Scope_):**
  - Pertanyaan umum di luar layanan akademik kampus (otomatis dijawab dengan pesan `fallback` dan diarahkan ke admin).
  - Kasus sensitif atau personal seperti masalah keuangan pribadi, kondisi kesehatan, dan laporan pelecehan (otomatis dirutekan ke admin manusia tanpa dijawab oleh bot).
  - Akses ke data nilai pribadi, pengisian KRS langsung, atau database SIAKAD mahasiswa.

---

## 3. Rincian Dataset

### A. Data Latih (_Knowledge Base_ — `intents.json`)

- **Cakupan Kelas:** 14 _intent_ layanan akademik + kelas `fallback`.
- **Komposisi:** Minimal 8 variasi kalimat latih per _intent_ yang disusun oleh _Data Engineer_ dan diverifikasi berdasarkan informasi resmi Program Studi S1 Informatika / Universitas Negeri Padang.

### B. Data Uji (_Evaluation Set_ — `uji.csv`)

- **Komposisi:** 75 kalimat uji berlabel (56 kalimat pada 14 _intent_ akademik dan 19 kalimat di luar cakupan berlabel `fallback`).
- **Pencegahan Kebocoran Data (_Data Leakage_):**
  - Seluruh kalimat uji dikumpulkan oleh _QA & Ethics Officer_ dari 12 mahasiswa responden di luar tim pengembang (`Mhs_01` s.d. `Mhs_12`), berbeda dari penulis data latih.
  - Pengecekan otomatis (`cek_kebocoran_data`) memastikan **0 kalimat** pada `uji.csv` yang identik dengan kalimat latih di `intents.json`.
  - Data uji hanya digunakan **satu kali** pada tahap evaluasi akhir setelah ambang batas (`threshold = 0.16`) dikunci.

---

## 4. Hasil Evaluasi Kinerja

Metrik utama evaluasi adalah **Macro F1** pada seluruh _intent_ (termasuk `fallback`) serta **Precision kelas `fallback`** untuk meminimalkan risiko chatbot memberikan jawaban yang salah/menyesatkan.

| Pendekatan Model                                                |   Macro F1   | Precision (`fallback`) | Recall (`fallback`) | Keterangan                     |
| :-------------------------------------------------------------- | :----------: | :--------------------: | :-----------------: | :----------------------------- |
| **M0:** Baseline (Selalu `fallback`)                            |   `0.0184`   |        `0.1600`        |      `1.0000`       | Acuan dasar                    |
| **M1:** Rule-based (_Substring_)                                |   `0.0633`   |        `0.1644`        |      `1.0000`       | Pencocokan kata persis         |
| **M2:** TF-IDF + Cosine Similarity                              |   `0.6557`   |        `0.0000`        |      `0.0000`       | Dengan ambang skor             |
| **M3:** TF-IDF + Logistic Regression (`C=10`, `threshold=0.16`) | **`0.9316`** |      **`1.0000`**      |    **`0.7500`**     | Dengan _char_wb_ & normalisasi |

_(Catatan: Angka evaluasi akhir diperoleh dari pengujian satu kali pada dataset uji independen `uji.csv` dengan 0 kalimat duplikat)._

---

## 5. Pertimbangan Etika, Privasi, dan Keterbatasan

1. **Transparansi Bot:** Antarmuka sistem secara eksplisit memberi tahu pengguna di awal sesi bahwa mereka berbicara dengan chatbot otomatis, bukan staf admin.
2. **Perlindungan Privasi (_Data Masking_):** Sistem tidak menggunakan fitur login dan otomatis menyensor NIM (10 digit angka) serta nomor telepon menjadi `********` sebelum log percakapan disimpan ke SQLite. Masa retensi log dibatasi selama 30 hari.
3. **Keterbatasan Model:**
   - Akurasi dapat menurun apabila pengguna menggunakan bahasa daerah yang tidak umum, singkatan baru yang belum terdaftar di kamus normalisasi, atau menggabungkan beberapa pertanyaan berbeda dalam satu kalimat panjang.
   - Jawaban bersifat informatif sesuai tanggal pembaruan dokumen resmi prodi dan tidak menggantikan keputusan resmi dosen Pembimbing Akademik (PA) maupun pimpinan program studi.

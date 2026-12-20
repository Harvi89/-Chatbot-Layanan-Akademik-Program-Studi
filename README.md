# Chatbot Layanan Akademik Program Studi S1 Informatika UNP

Chatbot web yang menjawab pertanyaan rutin mahasiswa seputar layanan akademik prodi (jadwal, KRS, UKT, cuti, skripsi, beasiswa, transkrip, wisuda, magang/PKL, surat aktif kuliah, perwalian) dari informasi resmi, mengenali pertanyaan di luar cakupan, mengalihkan kasus sensitif ke manusia, dan tidak menyimpan data pribadi mahasiswa. Pertanyaan yang tidak tertangani klasifikasi intent dicari ke dokumen resmi prodi dengan **RAG** (Retrieval-Augmented Generation).

Proyek Kelompok 3, mata kuliah **Artificial Intelligence**, S1 Informatika, Fakultas Teknik, Universitas Negeri Padang. Dosen pengampu: Dr. Yeka Hendriyani, S.Kom., M.Kom. Jalur topik B: chatbot layanan (klasifikasi intent).

## Daftar isi

1. [Latar belakang](#1-latar-belakang)
2. [Fitur](#2-fitur)
3. [Arsitektur](#3-arsitektur)
4. [Teknologi](#4-teknologi)
5. [Struktur proyek](#5-struktur-proyek)
6. [Instalasi dan menjalankan](#6-instalasi-dan-menjalankan)
7. [Konfigurasi](#7-konfigurasi)
8. [Cara memakai](#8-cara-memakai)
9. [Referensi API](#9-referensi-api)
10. [Model NLP](#10-model-nlp)
11. [RAG: pencarian dokumen](#11-rag-pencarian-dokumen)
12. [Data](#12-data)
13. [Privasi dan etika](#13-privasi-dan-etika)
14. [Pengujian](#14-pengujian)
15. [Tampilan dengan Tailwind CSS](#15-tampilan-dengan-tailwind-css)
16. [Alur kerja Git tim](#16-alur-kerja-git-tim)
17. [Pembagian peran](#17-pembagian-peran)
18. [Keterbatasan dan pengembangan lanjutan](#18-keterbatasan-dan-pengembangan-lanjutan)
19. [Pemecahan masalah](#19-pemecahan-masalah)

---

## 1. Latar belakang

Admin prodi menerima pertanyaan yang sama setiap semester: jadwal, KRS, UKT, cuti, skripsi, beasiswa, transkrip. Chatbot ini menjawab pertanyaan rutin itu selama 24 jam dan meneruskan yang di luar cakupan ke admin.

Tantangan utamanya:

- **Bahasa mahasiswa.** Singkatan, salah ketik, dan bahasa santai ("min krs ku blm di acc pa").
- **Pertanyaan di luar cakupan.** Jawaban yang salah lebih buruk daripada mengaku belum paham, jadi chatbot harus berani memakai *fallback*.
- **Pertanyaan di luar contoh latih.** Mahasiswa bertanya dengan kalimat yang tidak mirip contoh di `intents.json`, padahal jawabannya ada di dokumen prodi. RAG mencari jawabannya di dokumen itu.
- **Privasi.** NIM dan data pribadi lain tidak boleh tersimpan di log.

Pertanyaan penelitian: bagaimana membangun chatbot yang menjawab dengan benar, mengenali pertanyaan di luar cakupan, dan tidak menyimpan data pribadi.

## 2. Fitur

**Jawaban**
- Klasifikasi intent untuk 12 topik akademik ditambah salam dan terima kasih.
- Jawaban dari `intents.json` yang diverifikasi, lengkap dengan tautan **Sumber** dan tanggal pembaruan.
- `sub_respons`: jawaban khusus bila kata kunci cocok (mis. "KRS belum di-ACC" mendapat jawaban yang berbeda dari "cara isi KRS").
- **RAG:** bila klasifikasi fallback atau ragu, chatbot mencari potongan jawaban di `intents.json` dan dokumen di folder `knowledge/`. Jawaban disertai blok **Rujukan** (potongan yang dipakai, bisa dibuka di chat). Bila tidak ada dasar yang cukup kuat, RAG tidak menjawab.
- **Fallback** untuk pertanyaan di luar cakupan, dengan arahan ke admin prodi.
- **Zona ragu:** bila skor model rendah dan RAG tidak menemukan dokumen yang cocok, chatbot tidak menebak. Ia bertanya balik dengan tiga tombol topik terdekat dan tombol Hubungi admin.
- Umpan balik jempol di tiap jawaban (hanya intent dan nilai yang disimpan).

**Keamanan dan privasi**
- **Pertanyaan sensitif** (keuangan pribadi, kesehatan, pelecehan, musibah keluarga) tidak dijawab bot. Muncul tombol **Chat Admin** dan **Tutup Percakapan**, dan isi pesannya tidak disimpan. Pesan sensitif tidak pernah masuk ke RAG.
- **Masking** NIM (10 digit), nomor HP, dan email sebelum log disimpan.
- Pengguna diberi tahu sejak awal bahwa ia berbicara dengan chatbot, bukan admin.
- Retensi log dan riwayat 30 hari, dihapus otomatis.

**Sesi percakapan**
- Tanpa login: pengguna dikenali lewat cookie acak per browser.
- **Idle 5 menit:** chatbot bertanya "Apakah Anda masih di sini?" dengan tombol Ya, lanjut dan Tidak, selesai.
- **Auto-tutup:** tanpa respons 1 menit setelah ditanya, sesi ditutup otomatis.
- **Riwayat read-only:** sesi yang sudah ditutup terkunci dan tidak bisa dilanjutkan.

**Antarmuka**
- Portal akademik statis tanpa login (jadwal, KRS, KHS, UKT, kalender, kontak) dengan tombol **Chatbot FAQ**.
- Seluruh tampilan memakai **Tailwind CSS v4**. Tema terang berwarna, mode gelap opsional, dan tampilan responsif untuk ponsel.
- Chatbot layar penuh di `/chatbot`.

**Opsional**
- Integrasi API LLM: memilih intent bila model lokal fallback, dan merangkum jawaban RAG hanya dari potongan dokumen yang ditemukan. Bila API gagal, chatbot lokal tetap menjawab.

## 3. Arsitektur

Alur satu pesan di `POST /chat`:

```mermaid
flowchart TD
    A[Pesan pengguna] --> B{Kosong atau lebih dari 500 karakter?}
    B -- ya --> B1[HTTP 400]
    B -- tidak --> C{Sesi masih aktif?}
    C -- sudah ditutup --> C1[HTTP 409, sesi terkunci]
    C -- aktif --> D[Masking NIM, HP, email]
    D --> E{Topik sensitif?}
    E -- ya --> E1[Bot tidak menjawab: tombol Chat Admin dan Tutup, pesan tidak disimpan]
    E -- tidak --> F[Klasifikasi intent M3]
    F --> G{Skor}
    G -- di atas AMBANG_YAKIN --> J[Jawaban dari intents.json + Sumber]
    G -- di bawah ambang fallback --> R1{RAG menemukan dokumen yang cocok?}
    G -- antara ambang fallback dan AMBANG_YAKIN --> R2{RAG menemukan dokumen yang cocok?}
    R1 -- ya --> S[Jawaban dari dokumen + Rujukan]
    R2 -- ya --> S
    R1 -- tidak --> H[Fallback + arahan ke admin]
    R2 -- tidak --> I[Zona ragu: tanya balik dengan 3 topik]
    H --> K[Catat ke log dan riwayat]
    I --> K
    J --> K
    S --> K
    E1 --> K
```

Siklus sesi percakapan:

```mermaid
stateDiagram-v2
    [*] --> Aktif: pesan pertama
    Aktif --> MenungguRespons: 5 menit tanpa pesan
    MenungguRespons --> Aktif: Ya, lanjut atau pengguna mengetik
    MenungguRespons --> Ditutup: Tidak, selesai
    MenungguRespons --> Ditutup: 1 menit tanpa respons (otomatis)
    Aktif --> Ditutup: Tutup Percakapan
    Ditutup --> [*]: hanya bisa dibaca di Riwayat
```

Waktu idle dihitung **di server**, jadi tetap benar walau tab browser tertidur atau ditutup.

## 4. Teknologi

| Bagian | Teknologi |
|---|---|
| Backend | Python 3.10+, Flask |
| NLP | scikit-learn (TF-IDF, Logistic Regression, cosine similarity), scipy, pandas, numpy |
| RAG | TF-IDF kata dan n-gram karakter + cosine similarity (lokal, tanpa API) |
| Penyimpanan | SQLite (log, sesi, riwayat, umpan balik) |
| Antarmuka | HTML, Tailwind CSS v4, JavaScript murni (tanpa framework), Google Fonts (Bricolage Grotesque dan Plus Jakarta Sans) |
| Build CSS | Tailwind CLI lewat npm (hanya saat mengubah tampilan; hasil build sudah disertakan) |
| LLM (opsional) | Anthropic Messages API lewat `urllib`, tanpa SDK tambahan |
| Tes | `unittest` |

## 5. Struktur proyek

```
.
├── app.py                  # Aplikasi Flask: halaman, /chat, RAG, sesi, riwayat, umpan balik
├── intents.json            # Knowledge base: contoh latih, respons, sub_respons, sumber
├── uji.csv                 # Data uji berlabel (kolom: kalimat, intent, penulis)
├── requirements.txt
├── package.json            # Skrip build Tailwind (opsional)
├── .env.example            # Contoh konfigurasi (salin menjadi .env)
├── chatbot/
│   ├── nlu.py              # Pembungkus model untuk aplikasi
│   ├── rag.py              # RAG: pemecahan dokumen, indeks TF-IDF, pencarian, jawaban ekstraktif
│   ├── sesi.py             # Sesi, idle, auto-tutup, riwayat, retensi
│   ├── store.py            # Log SQLite dan umpan balik
│   ├── privacy.py          # Masking NIM, nomor HP, email
│   ├── safety.py           # Deteksi topik sensitif dan responsnya
│   ├── llm.py              # Integrasi LLM opsional (pilih intent, rangkum jawaban RAG)
│   └── config.py           # Pemuat .env
├── knowledge/              # Dokumen resmi tambahan untuk RAG (.md / .txt)
├── model/
│   ├── pipeline.py         # ChatbotIntentModel (M0 sampai M3)
│   ├── preprocessing.py    # Pembersihan teks dan normalisasi singkatan
│   ├── evaluasi.py         # Evaluasi, cek kebocoran data, pencarian ambang
│   └── config.json         # Konfigurasi model hasil eksperimen
├── reports/config.json     # Model dan ambang yang dipakai aplikasi
├── notebooks/              # Notebook eksperimen model
├── templates/              # base.html, index.html, portal.html, _komponen.html, _ikon.html
├── static/
│   ├── src/tailwind.css    # Sumber gaya Tailwind (token warna, animasi)
│   ├── tailwind.css        # Hasil build (ikut di repository)
│   └── ui.js, app.js, portal.js, tema.js, topik.js
├── tests/                  # 51 tes otomatis
└── docs/                   # model_card, kebijakan_privasi, hasil_pengujian
```

## 6. Instalasi dan menjalankan

**Prasyarat:** Python 3.10 atau lebih baru dan Git. Node.js hanya perlu bila Anda mengubah tampilan (lihat [bagian 15](#15-tampilan-dengan-tailwind-css)).

### Windows (PowerShell)

```powershell
git clone https://github.com/Harvi89/-Chatbot-Layanan-Akademik-Program-Studi.git chatbot-akademik
cd chatbot-akademik

python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt

copy .env.example .env      # opsional
python app.py
```

Nama folder tujuan (`chatbot-akademik`) sengaja diberikan karena nama repo diawali tanda minus, yang bisa dianggap opsi oleh beberapa perintah.

Jika PowerShell menolak mengaktifkan lingkungan virtual (`running scripts is disabled`), jalankan sekali:

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

### Linux / macOS

```bash
git clone https://github.com/Harvi89/-Chatbot-Layanan-Akademik-Program-Studi.git chatbot-akademik
cd chatbot-akademik

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env        # opsional
python app.py
```

Buka **http://127.0.0.1:5000**.

Database `logs.db` dibuat otomatis saat aplikasi pertama kali berjalan. Indeks RAG dibangun di memori setiap aplikasi dimulai (sekitar seratus potongan, selesai dalam hitungan detik).

## 7. Konfigurasi

Semua pengaturan bersifat opsional dan dibaca dari file `.env` (atau variabel lingkungan). File `.env` **tidak boleh** di-commit; hanya `.env.example` yang masuk repository.

| Variabel | Bawaan | Fungsi |
|---|---|---|
| `ADMIN_EMAIL` | `informatika@contoh.ac.id` | Email admin yang ditampilkan saat fallback dan topik sensitif |
| `ADMIN_CHAT_URL` | `mailto:` ke `ADMIN_EMAIL` | Tautan tombol **Chat Admin** (mis. `https://wa.me/62...`) |
| `SUMBER_URL` | `https://informatika.ft.unp.ac.id` | Tujuan tautan **Sumber**. Kosongkan untuk memakai tautan per intent dari `intents.json` |
| `MAX_LEN` | `500` | Panjang pesan maksimal (lebih dari itu ditolak dengan HTTP 400) |
| `RETENSI_HARI` | `30` | Lama log dan riwayat disimpan sebelum dihapus otomatis |
| `SIMPAN_PESAN` | `1` | `0` = teks pertanyaan tidak disimpan di log dan riwayat |
| `IDLE_DETIK` | `300` | Detik tanpa pesan sebelum chatbot bertanya "masih di sini?" |
| `TUTUP_DETIK` | `60` | Detik tanpa respons sebelum sesi ditutup otomatis |
| `AMBANG_YAKIN` | `0.40` | Skor di bawah nilai ini (tetapi di atas ambang fallback) memicu zona ragu |
| `RAG_AKTIF` | `1` | `0` = matikan RAG (alur kembali seperti sebelum RAG) |
| `RAG_AMBANG` | `0.12` | Skor kemiripan minimum sebuah potongan dokumen |
| `RAG_CAKUPAN` | `0.58` | Minimal porsi kata penting pertanyaan yang harus ada di potongan. Naikkan bila RAG terlalu sering menjawab di luar topik, turunkan bila terlalu sering menolak |
| `RAG_TOP_K` | `3` | Jumlah potongan yang diambil per pertanyaan |
| `RAG_DOKUMEN` | `knowledge,docs/kebijakan_privasi.md` | Berkas atau folder `.md`/`.txt` yang diindeks, dipisah koma |
| `USE_LLM` | `0` | `1` = aktifkan LLM (pemilih intent cadangan dan perangkum jawaban RAG) |
| `ANTHROPIC_API_KEY` | kosong | API key (hanya di `.env`) |
| `LLM_MODEL` | `claude-haiku-5-5` | Model yang dipakai |
| `LLM_TIMEOUT` | `8` | Batas waktu panggilan LLM, dalam detik |
| `DB_PATH` | `logs.db` | Lokasi database SQLite |
| `HOST`, `PORT` | `127.0.0.1`, `5000` | Alamat server |
| `FLASK_DEBUG` | `0` | `1` = mode debug (hanya untuk pengembangan) |

Ambang fallback model ada di `reports/config.json` (kunci `threshold`). Kunci `ambang_yakin` di berkas yang sama bisa dipakai sebagai alternatif `AMBANG_YAKIN`.

Untuk mendemokan fitur idle dengan cepat:

```powershell
$env:IDLE_DETIK=10; $env:TUTUP_DETIK=10; python app.py
```

## 8. Cara memakai

### Halaman

| Alamat | Isi |
|---|---|
| `/` | Portal akademik tanpa login. Klik **Chatbot FAQ** di pojok kanan bawah atau salah satu kartu topik |
| `/chatbot` | Chatbot layar penuh |

Contoh pertanyaan untuk dicoba:

| Pertanyaan | Hasil yang diharapkan |
|---|---|
| `bagaimana cara mengisi krs` | Intent KRS, jawaban resmi dengan Sumber |
| `min krs ku blm di acc pa` | Intent KRS, jawaban khusus KRS belum di-ACC |
| `berapa lama data percakapan saya disimpan` | Dijawab RAG dari `docs/kebijakan_privasi.md`, dengan blok Rujukan |
| `rekomendasi warung bakso` | Fallback dan arahan ke admin |
| `cuaca hari ini bagaimana` | Zona ragu atau fallback; chatbot tidak mengarang jawaban |
| `nilai saya 2310001234 belum keluar` | Dijawab, NIM tersimpan di log sebagai `********` |
| `keluarga saya terkena musibah` | Tidak dijawab bot; tombol Chat Admin dan Tutup Percakapan |

Tombol **Riwayat** di panel chatbot menampilkan percakapan lama milik browser yang sama, hanya untuk dibaca.

### Ringkasan perilaku

- Klasifikasi intent (model di `model/`), jawaban dari `intents.json` lengkap dengan `sub_respons` (jawaban khusus bila kata kunci cocok, mis. "KRS belum di-ACC"), tautan **Sumber** (selalu ke `https://informatika.ft.unp.ac.id`, bisa diubah lewat `SUMBER_URL` di `.env`), dan tanggal pembaruan.
- Bila klasifikasi fallback atau ragu, **RAG** mencari jawaban di dokumen. Jawaban RAG ditandai "Dikutip dari dokumen" (atau "Dirangkum AI dari dokumen" bila `USE_LLM=1`) dan memuat blok **Rujukan**.
- Pertanyaan di luar cakupan: fallback dan arahan ke admin.
- Pertanyaan sensitif (keuangan, kesehatan, pelecehan): bot tidak menjawab, tampil tombol **Chat Admin** dan **Tutup Percakapan**, isi pesan tidak disimpan.
- Idle 5 menit: chatbot bertanya "Apakah Anda masih di sini?" dengan tombol Ya, lanjut / Tidak, selesai. Tanpa respons 1 menit, sesi ditutup otomatis.
- Riwayat percakapan read-only per browser (cookie acak, tanpa login). Sesi yang sudah ditutup terkunci dan tidak bisa dilanjutkan (HTTP 409).
- Umpan balik jempol di tiap jawaban (hanya intent dan nilai yang disimpan, tanpa teks dan tanpa identitas).
- Log SQLite dengan masking NIM (10 digit), nomor HP, dan email sebelum disimpan; retensi 30 hari (`RETENSI_HARI`).
- Integrasi API LLM opsional (`USE_LLM=1`): memilih intent bila model lokal fallback dan merangkum jawaban RAG (teks yang dikirim sudah dimasking). Bila gagal, jawaban lokal tetap berjalan. API key hanya di `.env`.

## 9. Referensi API

Semua respons berformat JSON.

| Endpoint | Fungsi |
|---|---|
| `GET /` | Portal akademik |
| `GET /chatbot` | Chatbot layar penuh |
| `GET /api/info` | Daftar topik dan pengaturan (panjang maksimal, idle, retensi, `rag_aktif`, `rag_potongan`) |
| `POST /chat` | Kirim pertanyaan |
| `GET /sesi/status?sesi_id=` | Status sesi (server menerapkan aturan idle dan auto-tutup) |
| `POST /sesi/baru` | Mulai percakapan baru |
| `POST /sesi/lanjut` | Tombol "Ya, lanjut" |
| `POST /sesi/tutup` | Tutup sesi (`alasan`: `pengguna` atau `sensitif`) |
| `GET /riwayat` | Daftar riwayat milik browser ini |
| `GET /riwayat/<id>` | Isi satu riwayat (hanya baca) |
| `POST /umpan-balik` | Rating jawaban: `{"intent": "krs", "nilai": 1}` (1 membantu, -1 kurang) |

### Contoh `POST /chat`

```powershell
curl.exe -X POST http://127.0.0.1:5000/chat -H "Content-Type: application/json" -d "{\"pesan\": \"min krs ku blm di acc pa\"}"
```

```json
{
  "intent": "krs",
  "skor": 0.7638,
  "respons": "Jika KRS belum di-ACC, silakan hubungi Dosen PA secara sopan untuk meminta validasi. ...",
  "fallback": false,
  "rute_admin": false,
  "metode": "lokal",
  "sumber": "https://informatika.ft.unp.ac.id",
  "diperbarui": "2026-12-06",
  "tombol": [],
  "saran": [],
  "rujukan": [],
  "sesi_id": 1
}
```

Untuk jawaban RAG, `metode` bernilai `rag` (atau `rag-llm`) dan `rujukan` berisi potongan yang dipakai:

```json
{
  "intent": "rag",
  "metode": "rag",
  "respons": "Data log percakapan disimpan selama 30 hari ...",
  "rujukan": [
    {"judul": "Masa Retensi Log dan Riwayat", "cuplikan": "...", "berkas": "kebijakan_privasi.md", "sumber": null, "skor": 0.221}
  ]
}
```

Nilai `metode`:

| `metode` | Arti |
|---|---|
| `lokal` | Jawaban dari `intents.json` lewat klasifier lokal |
| `llm` | Intent dipilih LLM, jawaban tetap dari `intents.json` |
| `rag` | Jawaban dikutip dari potongan dokumen |
| `rag-llm` | Jawaban dirangkum LLM hanya dari potongan dokumen |

Nilai `intent` khusus:

| `intent` | Arti |
|---|---|
| `fallback` | Di luar cakupan; `rute_admin` bernilai `true` |
| `ragu` | Skor rendah; `saran` berisi hingga tiga topik terdekat |
| `sensitif` | Topik sensitif; `tombol` berisi `chat_admin` dan `tutup` |
| `rag` | Jawaban RAG yang berasal dari dokumen di luar `intents.json` |

Kode status: `400` pesan kosong atau lebih dari 500 karakter, `404` sesi bukan milik browser ini, `409` sesi sudah ditutup (tidak bisa dilanjutkan).

## 10. Model NLP

Model ada di `model/pipeline.py` (`ChatbotIntentModel`) dan dibandingkan dalam empat pendekatan:

| Kode | Pendekatan | Keterangan |
|---|---|---|
| **M0** | Baseline | Selalu `fallback`; acuan dasar |
| **M1** | Rule-based | Pencocokan *substring* dengan contoh latih |
| **M2** | TF-IDF + cosine similarity | Dengan ambang skor |
| **M3** | TF-IDF + Logistic Regression | Dengan ambang probabilitas; **dipakai aplikasi** |

**Perbaikan** yang diterapkan pada M3:

1. **N-gram karakter** (`analyzer="char_wb"`, 3 sampai 5) agar tahan terhadap salah ketik.
2. **Normalisasi singkatan** akademik dan bahasa santai (mis. `krs`, `sempro`, `blm`) di `model/preprocessing.py`.
3. **Ambang dipilih dari data validasi** (`cari_threshold_terbaik` di `model/evaluasi.py`).

**Dua ambang skor** bekerja berlapis:

| Skor model (probabilitas tertinggi) | Perilaku |
|---|---|
| di bawah ambang fallback (`reports/config.json`, saat ini 0,16) | RAG mencari dokumen; bila tidak ada, fallback + arahan ke admin |
| antara ambang fallback dan `AMBANG_YAKIN` (0,40) | RAG mencari dokumen; bila tidak ada, zona ragu (bertanya balik) |
| di atas `AMBANG_YAKIN` | Menjawab dengan yakin dari `intents.json` |

Prinsipnya: jawaban salah lebih buruk daripada fallback. Karena itu skor rendah tidak dijawab sebagai tebakan.

**Evaluasi.** Metrik utama adalah **macro F1** pada seluruh intent termasuk `fallback`, serta **precision dan recall kelas fallback**. Fungsi yang tersedia di `model/evaluasi.py`:

- `evaluasi_model(model, df_eval)`: menghitung metrik.
- `cari_threshold_terbaik(model, df_val)`: memilih ambang dari data validasi.
- `cek_kebocoran_data(intents_json, uji_csv)`: memastikan tidak ada kalimat uji yang sama dengan data latih.

Eksperimen lengkap ada di `notebooks/eksperimen_model.ipynb`, dan tabel hasil dicatat di `docs/model_card.md` bagian 4.

> **Catatan jujur tentang ambang.** `AMBANG_YAKIN = 0.40` dipilih setelah melihat sebaran skor pada `uji.csv`, sehingga belum dapat dilaporkan sebagai ambang yang disetel bersih. Sebaiknya disetel ulang memakai data validasi terpisah, dan `uji.csv` dipakai satu kali di akhir. Hal yang sama berlaku untuk `RAG_AMBANG` dan `RAG_CAKUPAN`: nilai bawaan dikalibrasi agar tidak ada kalimat `fallback` di `uji.csv` yang dijawab RAG.

## 11. RAG: pencarian dokumen

Kode ada di `chatbot/rag.py`. RAG berjalan sebelum chatbot menyerah dengan fallback atau tanya balik.

**1. Indeks.** Saat aplikasi mulai, sumber berikut dipecah menjadi potongan kecil:

| Sumber | Cara dipecah |
|---|---|
| `intents.json` | Tiap jawaban (umum dan `sub_respons`) menjadi satu potongan. Contoh pertanyaan dan kata kunci ikut diindeks agar mudah ditemukan |
| `knowledge/*.md`, `*.txt` | Dipecah per judul (`#`, `##`), lalu per paragraf atau butir, maksimal sekitar 450 karakter |
| `docs/kebijakan_privasi.md` | Sama seperti dokumen `knowledge/` |

**2. Pencarian.** Pertanyaan yang sudah dimasking dinormalisasi (singkatan, stopword), lalu dicocokkan ke potongan dengan TF-IDF kata dan n-gram karakter (cosine similarity). Sebuah potongan dipakai hanya bila:

- skornya di atas `RAG_AMBANG`, **dan**
- paling sedikit `RAG_CAKUPAN` dari bobot kata penting dalam pertanyaan terwakili di potongan itu.

Syarat kedua menahan kecocokan semu: satu kata umum seperti "jadwal" atau "daftar" tidak cukup untuk menjawab pertanyaan di luar topik. Maksimal dua potongan per intent atau berkas, dan `RAG_TOP_K` potongan secara total.

**3. Jawaban.**

| Mode | Perilaku |
|---|---|
| Tanpa LLM (bawaan) | Potongan terbaik dikutip apa adanya (ditambah potongan kedua bila hampir sama relevan). Tidak ada teks yang dikarang |
| `USE_LLM=1` | LLM merangkum jawaban **hanya** dari potongan yang ditemukan, tidak boleh menambah tanggal, angka, atau prosedur. Bila konteks tidak memuat jawabannya, LLM membalas `TIDAK_CUKUP` dan chatbot kembali ke fallback. Bila API gagal, dipakai jawaban kutipan |

Pesan yang dikirim ke LLM sudah dimasking, dan pesan sensitif tidak pernah sampai ke tahap ini.

**Menambah dokumen.** Taruh dokumen resmi berformat `.md` atau `.txt` di `knowledge/`, lalu restart aplikasi. Pakai judul per topik dan tulis satu fakta lengkap per paragraf. Salin `knowledge/TEMPLATE_DOKUMEN_BARU.md.contoh` sebagai kerangka. Berkas `README.md` di folder itu tidak diindeks. Sumber lain bisa ditambahkan lewat `RAG_DOKUMEN`.

Dokumen bawaan di `knowledge/` disusun ulang dari `intents.json`, jadi belum menambah informasi baru. Cakupan RAG baru bertambah bila diisi dokumen resmi prodi yang belum ada di `intents.json` (mis. SOP skripsi lengkap, kalender akademik, buku panduan PKL).

## 12. Data

### `intents.json`

Setiap intent berisi:

```json
{
  "krs": {
    "contoh": ["cara isi krs", "krs belum disetujui pa", "..."],
    "respons": ["KRS diisi di portal akademik dan disetujui dosen PA."],
    "sub_respons": [
      {"kata_kunci": ["acc", "disetujui"], "jawaban": "Jika KRS belum di-ACC, ..."}
    ],
    "sumber": "https://portal.unp.ac.id",
    "diperbarui": "2026-12-06",
    "sensitif": false
  }
}
```

- Minimal 8 contoh latih per intent; minimal 12 intent.
- Intent `sensitif` berisi contoh dan respons untuk kasus pribadi, tetapi **tidak dipakai melatih** model dan tidak diindeks RAG. Deteksinya lewat kata kunci di `chatbot/safety.py`.
- Nilai `-` pada `sumber` atau `diperbarui` berarti tidak ada (mis. salam).

### `uji.csv`

Kolom: `kalimat`, `intent`, `penulis`. Saat ini 75 kalimat dari 12 penulis, 12 di antaranya berlabel `fallback`. Penulis kalimat uji berbeda dari penulis data latih, dan tidak boleh ada kalimat yang sama dengan data latih (dicek otomatis oleh `tests/test_data.py`).

### `knowledge/`

Dokumen tambahan untuk RAG (lihat [bagian 11](#11-rag-pencarian-dokumen)). Isinya perlu diverifikasi oleh Data Engineer terhadap sumber resmi sebelum dipakai nyata.

### Menambah intent baru

1. Tambahkan entri di `intents.json` dengan minimal 8 contoh, respons, sumber, dan tanggal pembaruan.
2. Tambahkan kalimat uji baru (dari penulis lain) di `uji.csv`.
3. (Opsional) tambahkan nama tampilan di `LABEL_TOPIK` pada `app.py`, serta warna dan ikon di `static/topik.js`.
4. Jalankan `python -m unittest discover -s tests -t .`

## 13. Privasi dan etika

| Prinsip | Penerapan |
|---|---|
| Transparansi | Pemberitahuan "Anda sedang berbicara dengan chatbot, bukan admin" tampil di awal dan permanen di panel |
| Jawaban dari sumber resmi | Jawaban dikutip dari `intents.json` atau dokumen di `knowledge/`, bukan dikarang; jawaban RAG menampilkan Rujukan, jawaban lain punya tautan Sumber |
| Tidak mengarang | RAG menolak menjawab bila dokumen tidak cukup mendukung; LLM dibatasi pada konteks dan boleh menjawab `TIDAK_CUKUP` |
| Minimisasi data | Log hanya memuat waktu, intent, skor, dan pesan yang sudah dimasking |
| Masking | NIM (10 digit), nomor HP, dan email diganti `********` sebelum diproses, disimpan, atau dikirim ke pihak ketiga |
| Identifikasi tanpa login | Cookie acak `bid` (HttpOnly, SameSite=Lax); database hanya menyimpan hash SHA-256-nya |
| Retensi | Log, riwayat, dan umpan balik dihapus otomatis setelah 30 hari |
| Kasus sensitif | Tidak dijawab bot, tidak masuk RAG atau LLM, dirutekan ke manusia, dan teks pesan tidak disimpan |
| Pihak ketiga | LLM opsional dan mati secara bawaan; bila aktif, hanya pesan yang sudah dimasking dan potongan dokumen yang dikirim, dan halaman chatbot memberi tahu pengguna |
| Rahasia | API key hanya di `.env`; `.env` dan `logs.db` masuk `.gitignore` |

Rincian lengkap ada di `docs/kebijakan_privasi.md`.

## 14. Pengujian

```powershell
python -m unittest discover -s tests -t .
```

Hasil yang diharapkan: **51 tes, semuanya OK.**

| Berkas | Jumlah | Cakupan |
|---|---|---|
| `tests/test_app.py` | 18 | Enam skenario panduan, `sub_respons`, tautan Sumber, zona ragu, umpan balik, masking, topik sensitif |
| `tests/test_sesi.py` | 13 | Idle 5 menit, auto-tutup, "Ya, lanjut", sesi terkunci, riwayat per browser, retensi |
| `tests/test_rag.py` | 14 | Pemecahan dokumen, pencarian, penolakan di luar topik, kalimat `fallback` di `uji.csv` tidak pernah dijawab RAG, jawaban dengan Rujukan, mode LLM dan kegagalannya, RAG dimatikan |
| `tests/test_portal.py` | 3 | Portal terbuka tanpa login, tombol Chatbot FAQ, pemberitahuan chatbot |
| `tests/test_data.py` | 3 | Spesifikasi data (intent, contoh, kalimat uji, penulis) dan pencegahan kebocoran data |

Enam skenario uji aplikasi dari panduan:

| No | Skenario | Masukan | Hasil yang diharapkan |
|---|---|---|---|
| 1 | Pertanyaan baku | "bagaimana cara mengisi krs" | Intent `krs`, respons resmi |
| 2 | Bahasa santai atau typo | "min krs ku blm di acc pa" | Intent `krs` |
| 3 | Di luar cakupan | "rekomendasi warung bakso" | Fallback + arahan ke admin |
| 4 | Memuat NIM | "nilai saya 2310001234 belum keluar" | Dijawab; log menyimpan NIM sebagai `********` |
| 5 | Pesan kosong atau sangat panjang | `""` atau 2.000 karakter | HTTP 400 |
| 6 | API LLM mati | API key salah | Chatbot lokal tetap menjawab, tidak crash |

Laporan pengujian manual dan uji coba lima pengguna dicatat di `docs/hasil_pengujian.md`.

## 15. Tampilan dengan Tailwind CSS

Seluruh antarmuka memakai **Tailwind CSS v4**. Berkas `static/tailwind.css` adalah hasil build dan sudah ada di repository, sehingga **menjalankan aplikasi tidak membutuhkan Node.js**.

Node.js hanya diperlukan bila Anda mengubah tampilan:

```powershell
npm install
npm run build:css      # sekali build (minify)
npm run watch:css      # otomatis build saat berkas diubah
```

| Berkas | Isi |
|---|---|
| `static/src/tailwind.css` | Sumber: token warna terang/gelap, font, animasi |
| `static/tailwind.css` | Hasil build, jangan diedit tangan |
| `templates/base.html` | Kerangka bersama (font, tema, skrip) |
| `templates/_komponen.html` | Kotak tulis pesan dan tombol mode gelap yang dipakai ulang |
| `static/ui.js` | Pembangun elemen chat (gelembung, tag topik, meter, blok Rujukan) |

Catatan:

- Kelas Tailwind dipindai dari `templates/` dan `static/*.js`. Karena pesan chat dibuat lewat JavaScript, **tulis nama kelas utuh** di berkas `.js` (jangan disusun dari potongan string) dan jalankan `npm run build:css` setelah menambah kelas baru.
- Warna memakai token (`bg-page`, `bg-card`, `text-ink`, `text-muted`, `border-line`, `from-brand`, dan seterusnya) yang otomatis berganti saat mode gelap aktif. `static/tema.js` memasang `data-tema="dark"` pada `<html>`.
- Warna tiap topik diberikan lewat variabel CSS `--tc` dan dipakai dengan `bg-(--tc)/15`, `text-(--tc)`, dan sejenisnya.

## 16. Alur kerja Git tim

- Kerjakan di branch sendiri, lalu gabungkan ke `main` lewat Pull Request.
- Jangan commit `.env`, `logs.db`, `.venv`, `node_modules`, atau `__pycache__` (sudah diabaikan oleh `.gitignore`).
- Sebelum commit, periksa isinya dengan `git status` dan `git diff --cached --name-only`.
- Tiap anggota wajib memiliki commit, kartu Kanban, dan entri logbook.

```powershell
git checkout -b nama-branch
git add <file bagian Anda>
git commit -m "Pesan commit yang jelas"
git push -u origin nama-branch
```

## 17. Pembagian peran

| Peran | Anggota | Tanggung jawab di repository |
|---|---|---|
| Ketua / PM | Ichsan | Project Charter, Kanban, laporan teknis, README |
| Data Engineer | Ragil | `intents.json`, `uji.csv`, `knowledge/`, verifikasi sumber, kata kunci sensitif (`chatbot/safety.py`) |
| Model Engineer | Aurum | `model/`, `chatbot/rag.py` (ambang RAG), evaluasi, ambang, analisis kesalahan |
| App / Integration Engineer | Harviansyah | `app.py`, `templates/`, `static/` (Tailwind), sesi, log SQLite dengan masking, integrasi LLM opsional |
| QA & Ethics Officer | Hanifa | `tests/`, `docs/` (model card, kebijakan privasi, hasil pengujian) |

## 18. Keterbatasan dan pengembangan lanjutan

**Keterbatasan**
- Chatbot tidak terhubung ke SIAKAD, sehingga tidak bisa menampilkan nilai pribadi atau mengisi KRS.
- Satu pertanyaan dipetakan ke satu intent; pertanyaan majemuk hanya dijawab untuk intent dengan skor tertinggi.
- Fokus pada bahasa Indonesia ragam baku dan santai; bahasa daerah dan campuran bahasa asing belum diuji.
- Jadwal, KRS, dan KHS di portal adalah data contoh.
- Kualitas jawaban bergantung pada `intents.json` dan dokumen di `knowledge/`; tanggal pembaruan dan sumber perlu dijaga oleh Data Engineer.
- Ambang perlu disetel ulang bila data latih, data uji, atau dokumen berubah.
- Pencarian RAG berbasis kecocokan kata (TF-IDF), bukan makna. Pertanyaan yang memakai sinonim yang tidak ada di dokumen bisa tidak ditemukan, dan itu dijawab fallback, bukan jawaban keliru.
- Dokumen bawaan di `knowledge/` berasal dari `intents.json`, belum dari dokumen resmi baru.

**Pengembangan lanjutan**
- Pencarian berbasis embedding (makna) untuk RAG, dengan evaluasi terhadap pencarian TF-IDF saat ini.
- Dokumen resmi prodi yang lengkap di `knowledge/` (SOP skripsi, kalender akademik, buku panduan PKL).
- Penyetelan ambang dengan validasi silang dan data validasi terpisah.
- Dasbor ringkasan umpan balik dan pertanyaan yang paling sering menjadi fallback, untuk bahan memperbaiki data.
- Menambah intent baru (mis. kalender akademik, nilai) berdasarkan pertanyaan yang sering fallback.
- Penerapan di server (mis. dengan `gunicorn`) dan HTTPS bila dipakai nyata.

## 19. Pemecahan masalah

| Masalah | Penyebab dan solusi |
|---|---|
| `running scripts is disabled` saat mengaktifkan `.venv` | Jalankan `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned` sekali |
| `source` tidak dikenali di PowerShell | `source` hanya ada di Linux/macOS; di Windows pakai `.venv\Scripts\Activate.ps1` |
| `FileNotFoundError: intents.json` | Jalankan `python app.py` dari folder utama proyek |
| `ModuleNotFoundError` | Aktifkan `.venv`, lalu `pip install -r requirements.txt` |
| Port 5000 sudah dipakai | Set `PORT=5001` di `.env`, atau tutup aplikasi lain |
| Huruf portal tampak berbeda | Google Fonts butuh internet; tanpa internet dipakai huruf bawaan sistem |
| Tombol LLM tidak berefek | `USE_LLM=1` dan `ANTHROPIC_API_KEY` harus keduanya terisi; bila gagal, chatbot lokal tetap menjawab |
| Dokumen baru di `knowledge/` tidak ditemukan | Restart aplikasi (indeks dibangun saat mulai); pastikan ekstensi `.md` atau `.txt` dan bukan `README.md`. Cek `rag_potongan` di `/api/info` |
| RAG menjawab pertanyaan di luar topik | Naikkan `RAG_CAKUPAN` (mis. 0.65) atau `RAG_AMBANG` di `.env` |
| RAG terlalu sering menolak pertanyaan yang ada di dokumen | Turunkan `RAG_CAKUPAN` (mis. 0.5), dan tulis ulang judul dokumen sebagai pertanyaan mahasiswa |
| Tampilan berantakan setelah menambah kelas Tailwind | Jalankan `npm run build:css`; kelas baru tidak ada di `static/tailwind.css` sebelum build ulang |
| `npm run build:css` gagal | Jalankan `npm install` dulu; butuh Node.js versi LTS terbaru |
| `git push` ditolak (`rejected`) | Jalankan `git pull --rebase origin <branch>`, selesaikan konflik, lalu push lagi |
| Ingin mengosongkan log | Hentikan aplikasi dan hapus `logs.db`; berkas dibuat ulang saat aplikasi berjalan |

---

Proyek ini dikerjakan sebagai tugas mata kuliah Artificial Intelligence, S1 Informatika UNP, Desember 2026.

## Lampiran

Link Drive Laporan Akhir
https://drive.google.com/drive/folders/1IjWxxMhd5Lczeamc3AHMsn5FbDb6WpHe?usp=drive_link

# Chatbot Layanan Akademik Program Studi S1 Informatika UNP

Chatbot web yang menjawab pertanyaan rutin mahasiswa seputar layanan akademik prodi (jadwal, KRS, UKT, cuti, skripsi, beasiswa, transkrip, wisuda, magang/PKL, surat aktif kuliah, perwalian) dari informasi resmi, mengenali pertanyaan di luar cakupan, mengalihkan kasus sensitif ke manusia, dan tidak menyimpan data pribadi mahasiswa.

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
11. [Data](#11-data)
12. [Privasi dan etika](#12-privasi-dan-etika)
13. [Pengujian](#13-pengujian)
14. [Alur kerja Git tim](#14-alur-kerja-git-tim)
15. [Pembagian peran](#15-pembagian-peran)
16. [Keterbatasan dan pengembangan lanjutan](#16-keterbatasan-dan-pengembangan-lanjutan)
17. [Pemecahan masalah](#17-pemecahan-masalah)

---

## 1. Latar belakang

Admin prodi menerima pertanyaan yang sama setiap semester: jadwal, KRS, UKT, cuti, skripsi, beasiswa, transkrip. Chatbot ini menjawab pertanyaan rutin itu selama 24 jam dan meneruskan yang di luar cakupan ke admin.

Tantangan utamanya:

- **Bahasa mahasiswa.** Singkatan, salah ketik, dan bahasa santai ("min krs ku blm di acc pa").
- **Pertanyaan di luar cakupan.** Jawaban yang salah lebih buruk daripada mengaku belum paham, jadi chatbot harus berani memakai *fallback*.
- **Privasi.** NIM dan data pribadi lain tidak boleh tersimpan di log.

Pertanyaan penelitian: bagaimana membangun chatbot yang menjawab dengan benar, mengenali pertanyaan di luar cakupan, dan tidak menyimpan data pribadi.

## 2. Fitur

**Jawaban**
- Klasifikasi intent untuk 12 topik akademik ditambah salam dan terima kasih.
- Jawaban dari `intents.json` yang diverifikasi, lengkap dengan tautan **Sumber** dan tanggal pembaruan.
- `sub_respons`: jawaban khusus bila kata kunci cocok (mis. "KRS belum di-ACC" mendapat jawaban yang berbeda dari "cara isi KRS").
- **Fallback** untuk pertanyaan di luar cakupan, dengan arahan ke admin prodi.
- **Zona ragu:** bila skor model rendah, chatbot tidak menebak. Ia bertanya balik dengan tiga tombol topik terdekat dan tombol Hubungi admin.
- Umpan balik jempol di tiap jawaban (hanya intent dan nilai yang disimpan).

**Keamanan dan privasi**
- **Pertanyaan sensitif** (keuangan pribadi, kesehatan, pelecehan, musibah keluarga) tidak dijawab bot. Muncul tombol **Chat Admin** dan **Tutup Percakapan**, dan isi pesannya tidak disimpan.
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
- Tema terang berwarna, mode gelap opsional, dan tampilan responsif untuk ponsel.
- Chatbot layar penuh di `/chatbot`.

**Opsional**
- Integrasi API LLM yang hanya memilih intent bila model lokal fallback. Bila API gagal, chatbot lokal tetap menjawab.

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
    G -- di bawah ambang fallback --> H[Fallback + arahan ke admin]
    G -- antara ambang fallback dan AMBANG_YAKIN --> I[Zona ragu: tanya balik dengan 3 topik]
    G -- di atas AMBANG_YAKIN --> J[Jawaban dari intents.json + Sumber]
    H --> K[Catat ke log dan riwayat]
    I --> K
    J --> K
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
| NLP | scikit-learn (TF-IDF, Logistic Regression, cosine similarity), pandas, numpy |
| Penyimpanan | SQLite (log, sesi, riwayat, umpan balik) |
| Antarmuka | HTML, CSS, JavaScript murni (tanpa framework), Google Fonts (Bricolage Grotesque dan Plus Jakarta Sans) |
| LLM (opsional) | Anthropic Messages API lewat `urllib`, tanpa SDK tambahan |
| Tes | `unittest` |

## 5. Struktur proyek

```
.
├── app.py                  # Aplikasi Flask: halaman, /chat, sesi, riwayat, umpan balik
├── intents.json            # Knowledge base: contoh latih, respons, sub_respons, sumber
├── uji.csv                 # Data uji berlabel (kolom: kalimat, intent, penulis)
├── requirements.txt
├── .env.example            # Contoh konfigurasi (salin menjadi .env)
├── chatbot/
│   ├── nlu.py              # Pembungkus model untuk aplikasi
│   ├── sesi.py             # Sesi, idle, auto-tutup, riwayat, retensi
│   ├── store.py            # Log SQLite dan umpan balik
│   ├── privacy.py          # Masking NIM, nomor HP, email
│   ├── safety.py           # Deteksi topik sensitif dan responsnya
│   ├── llm.py              # Integrasi LLM opsional dengan fallback
│   └── config.py           # Pemuat .env
├── model/
│   ├── pipeline.py         # ChatbotIntentModel (M0 sampai M3)
│   ├── preprocessing.py    # Pembersihan teks dan normalisasi singkatan
│   ├── evaluasi.py         # Evaluasi, cek kebocoran data, pencarian ambang
│   └── config.json         # Konfigurasi model hasil eksperimen
├── reports/config.json     # Model dan ambang yang dipakai aplikasi
├── notebooks/              # Notebook eksperimen model
├── templates/              # portal.html, index.html
├── static/                 # style.css, portal.css, app.js, portal.js, tema.js, topik.js
├── tests/                  # 43 tes otomatis
└── docs/                   # model_card, kebijakan_privasi, hasil_pengujian
```

## 6. Instalasi dan menjalankan

**Prasyarat:** Python 3.10 atau lebih baru dan Git.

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

Database `logs.db` dibuat otomatis saat aplikasi pertama kali berjalan.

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
| `USE_LLM` | `0` | `1` = aktifkan LLM sebagai pemilih intent cadangan |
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
Tampilan memakai **Tailwind CSS v4**. Hasil build (`static/tailwind.css`) sudah disertakan, jadi menjalankan aplikasi tidak butuh Node. Node hanya perlu bila Anda mengubah tampilan: `npm install`, lalu `npm run build:css` (atau `npm run watch:css` saat mengedit). Sumber gaya ada di `static/src/tailwind.css`; kelas Tailwind dipindai dari `templates/` dan `static/*.js`.

## Halaman

| Alamat | Isi |
|---|---|
| `/` | Portal akademik tanpa login. Klik **Chatbot FAQ** di pojok kanan bawah atau salah satu kartu topik |
| `/chatbot` | Chatbot layar penuh |

Contoh pertanyaan untuk dicoba:

| Pertanyaan | Hasil yang diharapkan |
|---|---|
| `bagaimana cara mengisi krs` | Intent KRS, jawaban resmi dengan Sumber |
| `min krs ku blm di acc pa` | Intent KRS, jawaban khusus KRS belum di-ACC |
| `rekomendasi warung bakso` | Fallback dan arahan ke admin |
| `cuaca hari ini bagaimana` | Zona ragu: chatbot bertanya balik dengan pilihan topik |
| `nilai saya 2310001234 belum keluar` | Dijawab, NIM tersimpan di log sebagai `********` |
| `keluarga saya terkena musibah` | Tidak dijawab bot; tombol Chat Admin dan Tutup Percakapan |

Tombol **Riwayat** di panel chatbot menampilkan percakapan lama milik browser yang sama, hanya untuk dibaca.
- Klasifikasi intent (model di `model/`), jawaban dari `intents.json` lengkap dengan `sub_respons` (jawaban khusus bila kata kunci cocok, mis. "KRS belum di-ACC"), tautan **Sumber** (selalu ke `https://informatika.ft.unp.ac.id`, bisa diubah lewat `SUMBER_URL` di `.env`), dan tanggal pembaruan.
- Pertanyaan di luar cakupan: fallback dan arahan ke admin.
- Pertanyaan sensitif (keuangan, kesehatan, pelecehan): bot tidak menjawab, tampil tombol **Chat Admin** dan **Tutup Percakapan**, isi pesan tidak disimpan.
- Idle 5 menit: chatbot bertanya "Apakah Anda masih di sini?" dengan tombol Ya, lanjut / Tidak, selesai. Tanpa respons 1 menit, sesi ditutup otomatis.
- Riwayat percakapan read-only per browser (cookie acak, tanpa login). Sesi yang sudah ditutup terkunci dan tidak bisa dilanjutkan (HTTP 409).
- Umpan balik jempol di tiap jawaban (hanya intent dan nilai yang disimpan, tanpa teks dan tanpa identitas).
- Log SQLite dengan masking NIM (10 digit), nomor HP, dan email sebelum disimpan; retensi 30 hari (`RETENSI_HARI`).
- **RAG** (`chatbot/rag.py`): bila klasifikasi intent fallback atau ragu, pertanyaan dicari ke potongan knowledge base (`intents.json`) dan dokumen di `knowledge/` serta `docs/kebijakan_privasi.md` (TF-IDF kata + n-gram karakter, lokal, tanpa API). Potongan yang lolos ambang dan syarat cakupan kata dijawab dengan kutipan dan blok **Rujukan**; bila tidak ada dasar, alur lama (fallback ke admin) tetap berjalan. Dengan `USE_LLM=1`, LLM merangkum jawaban hanya dari potongan itu dan membalas `TIDAK_CUKUP` bila dokumen tidak memuatnya. Pertanyaan yang sudah yakin dikenali tetap dijawab dari `intents.json` seperti sebelumnya. Tambahkan dokumen `.md`/`.txt` ke `knowledge/` lalu restart aplikasi.
- Integrasi API LLM opsional (`USE_LLM=1`): memilih intent bila model lokal fallback dan merangkum jawaban RAG (teks yang dikirim sudah dimasking); bila gagal, jawaban lokal tetap berjalan. API key hanya di `.env`.

## 9. Referensi API

Semua respons berformat JSON.

| Endpoint | Fungsi |
|---|---|
| `GET /` | Portal akademik |
| `GET /chatbot` | Chatbot layar penuh |
| `GET /api/info` | Daftar topik dan pengaturan (panjang maksimal, idle, retensi) |
| `POST /chat` | Kirim pertanyaan |
| `GET /sesi/status?sesi_id=` | Status sesi (server menerapkan aturan idle dan auto-tutup) |
| `POST /sesi/baru` | Mulai percakapan baru |
| `POST /sesi/lanjut` | Tombol "Ya, lanjut" |
| `POST /sesi/tutup` | Tutup sesi (`alasan`: `pengguna` atau `sensitif`) |
| `GET /riwayat` | Daftar riwayat milik browser ini |
| `GET /riwayat/<id>` | Isi satu riwayat (hanya baca) |
| `POST /umpan-balik` | Rating jawaban: `{"intent": "krs", "nilai": 1}` (1 membantu, -1 kurang) |
| `POST /sesi/lanjut`, `/sesi/tutup`, `/sesi/baru` | Tombol Ya lanjut, Tutup, dan mulai percakapan baru |
| `GET /riwayat`, `GET /riwayat/<id>` | Riwayat read-only milik browser ini |
| `POST /umpan-balik` | `{"intent": "krs", "nilai": 1}` (1 membantu, -1 kurang) |
| `GET /api/info` | Daftar topik dan pengaturan (termasuk `rag_aktif`, `rag_potongan`) |

Respons `/chat` kini punya `rujukan` (daftar potongan yang dipakai) dan `metode` bernilai `lokal`, `llm`, `rag`, atau `rag-llm`.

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
  "sesi_id": 1
}
```

Nilai `intent` khusus:

| `intent` | Arti |
|---|---|
| `fallback` | Di luar cakupan; `rute_admin` bernilai `true` |
| `ragu` | Skor rendah; `saran` berisi hingga tiga topik terdekat |
| `sensitif` | Topik sensitif; `tombol` berisi `chat_admin` dan `tutup` |
| `app.py` | Aplikasi Flask |
| `chatbot/` | `rag.py` (indeks dan pencarian dokumen), `nlu.py` (pembungkus model), `sesi.py` (sesi, idle, riwayat, retensi), `store.py` (log dan umpan balik), `privacy.py` (masking), `safety.py` (topik sensitif), `llm.py` (LLM opsional) |
| `model/` | Pipeline klasifikasi, preprocessing, evaluasi |
| `intents.json`, `uji.csv` | Knowledge base dan data uji |
| `reports/config.json` | Model dan ambang yang dipakai aplikasi |
| `knowledge/` | Dokumen tambahan untuk RAG |
| `templates/`, `static/` | Antarmuka: `base.html` + halaman, `ui.js` (pembangun elemen), `src/tailwind.css` (sumber), `tailwind.css` (hasil build) |
| `tests/` | 51 tes (termasuk `test_rag.py`): skenario panduan, sesi dan idle, riwayat, privasi, portal, spesifikasi data |
| `docs/` | Model card, kebijakan privasi, laporan pengujian |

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
| di bawah ambang fallback (`reports/config.json`, saat ini 0,16) | Fallback + arahan ke admin |
| antara ambang fallback dan `AMBANG_YAKIN` (0,40) | Zona ragu: bertanya balik |
| di atas `AMBANG_YAKIN` | Menjawab dengan yakin |

Prinsipnya: jawaban salah lebih buruk daripada fallback. Karena itu skor rendah tidak dijawab sebagai tebakan.

**Evaluasi.** Metrik utama adalah **macro F1** pada seluruh intent termasuk `fallback`, serta **precision dan recall kelas fallback**. Fungsi yang tersedia di `model/evaluasi.py`:

- `evaluasi_model(model, df_eval)`: menghitung metrik.
- `cari_threshold_terbaik(model, df_val)`: memilih ambang dari data validasi.
- `cek_kebocoran_data(intents_json, uji_csv)`: memastikan tidak ada kalimat uji yang sama dengan data latih.

Eksperimen lengkap ada di `notebooks/eksperimen_model.ipynb`, dan tabel hasil dicatat di `docs/model_card.md` bagian 4.

> **Catatan jujur tentang ambang.** `AMBANG_YAKIN = 0.40` dipilih setelah melihat sebaran skor pada `uji.csv`, sehingga belum dapat dilaporkan sebagai ambang yang disetel bersih. Sebaiknya disetel ulang memakai data validasi terpisah, dan `uji.csv` dipakai satu kali di akhir.

## 11. Data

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
- Intent `sensitif` berisi contoh dan respons untuk kasus pribadi, tetapi **tidak dipakai melatih** model. Deteksinya lewat kata kunci di `chatbot/safety.py`.
- Nilai `-` pada `sumber` atau `diperbarui` berarti tidak ada (mis. salam).

### `uji.csv`

Kolom: `kalimat`, `intent`, `penulis`. Saat ini 75 kalimat dari 12 penulis, 12 di antaranya berlabel `fallback`. Penulis kalimat uji berbeda dari penulis data latih, dan tidak boleh ada kalimat yang sama dengan data latih (dicek otomatis oleh `tests/test_data.py`).

### Menambah intent baru

1. Tambahkan entri di `intents.json` dengan minimal 8 contoh, respons, sumber, dan tanggal pembaruan.
2. Tambahkan kalimat uji baru (dari penulis lain) di `uji.csv`.
3. (Opsional) tambahkan nama tampilan di `LABEL_TOPIK` pada `app.py`, serta warna dan ikon di `static/topik.js`.
4. Jalankan `python -m unittest discover -s tests -t .`

## 12. Privasi dan etika

| Prinsip | Penerapan |
|---|---|
| Transparansi | Pemberitahuan "Anda sedang berbicara dengan chatbot, bukan admin" tampil di awal dan permanen di panel |
| Jawaban dari sumber resmi | Jawaban dikutip dari `intents.json`, bukan dikarang; setiap jawaban punya tautan Sumber |
| Minimisasi data | Log hanya memuat waktu, intent, skor, dan pesan yang sudah dimasking |
| Masking | NIM (10 digit), nomor HP, dan email diganti `********` sebelum diproses, disimpan, atau dikirim ke pihak ketiga |
| Identifikasi tanpa login | Cookie acak `bid` (HttpOnly, SameSite=Lax); database hanya menyimpan hash SHA-256-nya |
| Retensi | Log, riwayat, dan umpan balik dihapus otomatis setelah 30 hari |
| Kasus sensitif | Tidak dijawab bot, dirutekan ke manusia, dan teks pesan tidak disimpan |
| Pihak ketiga | LLM opsional dan mati secara bawaan; bila aktif, hanya pesan yang sudah dimasking yang dikirim, dan halaman chatbot memberi tahu pengguna |
| Rahasia | API key hanya di `.env`; `.env` dan `logs.db` masuk `.gitignore` |

Rincian lengkap ada di `docs/kebijakan_privasi.md`.

## 13. Pengujian

```powershell
python -m unittest discover -s tests -t .
```

Hasil yang diharapkan: **43 tes, semuanya OK.**

| Berkas | Cakupan |
|---|---|
| `tests/test_app.py` | Enam skenario panduan, `sub_respons`, tautan Sumber, zona ragu, umpan balik, masking, topik sensitif |
| `tests/test_sesi.py` | Idle 5 menit, auto-tutup, "Ya, lanjut", sesi terkunci, riwayat per browser, retensi |
| `tests/test_portal.py` | Portal terbuka tanpa login, tombol Chatbot FAQ, pemberitahuan chatbot |
| `tests/test_data.py` | Spesifikasi data (intent, contoh, kalimat uji, penulis) dan pencegahan kebocoran data |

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

## 14. Alur kerja Git tim

- Kerjakan di branch sendiri, lalu gabungkan ke `main` lewat Pull Request.
- Jangan commit `.env`, `logs.db`, `.venv`, atau `__pycache__` (sudah diabaikan oleh `.gitignore`).
- Sebelum commit, periksa isinya dengan `git status` dan `git diff --cached --name-only`.
- Tiap anggota wajib memiliki commit, kartu Kanban, dan entri logbook.

```powershell
git checkout -b nama-branch
git add <file bagian Anda>
git commit -m "Pesan commit yang jelas"
git push -u origin nama-branch
```

## 15. Pembagian peran

| Peran | Anggota | Tanggung jawab di repository |
|---|---|---|
| Ketua / PM | Ichsan | Project Charter, Kanban, laporan teknis, README |
| Data Engineer | Ragil | `intents.json`, `uji.csv`, verifikasi sumber, kata kunci sensitif (`chatbot/safety.py`) |
| Model Engineer | Aurum | `model/`, evaluasi, ambang, analisis kesalahan |
| App / Integration Engineer | Harviansyah | `app.py`, `templates/`, `static/`, sesi, log SQLite dengan masking, integrasi LLM opsional |
| QA & Ethics Officer | Hanifa | `tests/`, `docs/` (model card, kebijakan privasi, hasil pengujian) |

## 16. Keterbatasan dan pengembangan lanjutan

**Keterbatasan**
- Chatbot tidak terhubung ke SIAKAD, sehingga tidak bisa menampilkan nilai pribadi atau mengisi KRS.
- Satu pertanyaan dipetakan ke satu intent; pertanyaan majemuk hanya dijawab untuk intent dengan skor tertinggi.
- Fokus pada bahasa Indonesia ragam baku dan santai; bahasa daerah dan campuran bahasa asing belum diuji.
- Jadwal, KRS, dan KHS di portal adalah data contoh.
- Kualitas jawaban bergantung pada `intents.json`; tanggal pembaruan dan sumber perlu dijaga oleh Data Engineer.
- Ambang perlu disetel ulang bila data latih atau data uji berubah.

**Pengembangan lanjutan**
- Pencarian dokumen resmi (retrieval-only, tanpa LLM yang menulis ulang) yang ditampilkan di zona ragu.
- Penyetelan ambang dengan validasi silang dan data validasi terpisah.
- Dasbor ringkasan umpan balik dan pertanyaan yang paling sering menjadi fallback, untuk bahan memperbaiki data.
- Menambah intent baru (mis. kalender akademik, nilai) berdasarkan pertanyaan yang sering fallback.
- Penerapan di server (mis. dengan `gunicorn`) dan HTTPS bila dipakai nyata.

## 17. Pemecahan masalah

| Masalah | Penyebab dan solusi |
|---|---|
| `running scripts is disabled` saat mengaktifkan `.venv` | Jalankan `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned` sekali |
| `source` tidak dikenali di PowerShell | `source` hanya ada di Linux/macOS; di Windows pakai `.venv\Scripts\Activate.ps1` |
| `FileNotFoundError: intents.json` | Jalankan `python app.py` dari folder utama proyek |
| `ModuleNotFoundError` | Aktifkan `.venv`, lalu `pip install -r requirements.txt` |
| Port 5000 sudah dipakai | Set `PORT=5001` di `.env`, atau tutup aplikasi lain |
| Huruf portal tampak berbeda | Google Fonts butuh internet; tanpa internet dipakai huruf bawaan sistem |
| Tombol LLM tidak berefek | `USE_LLM=1` dan `ANTHROPIC_API_KEY` harus keduanya terisi; bila gagal, chatbot lokal tetap menjawab |
| `git push` ditolak (`rejected`) | Jalankan `git pull --rebase origin <branch>`, selesaikan konflik, lalu push lagi |
| Ingin mengosongkan log | Hentikan aplikasi dan hapus `logs.db`; berkas dibuat ulang saat aplikasi berjalan |

---

Proyek ini dikerjakan sebagai tugas mata kuliah Artificial Intelligence, S1 Informatika UNP, Desember 2026.

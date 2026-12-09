# Chatbot Layanan Akademik Program Studi S1 Informatika UNP

Proyek Kelompok 3, Artificial Intelligence. Chatbot menjawab pertanyaan rutin mahasiswa (jadwal, KRS, UKT, cuti, skripsi, beasiswa, transkrip, wisuda, magang/PKL, surat aktif, perwalian) dari informasi resmi prodi, mengenali pertanyaan di luar cakupan, dan tidak menyimpan data pribadi.

## Menjalankan

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1        # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env            # opsional; Linux/macOS: cp .env.example .env
python app.py
```

Buka `http://127.0.0.1:5000`. Jika PowerShell menolak menjalankan skrip, jalankan sekali `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned`.

Tes otomatis: `python -m unittest discover -s tests -t .`

## Halaman

| Alamat | Isi |
|---|---|
| `/` | Portal akademik statis, terbuka tanpa login, dengan tombol **Chatbot FAQ** (pemberitahuan "Anda sedang berbicara dengan chatbot, bukan admin" tampil di awal) |
| `/chatbot` | Chatbot layar penuh |

Tema terang bawaan; tombol "Mode gelap" tersedia di menu kiri.

## Fitur

- Klasifikasi intent (model di `model/`), jawaban dari `intents.json` lengkap dengan `sub_respons` (jawaban khusus bila kata kunci cocok, mis. "KRS belum di-ACC"), tautan **Sumber** (selalu ke `https://informatika.ft.unp.ac.id`, bisa diubah lewat `SUMBER_URL` di `.env`), dan tanggal pembaruan.
- Pertanyaan di luar cakupan: fallback dan arahan ke admin.
- Pertanyaan sensitif (keuangan, kesehatan, pelecehan): bot tidak menjawab, tampil tombol **Chat Admin** dan **Tutup Percakapan**, isi pesan tidak disimpan.
- Idle 5 menit: chatbot bertanya "Apakah Anda masih di sini?" dengan tombol Ya, lanjut / Tidak, selesai. Tanpa respons 1 menit, sesi ditutup otomatis.
- Riwayat percakapan read-only per browser (cookie acak, tanpa login). Sesi yang sudah ditutup terkunci dan tidak bisa dilanjutkan (HTTP 409).
- Umpan balik jempol di tiap jawaban (hanya intent dan nilai yang disimpan, tanpa teks dan tanpa identitas).
- Log SQLite dengan masking NIM (10 digit), nomor HP, dan email sebelum disimpan; retensi 30 hari (`RETENSI_HARI`).
- Integrasi API LLM opsional (`USE_LLM=1`): hanya memilih intent bila model lokal fallback; bila gagal, jawaban lokal tetap berjalan. API key hanya di `.env`.

## Endpoint

| Endpoint | Fungsi |
|---|---|
| `POST /chat` | `{"pesan": "...", "sesi_id": 1}` -> intent, skor, respons, sumber, tombol. Pesan kosong atau lebih dari 500 karakter -> 400; sesi tertutup -> 409 |
| `GET /sesi/status?sesi_id=` | Status sesi (server menerapkan aturan idle dan auto-tutup) |
| `POST /sesi/lanjut`, `/sesi/tutup`, `/sesi/baru` | Tombol Ya lanjut, Tutup, dan mulai percakapan baru |
| `GET /riwayat`, `GET /riwayat/<id>` | Riwayat read-only milik browser ini |
| `POST /umpan-balik` | `{"intent": "krs", "nilai": 1}` (1 membantu, -1 kurang) |
| `GET /api/info` | Daftar topik dan pengaturan |

## Struktur

| Path | Isi |
|---|---|
| `app.py` | Aplikasi Flask |
| `chatbot/` | `nlu.py` (pembungkus model), `sesi.py` (sesi, idle, riwayat, retensi), `store.py` (log dan umpan balik), `privacy.py` (masking), `safety.py` (topik sensitif), `llm.py` (LLM opsional) |
| `model/` | Pipeline klasifikasi, preprocessing, evaluasi |
| `intents.json`, `uji.csv` | Knowledge base dan data uji |
| `reports/config.json` | Model dan ambang yang dipakai aplikasi |
| `templates/`, `static/` | Antarmuka |
| `tests/` | 35 tes: skenario panduan, sesi dan idle, riwayat, privasi, portal, spesifikasi data |
| `docs/` | Model card, kebijakan privasi, laporan pengujian |

## Catatan untuk tim

- `docs/hasil_pengujian.md` dan tabel kinerja di `docs/model_card.md` masih berisi isian `[Isi saat uji]` / `[Isi skor]`. Hasil tes otomatis di `tests/` bisa jadi acuan skenario 1 sampai 10.
- Contoh jadwal, KRS, dan KHS di portal adalah data contoh (ditandai "Tanpa login, data contoh").
- Isi `ADMIN_EMAIL` dan, bila ada, `ADMIN_CHAT_URL` (mis. tautan WhatsApp admin) di `.env`.

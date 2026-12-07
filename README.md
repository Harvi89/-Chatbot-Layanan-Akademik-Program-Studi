# ai-kelompok-03: Chatbot Layanan Akademik Program Studi

Proyek Kelompok 3, Artificial Intelligence, S1 Informatika UNP. Jalur topik B: chatbot layanan (klasifikasi intent), sesuai Panduan Proyek Kelompok 3.

## Menjalankan
```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            # opsional
python app.py                   # buka http://127.0.0.1:5000
```

## Struktur
| Path | Isi |
|---|---|
| `data/intents.json` | Knowledge base: 16 intent x 10 contoh + respons, sumber, status verifikasi |
| `data/validasi.csv`, `data/uji.csv` | Data validasi (pilih ambang) dan data uji (dipakai sekali di akhir) |
| `chatbot/nlu.py` | Baseline, rule-based, TF-IDF + cosine, TF-IDF + LogReg, normalisasi singkatan, n-gram karakter |
| `chatbot/privacy.py`, `safety.py`, `store.py`, `llm.py` | Masking NIM/HP/email, rute sensitif, log SQLite + retensi, LLM opsional |
| `app.py`, `templates/`, `static/` | Flask `POST /chat`, antarmuka percakapan |
| `evaluate.py` | Evaluasi (validasi atau `--test`), confusion matrix, daftar kesalahan |
| `cek_data.py` | Cek spesifikasi data (Panduan bagian 3) dan kebocoran data latih ke uji |
| `tests/` | Enam skenario uji aplikasi + privasi + spesifikasi data |
| `docs/` | Model card, kebijakan privasi log |

## API
`POST /chat` dengan JSON `{"pesan": "krs saya belum disetujui"}` mengembalikan `intent`, `skor`, `respons`, `fallback`, `rute_admin`, `metode`, `sumber`, `diperbarui`, `kontak`. Pesan kosong atau lebih dari 500 karakter -> HTTP 400.

## Alur kerja eksperimen
```bash
python cek_data.py          # data memenuhi spesifikasi? ada kebocoran?
python evaluate.py          # iterasi memakai VALIDASI; menulis reports/config.json (model + ambang)
python evaluate.py --test   # SEKALI di akhir pada data uji
python -m unittest discover -s tests -t .
```

## Hasil pada data uji draf (80 kalimat, ambang 0,39)
| Pendekatan | Macro F1 | Precision fallback |
|---|---|---|
| Baseline (selalu fallback) | 0,020 | 0,200 |
| Rule-based (kode awal) | 0,182 | 0,222 |
| TF-IDF + cosine (kode awal) | 0,851 | 0,909 |
| Cosine + normalisasi + char_wb + ambang validasi | 0,942 | 0,923 |
| LogReg + normalisasi + char_wb + ambang validasi (dipakai di aplikasi) | 0,929 | 0,812 |

Tabel lengkap sebelum-sesudah ada di `reports/hasil_uji.md`. Kesalahan (7 dari 80) ada di `reports/kesalahan.csv`; pola utamanya: kalimat di luar cakupan yang berbagi kata dengan intent ("jadwal kereta api", "install python" -> krs) dan kalimat valid dengan skor tepat di bawah ambang.

## Yang HARUS dilakukan kelompok sebelum dikumpulkan
Kode dan pipeline sudah lengkap, tetapi beberapa syarat Panduan hanya bisa dipenuhi manusia:
1. **Kalimat uji dari pengguna nyata.** `uji.csv` dan `validasi.csv` saat ini draf. Panduan mewajibkan kalimat uji dari minimal 10 mahasiswa lain, ditulis anggota yang berbeda dari penulis data latih. Ganti/tambahkan, jalankan `cek_data.py`, lalu `evaluate.py` dan `evaluate.py --test`. Angka di atas akan berubah dan kemungkinan turun.
2. **Verifikasi respons** tiap intent ke sumber resmi prodi: isi `sumber`, `diperbarui`, set `terverifikasi: true` di `intents.json`. Tautan `contoh.ac.id` dan email admin hanyalah placeholder.
3. **Perbaikan "tambah contoh pada intent lemah":** setelah menganalisis `kesalahan.csv` dari data nyata, tambahkan contoh latih, lalu ulangi evaluasi.
4. Dokumen non-kode: Project Charter, Kanban, logbook, laporan teknis, slide, video demo, pengisian bagian "Sumber data uji" di model card, dan tag `v1.0`.
5. Pastikan tidak ada API key di repository (`.env` sudah di `.gitignore`).

## Pemetaan ke Panduan
- Empat pendekatan + macro F1 + precision/recall per intent: `evaluate.py`, `reports/laporan_per_intent.txt`.
- Perbaikan (minimal dua): n-gram karakter `char_wb`, normalisasi singkatan, ambang dari validasi.
- Confusion matrix + daftar kalimat salah: `reports/confusion_matrix.png`, `reports/kesalahan.csv`.
- Flask `/chat`, UI, log SQLite ber-masking, rute sensitif, LLM opsional dengan fallback: `app.py`, `chatbot/`.
- Etika: pernyataan chatbot di UI, respons dari sumber resmi, tanpa data pribadi di log, rute ke admin.

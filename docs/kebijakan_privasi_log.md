# Kebijakan privasi log chatbot

1. **Pemberitahuan:** antarmuka menyatakan sejak awal bahwa pengguna berbicara dengan chatbot, bukan admin, dan meminta pengguna tidak mengirim NIM atau nomor HP.
2. **Yang disimpan (tabel `logs`, SQLite):** waktu (UTC), intent, skor, pesan yang sudah dimasking, penanda rute ke admin, metode (lokal/llm/sensitif).
3. **Masking sebelum simpan:** NIM (angka 10 digit) -> `********`; nomor HP Indonesia dan alamat email juga disamarkan. Masking terjadi sebelum klasifikasi, log, maupun pengiriman ke LLM.
4. **Pertanyaan sensitif** (keuangan pribadi, kesehatan, pelecehan): dirutekan ke manusia dan teks pesan **tidak** disimpan (`[tidak disimpan]`).
5. **Retensi:** log lebih dari `RETENSI_HARI` (bawaan 90 hari) dihapus otomatis saat aplikasi dijalankan. Set `SIMPAN_PESAN=0` untuk hanya menyimpan waktu, intent, dan skor.
6. **API LLM eksternal (opsional):** bila `USE_LLM=1`, pesan yang sudah dimasking dapat dikirim ke pihak ketiga hanya saat klasifikasi lokal fallback; antarmuka menampilkan pemberitahuannya. API key hanya di `.env`, tidak masuk repository.
7. **Akses log:** hanya admin/pengelola prodi. `logs.db` tidak di-commit (lihat `.gitignore`).
8. **Kapan diteruskan ke admin:** pertanyaan di luar cakupan (fallback) dan semua kasus sensitif.

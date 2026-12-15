# Folder `knowledge/` (sumber tambahan untuk RAG)

Letakkan dokumen resmi prodi di sini dalam format `.md` atau `.txt` (mis. panduan akademik, SOP skripsi, kalender
akademik, FAQ). Saat aplikasi dijalankan, isinya dipecah per judul/paragraf, diindeks, lalu dipakai chatbot untuk
menjawab pertanyaan yang tidak tertangani klasifikasi intent.

- Pakai judul markdown (`#`, `##`) per topik; satu paragraf sebaiknya memuat satu fakta lengkap.
- Cantumkan tanggal berlaku di dalam teks bila informasinya berubah tiap semester.
- Berkas `README.md` ini tidak ikut diindeks.
- Restart aplikasi setelah mengubah isi folder.
- Folder atau berkas lain dapat ditambahkan lewat `RAG_DOKUMEN` di `.env` (pisah koma).

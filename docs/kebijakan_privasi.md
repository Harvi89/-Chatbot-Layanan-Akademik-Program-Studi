# Kebijakan Privasi & Tata Kelola Log
**Sistem Chatbot Layanan Akademik Program Studi S1 Informatika**  
**Universitas Negeri Padang (Kelompok 3 — Artificial Intelligence)**  
*Terakhir diperbarui: Desember 2026*

---

## 1. Transparansi Identitas Sistem
1. Pada awal sesi percakapan, sistem menampilkan pemberitahuan eksplisit bahwa pengguna sedang berinteraksi dengan **Chatbot FAQ otomatis**, bukan admin program studi secara langsung.
2. Seluruh jawaban yang diberikan bersumber dari informasi resmi Program Studi S1 Informatika / Universitas Negeri Padang beserta tautan rujukan dan tanggal pembaruan data.

---

## 2. Prinsip Minimisasi Data & Identifikasi Tanpa Login
1. Sistem **tidak mewajibkan login** dan tidak mengumpulkan nama lengkap, alamat email, maupun kredensial SIAKAD mahasiswa.
2. Untuk keperluan fitur *Riwayat (Read-Only)* pada browser pengguna, sistem menggunakan pengenal sesi acak (**UUID**) yang disimpan sementara pada *cookie* browser. UUID ini tidak terhubung dengan identitas pribadi mahasiswa mana pun.

---

## 3. Penyensoran Data Pribadi (*Data Masking*) Sebelum Penyimpanan
Untuk mencegah kebocoran data pribadi ke dalam basis data log (`SQLite`), setiap pesan yang dikirim pengguna melewati tahap penyensoran otomatis (*regex masking*) **sebelum** disimpan ke tabel `pesan`:
* **Nomor Induk Mahasiswa (NIM):** Pola angka 10 digit berurutan (contoh: `2310001234`) otomatis diubah menjadi `********`.
* **Nomor Telepon / WhatsApp:** Pola nomor telepon Indonesia (awalan `08...` atau `+628...`) otomatis diubah menjadi `********`.

Data yang dicatat pada log percakapan hanya terbatas pada: *ID sesi (UUID), waktu pengiriman, peran (pengguna/bot), teks yang sudah disensor (`teks_masking`), label intent terprediksi, dan skor keyakinan model*.

---

## 4. Masa Retensi Log dan Riwayat
1. Data log percakapan dan riwayat sesi disimpan selama **30 hari kalender** sejak sesi ditutup (*masa retensi*).
2. Data yang telah melewati batas waktu 30 hari akan dihapus secara berkala dari basis data SQLite.
3. Sesi yang telah berstatus `DITUTUP` (baik karena ditutup pengguna, dialihkan ke admin, maupun habis waktu *idle* 5 menit + 1 menit konfirmasi) bersifat **read-only** dan tidak dapat dilanjutkan kembali.

---

## 5. Penanganan Pertanyaan Sensitif & Eskalasi ke Admin
Chatbot tidak dirancang untuk menangani kasus pribadi atau sensitif. Apabila pengguna menanyakan topik terkait:
* Masalah keuangan pribadi / tunggakan UKT khusus
* Kondisi kesehatan fisik maupun mental
* Laporan pelecehan atau pelanggaran etika

Sistem akan menghentikan pemrosesan klasifikasi otomatis dan menampilkan opsi **Chat Admin** (mengarahkan ke kanal resmi admin program studi) atau **Tutup Percakapan**.

---

## 6. Penggunaan API Pihak Ketiga (Opsional)
Apabila fitur integrasi API LLM eksternal diaktifkan:
1. Pemberitahuan bahwa pesan diproses melalui layanan pihak ketiga ditampilkan secara jelas pada antarmuka chatbot.
2. Teks yang dikirimkan ke API eksternal telah melalui proses *masking* data pribadi terlebih dahulu.
3. Kunci API (*API Key*) disimpan secara terpisah pada berkas `.env` dan dikecualikan dari repositori publik melalui `.gitignore`.
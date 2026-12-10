import re

RESPONS = {
    "keuangan_darurat": (
        "Kami turut prihatin atas kondisi ekonomimu. Karena menyangkut kondisi pribadi yang sensitif, "
        "silakan hubungi langsung admin prodi atau Dosen PA agar dapat dibantu pengajuan keringanan UKT atau bantuan darurat."
    ),
    "kesehatan_mental": (
        "Kamu tidak sendirian. Untuk pendampingan yang tepat dan menjaga kerahasiaanmu, silakan hubungi Dosen PA, "
        "admin prodi, atau layanan konseling mahasiswa di UPT Layanan Bimbingan dan Konseling UNP."
    ),
    "pelecehan_kekerasan": (
        "Keamanan dan perlindunganmu adalah prioritas. Silakan segera laporkan kejadian ini melalui kanal resmi "
        "Satgas PPKS UNP atau hubungi pimpinan prodi/fakultas dengan jaminan kerahasiaan penuh."
    ),
    "musibah_keluarga": (
        "Kami turut prihatin atas musibah yang Anda alami. Karena menyangkut kondisi pribadi, silakan hubungi langsung "
        "admin prodi atau Dosen PA agar dapat dibantu, misalnya terkait izin perkuliahan, cuti, atau keringanan administrasi."
    ),
}

POLA_SENSITIF = {
    "pelecehan_kekerasan": r"\b(pelecehan|kekerasan|perundungan|bully|bullying|ppks|dicabuli|diancam)\b",
    "kesehatan_mental": r"\b(depresi|bunuh diri|kecemasan|stres berat|gangguan mental|sakit keras|rawat inap|opname)\b",
    "keuangan_darurat": r"\b(phk|tidak mampu bayar|terancam putus kuliah|bangkrut|musibah ekonomi)\b",
    # dicek terakhir: kata musibah/duka yang tidak menyebut ekonomi
    "musibah_keluarga": r"\b(musibah|meninggal|kecelakaan|bencana|kehilangan orang tua)\b",
}


def deteksi_sensitif(teks_termasking: str):
    teks = teks_termasking.lower()
    for kategori, pola in POLA_SENSITIF.items():
        if re.search(pola, teks):
            return kategori
    return None
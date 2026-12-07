import re

KAMUS_SINGKATAN = {
    "krs": "kartu rencana studi",
    "khs": "kartu hasil studi",
    "ukt": "uang kuliah tunggal",
    "pa": "pembimbing akademik",
    "acc": "disetujui",
    "sempro": "seminar proposal",
    "pkl": "praktik kerja lapangan",
    "sks": "satuan kredit semester",
    "matkul": "mata kuliah",
    "mk": "mata kuliah",
    "jdwl": "jadwal",
    "byr": "bayar",
    "bsw": "beasiswa",
    "dmn": "dimana",
    "liat": "lihat",
    "blm": "belum",
    "udh": "sudah",
    "sdh": "sudah",
    "yg": "yang",
    "dgn": "dengan",
    "utk": "untuk",
    "gmn": "bagaimana",
    "gimana": "bagaimana",
    "bgmn": "bagaimana",
    "kpn": "kapan",
    "syarat2": "syarat",
    "min": "admin",
    "makasih": "terima kasih",
    "mksh": "terima kasih",
    "thx": "terima kasih",
}


def bersihkan_teks(teks: str, normalisasi: bool = True) -> str:
    if not isinstance(teks, str):
        return ""
    teks = teks.lower().strip()
    teks = re.sub(r"[^a-z0-9\s]", " ", teks)
    teks = re.sub(r"\s+", " ", teks).strip()

    if normalisasi:
        kata_list = [KAMUS_SINGKATAN.get(k, k) for k in teks.split()]
        teks = " ".join(kata_list)

    return teks
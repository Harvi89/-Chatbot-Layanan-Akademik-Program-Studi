"""Masking data pribadi sebelum log disimpan atau pesan dikirim ke pihak ketiga."""
import re

MASK = "********"
RE_NIM = re.compile(r"(?<!\d)\d{10}(?!\d)")                       # NIM: 10 digit angka
RE_TELP = re.compile(r"(?<!\d)(?:\+62|62|0)8\d{8,11}(?!\d)")     # nomor HP Indonesia
RE_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


def mask_pii(teks: str) -> str:
    """Urutan penting: telepon dan email dulu, baru NIM."""
    teks = RE_TELP.sub(MASK, teks)
    teks = RE_EMAIL.sub(MASK, teks)
    return RE_NIM.sub(MASK, teks)

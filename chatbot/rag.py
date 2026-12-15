"""RAG (Retrieval-Augmented Generation) untuk chatbot layanan akademik.

Alur:
  1. INDEKS   : knowledge base (intents.json) dan dokumen teks/markdown dipecah menjadi potongan kecil.
  2. RETRIEVAL: pertanyaan dicocokkan ke potongan lewat TF-IDF (kata + n-gram karakter) dan cosine similarity.
               Berjalan lokal tanpa API, memakai preprocessing yang sama dengan klasifier intent.
  3. GENERASI : (a) USE_LLM=1 -> LLM menyusun jawaban HANYA dari potongan yang ditemukan (llm.jawab_rag);
               (b) selain itu / bila LLM gagal -> jawaban ekstraktif: potongan terbaik dikutip apa adanya.
Skor di bawah ambang berarti "tidak ada dasar di dokumen": RAG tidak menjawab dan alur lama (fallback/admin) jalan.
"""
import math
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.sparse import hstack
from sklearn.feature_extraction.text import TfidfVectorizer

from model.preprocessing import bersihkan_teks

# Kata fungsi dan kata tanya umum: tidak membawa topik, jadi dibuang agar tidak menghasilkan kecocokan semu.
STOPWORD = frozenset("""
yang di ke dari dan atau untuk dengan pada dalam ini itu adalah ada akan juga saya aku kamu anda kami kita mereka
apa apakah siapa kapan dimana mana bagaimana berapa kenapa mengapa bisa dapat boleh harus perlu mau ingin tolong
min admin dong sih ya nih deh kah lah pun saja sudah belum tidak bukan tak gak ga jika bila agar supaya karena
sebagai oleh para sebuah suatu setiap semua lebih sangat sekali masih telah sedang
aja kalau kalo kok dulu lagi nanya tanya info informasi minta kak mohon izin bantu bantuan permisi halo
semester ini itu nya
""".split())

MAKS_KARAKTER = 450   # panjang potongan dokumen
EKSTENSI = {".md", ".txt"}


@dataclass
class Potongan:
    id: str
    judul: str
    teks: str                  # yang ditampilkan / dikutip
    indeks: str                # yang diindeks (teks + judul + contoh pertanyaan)
    intent: str | None = None  # bila berasal dari knowledge base
    berkas: str | None = None  # bila berasal dari dokumen
    sumber: str | None = None  # tautan resmi
    diperbarui: str | None = None


def token_bersih(teks: str) -> str:
    """Normalisasi (singkatan, huruf kecil, tanda baca) lalu buang stopword."""
    return " ".join(k for k in bersihkan_teks(teks, True).split() if k not in STOPWORD)


def _rapikan_md(teks: str) -> str:
    teks = re.sub(r"`([^`]*)`", r"\1", teks)
    teks = re.sub(r"\*\*([^*]+)\*\*|__([^_]+)__", lambda m: m.group(1) or m.group(2), teks)
    teks = re.sub(r"(?<!\w)\*([^*\n]+)\*(?!\w)", r"\1", teks)
    teks = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", teks)
    return teks.strip()


# ---------------------------------------------------------------- pembentukan potongan
def potongan_dari_kb(kb: dict, abaikan=(), sumber_url=None) -> list[Potongan]:
    """Setiap jawaban (umum maupun sub_respons) menjadi satu potongan; contoh pertanyaan ikut diindeks."""
    hasil = []
    for intent, item in kb.items():
        if intent in abaikan:
            continue
        judul = item.get("label", intent)
        contoh = " ".join(item.get("contoh", []))
        sumber = sumber_url or (item.get("sumber") if item.get("sumber") not in (None, "", "-") else None)
        jawaban = [("umum", j) for j in item.get("respons", [])]
        for sub in item.get("sub_respons", []):
            jawaban.append(("khusus", sub["jawaban"], " ".join(sub.get("kata_kunci", []))))
        for n, j in enumerate(jawaban):
            teks = j[1]
            kunci = j[2] if len(j) > 2 else ""
            hasil.append(Potongan(
                id=f"kb:{intent}:{n}", judul=judul, teks=teks,
                indeks=f"{judul} {kunci} {teks} {contoh}", intent=intent, sumber=sumber,
                diperbarui=item.get("diperbarui") if item.get("diperbarui") not in (None, "", "-") else None))
    return hasil


def potongan_dari_teks(isi: str, berkas: str) -> list[Potongan]:
    """Pecah dokumen markdown/teks per judul, lalu per paragraf yang digabung sampai MAKS_KARAKTER."""
    judul_doc = Path(berkas).stem.replace("_", " ").title()
    bagian, judul, buf = [], judul_doc, []

    def tutup():
        if buf:
            bagian.append((judul, "\n".join(buf).strip()))
            buf.clear()

    for baris in isi.splitlines():
        m = re.match(r"^\s{0,3}#{1,6}\s+(.*)", baris)
        if m:
            tutup()
            judul = _rapikan_md(m.group(1)).strip() or judul_doc
            continue
        if re.fullmatch(r"\s*(-{3,}|\*{3,}|_{3,})\s*", baris) or baris.strip().startswith("|"):
            continue  # garis pemisah dan tabel markdown
        buf.append(baris)
    tutup()

    hasil = []
    for jdl, teks in bagian:
        paragraf = [_rapikan_md(p) for p in re.split(r"\n\s*\n|\n(?=\s*(?:[*\-•]|\d+\.)\s)", teks)]
        paragraf = [re.sub(r"\s*\n\s*", " ", p) for p in paragraf if len(p) > 1]
        cur = ""
        potongan_bagian = []
        for p in paragraf:
            if cur and len(cur) + len(p) + 1 > MAKS_KARAKTER:
                potongan_bagian.append(cur)
                cur = p
            else:
                cur = f"{cur}\n{p}".strip()   # satu butir per baris; bubble chat mempertahankan baris baru
        if cur:
            potongan_bagian.append(cur)
        for n, t in enumerate(potongan_bagian):
            if len(t) < 25:   # sisa judul/penanda saja
                continue
            hasil.append(Potongan(id=f"dok:{Path(berkas).name}:{len(hasil)}", judul=jdl, teks=t,
                                  indeks=f"{jdl} {t}", berkas=Path(berkas).name))
    return hasil


def potongan_dari_jalur(jalur) -> list[Potongan]:
    """Satu berkas (.md/.txt) atau seluruh isi sebuah folder (rekursif). Jalur yang tidak ada dilewati."""
    jalur = Path(jalur)
    if jalur.is_file():
        berkas = [jalur]
    elif jalur.is_dir():
        berkas = sorted(p for p in jalur.rglob("*") if p.is_file() and p.suffix.lower() in EKSTENSI
                        and p.name.lower() != "readme.md")
    else:
        return []
    hasil = []
    for b in berkas:
        try:
            hasil += potongan_dari_teks(b.read_text(encoding="utf-8"), b.name)
        except (OSError, UnicodeDecodeError):
            continue
    return hasil


# ---------------------------------------------------------------- retriever
class Retriever:
    """Skor = campuran cosine TF-IDF kata dan n-gram karakter. Potongan baru diterima bila skornya >= ambang DAN
    cukup banyak kata penting dalam pertanyaan terwakili di potongan itu (cakupan >= cakupan_min). Syarat kedua
    menahan kecocokan semu: satu kata umum ("jadwal", "sekitar") tidak cukup untuk menjawab pertanyaan di luar topik."""
    BOBOT_KATA, BOBOT_CHAR = 0.65, 0.35

    def __init__(self, potongan: list[Potongan], ambang=0.12, k=3, cakupan_min=0.5):
        self.potongan = potongan
        self.ambang = ambang
        self.k = k
        self.cakupan_min = cakupan_min
        self.siap = False
        teks = [token_bersih(p.indeks) for p in potongan]
        if not any(teks):
            return
        self.kata_potongan = [set(t.split()) for t in teks]
        df = {}
        for himpunan in self.kata_potongan:
            for w in himpunan:
                df[w] = df.get(w, 0) + 1
        n = len(teks)
        self.idf = {w: math.log((1 + n) / (1 + c)) + 1 for w, c in df.items()}
        self.idf_maks = math.log(1 + n) + 1   # kata yang tidak ada di dokumen mana pun = sangat informatif
        self.vk = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)
        self.vc = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)
        self.mk = self.vk.fit_transform(teks)
        self.mc = self.vc.fit_transform(teks)
        self.siap = True

    def __len__(self):
        return len(self.potongan)

    @staticmethod
    def _mirip(w: str, kata: set) -> bool:
        """Kata ada di potongan, atau berawalan sama >= 5 huruf (disimpan ~ simpan, penyimpanan ~ simpan)."""
        if w in kata:
            return True
        if len(w) < 5:
            return False
        awal = w[:5]
        return any(len(x) >= 5 and (x.startswith(awal) or w.startswith(x[:5])) for x in kata)

    def cakupan(self, pertanyaan: str, i: int) -> float:
        """Bagian bobot kata pertanyaan (berbobot IDF) yang terwakili di potongan i."""
        kata = set(token_bersih(pertanyaan).split())
        if not kata:
            return 0.0
        total = hit = 0.0
        for w in kata:
            bobot = self.idf.get(w, self.idf_maks)
            total += bobot
            if self._mirip(w, self.kata_potongan[i]):
                hit += bobot
        return hit / total if total else 0.0

    def skor_semua(self, pertanyaan: str) -> np.ndarray:
        q = token_bersih(pertanyaan)
        nol = np.zeros(len(self.potongan))
        if not self.siap or not q:
            return nol
        qk = self.vk.transform([q])
        if qk.nnz == 0:   # tidak ada satu kata pun yang dikenal: kecocokan karakter saja dianggap kebetulan
            return nol
        sk = (self.mk @ qk.T).toarray().ravel()
        sc = (self.mc @ self.vc.transform([q]).T).toarray().ravel()
        return self.BOBOT_KATA * sk + self.BOBOT_CHAR * sc

    def cari(self, pertanyaan: str, k=None, ambang=None, cakupan_min=None) -> list[tuple[Potongan, float]]:
        """Potongan teratas yang lolos ambang skor dan cakupan. Maksimal 2 potongan per intent/berkas agar beragam."""
        k = k or self.k
        ambang = self.ambang if ambang is None else ambang
        cakupan_min = self.cakupan_min if cakupan_min is None else cakupan_min
        skor = self.skor_semua(pertanyaan)
        hasil, hitung = [], {}
        for i in np.argsort(-skor):
            if skor[i] < ambang or len(hasil) >= k:
                break
            if self.cakupan(pertanyaan, int(i)) < cakupan_min:
                continue
            p = self.potongan[i]
            kunci = p.intent or p.berkas
            if hitung.get(kunci, 0) >= 2:
                continue
            hitung[kunci] = hitung.get(kunci, 0) + 1
            hasil.append((p, float(skor[i])))
        return hasil


# ---------------------------------------------------------------- jawaban ekstraktif
def jawaban_ekstraktif(hasil: list[tuple[Potongan, float]]) -> str:
    """Tanpa LLM: kutip potongan terbaik; tambahkan potongan kedua hanya bila hampir sama relevan dan berbeda isi."""
    utama, skor_utama = hasil[0]
    teks = utama.teks
    for p, s in hasil[1:2]:
        if s >= 0.85 * skor_utama and p.teks != utama.teks and p.teks not in teks:
            teks += "\n\n" + p.teks
    return teks


def rujukan(hasil: list[tuple[Potongan, float]], panjang=220) -> list[dict]:
    out = []
    for p, s in hasil:
        t = p.teks if len(p.teks) <= panjang else p.teks[:panjang].rsplit(" ", 1)[0] + "…"
        out.append(dict(id=p.id, judul=p.judul, cuplikan=t, sumber=p.sumber, berkas=p.berkas,
                        diperbarui=p.diperbarui, skor=round(s, 3)))
    return out

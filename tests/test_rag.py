"""RAG: retrieval dari knowledge base + dokumen, jawaban ekstraktif/LLM, dan batas "tidak ada dasar"."""
import csv
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from app import create_app
from chatbot import llm, rag
from chatbot.config import BASE_DIR


class Dasar(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = str(Path(self.tmp.name) / "r.db")
        self.mk = lambda **kw: create_app({"DB_PATH": self.db, "TESTING": True, **kw}).test_client()
        self.c = self.mk()

    def tearDown(self):
        self.tmp.cleanup()

    def tanya(self, teks, c=None):
        return (c or self.c).post("/chat", json={"pesan": teks}).get_json()


class Retrieval(unittest.TestCase):
    def test_potongan_dokumen_per_judul(self):
        md = "# Dokumen\n\n## Cuti\nCuti akademik diajukan paling lambat dua minggu sebelum perkuliahan dimulai.\n\n" \
             "## Wisuda\nWisuda diselenggarakan beberapa kali dalam setahun menurut kalender universitas.\n"
        p = rag.potongan_dari_teks(md, "panduan.md")
        self.assertEqual([x.judul for x in p], ["Cuti", "Wisuda"])
        self.assertTrue(all(x.berkas == "panduan.md" for x in p))

    def test_retriever_menemukan_dokumen_yang_tepat(self):
        md = "## Cuti\nCuti akademik diajukan paling lambat dua minggu sebelum perkuliahan dimulai.\n\n" \
             "## Parkir\nKendaraan mahasiswa wajib parkir di area belakang gedung fakultas.\n"
        r = rag.Retriever(rag.potongan_dari_teks(md, "x.md"))
        hasil = r.cari("kapan cuti akademik diajukan")
        self.assertTrue(hasil)
        self.assertEqual(hasil[0][0].judul, "Cuti")

    def test_pertanyaan_di_luar_topik_tidak_ditemukan(self):
        md = "## Cuti\nCuti akademik diajukan paling lambat dua minggu sebelum perkuliahan dimulai.\n"
        r = rag.Retriever(rag.potongan_dari_teks(md, "x.md"))
        self.assertEqual(r.cari("resep rendang daging yang empuk"), [])
        self.assertEqual(r.cari(""), [])

    def test_kalimat_fallback_uji_csv_tidak_pernah_dijawab_rag(self):
        """Tidak boleh ada jawaban palsu untuk pertanyaan di luar cakupan (data uji milik tim)."""
        app = create_app({"DB_PATH": str(Path(tempfile.mkdtemp()) / "u.db"), "TESTING": True})
        r = app.extensions["retriever"]
        with open(BASE_DIR / "uji.csv", encoding="utf-8") as f:
            luar = [row["kalimat"] for row in csv.DictReader(f) if row["intent"] == "fallback"]
        self.assertGreaterEqual(len(luar), 12)
        for q in luar:
            self.assertEqual(r.cari(q), [], q)


class AlurChat(Dasar):
    def test_pertanyaan_dokumen_dijawab_dengan_rujukan(self):
        d = self.tanya("berapa lama data percakapan saya disimpan")
        self.assertEqual(d["metode"], "rag")
        self.assertIn("30 hari", d["respons"])
        self.assertTrue(d["rujukan"])
        self.assertEqual(d["rujukan"][0]["berkas"], "kebijakan_privasi.md")
        self.assertFalse(d["fallback"] or d["rute_admin"])

    def test_di_luar_cakupan_tetap_fallback(self):
        d = self.tanya("rekomendasi warung bakso")
        self.assertEqual((d["intent"], d["metode"], d["rujukan"]), ("fallback", "lokal", []))

    def test_intent_yakin_tetap_dari_knowledge_base(self):
        d = self.tanya("bagaimana cara mengisi krs")
        self.assertEqual((d["intent"], d["metode"], d["rujukan"]), ("krs", "lokal", []))

    def test_rag_dimatikan(self):
        c = self.mk(RAG_AKTIF=False)
        d = self.tanya("berapa lama data percakapan saya disimpan", c)
        self.assertNotEqual(d["metode"], "rag")
        self.assertFalse(c.get("/api/info").get_json()["rag_aktif"])

    def test_umpan_balik_untuk_jawaban_rag(self):
        self.assertEqual(self.c.post("/umpan-balik", json={"intent": "rag", "nilai": 1}).status_code, 201)

    def test_pesan_sensitif_tidak_masuk_rag(self):
        d = self.tanya("saya depresi berat soal masa retensi data")
        self.assertEqual(d["intent"], "sensitif")

    def test_llm_menyusun_jawaban_dari_konteks(self):
        with mock.patch.object(llm, "aktif", return_value=True), \
             mock.patch.object(llm, "pilih_intent", return_value=None), \
             mock.patch.object(llm, "jawab_rag", return_value="Data disimpan 30 hari.") as m:
            d = self.tanya("berapa lama data percakapan saya disimpan")
        self.assertEqual((d["metode"], d["respons"]), ("rag-llm", "Data disimpan 30 hari."))
        konteks = m.call_args[0][1]
        self.assertTrue(any("30 hari" in teks for _, teks in konteks))

    def test_llm_menilai_konteks_tidak_cukup_maka_fallback(self):
        with mock.patch.object(llm, "aktif", return_value=True), \
             mock.patch.object(llm, "pilih_intent", return_value=None), \
             mock.patch.object(llm, "jawab_rag", return_value=llm.TIDAK_CUKUP):
            d = self.tanya("berapa lama data percakapan saya disimpan")
        self.assertNotIn(d["metode"], ("rag", "rag-llm"))   # tidak mengarang: fallback atau tanya balik
        self.assertEqual(d["rujukan"], [])

    def test_llm_gagal_memakai_jawaban_ekstraktif(self):
        with mock.patch.object(llm, "aktif", return_value=True), \
             mock.patch.object(llm, "pilih_intent", return_value=None), \
             mock.patch.object(llm, "jawab_rag", return_value=None):
            d = self.tanya("berapa lama data percakapan saya disimpan")
        self.assertEqual(d["metode"], "rag")
        self.assertIn("30 hari", d["respons"])


class LlmRag(unittest.TestCase):
    def test_tanpa_api_key_tidak_memanggil_jaringan(self):
        with mock.patch.dict("os.environ", {"USE_LLM": "0"}), mock.patch("urllib.request.urlopen") as u:
            self.assertIsNone(llm.jawab_rag("tanya", [("Judul", "isi")]))
            u.assert_not_called()


if __name__ == "__main__":
    unittest.main()

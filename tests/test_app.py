"""Enam skenario uji aplikasi (Panduan bagian 8) + sub_respons, umpan balik, dan privasi log."""
import sqlite3
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

from app import create_app
from chatbot.privacy import MASK, mask_pii


class Dasar(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = str(Path(self.tmp.name) / "uji.db")
        self.app = create_app({"DB_PATH": self.db, "TESTING": True})
        self.c = self.app.test_client()

    def tearDown(self):
        self.tmp.cleanup()

    def tanya(self, teks):
        return self.c.post("/chat", json={"pesan": teks})

    def baris_log(self):
        with sqlite3.connect(self.db) as con:
            return con.execute("SELECT waktu, intent, skor, pesan, rute_admin FROM logs").fetchall()


class SkenarioUji(Dasar):
    def test_1_pertanyaan_baku(self):
        d = self.tanya("bagaimana cara mengisi krs").get_json()
        self.assertEqual(d["intent"], "krs")
        self.assertFalse(d["fallback"])
        self.assertEqual(d["sumber"], "https://informatika.ft.unp.ac.id")  # semua tautan Sumber ke situs prodi

    def test_2_bahasa_santai_typo(self):
        self.assertEqual(self.tanya("min krs ku blm di acc pa").get_json()["intent"], "krs")

    def test_3_di_luar_cakupan(self):
        d = self.tanya("rekomendasi warung bakso").get_json()
        self.assertEqual(d["intent"], "fallback")
        self.assertTrue(d["fallback"] and d["rute_admin"])
        self.assertIn("admin", d["respons"].lower())

    def test_4_nim_dimasking_di_log(self):
        r = self.tanya("nilai saya 2310001234 belum keluar")
        self.assertEqual(r.status_code, 200)
        isi = " ".join(str(x) for row in self.baris_log() for x in row)
        self.assertNotIn("2310001234", isi)
        self.assertIn(MASK, isi)

    def test_5_pesan_kosong_dan_sangat_panjang(self):
        self.assertEqual(self.tanya("").status_code, 400)
        self.assertEqual(self.tanya("   ").status_code, 400)
        r = self.tanya("a" * 2000)
        self.assertEqual(r.status_code, 400)
        self.assertIn("terlalu panjang", r.get_json()["error"])

    def test_6_api_llm_gagal_fallback_lokal_tetap_jawab(self):
        env = {"USE_LLM": "1", "ANTHROPIC_API_KEY": "kunci-salah"}
        galat = urllib.error.HTTPError("https://api.anthropic.com/v1/messages", 401, "Unauthorized", {}, None)
        with mock.patch.dict("os.environ", env), mock.patch("urllib.request.urlopen", side_effect=galat):
            r = self.tanya("rekomendasi warung bakso")
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.get_json()["intent"], "fallback")
            self.assertEqual(self.tanya("bagaimana cara mengisi krs").get_json()["intent"], "krs")


class IsiJawaban(Dasar):
    def test_sub_respons_dipakai_bila_kata_kunci_cocok(self):
        d = self.tanya("min krs ku blm di acc pa").get_json()
        self.assertIn("di-ACC", d["respons"])  # jawaban khusus KRS belum disetujui, bukan jawaban umum

    def test_semua_jawaban_akademik_menuju_situs_prodi(self):
        for q in ("cara bayar ukt", "syarat wisuda apa saja", "jadwal kuliah", "cara minta transkrip"):
            d = self.tanya(q).get_json()
            self.assertEqual(d["sumber"], "https://informatika.ft.unp.ac.id", q)

    def test_sumber_per_intent_bila_sumber_url_dikosongkan(self):
        app = create_app({"DB_PATH": str(Path(self.tmp.name) / "b.db"), "TESTING": True, "SUMBER_URL": ""})
        d = app.test_client().post("/chat", json={"pesan": "cara bayar ukt"}).get_json()
        self.assertEqual(d["intent"], "ukt")
        self.assertNotEqual(d["sumber"], "https://informatika.ft.unp.ac.id")

    def test_salam_tanpa_sumber_strip(self):
        d = self.tanya("halo min").get_json()
        self.assertEqual(d["intent"], "salam")
        self.assertIsNone(d["sumber"])
        self.assertIsNone(d["diperbarui"])

    def test_daftar_topik_tidak_memuat_salam_dan_sensitif(self):
        intents = {t["intent"] for t in self.c.get("/api/info").get_json()["topik"]}
        self.assertTrue({"krs", "ukt", "jadwal"} <= intents)
        self.assertFalse(intents & {"salam", "terima_kasih", "sensitif"})

    def test_retensi_bawaan_30_hari_sesuai_kebijakan_privasi(self):
        self.assertEqual(self.c.get("/api/info").get_json()["retensi_hari"], 30)


class UmpanBalik(Dasar):
    def test_rating_tersimpan_tanpa_teks(self):
        self.assertEqual(self.c.post("/umpan-balik", json={"intent": "krs", "nilai": 1}).status_code, 201)
        self.assertEqual(self.c.post("/umpan-balik", json={"intent": "fallback", "nilai": -1}).status_code, 201)
        with sqlite3.connect(self.db) as con:
            rows = con.execute("SELECT intent, nilai FROM umpan_balik ORDER BY id").fetchall()
            kolom = [r[1] for r in con.execute("PRAGMA table_info(umpan_balik)")]
        self.assertEqual(rows, [("krs", 1), ("fallback", -1)])
        self.assertEqual(kolom, ["id", "waktu", "intent", "nilai"])

    def test_rating_tidak_valid_ditolak(self):
        self.assertEqual(self.c.post("/umpan-balik", json={"intent": "krs", "nilai": 5}).status_code, 400)
        self.assertEqual(self.c.post("/umpan-balik", json={"intent": "tidak-ada", "nilai": 1}).status_code, 400)


class Privasi(Dasar):
    def test_masking_nim_telepon_email(self):
        t = mask_pii("nim 2310001234 hp 081234567890 email a.b@mail.com")
        for asli in ("2310001234", "081234567890", "a.b@mail.com"):
            self.assertNotIn(asli, t)
        self.assertEqual(t.count(MASK), 3)

    def test_angka_bukan_nim_tidak_dimasking(self):
        self.assertEqual(mask_pii("semester 5 tahun 2026"), "semester 5 tahun 2026")

    def test_pertanyaan_sensitif_dirute_ke_manusia_dan_tidak_disimpan(self):
        for teks in ("orang tua saya di phk, saya tidak mampu bayar ukt",
                     "saya mengalami pelecehan di kampus",
                     "saya depresi berat dan susah kuliah"):
            d = self.tanya(teks).get_json()
            self.assertEqual(d["intent"], "sensitif")
            self.assertTrue(d["rute_admin"])
        with sqlite3.connect(self.db) as con:
            pesan = [r[0] for r in con.execute("SELECT pesan FROM logs")]
        self.assertTrue(all(p == "[tidak disimpan]" for p in pesan))

    def test_ukt_biasa_tidak_dianggap_sensitif(self):
        self.assertEqual(self.tanya("cara mengajukan keringanan ukt").get_json()["intent"], "ukt")


if __name__ == "__main__":
    unittest.main()

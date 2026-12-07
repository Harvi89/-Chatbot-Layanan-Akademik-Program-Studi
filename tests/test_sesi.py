"""Fitur 5-8 (App): sensitif + tombol, idle 5 menit, auto-tutup, riwayat read-only per browser, retensi."""
import sqlite3
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path

from app import create_app
from chatbot import sesi


class Dasar(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = str(Path(self.tmp.name) / "s.db")
        self.app = create_app({"DB_PATH": self.db, "TESTING": True, "IDLE_DETIK": 300, "TUTUP_DETIK": 60})
        self.c = self.app.test_client()

    def tearDown(self):
        self.tmp.cleanup()

    def tanya(self, teks, sid=None, klien=None):
        body = {"pesan": teks}
        if sid is not None:
            body["sesi_id"] = sid
        return (klien or self.c).post("/chat", json=body)

    def geser_waktu(self, sid, kolom, detik_lalu):
        t = sesi.iso(sesi.sekarang() - timedelta(seconds=detik_lalu))
        with sqlite3.connect(self.db) as con:
            con.execute(f"UPDATE sesi SET {kolom}=? WHERE id=?", (t, sid))


class Sensitif(Dasar):
    def test_pesan_dan_dua_tombol(self):
        d = self.tanya("orang tua saya di phk, saya tidak mampu bayar ukt").get_json()
        self.assertEqual(d["intent"], "sensitif")
        self.assertIn("Pertanyaan ini tidak bisa dijawab chatbot.", d["respons"])
        self.assertEqual(d["tombol"], ["chat_admin", "tutup"])
        self.assertTrue(d["chat_admin_url"])

    def test_pertanyaan_biasa_tanpa_tombol(self):
        self.assertEqual(self.tanya("bagaimana cara mengisi krs").get_json()["tombol"], [])

    def test_isi_pesan_sensitif_tidak_masuk_riwayat(self):
        d = self.tanya("saya depresi berat").get_json()
        pesan = self.c.get(f"/riwayat/{d['sesi_id']}").get_json()["pesan"]
        user = [p["teks"] for p in pesan if p["peran"] == "user"]
        self.assertEqual(user, ["[tidak disimpan]"])


class IdleDanAutoTutup(Dasar):
    def test_idle_5_menit_bertanya_masih_di_sini(self):
        sid = self.tanya("bagaimana cara mengisi krs").get_json()["sesi_id"]
        d = self.c.get(f"/sesi/status?sesi_id={sid}").get_json()
        self.assertEqual((d["status"], d["menunggu"]), ("aktif", False))
        self.geser_waktu(sid, "aktivitas_terakhir", 301)
        d = self.c.get(f"/sesi/status?sesi_id={sid}").get_json()
        self.assertEqual((d["status"], d["menunggu"]), ("aktif", True))
        self.assertGreater(d["sisa_detik"], 0)
        teks = [p["teks"] for p in self.c.get(f"/riwayat/{sid}").get_json()["pesan"]]
        self.assertIn(sesi.TEKS_IDLE, teks)

    def test_ya_lanjut_membatalkan_penutupan(self):
        sid = self.tanya("bagaimana cara mengisi krs").get_json()["sesi_id"]
        self.geser_waktu(sid, "aktivitas_terakhir", 301)
        self.c.get(f"/sesi/status?sesi_id={sid}")
        r = self.c.post("/sesi/lanjut", json={"sesi_id": sid})
        self.assertEqual(r.status_code, 200)
        d = self.c.get(f"/sesi/status?sesi_id={sid}").get_json()
        self.assertEqual((d["status"], d["menunggu"]), ("aktif", False))

    def test_mengetik_saat_ditanya_juga_dianggap_respons(self):
        sid = self.tanya("bagaimana cara mengisi krs").get_json()["sesi_id"]
        self.geser_waktu(sid, "aktivitas_terakhir", 301)
        self.c.get(f"/sesi/status?sesi_id={sid}")
        self.assertEqual(self.tanya("kapan krs dibuka", sid).status_code, 200)
        self.assertFalse(self.c.get(f"/sesi/status?sesi_id={sid}").get_json()["menunggu"])

    def test_tanpa_respons_1_menit_sesi_ditutup_otomatis_dan_terkunci(self):
        sid = self.tanya("bagaimana cara mengisi krs").get_json()["sesi_id"]
        self.geser_waktu(sid, "aktivitas_terakhir", 301)
        self.c.get(f"/sesi/status?sesi_id={sid}")        # muncul pertanyaan idle
        self.geser_waktu(sid, "menunggu_sejak", 61)       # 1 menit berlalu tanpa respons
        d = self.c.get(f"/sesi/status?sesi_id={sid}").get_json()
        self.assertEqual((d["status"], d["alasan"]), ("ditutup", "auto"))
        self.assertIn("ditutup otomatis", d["pesan_penutup"])
        r = self.tanya("halo", sid)
        self.assertEqual(r.status_code, 409)
        self.assertTrue(r.get_json()["sesi_ditutup"])
        self.assertEqual(self.c.post("/sesi/lanjut", json={"sesi_id": sid}).status_code, 409)

    def test_tutup_oleh_pengguna_lalu_mulai_sesi_baru(self):
        sid = self.tanya("bagaimana cara mengisi krs").get_json()["sesi_id"]
        d = self.c.post("/sesi/tutup", json={"sesi_id": sid, "alasan": "pengguna"}).get_json()
        self.assertEqual((d["status"], d["alasan"]), ("ditutup", "pengguna"))
        self.assertEqual(self.tanya("halo", sid).status_code, 409)
        baru = self.c.post("/sesi/baru").get_json()["sesi_id"]
        self.assertNotEqual(baru, sid)
        self.assertEqual(self.tanya("halo", baru).status_code, 200)

    def test_klien_tidak_bisa_memalsukan_alasan_auto(self):
        sid = self.tanya("halo").get_json()["sesi_id"]
        d = self.c.post("/sesi/tutup", json={"sesi_id": sid, "alasan": "auto"}).get_json()
        self.assertEqual(d["alasan"], "pengguna")


class Riwayat(Dasar):
    def test_riwayat_bisa_dibaca_hanya_baca(self):
        sid = self.tanya("nilai saya 2310001234 belum keluar").get_json()["sesi_id"]
        self.c.post("/sesi/tutup", json={"sesi_id": sid})
        daftar = self.c.get("/riwayat").get_json()["sesi"]
        self.assertEqual([x["id"] for x in daftar], [sid])
        self.assertEqual(daftar[0]["status"], "ditutup")
        d = self.c.get(f"/riwayat/{sid}").get_json()
        self.assertTrue(d["hanya_baca"])
        isi = " ".join(p["teks"] for p in d["pesan"])
        self.assertIn("********", isi)
        self.assertNotIn("2310001234", isi)
        # tidak ada cara mengubah/melanjutkan lewat riwayat
        self.assertEqual(self.c.post(f"/riwayat/{sid}", json={}).status_code, 405)
        self.assertEqual(self.tanya("halo", sid).status_code, 409)

    def test_riwayat_per_browser(self):
        sid = self.tanya("bagaimana cara mengisi krs").get_json()["sesi_id"]
        lain = self.app.test_client()  # browser lain = cookie lain
        self.assertEqual(lain.get("/riwayat").get_json()["sesi"], [])
        self.assertEqual(lain.get(f"/riwayat/{sid}").status_code, 404)
        self.assertEqual(self.tanya("halo", sid, klien=lain).status_code, 404)
        self.assertEqual(lain.post("/sesi/tutup", json={"sesi_id": sid}).status_code, 404)

    def test_cookie_acak_dan_hash_di_database(self):
        self.tanya("halo")
        token = self.c.get_cookie("bid").value
        with sqlite3.connect(self.db) as con:
            tersimpan = [r[0] for r in con.execute("SELECT browser FROM sesi")]
        self.assertNotIn(token, tersimpan)
        self.assertEqual(tersimpan[0], sesi.hash_browser(token))

    def test_retensi_menghapus_riwayat_lama(self):
        sid = self.tanya("bagaimana cara mengisi krs").get_json()["sesi_id"]
        self.geser_waktu(sid, "aktivitas_terakhir", 91 * 86400)
        self.assertEqual(sesi.hapus_kedaluwarsa(self.db, 90), 1)
        with sqlite3.connect(self.db) as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM pesan").fetchone()[0], 0)
        self.assertEqual(self.c.get("/riwayat").get_json()["sesi"], [])


if __name__ == "__main__":
    unittest.main()

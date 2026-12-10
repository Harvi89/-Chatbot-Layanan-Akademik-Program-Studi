"""Fitur 1 dan 2 (App): portal tanpa login + tombol Chatbot FAQ dengan pemberitahuan."""
import tempfile
import unittest
from pathlib import Path

from app import create_app


class PortalTanpaLogin(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.c = create_app({"DB_PATH": str(Path(self.tmp.name) / "p.db"), "TESTING": True}).test_client()

    def tearDown(self):
        self.tmp.cleanup()

    def test_halaman_terbuka_tanpa_login(self):
        r = self.c.get("/")
        self.assertEqual(r.status_code, 200)  # bukan 401/302 ke halaman login
        html = r.get_data(as_text=True)
        for menu in ("Jadwal kuliah", "KRS", "KHS dan transkrip", "Kalender akademik"):
            self.assertIn(menu, html)
        self.assertNotIn('type="password"', html)

    def test_tombol_chatbot_dan_pemberitahuan(self):
        html = self.c.get("/").get_data(as_text=True)
        self.assertIn('id="chat-toggle"', html)
        self.assertIn("Chatbot FAQ", html)
        self.assertIn("Anda sedang berbicara dengan chatbot, bukan admin.", html)

    def test_halaman_penuh_chatbot_tetap_ada(self):
        self.assertEqual(self.c.get("/chatbot").status_code, 200)


if __name__ == "__main__":
    unittest.main()

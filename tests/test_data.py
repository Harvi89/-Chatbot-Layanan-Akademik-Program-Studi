"""Spesifikasi data (Panduan bagian 3) dan pencegahan kebocoran data uji ke data latih."""
import json
import unittest
from pathlib import Path

import pandas as pd

from model.evaluasi import cek_kebocoran_data

ROOT = Path(__file__).resolve().parent.parent
INTENTS = ROOT / "intents.json"
UJI = ROOT / "uji.csv"


class SpesifikasiData(unittest.TestCase):
    def test_knowledge_base(self):
        kb = json.loads(INTENTS.read_text(encoding="utf-8"))
        akademik = {k: v for k, v in kb.items() if k not in ("salam", "terima_kasih", "sensitif")}
        self.assertGreaterEqual(len(kb), 12, "minimal 12 intent")
        for k, v in kb.items():
            self.assertGreaterEqual(len(v["contoh"]), 8, f"intent {k}: minimal 8 contoh latih")
            self.assertTrue(1 <= len(v["respons"]) <= 2 or v.get("sub_respons"), f"intent {k}: respons 1-2")
        for k, v in akademik.items():
            self.assertTrue(v["sumber"].startswith("http"), f"intent {k}: sumber resmi harus berupa tautan")

    def test_data_uji(self):
        df = pd.read_csv(UJI)
        self.assertGreaterEqual(len(df), 60, "minimal 60 kalimat uji")
        self.assertGreaterEqual((df["intent"] == "fallback").sum(), 12, "minimal 12 kalimat fallback")
        if "penulis" in df.columns:
            self.assertGreaterEqual(df["penulis"].nunique(), 10, "kalimat uji dari minimal 10 mahasiswa")

    def test_tidak_ada_kebocoran(self):
        self.assertEqual(cek_kebocoran_data(str(INTENTS), str(UJI)), [])


if __name__ == "__main__":
    unittest.main()

import json
from pathlib import Path
from model.pipeline import ChatbotIntentModel
from model.preprocessing import bersihkan_teks

FALLBACK = "fallback"

MAP_METODE = {
    "baseline": "M0",
    "rule": "M1",
    "cosine": "M2",
    "logreg": "M3",
    "M0": "M0",
    "M1": "M1",
    "M2": "M2",
    "M3": "M3",
}


def load_kb(path) -> dict:
    with open(Path(path), "r", encoding="utf-8") as f:
        kb = json.load(f)
    for k, v in kb.items():
        if "label" not in v:
            v["label"] = k.replace("_", " ").title()
    return kb


class Chatbot:
    def __init__(self, kb: dict, method="logreg", norm=True, char=True, threshold=0.39):
        pendekatan = MAP_METODE.get(method, "M3")
        self.engine = ChatbotIntentModel(
            pendekatan=pendekatan,
            threshold=threshold,
            gunakan_char_wb=char,
            gunakan_normalisasi=norm,
        )
        self.engine.kb = kb
        self._latih_dari_kb(kb)

    def _latih_dari_kb(self, kb: dict):
        self.engine.X_train_text = []
        self.engine.y_train = []
        for intent, konten in kb.items():
            if intent == "sensitif":
                continue
            for contoh in konten.get("contoh", []):
                teks_bersih = bersihkan_teks(contoh, self.engine.gunakan_normalisasi)
                self.engine.X_train_text.append(teks_bersih)
                self.engine.y_train.append(intent)

        if self.engine.pendekatan in ["M2", "M3"] and self.engine.X_train_text:
            self.engine.X_train_vec = self.engine.vectorizer.fit_transform(self.engine.X_train_text)
            if self.engine.pendekatan == "M3":
                self.engine.clf.fit(self.engine.X_train_vec, self.engine.y_train)

    def predict(self, teks: str) -> tuple[str, float]:
        return self.engine.prediksi_satu(teks)
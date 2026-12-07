import json
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics.pairwise import cosine_similarity
from model.preprocessing import bersihkan_teks


class ChatbotIntentModel:
    def __init__(self, pendekatan="M3", threshold=0.25, gunakan_char_wb=True, gunakan_normalisasi=True):
        self.pendekatan = pendekatan
        self.threshold = threshold
        self.gunakan_char_wb = gunakan_char_wb
        self.gunakan_normalisasi = gunakan_normalisasi
        self.kb = {}
        self.X_train_text = []
        self.y_train = []

        analyzer = "char_wb" if gunakan_char_wb else "word"
        ngram_range = (3, 5) if gunakan_char_wb else (1, 2)

        self.vectorizer = TfidfVectorizer(analyzer=analyzer, ngram_range=ngram_range)
        self.X_train_vec = None
        self.clf = LogisticRegression(C=10.0, max_iter=1000, random_state=42)

    def latih(self, path_intents_json: str):
        with open(path_intents_json, "r", encoding="utf-8") as f:
            self.kb = json.load(f)

        self.X_train_text = []
        self.y_train = []
        for intent, konten in self.kb.items():
            if intent == "sensitif":
                continue
            for contoh in konten.get("contoh", []):
                teks_bersih = bersihkan_teks(contoh, self.gunakan_normalisasi)
                self.X_train_text.append(teks_bersih)
                self.y_train.append(intent)

        if self.pendekatan in ["M2", "M3"] and self.X_train_text:
            self.X_train_vec = self.vectorizer.fit_transform(self.X_train_text)
            if self.pendekatan == "M3":
                self.clf.fit(self.X_train_vec, self.y_train)

    def prediksi_satu(self, teks: str) -> tuple[str, float]:
        if self.pendekatan == "M0":
            return "fallback", 0.0

        teks_bersih = bersihkan_teks(teks, self.gunakan_normalisasi)
        if not teks_bersih:
            return "fallback", 0.0

        if self.pendekatan == "M1":
            for contoh, intent in zip(self.X_train_text, self.y_train):
                if contoh in teks_bersih or teks_bersih in contoh:
                    return intent, 1.0
            return "fallback", 0.0

        vec = self.vectorizer.transform([teks_bersih])

        if self.pendekatan == "M2":
            skor_sim = cosine_similarity(vec, self.X_train_vec)[0]
            idx_max = int(np.argmax(skor_sim))
            skor_tertinggi = float(skor_sim[idx_max])
            if skor_tertinggi < self.threshold:
                return "fallback", skor_tertinggi
            return self.y_train[idx_max], skor_tertinggi

        if self.pendekatan == "M3":
            proba = self.clf.predict_proba(vec)[0]
            idx_max = int(np.argmax(proba))
            skor_tertinggi = float(proba[idx_max])
            if skor_tertinggi < self.threshold:
                return "fallback", skor_tertinggi
            return str(self.clf.classes_[idx_max]), skor_tertinggi

        return "fallback", 0.0

    def jawab(self, teks: str) -> dict:
        intent, skor = self.prediksi_satu(teks)
        if intent == "fallback" or intent not in self.kb:
            return {
                "intent": "fallback",
                "skor": round(skor, 4),
                "respons": "Maaf, pertanyaan tersebut di luar cakupan informasi otomatis. Silakan hubungi admin program studi.",
                "sumber": None,
            }
        data_intent = self.kb[intent]
        teks_lower = teks.lower()
        jawaban_terpilih = data_intent["respons"][0]

        for sub in data_intent.get("sub_respons", []):
            if any(kk in teks_lower for kk in sub.get("kata_kunci", [])):
                jawaban_terpilih = sub["jawaban"]
                break

        return {
            "intent": intent,
            "skor": round(skor, 4),
            "respons": jawaban_terpilih,
            "sumber": data_intent.get("sumber"),
        }
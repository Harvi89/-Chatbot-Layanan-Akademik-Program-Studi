"""Evaluasi lengkap M0-M4 pada uji.csv (500 kalimat) tanpa menyetel ulang ambang apa pun.

Jalankan dari akar repositori:   python -m model.evaluasi_uji500

Keluaran (folder reports/):
  hasil_evaluasi_uji500.json, prediksi_m4.csv, confusion_matrix_m3.png, confusion_matrix_m4.png
Aturan hitung:
  - M0-M3 dinilai pada kalimat non-sensitif (label 'sensitif' ditangani chatbot/safety.py).
  - M4 = aplikasi lengkap lewat endpoint /chat (klasifier + RAG + zona ragu).
    Keluaran 'ragu' dihitung 'fallback' (tidak menjawab); Macro F1 dihitung atas label yang ada di data uji.
"""
import json
import os
import tempfile
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
from sklearn.metrics import confusion_matrix, f1_score, precision_score, recall_score

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from app import create_app  # noqa: E402
from chatbot.privacy import mask_pii  # noqa: E402
from chatbot.safety import deteksi_sensitif  # noqa: E402
from model.evaluasi import cek_kebocoran_data  # noqa: E402
from model.pipeline import ChatbotIntentModel  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "reports"
THRESHOLD = json.loads((ROOT / "reports" / "config.json").read_text())["threshold"]  # 0.16, tidak disetel ulang


def ringkas(y, p, labels=None):
    labels = labels or sorted(set(y))
    return dict(
        macro_f1=round(float(f1_score(y, p, labels=labels, average="macro", zero_division=0)), 4),
        precision_fallback=round(float(precision_score(y, p, labels=["fallback"], average=None, zero_division=0)[0]), 4),
        recall_fallback=round(float(recall_score(y, p, labels=["fallback"], average=None, zero_division=0)[0]), 4),
        akurasi=round(float(np.mean(np.array(y) == np.array(p))), 4),
    )


def gambar_cm(y, p, urutan, kolom, judul, berkas):
    cm = confusion_matrix(y, p, labels=kolom)[: len(urutan)]
    fig, ax = plt.subplots(figsize=(9.6, 8))
    ax.imshow(cm, cmap="Blues", vmax=8)
    ax.set_xticks(range(len(kolom)))
    ax.set_xticklabels(kolom, rotation=60, ha="right", fontsize=8)
    ax.set_yticks(range(len(urutan)))
    ax.set_yticklabels(urutan, fontsize=8)
    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            if cm[i, j]:
                ax.text(j, i, cm[i, j], ha="center", va="center", fontsize=7)
    ax.set_xlabel("Keluaran sistem")
    ax.set_ylabel("Label sebenarnya")
    ax.set_title(judul)
    plt.tight_layout()
    plt.savefig(OUT / berkas, dpi=170)
    plt.close()


def main():
    os.chdir(ROOT)
    df = pd.read_csv("uji.csv")
    hasil = {"jumlah_uji": len(df), "duplikat_latih_uji": len(cek_kebocoran_data("intents.json", "uji.csv"))}
    non = df[df.intent != "sensitif"].reset_index(drop=True)
    y = non.intent.tolist()
    urutan = sorted(set(y) - {"fallback"}) + ["fallback"]

    pred = {}
    for nama, (k, char, norm) in {"M0": ("M0", False, False), "M1": ("M1", False, False),
                                  "M2": ("M2", False, False), "M3": ("M3", True, True)}.items():
        m = ChatbotIntentModel(pendekatan=k, threshold=THRESHOLD, gunakan_char_wb=char, gunakan_normalisasi=norm)
        m.latih("intents.json")
        pred[nama] = [m.prediksi_satu(str(x))[0] for x in non.kalimat]
        hasil[nama] = ringkas(y, pred[nama], urutan)

    # M4: aplikasi lengkap
    app = create_app({"DB_PATH": os.path.join(tempfile.mkdtemp(), "eval.db"), "TESTING": True})
    c = app.test_client()
    baris = []
    for kal, lab in zip(df.kalimat, df.intent):
        j = c.post("/chat", json={"pesan": str(kal)}).get_json()
        baris.append((kal, lab, j["intent"], j["metode"], j["skor"]))
    m4 = pd.DataFrame(baris, columns=["kalimat", "label", "keluaran", "metode", "skor"])
    m4.to_csv(OUT / "prediksi_m4.csv", index=False)
    n4 = m4[m4.label != "sensitif"]
    p4 = n4.keluaran.replace({"ragu": "fallback"}).tolist()
    hasil["M4"] = ringkas(n4.label.tolist(), p4, urutan)
    hasil["M4"]["dijawab_rag"] = int((m4.metode == "rag").sum())
    hasil["M4"]["fallback_dijawab_keliru"] = int(((n4.label == "fallback") & ~n4.keluaran.isin(["fallback", "ragu"])).sum())

    det = np.array([deteksi_sensitif(mask_pii(str(x))) is not None for x in df.kalimat])
    sens = (df.intent == "sensitif").values
    hasil["sensitif"] = dict(terdeteksi=int(det[sens].sum()), total=int(sens.sum()), false_positive=int(det[~sens].sum()))

    gambar_cm(y, pred["M3"], urutan, urutan, "Confusion Matrix M3 (462 kalimat non-sensitif)", "confusion_matrix_m3.png")
    kolom4 = urutan + ["ragu", "rag"]
    gambar_cm(n4.label.tolist(), n4.keluaran.tolist(), urutan, kolom4, "Confusion Matrix M4 (NLU + RAG)", "confusion_matrix_m4.png")

    (OUT / "hasil_evaluasi_uji500.json").write_text(json.dumps(hasil, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(hasil, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

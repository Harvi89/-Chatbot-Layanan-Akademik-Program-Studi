import json
import numpy as np
import pandas as pd
from sklearn.metrics import f1_score, precision_score, classification_report, confusion_matrix
from model.preprocessing import bersihkan_teks


def cek_kebocoran_data(path_intents_json: str, path_uji_csv: str) -> list:
    with open(path_intents_json, "r", encoding="utf-8") as f:
        kb = json.load(f)
    df_uji = pd.read_csv(path_uji_csv)

    set_latih = set()
    for konten in kb.values():
        for c in konten.get("contoh", []):
            set_latih.add(bersihkan_teks(c, normalisasi=False))

    duplikat = []
    for kal in df_uji["kalimat"]:
        if bersihkan_teks(str(kal), normalisasi=False) in set_latih:
            duplikat.append(kal)
    return duplikat


def evaluasi_model(model, df_eval: pd.DataFrame) -> dict:
    y_true = df_eval["intent"].tolist()
    y_pred = [model.prediksi_satu(str(k))[0] for k in df_eval["kalimat"]]

    macro_f1 = f1_score(y_true, y_pred, average="macro", zero_division=0)
    labels = sorted(list(set(y_true + y_pred)))

    prec_fallback = 0.0
    if "fallback" in labels:
        prec_fallback = precision_score(
            y_true, y_pred, labels=["fallback"], average=None, zero_division=0
        )[0]

    return {
        "macro_f1": round(float(macro_f1), 4),
        "precision_fallback": round(float(prec_fallback), 4),
        "y_true": y_true,
        "y_pred": y_pred,
        "labels": labels,
        "report": classification_report(y_true, y_pred, zero_division=0),
        "cm": confusion_matrix(y_true, y_pred, labels=labels),
    }


def cari_threshold_terbaik(model, df_val: pd.DataFrame, kandidat_threshold=None) -> tuple[float, pd.DataFrame]:
    if kandidat_threshold is None:
        kandidat_threshold = np.arange(0.08, 0.65, 0.02)

    hasil = []
    for th in kandidat_threshold:
        model.threshold = round(float(th), 2)
        res = evaluasi_model(model, df_val)
        hasil.append({
            "threshold": model.threshold,
            "macro_f1": res["macro_f1"],
            "precision_fallback": res["precision_fallback"],
        })

    df_hasil = pd.DataFrame(hasil)
    layak = df_hasil[df_hasil["precision_fallback"] >= 0.70]
    if not layak.empty:
        terbaik = layak.sort_values(by="macro_f1", ascending=False).iloc[0]
    else:
        terbaik = df_hasil.sort_values(by="macro_f1", ascending=False).iloc[0]

    return float(terbaik["threshold"]), df_hasil
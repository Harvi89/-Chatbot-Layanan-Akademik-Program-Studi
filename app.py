"""Flask: POST /chat (pesan -> intent, skor, respons), antarmuka web, log SQLite ber-masking NIM."""
import json
import os
import random
from pathlib import Path

from flask import Flask, jsonify, render_template, request

from chatbot import llm, store
from chatbot.config import BASE_DIR, load_env
from chatbot.nlu import FALLBACK, Chatbot, load_kb
from chatbot.privacy import mask_pii
from chatbot.safety import RESPONS as RESPONS_SENSITIF
from chatbot.safety import deteksi_sensitif

CONFIG_DEFAULT = dict(method="logreg", norm=True, char=True, threshold=0.39)


def create_app(test_config=None):
    load_env()
    app = Flask(__name__)
    app.json.ensure_ascii = False

    cfg = dict(
        DB_PATH=os.environ.get("DB_PATH", str(BASE_DIR / "logs.db")),
        MAX_LEN=int(os.environ.get("MAX_LEN", "500")),
        RETENSI_HARI=int(os.environ.get("RETENSI_HARI", "90")),
        SIMPAN_PESAN=os.environ.get("SIMPAN_PESAN", "1") == "1",
        ADMIN_EMAIL=os.environ.get("ADMIN_EMAIL", "informatika@contoh.ac.id"),
    )
    cfg.update(test_config or {})
    app.config.update(cfg)

    kb = load_kb(BASE_DIR / "data" / "intents.json")
    model_cfg = dict(CONFIG_DEFAULT)
    cfg_file = BASE_DIR / "reports" / "config.json"
    if cfg_file.exists():
        model_cfg.update(json.loads(cfg_file.read_text(encoding="utf-8")))
    bot = Chatbot(kb, method=model_cfg["method"], norm=model_cfg["norm"],
                  char=model_cfg["char"], threshold=model_cfg["threshold"])

    store.init_db(app.config["DB_PATH"])
    store.hapus_kedaluwarsa(app.config["DB_PATH"], app.config["RETENSI_HARI"])

    def jawab(**kw):
        dasar = dict(intent=FALLBACK, skor=0.0, respons="", fallback=False, rute_admin=False,
                     metode="lokal", sumber=None, diperbarui=None, kontak=None)
        dasar.update(kw)
        return dasar

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/api/info")
    def info():
        return jsonify(
            llm_aktif=llm.aktif(), max_len=app.config["MAX_LEN"], retensi_hari=app.config["RETENSI_HARI"],
            topik=[dict(intent=k, label=v["label"], contoh=v["contoh"][0])
                   for k, v in kb.items() if k not in ("salam", "terima_kasih")])

    @app.post("/chat")
    def chat():
        data = request.get_json(silent=True) or {}
        pesan = data.get("pesan", data.get("message"))
        if not isinstance(pesan, str) or not pesan.strip():
            return jsonify(error="Pesan kosong. Tulis pertanyaan seputar layanan akademik."), 400
        if len(pesan) > app.config["MAX_LEN"]:
            return jsonify(error=f"Pesan terlalu panjang (maksimal {app.config['MAX_LEN']} karakter)."), 400

        masked = mask_pii(pesan.strip())  # semua proses selanjutnya memakai teks yang sudah dimasking

        # 1) pertanyaan sensitif -> manusia, pesan tidak disimpan
        kategori = deteksi_sensitif(masked)
        if kategori:
            out = jawab(intent="sensitif", respons=RESPONS_SENSITIF[kategori], rute_admin=True,
                        metode="sensitif", kontak=app.config["ADMIN_EMAIL"])
            store.simpan(app.config["DB_PATH"], "sensitif", None, "[tidak disimpan]", True, "sensitif")
            return jsonify(out)

        # 2) klasifikasi lokal
        intent, skor = bot.predict(masked)
        metode = "lokal"

        # 3) opsional: LLM memilih intent bila lokal fallback; gagal -> tetap fallback lokal
        if intent == FALLBACK and llm.aktif():
            kandidat = llm.pilih_intent(masked, {k: v["label"] for k, v in kb.items()})
            if kandidat and kandidat != FALLBACK:
                intent, metode = kandidat, "llm"

        if intent == FALLBACK:
            out = jawab(skor=round(skor, 4), fallback=True, rute_admin=True, metode=metode,
                        kontak=app.config["ADMIN_EMAIL"],
                        respons="Maaf, saya belum memahami pertanyaan itu. Silakan hubungi admin prodi.")
        else:
            item = kb[intent]
            out = jawab(intent=intent, skor=round(skor, 4), metode=metode,
                        respons=random.choice(item["respons"]),
                        sumber=item.get("sumber"), diperbarui=item.get("diperbarui"))

        store.simpan(app.config["DB_PATH"], out["intent"], out["skor"],
                     masked if app.config["SIMPAN_PESAN"] else None, out["rute_admin"], metode)
        return jsonify(out)

    return app


if __name__ == "__main__":
    create_app().run(host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", "5000")),
                     debug=os.environ.get("FLASK_DEBUG", "0") == "1")

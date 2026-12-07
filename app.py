"""Flask: portal akademik, POST /chat, sesi percakapan, idle/auto-tutup, riwayat read-only, log ber-masking NIM."""
import json
import math
import os
import random
import secrets
import time

from flask import Flask, g, jsonify, render_template, request

from chatbot import llm, sesi, store
from chatbot.config import BASE_DIR, load_env
from chatbot.nlu import FALLBACK, Chatbot, load_kb
from chatbot.privacy import mask_pii
from chatbot.safety import RESPONS as RESPONS_SENSITIF
from chatbot.safety import deteksi_sensitif

CONFIG_DEFAULT = dict(method="logreg", norm=True, char=True, threshold=0.39)
TIDAK_DISIMPAN = "[tidak disimpan]"


def create_app(test_config=None):
    load_env()
    app = Flask(__name__)
    app.json.ensure_ascii = False

    admin_email = os.environ.get("ADMIN_EMAIL", "informatika@contoh.ac.id")
    cfg = dict(
        DB_PATH=os.environ.get("DB_PATH", str(BASE_DIR / "logs.db")),
        MAX_LEN=int(os.environ.get("MAX_LEN", "500")),
        RETENSI_HARI=int(os.environ.get("RETENSI_HARI", "90")),
        SIMPAN_PESAN=os.environ.get("SIMPAN_PESAN", "1") == "1",
        ADMIN_EMAIL=admin_email,
        ADMIN_CHAT_URL=os.environ.get("ADMIN_CHAT_URL") or f"mailto:{admin_email}",
        IDLE_DETIK=int(os.environ.get("IDLE_DETIK", "300")),    # 5 menit tanpa pesan -> "masih di sini?"
        TUTUP_DETIK=int(os.environ.get("TUTUP_DETIK", "60")),   # 1 menit tanpa respons -> sesi ditutup
    )
    cfg.update(test_config or {})
    app.config.update(cfg)
    DB = lambda: app.config["DB_PATH"]  # noqa: E731

    kb = load_kb(BASE_DIR / "data" / "intents.json")
    model_cfg = dict(CONFIG_DEFAULT)
    cfg_file = BASE_DIR / "reports" / "config.json"
    if cfg_file.exists():
        model_cfg.update(json.loads(cfg_file.read_text(encoding="utf-8")))
    bot = Chatbot(kb, method=model_cfg["method"], norm=model_cfg["norm"],
                  char=model_cfg["char"], threshold=model_cfg["threshold"])

    store.init_db(DB())
    sesi.init_db(DB())

    # ---- retensi log + riwayat (saat start, lalu paling cepat sekali per jam) ----
    bersih = {"t": None}

    def bersihkan(paksa=False):
        if not paksa and bersih["t"] is not None and time.monotonic() - bersih["t"] < 3600:
            return
        bersih["t"] = time.monotonic()
        store.hapus_kedaluwarsa(DB(), app.config["RETENSI_HARI"])
        sesi.hapus_kedaluwarsa(DB(), app.config["RETENSI_HARI"])

    bersihkan(paksa=True)

    # ---- identitas browser lewat cookie acak (tanpa login) ----
    @app.before_request
    def kenali_browser():
        if request.endpoint == "static":
            return
        token = request.cookies.get("bid", "")
        if not (16 <= len(token) <= 64):
            token = secrets.token_urlsafe(24)
            g.bid_baru = token
        g.browser = sesi.hash_browser(token)
        bersihkan()

    @app.after_request
    def pasang_cookie(resp):
        token = getattr(g, "bid_baru", None)
        if token:
            resp.set_cookie("bid", token, max_age=app.config["RETENSI_HARI"] * 86400, httponly=True,
                            samesite="Lax", secure=request.is_secure)
        return resp

    def milik(sesi_id):
        """Sesi hanya boleh diakses browser pemiliknya."""
        if not isinstance(sesi_id, int) or isinstance(sesi_id, bool):
            return None
        s = sesi.ambil(DB(), sesi_id)
        return s if s is not None and s["browser"] == g.browser else None

    def periksa(sesi_id, now):
        return sesi.periksa(DB(), sesi_id, now, app.config["IDLE_DETIK"], app.config["TUTUP_DETIK"])

    def status_dict(s, now, muat=False):
        if s["status"] != "aktif":
            return dict(status="ditutup", sesi_id=s["id"], alasan=s["alasan"], menunggu=False,
                        pesan_penutup=sesi.pesan_terakhir_bot(DB(), s["id"]))
        d = dict(status="aktif", sesi_id=s["id"], menunggu=bool(s["menunggu_sejak"]),
                 sisa_detik=None, sisa_idle_detik=None)
        if s["menunggu_sejak"]:
            lewat = (now - sesi.parse(s["menunggu_sejak"])).total_seconds()
            d["sisa_detik"] = max(0, math.ceil(app.config["TUTUP_DETIK"] - lewat))
        else:
            lewat = (now - sesi.parse(s["aktivitas_terakhir"])).total_seconds()
            d["sisa_idle_detik"] = max(0, math.ceil(app.config["IDLE_DETIK"] - lewat))
        if muat:
            d["pesan"] = [dict(peran=p["peran"], teks=p["teks"], intent=p["intent"])
                          for p in sesi.pesan_sesi(DB(), s["id"])]
        return d

    def jawab(**kw):
        dasar = dict(intent=FALLBACK, skor=0.0, respons="", fallback=False, rute_admin=False,
                     metode="lokal", sumber=None, diperbarui=None, kontak=None,
                     tombol=[], chat_admin_url=None, sesi_id=None)
        dasar.update(kw)
        return dasar

    # ---- halaman ----
    @app.get("/")
    def portal():
        """Portal akademik statis, terbuka tanpa login; chatbot dibuka lewat tombol Chatbot FAQ."""
        return render_template("portal.html")

    @app.get("/chatbot")
    def chatbot_halaman_penuh():
        return render_template("index.html")

    @app.get("/api/info")
    def info():
        return jsonify(
            llm_aktif=llm.aktif(), max_len=app.config["MAX_LEN"], retensi_hari=app.config["RETENSI_HARI"],
            idle_detik=app.config["IDLE_DETIK"], tutup_detik=app.config["TUTUP_DETIK"],
            topik=[dict(intent=k, label=v["label"], contoh=v["contoh"][0])
                   for k, v in kb.items() if k not in ("salam", "terima_kasih")])

    # ---- chat ----
    @app.post("/chat")
    def chat():
        data = request.get_json(silent=True) or {}
        pesan = data.get("pesan", data.get("message"))
        if not isinstance(pesan, str) or not pesan.strip():
            return jsonify(error="Pesan kosong. Tulis pertanyaan seputar layanan akademik."), 400
        if len(pesan) > app.config["MAX_LEN"]:
            return jsonify(error=f"Pesan terlalu panjang (maksimal {app.config['MAX_LEN']} karakter)."), 400

        now = sesi.sekarang()
        sid = data.get("sesi_id")
        if sid is not None:
            s = milik(sid)
            if s is None:
                return jsonify(error="Sesi tidak ditemukan."), 404
            s = periksa(s["id"], now)
            if s["status"] != "aktif":  # sesi terkunci: tidak bisa dilanjutkan
                return jsonify(error="Sesi sudah ditutup dan tidak bisa dilanjutkan. Mulai percakapan baru.",
                               sesi_ditutup=True, **status_dict(s, now)), 409
        else:
            s = sesi.aktif(DB(), g.browser)
            if s is not None:
                s = periksa(s["id"], now)
            if s is None or s["status"] != "aktif":
                s = sesi.ambil(DB(), sesi.buat(DB(), g.browser, now))

        masked = mask_pii(pesan.strip())  # semua proses selanjutnya memakai teks yang sudah dimasking

        # 1) pertanyaan sensitif -> manusia; pesan tidak disimpan; tombol [Chat Admin] [Tutup Percakapan]
        kategori = deteksi_sensitif(masked)
        if kategori:
            out = jawab(intent="sensitif", rute_admin=True, metode="sensitif", kontak=app.config["ADMIN_EMAIL"],
                        respons="Pertanyaan ini tidak bisa dijawab chatbot. " + RESPONS_SENSITIF[kategori],
                        tombol=["chat_admin", "tutup"], chat_admin_url=app.config["ADMIN_CHAT_URL"])
            store.simpan(DB(), "sensitif", None, TIDAK_DISIMPAN, True, "sensitif")
        else:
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
            store.simpan(DB(), out["intent"], out["skor"],
                         masked if app.config["SIMPAN_PESAN"] else None, out["rute_admin"], metode)

        # riwayat sesi (read-only bagi pengguna); pesan sensitif tidak disimpan
        simpan_teks = masked if (not kategori and app.config["SIMPAN_PESAN"]) else TIDAK_DISIMPAN
        sesi.catat(DB(), s["id"], "user", simpan_teks, None, now)
        sesi.catat(DB(), s["id"], "bot", out["respons"], out["intent"], now)
        sesi.sentuh(DB(), s["id"], now)
        out["sesi_id"] = s["id"]
        return jsonify(out)

    # ---- sesi ----
    @app.get("/sesi/status")
    def sesi_status():
        now = sesi.sekarang()
        sid = request.args.get("sesi_id", type=int)
        s = milik(sid) if sid else sesi.aktif(DB(), g.browser)
        if s is None:
            return jsonify(status="kosong", sesi_id=None, menunggu=False)
        s = periksa(s["id"], now)
        return jsonify(status_dict(s, now, muat=request.args.get("muat") == "1"))

    @app.post("/sesi/baru")
    def sesi_baru():
        now = sesi.sekarang()
        s = sesi.aktif(DB(), g.browser)
        if s is not None:
            s = periksa(s["id"], now)
        if s is None or s["status"] != "aktif":
            s = sesi.ambil(DB(), sesi.buat(DB(), g.browser, now))
        return jsonify(status="aktif", sesi_id=s["id"]), 201

    @app.post("/sesi/tutup")
    def sesi_tutup():
        data = request.get_json(silent=True) or {}
        s = milik(data.get("sesi_id"))
        if s is None:
            return jsonify(error="Sesi tidak ditemukan."), 404
        alasan = data.get("alasan") if data.get("alasan") in sesi.ALASAN_BOLEH_DARI_KLIEN else "pengguna"
        sesi.tutup(DB(), s["id"], alasan, sesi.sekarang(), sesi.TEKS_TUTUP_PENGGUNA)
        return jsonify(status_dict(sesi.ambil(DB(), s["id"]), sesi.sekarang()))

    @app.post("/sesi/lanjut")
    def sesi_lanjut():
        data = request.get_json(silent=True) or {}
        s = milik(data.get("sesi_id"))
        if s is None:
            return jsonify(error="Sesi tidak ditemukan."), 404
        now = sesi.sekarang()
        s = periksa(s["id"], now)
        if s["status"] != "aktif":
            return jsonify(error="Sesi sudah ditutup.", **status_dict(s, now)), 409
        sesi.catat(DB(), s["id"], "user", "Ya, lanjut", None, now)
        sesi.catat(DB(), s["id"], "bot", sesi.TEKS_LANJUT, "lanjut", now)
        sesi.sentuh(DB(), s["id"], now)
        return jsonify(status="aktif", sesi_id=s["id"], respons=sesi.TEKS_LANJUT)

    # ---- riwayat (read-only, per browser) ----
    @app.get("/riwayat")
    def riwayat():
        return jsonify(retensi_hari=app.config["RETENSI_HARI"], sesi=sesi.daftar_riwayat(DB(), g.browser))

    @app.get("/riwayat/<int:sesi_id>")
    def riwayat_detail(sesi_id):
        s = milik(sesi_id)
        if s is None:
            return jsonify(error="Riwayat tidak ditemukan."), 404
        s = periksa(s["id"], sesi.sekarang())
        return jsonify(sesi=dict(id=s["id"], mulai=s["mulai"], selesai=s["selesai"],
                                 status=s["status"], alasan=s["alasan"]),
                       pesan=sesi.pesan_sesi(DB(), s["id"]), hanya_baca=True)

    return app


if __name__ == "__main__":
    create_app().run(host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", "5000")),
                     debug=os.environ.get("FLASK_DEBUG", "0") == "1")

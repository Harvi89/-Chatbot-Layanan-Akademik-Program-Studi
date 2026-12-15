"""Flask: portal akademik tanpa login, POST /chat, sesi percakapan (idle, auto-tutup, riwayat read-only),
umpan balik jawaban, dan log SQLite ber-masking NIM."""
import json
import math
import os
import random
import re
import secrets
import time

from flask import Flask, g, jsonify, render_template, request

from chatbot import llm, rag, sesi, store
from chatbot.config import BASE_DIR, load_env
from chatbot.nlu import FALLBACK, Chatbot, load_kb
from chatbot.privacy import mask_pii
from chatbot.safety import RESPONS as RESPONS_SENSITIF
from chatbot.safety import deteksi_sensitif
from model.preprocessing import bersihkan_teks

CONFIG_DEFAULT = dict(method="logreg", norm=True, char=True, threshold=0.39)
TIDAK_DISIMPAN = "[tidak disimpan]"
BUKAN_TOPIK = ("salam", "terima_kasih", "sensitif")  # tidak tampil sebagai topik dan tidak ditawarkan ke LLM


# Nama tampilan topik. load_kb() membuat label otomatis ("Krs", "Ukt"), jadi singkatan dibetulkan di sini.
# Bila sebuah intent di intents.json punya kunci "label" sendiri, kunci itu yang dipakai.
LABEL_TOPIK = {
    "jadwal": "Jadwal kuliah", "krs": "KRS", "ukt": "UKT", "cuti": "Cuti akademik", "skripsi": "Skripsi",
    "beasiswa": "Beasiswa", "transkrip": "Transkrip & KHS", "kontak": "Kontak admin prodi",
    "wisuda": "Wisuda & yudisium", "magang_pkl": "Magang / PKL", "surat_aktif_kuliah": "Surat aktif kuliah",
    "perwalian": "Perwalian & dosen PA",
}


def cari_kb():
    """intents.json boleh di folder utama (susunan repo ini) atau di data/."""
    for p in (BASE_DIR / "data" / "intents.json", BASE_DIR / "intents.json"):
        if p.exists():
            return p
    raise FileNotFoundError("intents.json tidak ditemukan (cari di data/ dan folder utama)")


def bersih(v):
    """Nilai '-' atau kosong pada intents.json berarti tidak ada."""
    return None if v in (None, "", "-") else v


def pilih_respons(item, teks):
    """Pakai sub_respons bila kata kuncinya muncul di pertanyaan; selain itu salah satu respons umum."""
    t = teks.lower()
    for sub in item.get("sub_respons", []):
        if any(re.search(r"\b" + re.escape(k.lower()), t) for k in sub.get("kata_kunci", [])):
            return sub["jawaban"]
    return random.choice(item["respons"])


def create_app(test_config=None):
    load_env()
    app = Flask(__name__)
    app.json.ensure_ascii = False

    admin_email = os.environ.get("ADMIN_EMAIL", "informatika@contoh.ac.id")
    cfg = dict(
        DB_PATH=os.environ.get("DB_PATH", str(BASE_DIR / "logs.db")),
        MAX_LEN=int(os.environ.get("MAX_LEN", "500")),
        RETENSI_HARI=int(os.environ.get("RETENSI_HARI", "30")),   # sama dengan docs/kebijakan_privasi.md
        SIMPAN_PESAN=os.environ.get("SIMPAN_PESAN", "1") == "1",
        ADMIN_EMAIL=admin_email,
        ADMIN_CHAT_URL=os.environ.get("ADMIN_CHAT_URL") or f"mailto:{admin_email}",
        IDLE_DETIK=int(os.environ.get("IDLE_DETIK", "300")),    # 5 menit tanpa pesan -> "masih di sini?"
        TUTUP_DETIK=int(os.environ.get("TUTUP_DETIK", "60")),   # 1 menit tanpa respons -> sesi ditutup
        # Tautan "Sumber" di setiap jawaban. Kosongkan (SUMBER_URL=) untuk memakai tautan per intent dari intents.json.
        SUMBER_URL=os.environ.get("SUMBER_URL", "https://informatika.ft.unp.ac.id"),
        # Skor di antara ambang fallback dan AMBANG_YAKIN = "zona ragu": bot bertanya balik, tidak menebak.
        AMBANG_YAKIN=float(os.environ["AMBANG_YAKIN"]) if os.environ.get("AMBANG_YAKIN") else None,
        # RAG: cari potongan jawaban di knowledge base + dokumen bila klasifier fallback / ragu.
        RAG_AKTIF=os.environ.get("RAG_AKTIF", "1") == "1",
        RAG_AMBANG=float(os.environ.get("RAG_AMBANG", "0.12")),
        RAG_CAKUPAN=float(os.environ.get("RAG_CAKUPAN", "0.5")),
        RAG_TOP_K=int(os.environ.get("RAG_TOP_K", "3")),
        RAG_DOKUMEN=os.environ.get("RAG_DOKUMEN", "knowledge,docs/kebijakan_privasi.md"),  # berkas/folder, pisah koma
    )
    cfg.update(test_config or {})
    app.config.update(cfg)
    DB = lambda: app.config["DB_PATH"]  # noqa: E731

    kb_path = cari_kb()
    kb = load_kb(kb_path)
    mentah = json.loads(kb_path.read_text(encoding="utf-8"))
    for k, v in kb.items():
        if "label" not in mentah.get(k, {}) and k in LABEL_TOPIK:
            v["label"] = LABEL_TOPIK[k]
    model_cfg = dict(CONFIG_DEFAULT)
    cfg_file = BASE_DIR / "reports" / "config.json"
    if cfg_file.exists():
        model_cfg.update(json.loads(cfg_file.read_text(encoding="utf-8")))
    bot = Chatbot(kb, method=model_cfg["method"], norm=model_cfg["norm"],
                  char=model_cfg["char"], threshold=model_cfg["threshold"])
    daftar_llm = {k: v["label"] for k, v in kb.items() if k != "sensitif"}
    if app.config["AMBANG_YAKIN"] is None:
        app.config["AMBANG_YAKIN"] = float(model_cfg.get("ambang_yakin", 0.40))

    def kandidat_topik(teks, intent_utama, k=3):
        """Tiga topik paling mungkin (untuk tombol saran). Bila model tidak punya probabilitas, hanya topik utama."""
        try:
            e = bot.engine
            vec = e.vectorizer.transform([bersihkan_teks(teks, e.gunakan_normalisasi)])
            urut = sorted(zip(e.clf.classes_, e.clf.predict_proba(vec)[0]), key=lambda x: -x[1])
            hasil = [str(i) for i, _ in urut if str(i) not in BUKAN_TOPIK][:k]
        except Exception:
            hasil = [intent_utama] if intent_utama not in BUKAN_TOPIK else []
        return [dict(intent=i, label=kb[i]["label"], contoh=kb[i]["contoh"][0]) for i in hasil if i in kb]

    # ---- RAG: indeks dari knowledge base + dokumen tambahan ----
    retriever = None
    if app.config["RAG_AKTIF"]:
        potongan = rag.potongan_dari_kb(kb, abaikan=BUKAN_TOPIK, sumber_url=app.config["SUMBER_URL"] or None)
        for j in filter(None, (x.strip() for x in app.config["RAG_DOKUMEN"].split(","))):
            potongan += rag.potongan_dari_jalur(BASE_DIR / j)
        retriever = rag.Retriever(potongan, ambang=app.config["RAG_AMBANG"], k=app.config["RAG_TOP_K"],
                                  cakupan_min=app.config["RAG_CAKUPAN"])
        if not retriever.siap:
            retriever = None
    app.extensions["retriever"] = retriever

    def jawab_rag(teks):
        """Jawaban dari dokumen (RAG) atau None bila tidak ada dasar yang cukup kuat."""
        if retriever is None:
            return None
        hasil = retriever.cari(teks)
        if not hasil:
            return None
        metode, jawaban = "rag", None
        if llm.aktif():
            g = llm.jawab_rag(teks, [(p.judul, p.teks) for p, _ in hasil])
            if g == llm.TIDAK_CUKUP:
                return None            # LLM menilai dokumen tidak memuat jawabannya
            if g:
                metode, jawaban = "rag-llm", g
        jawaban = jawaban or rag.jawaban_ekstraktif(hasil)
        utama = hasil[0][0]
        intent = utama.intent if utama.intent in kb else "rag"
        return jawab(intent=intent, skor=round(hasil[0][1], 4), metode=metode, respons=jawaban,
                     sumber=utama.sumber, diperbarui=utama.diperbarui, rujukan=rag.rujukan(hasil))

    store.init_db(DB())
    sesi.init_db(DB())

    # ---- retensi log + riwayat (saat start, lalu paling cepat sekali per jam) ----
    bersih_state = {"t": None}

    def bersihkan(paksa=False):
        t = bersih_state["t"]
        if not paksa and t is not None and time.monotonic() - t < 3600:
            return
        bersih_state["t"] = time.monotonic()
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
                     tombol=[], chat_admin_url=None, sesi_id=None, saran=[], rujukan=[])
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
            llm_aktif=llm.aktif(), rag_aktif=retriever is not None, rag_potongan=len(retriever) if retriever else 0,
            max_len=app.config["MAX_LEN"], retensi_hari=app.config["RETENSI_HARI"],
            idle_detik=app.config["IDLE_DETIK"], tutup_detik=app.config["TUTUP_DETIK"],
            topik=[dict(intent=k, label=v["label"], contoh=v["contoh"][0])
                   for k, v in kb.items() if k not in BUKAN_TOPIK])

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
                kandidat = llm.pilih_intent(masked, daftar_llm)
                if kandidat and kandidat != FALLBACK:
                    intent, metode = kandidat, "llm"
            saran = []
            if intent not in (FALLBACK,) and intent in kb and skor < app.config["AMBANG_YAKIN"]:
                saran = kandidat_topik(masked, intent)   # tidak cukup yakin: tanya balik
            # 3b) RAG: klasifier fallback/ragu -> cari jawaban di knowledge base dan dokumen
            rag_out = jawab_rag(masked) if (saran or intent == FALLBACK or intent not in kb) else None
            if rag_out:
                out, metode = rag_out, rag_out["metode"]
            elif saran:
                out = jawab(intent="ragu", skor=round(skor, 4), metode=metode, saran=saran,
                            kontak=app.config["ADMIN_EMAIL"], chat_admin_url=app.config["ADMIN_CHAT_URL"],
                            respons="Saya kurang yakin dengan maksud pertanyaan Anda. Apakah salah satu topik ini "
                                    "yang Anda maksud? Jika bukan, silakan hubungi admin prodi.")
            elif intent == FALLBACK or intent not in kb:
                out = jawab(skor=round(skor, 4), fallback=True, rute_admin=True, metode=metode,
                            kontak=app.config["ADMIN_EMAIL"],
                            respons="Maaf, saya belum memahami pertanyaan itu. Silakan hubungi admin prodi.")
            else:
                item = kb[intent]
                ada_sumber = bersih(item.get("sumber")) is not None   # salam/terima kasih tidak punya sumber
                sumber = (app.config["SUMBER_URL"] or bersih(item.get("sumber"))) if ada_sumber else None
                out = jawab(intent=intent, skor=round(skor, 4), metode=metode,
                            respons=pilih_respons(item, masked),
                            sumber=sumber, diperbarui=bersih(item.get("diperbarui")))
            store.simpan(DB(), out["intent"], out["skor"],
                         masked if app.config["SIMPAN_PESAN"] else None, out["rute_admin"], metode)

        # riwayat sesi (read-only bagi pengguna); pesan sensitif tidak disimpan
        simpan_teks = masked if (not kategori and app.config["SIMPAN_PESAN"]) else TIDAK_DISIMPAN
        sesi.catat(DB(), s["id"], "user", simpan_teks, None, now)
        sesi.catat(DB(), s["id"], "bot", out["respons"], out["intent"], now)
        sesi.sentuh(DB(), s["id"], now)
        out["sesi_id"] = s["id"]
        return jsonify(out)

    # ---- umpan balik jawaban (jempol) ----
    @app.post("/umpan-balik")
    def umpan_balik():
        data = request.get_json(silent=True) or {}
        intent, nilai = data.get("intent"), data.get("nilai")
        if nilai not in (1, -1) or isinstance(nilai, bool):
            return jsonify(error="Nilai harus 1 (membantu) atau -1 (kurang membantu)."), 400
        if intent not in (FALLBACK, "rag") and intent not in kb:
            return jsonify(error="Intent tidak dikenal."), 400
        store.simpan_umpan_balik(DB(), intent, nilai)
        return jsonify(status="ok"), 201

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

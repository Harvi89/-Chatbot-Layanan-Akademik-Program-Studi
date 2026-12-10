"""Integrasi API LLM (OPSIONAL). LLM hanya dipakai sebagai pendapat kedua untuk MEMILIH intent
saat klasifikasi lokal berujung fallback. Jawaban tetap diambil dari knowledge base resmi.
Gagal apa pun (key salah, jaringan mati, balasan aneh) -> None, lalu fallback lokal tetap menjawab."""
import json
import os
import urllib.request

API_URL = "https://api.anthropic.com/v1/messages"


def aktif() -> bool:
    return os.environ.get("USE_LLM", "0") == "1" and bool(os.environ.get("ANTHROPIC_API_KEY"))


def pilih_intent(pesan_termasking: str, daftar_intent: dict):
    """daftar_intent: {nama_intent: label}. Mengembalikan nama intent atau None."""
    if not aktif():
        return None
    sistem = ("Kamu pengklasifikasi pertanyaan layanan akademik prodi. Pilih SATU intent dari daftar yang paling "
              "sesuai, atau jawab fallback jika pertanyaan di luar layanan akademik. Balas hanya dengan nama intent.\n"
              + "\n".join(f"- {k}: {v}" for k, v in daftar_intent.items()))
    body = json.dumps({
        "model": os.environ.get("LLM_MODEL", "claude-haiku-5-5"),
        "max_tokens": 20,
        "system": sistem,
        "messages": [{"role": "user", "content": pesan_termasking}],
    }).encode("utf-8")
    req = urllib.request.Request(API_URL, data=body, method="POST", headers={
        "content-type": "application/json",
        "x-api-key": os.environ["ANTHROPIC_API_KEY"],
        "anthropic-version": "2023-06-01",
    })
    try:
        with urllib.request.urlopen(req, timeout=float(os.environ.get("LLM_TIMEOUT", "8"))) as r:
            data = json.loads(r.read().decode("utf-8"))
        jawaban = data["content"][0]["text"].strip().lower()
    except Exception:
        return None
    return jawaban if jawaban in daftar_intent else None

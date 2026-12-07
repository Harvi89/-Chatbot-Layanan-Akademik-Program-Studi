"""Sesi percakapan per browser (cookie acak, di-hash), riwayat read-only, idle, auto-tutup, retensi.

Status sesi: 'aktif' -> 'ditutup' (alasan: pengguna | sensitif | auto). Sesi yang sudah ditutup terkunci:
tidak bisa menerima pesan baru, hanya bisa dibaca lewat riwayat. Waktu idle ditentukan SERVER (lazy), jadi
tetap benar walau tab browser tertidur atau ditutup."""
import hashlib
import sqlite3
from datetime import datetime, timedelta, timezone

TEKS_IDLE = "Apakah Anda masih di sini? Ada yang bisa dibantu lagi?"
TEKS_LANJUT = "Baik, silakan lanjutkan pertanyaan Anda."
TEKS_TUTUP_PENGGUNA = "Percakapan ditutup. Terima kasih, silakan mulai percakapan baru kapan saja."
TEKS_TUTUP_AUTO = ("Sesi ditutup otomatis karena tidak ada respons. "
                   "Terima kasih, silakan mulai percakapan baru kapan saja.")
ALASAN_BOLEH_DARI_KLIEN = {"pengguna", "sensitif"}


def _conn(path):
    c = sqlite3.connect(path)
    c.row_factory = sqlite3.Row
    return c


def sekarang():
    return datetime.now(timezone.utc)


def iso(dt):
    return dt.isoformat(timespec="seconds")


def parse(s):
    return datetime.fromisoformat(s)


def hash_browser(token: str) -> str:
    """Yang disimpan di database hanya hash dari cookie, bukan cookie-nya."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def init_db(path):
    with _conn(path) as c:
        c.execute("""CREATE TABLE IF NOT EXISTS sesi (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            browser TEXT NOT NULL,
            mulai TEXT NOT NULL,
            aktivitas_terakhir TEXT NOT NULL,
            menunggu_sejak TEXT,
            status TEXT NOT NULL DEFAULT 'aktif',
            selesai TEXT,
            alasan TEXT)""")
        c.execute("""CREATE TABLE IF NOT EXISTS pesan (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sesi_id INTEGER NOT NULL,
            waktu TEXT NOT NULL,
            peran TEXT NOT NULL,
            teks TEXT,
            intent TEXT)""")
        c.execute("CREATE INDEX IF NOT EXISTS ix_sesi_browser ON sesi(browser)")
        c.execute("CREATE INDEX IF NOT EXISTS ix_pesan_sesi ON pesan(sesi_id)")


def buat(path, browser, now):
    with _conn(path) as c:
        cur = c.execute("INSERT INTO sesi (browser, mulai, aktivitas_terakhir) VALUES (?,?,?)",
                        (browser, iso(now), iso(now)))
        return cur.lastrowid


def ambil(path, sesi_id):
    with _conn(path) as c:
        return c.execute("SELECT * FROM sesi WHERE id=?", (sesi_id,)).fetchone()


def aktif(path, browser):
    with _conn(path) as c:
        return c.execute("SELECT * FROM sesi WHERE browser=? AND status='aktif' ORDER BY id DESC LIMIT 1",
                         (browser,)).fetchone()


def catat(path, sesi_id, peran, teks, intent, now):
    with _conn(path) as c:
        c.execute("INSERT INTO pesan (sesi_id, waktu, peran, teks, intent) VALUES (?,?,?,?,?)",
                  (sesi_id, iso(now), peran, teks, intent))


def sentuh(path, sesi_id, now):
    """Ada aktivitas pengguna: reset hitungan idle dan batalkan pertanyaan 'masih di sini?'."""
    with _conn(path) as c:
        c.execute("UPDATE sesi SET aktivitas_terakhir=?, menunggu_sejak=NULL WHERE id=? AND status='aktif'",
                  (iso(now), sesi_id))


def tutup(path, sesi_id, alasan, now, teks):
    with _conn(path) as c:
        cur = c.execute("UPDATE sesi SET status='ditutup', selesai=?, alasan=?, menunggu_sejak=NULL "
                        "WHERE id=? AND status='aktif'", (iso(now), alasan, sesi_id))
        if cur.rowcount:
            c.execute("INSERT INTO pesan (sesi_id, waktu, peran, teks, intent) VALUES (?,?,?,?,?)",
                      (sesi_id, iso(now), "bot", teks, "tutup"))


def periksa(path, sesi_id, now, idle, tunggu):
    """Terapkan transisi waktu secara lazy: idle -> tanya 'masih di sini?' -> auto-tutup."""
    s = ambil(path, sesi_id)
    if s is None or s["status"] != "aktif":
        return s
    if not s["menunggu_sejak"]:
        batas = parse(s["aktivitas_terakhir"]) + timedelta(seconds=idle)
        if now >= batas:
            with _conn(path) as c:
                c.execute("UPDATE sesi SET menunggu_sejak=? WHERE id=?", (iso(batas), sesi_id))
            catat(path, sesi_id, "bot", TEKS_IDLE, "idle", batas)
            s = ambil(path, sesi_id)
    if s["menunggu_sejak"] and now >= parse(s["menunggu_sejak"]) + timedelta(seconds=tunggu):
        tutup(path, sesi_id, "auto", now, TEKS_TUTUP_AUTO)
        s = ambil(path, sesi_id)
    return s


def pesan_sesi(path, sesi_id):
    with _conn(path) as c:
        return [dict(r) for r in c.execute(
            "SELECT waktu, peran, teks, intent FROM pesan WHERE sesi_id=? ORDER BY id", (sesi_id,))]


def pesan_terakhir_bot(path, sesi_id):
    with _conn(path) as c:
        r = c.execute("SELECT teks FROM pesan WHERE sesi_id=? AND peran='bot' ORDER BY id DESC LIMIT 1",
                      (sesi_id,)).fetchone()
    return r["teks"] if r else None


def daftar_riwayat(path, browser, batas=50):
    with _conn(path) as c:
        rows = c.execute("""
            SELECT s.id, s.mulai, s.selesai, s.status, s.alasan,
              (SELECT COUNT(*) FROM pesan p WHERE p.sesi_id=s.id AND p.peran='user') AS jumlah_pertanyaan,
              (SELECT teks FROM pesan p WHERE p.sesi_id=s.id AND p.peran='user'
                 AND p.teks != '[tidak disimpan]' ORDER BY p.id LIMIT 1) AS judul
            FROM sesi s
            WHERE s.browser=? AND EXISTS (SELECT 1 FROM pesan p WHERE p.sesi_id=s.id)
            ORDER BY s.id DESC LIMIT ?""", (browser, batas)).fetchall()
    return [dict(r) for r in rows]


def hapus_kedaluwarsa(path, hari):
    """Retensi riwayat: hapus sesi (dan pesannya) yang aktivitas terakhirnya lebih lama dari `hari`."""
    batas = iso(sekarang() - timedelta(days=hari))
    with _conn(path) as c:
        c.execute("DELETE FROM pesan WHERE sesi_id IN (SELECT id FROM sesi WHERE aktivitas_terakhir < ?)", (batas,))
        return c.execute("DELETE FROM sesi WHERE aktivitas_terakhir < ?", (batas,)).rowcount

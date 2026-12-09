"""Log SQLite: waktu, intent, skor, pesan yang sudah dimasking. Ada masa retensi."""
import sqlite3
from datetime import datetime, timedelta, timezone


def _conn(path):
    c = sqlite3.connect(path)
    c.row_factory = sqlite3.Row
    return c


def init_db(path):
    with _conn(path) as c:
        c.execute("""CREATE TABLE IF NOT EXISTS logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            waktu TEXT NOT NULL,
            intent TEXT NOT NULL,
            skor REAL,
            pesan TEXT,
            rute_admin INTEGER NOT NULL DEFAULT 0,
            metode TEXT)""")
        c.execute("""CREATE TABLE IF NOT EXISTS umpan_balik (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            waktu TEXT NOT NULL,
            intent TEXT NOT NULL,
            nilai INTEGER NOT NULL)""")


def simpan_umpan_balik(path, intent, nilai):
    """Rating jawaban (+1 membantu, -1 kurang). Hanya intent dan nilai: tanpa teks dan tanpa identitas."""
    waktu = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with _conn(path) as c:
        c.execute("INSERT INTO umpan_balik (waktu, intent, nilai) VALUES (?,?,?)", (waktu, intent, nilai))


def simpan(path, intent, skor, pesan, rute_admin, metode):
    waktu = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with _conn(path) as c:
        c.execute("INSERT INTO logs (waktu, intent, skor, pesan, rute_admin, metode) VALUES (?,?,?,?,?,?)",
                  (waktu, intent, skor, pesan, int(rute_admin), metode))


def hapus_kedaluwarsa(path, hari):
    batas = (datetime.now(timezone.utc) - timedelta(days=hari)).isoformat(timespec="seconds")
    with _conn(path) as c:
        c.execute("DELETE FROM umpan_balik WHERE waktu < ?", (batas,))
        return c.execute("DELETE FROM logs WHERE waktu < ?", (batas,)).rowcount

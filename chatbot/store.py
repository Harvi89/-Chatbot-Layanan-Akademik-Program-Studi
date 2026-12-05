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


def simpan(path, intent, skor, pesan, rute_admin, metode):
    waktu = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with _conn(path) as c:
        c.execute("INSERT INTO logs (waktu, intent, skor, pesan, rute_admin, metode) VALUES (?,?,?,?,?,?)",
                  (waktu, intent, skor, pesan, int(rute_admin), metode))


def hapus_kedaluwarsa(path, hari):
    batas = (datetime.now(timezone.utc) - timedelta(days=hari)).isoformat(timespec="seconds")
    with _conn(path) as c:
        return c.execute("DELETE FROM logs WHERE waktu < ?", (batas,)).rowcount

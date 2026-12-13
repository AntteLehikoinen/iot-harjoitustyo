"""Paikallinen SQLite-puskuri: jokainen mittaus tallennetaan ensin tänne."""
import json
import sqlite3
import threading


class Buffer:
    def __init__(self, path):
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.lock = threading.Lock()
        with self.lock:
            self.conn.execute("PRAGMA journal_mode=WAL")
            self.conn.execute("""
                CREATE TABLE IF NOT EXISTS readings (
                    seq     INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts      TEXT NOT NULL,
                    data    TEXT NOT NULL,
                    sent    INTEGER NOT NULL DEFAULT 0,
                    sent_at TEXT
                )""")
            self.conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_unsent ON readings(sent, seq)")
            self.conn.commit()

    def add(self, ts, data):
        """Tallentaa mittauksen ja palauttaa sen järjestysnumeron (seq)."""
        with self.lock:
            cur = self.conn.execute(
                "INSERT INTO readings (ts, data) VALUES (?, ?)", (ts, json.dumps(data)))
            self.conn.commit()
            return cur.lastrowid

    def unsent(self, limit=50):
        """Palauttaa vanhimmat lähettämättömät mittaukset järjestyksessä."""
        with self.lock:
            rows = self.conn.execute(
                "SELECT seq, ts, data FROM readings WHERE sent = 0 ORDER BY seq LIMIT ?",
                (limit,)).fetchall()
        return [(seq, ts, json.loads(data)) for seq, ts, data in rows]

    def mark_sent(self, seq):
        with self.lock:
            self.conn.execute(
                "UPDATE readings SET sent = 1, sent_at = datetime('now') WHERE seq = ?", (seq,))
            self.conn.commit()

    def count_unsent(self):
        with self.lock:
            return self.conn.execute(
                "SELECT COUNT(*) FROM readings WHERE sent = 0").fetchone()[0]

    def cleanup(self, days=7):
        """Poistaa yli `days` päivää sitten lähetetyt rivit, ettei levy täyty."""
        with self.lock:
            self.conn.execute(
                "DELETE FROM readings WHERE sent = 1 AND sent_at < datetime('now', ?)",
                (f"-{days} days",))
            self.conn.commit()
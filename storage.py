"""Thread-safe SQLite review storage. All SQL is parameterised."""
import json
import sqlite3
import threading


class ReviewStore:
    def __init__(self, path=":memory:"):
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(path, check_same_thread=False)
        with self._lock:
            self._conn.execute(
                "CREATE TABLE IF NOT EXISTS reviews ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, request_id TEXT, "
                "created_at TEXT, priority TEXT, payload TEXT)")
            self._conn.commit()

    def add(self, result):
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO reviews (request_id, created_at, priority, payload) VALUES (?, ?, ?, ?)",
                (result["request_id"], result["created_at"], result["priority"], json.dumps(result)))
            self._conn.commit()
            return cur.lastrowid

    def latest(self, limit=20):
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, payload FROM reviews ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        items = []
        for row_id, payload in rows:
            item = json.loads(payload)
            item["id"] = row_id
            items.append(item)
        return items

    def count(self):
        with self._lock:
            return self._conn.execute("SELECT COUNT(*) FROM reviews").fetchone()[0]

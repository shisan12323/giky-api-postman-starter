import json
import sqlite3
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer


@contextmanager
def connect(path):
    db = sqlite3.connect(path)
    try:
        with db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS seen (event_key TEXT PRIMARY KEY, seq INTEGER NOT NULL);
                CREATE TABLE IF NOT EXISTS latest (singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
                                                  seq INTEGER NOT NULL, status TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS history (seq INTEGER PRIMARY KEY, status TEXT NOT NULL);
            """)
            yield db
    finally:
        db.close()


def record(path, event_key, status):
    with connect(path) as db:
        db.execute("BEGIN IMMEDIATE")
        prior = db.execute("SELECT seq FROM seen WHERE event_key = ?", (event_key,)).fetchone()
        if prior:
            return prior[0]
        previous = db.execute("SELECT seq FROM latest").fetchone()
        sequence = 1 if previous is None else previous[0] + 1
        db.execute("INSERT INTO seen VALUES (?, ?)", (event_key, sequence))
        db.execute("INSERT INTO history VALUES (?, ?)", (sequence, status))
        db.execute(
            "INSERT INTO latest VALUES (1, ?, ?) ON CONFLICT (singleton)"
            " DO UPDATE SET seq = excluded.seq, status = excluded.status",
            (sequence, status),
        )
        return sequence


def snapshot(path):
    with connect(path) as db:
        return db.execute("SELECT seq, status FROM latest").fetchone()


def events(path, cursor):
    with connect(path) as db:
        db.execute("BEGIN")
        latest = db.execute("SELECT seq, status FROM latest").fetchone()
        if latest is None:
            return []
        start = db.execute("SELECT min(seq) FROM history").fetchone()[0]
        if cursor == latest[0]:
            return []
        if start is None or cursor < start - 1 or cursor > latest[0]:
            return [("snapshot", *latest)]
        rows = db.execute("SELECT seq, status FROM history WHERE seq > ? ORDER BY seq", (cursor,))
        return [("progress", seq, status) for seq, status in rows]


def prune(path, keep_from):
    with connect(path) as db:
        db.execute("DELETE FROM history WHERE seq < ?", (keep_from,))


def serve(path):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/snapshot":
                current = snapshot(path)
                if current is None:
                    return self.send_error(404)
                seq, status = current
                return self.reply("application/json", json.dumps({"seq": seq, "status": status}))
            if self.path != "/events":
                return self.send_error(404)

            cursor = self.headers.get("Last-Event-ID", "0")
            if not cursor.isascii() or not cursor.isdecimal() or len(cursor) > 15:
                return self.send_error(400)
            frames = ["retry: 1000\n\n"]
            for kind, seq, status in events(path, int(cursor)):
                data = json.dumps({"seq": seq, "status": status})
                frames.append(f"id: {seq}\nevent: {kind}\ndata: {data}\n\n")
            self.reply("text/event-stream", "".join(frames))

        def reply(self, media_type, text):
            payload = text.encode()
            self.send_response(200)
            self.send_header("Content-Type", f"{media_type}; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, _message, *_args):
            pass

    return HTTPServer(("127.0.0.1", 0), Handler)

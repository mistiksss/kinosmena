"""Local standalone HTTP server. Every mutation has one SQLite transaction."""

import argparse
import hashlib
import json
import mimetypes
import re
import secrets
import sqlite3
import time
from contextlib import closing
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from festival import store
from festival.store import Problem

ROOT = Path(__file__).resolve().parent


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


class Handler(BaseHTTPRequestHandler):
    def send(
        self, body, status=200, mime="application/json; charset=utf-8", cookie=None
    ):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store" if "json" in mime else "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'",
        )
        if cookie is not None:
            self.send_header(
                "Set-Cookie",
                f"session={cookie}; HttpOnly; SameSite=Strict; Path=/; Max-Age={43200 if cookie else 0}",
            )
        self.end_headers()
        self.wfile.write(body)

    def user(self, db):
        jar = SimpleCookie(self.headers.get("Cookie", ""))
        self.token = digest(jar["session"].value if "session" in jar else "")
        row = db.execute(
            """SELECT id,name,email,role FROM sessions JOIN users ON user_id=id
                            WHERE token=? AND expires>?""",
            (self.token, time.time()),
        ).fetchone()
        return dict(row) if row else None

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/api/state":
            with closing(store.connect(self.server.db)) as db:
                db.execute("BEGIN")
                self.send(store.public(db, self.user(db)))
            return
        file = ROOT / "static" / ("index.html" if path == "/" else path[1:])
        if not re.fullmatch(r"/[a-zA-Z0-9._-]*", path) or not file.is_file():
            return self.send({}, 404)
        self.send(
            file.read_bytes(),
            mime=mimetypes.guess_type(file.name)[0] or "application/octet-stream",
        )

    def do_POST(self):
        try:
            if (
                self.headers.get_content_type() != "application/json"
                or self.headers.get("X-Kino") != "1"
            ):
                raise Problem("Требуется JSON", 403)
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 16384:
                raise Problem("Проверьте размер запроса")
            p = json.loads(self.rfile.read(size))
            if not isinstance(p, dict):
                raise Problem("Ожидается объект")
            self.cookie = None
            with closing(store.connect(self.server.db)) as db, db:
                db.execute("BEGIN IMMEDIATE")
                result = self.action(db, self.user(db), p)
            self.send(result or {"ok": True}, cookie=self.cookie)
        except Problem as e:
            self.send({"error": str(e)}, e.status)
        except sqlite3.IntegrityError:
            self.send(
                {"error": "Такая запись уже есть или ссылка недействительна"}, 409
            )
        except (
            ValueError,
            TypeError,
            KeyError,
            OverflowError,
            RecursionError,
            sqlite3.ProgrammingError,
        ):
            self.send({"error": "Проверьте поля запроса"}, 400)

    def action(self, db, user, p):
        if self.path in ("/api/login", "/api/register"):
            email = store.string(p["email"], 180).lower()
            pw = store.string(p["password"], 128)
            if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) or len(pw) < 8:
                raise Problem("Нужны email и пароль от 8 символов")
            if self.path == "/api/register":
                db.execute(
                    "INSERT INTO users(name,email,password,role) VALUES(?,?,?,'visitor')",
                    (store.string(p["name"], 50), email, store.password(pw)),
                )
            row = db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
            if not row or not secrets.compare_digest(
                row["password"], store.password(pw, row["password"].split(":")[0])
            ):
                raise Problem("Неверная почта или пароль", 401)
            self.cookie = secrets.token_urlsafe(32)
            db.execute(
                "DELETE FROM sessions WHERE token=? OR expires<=?",
                (self.token, time.time()),
            )
            db.execute(
                "INSERT INTO sessions VALUES(?,?,?)",
                (digest(self.cookie), row["id"], int(time.time()) + 43200),
            )
            return
        if not user:
            raise Problem("Войдите в аккаунт", 401)
        if self.path == "/api/logout":
            db.execute("DELETE FROM sessions WHERE token=?", (self.token,))
            self.cookie = ""
            return
        if self.path in ("/api/book", "/api/cancel") and user["role"] == "visitor":
            return store.book(
                db, user["id"], store.number(p["id"]), self.path == "/api/cancel"
            )
        if user["role"] != "admin":
            raise Problem("Только для организатора", 403)
        if self.path == "/api/save":
            return store.save(db, p["table"], p)
        if self.path == "/api/preview":
            return store.plan(db)
        if self.path == "/api/apply":
            return store.plan(db, store.string(p["token"]))
        raise Problem("Действие недоступно", 403)


def make_server(path, port=8000):
    store.init(path)
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.db = path
    return server


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--db", default=str(ROOT / "festival.sqlite"))
    args = parser.parse_args()
    with make_server(args.db, args.port) as httpd:
        print(f"http://127.0.0.1:{httpd.server_port}", flush=True)
        httpd.serve_forever()

"""Servidor local de prototipagem. Sem dependências externas."""
import secrets
from credential_guard import reject_secrets, MATERIAL
import datetime
import json
import math
import re
import sqlite3
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
SPEC = json.loads((ROOT / "blueprint.json").read_text(encoding="utf-8"))
for entity in SPEC["entities"]:
    for part in [entity, *entity["fields"]]:
        reject_secrets(part["name"])
        reject_secrets(part["label"])
reject_secrets(SPEC["title"])
ENTITIES = {e["name"]: e["fields"] for e in SPEC["entities"]}


def clean(fields, data):
    if not isinstance(data, dict) or set(data) - {f["name"] for f in fields}:
        raise ValueError
    row = {}
    for f in fields:
        value = data.get(f["name"])
        kind = f["type"]
        if isinstance(value, str):
            value = value.strip()
            if MATERIAL.search(value):
                raise ValueError
        if value is None or value == "":
            if f["required"]:
                raise ValueError
            value = None
        elif kind in ("integer", "number"):
            if type(value) not in (int, float) or abs(value) > 2**53-1 or not math.isfinite(value):
                raise ValueError
            if kind == "integer" and type(value) is not int:
                raise ValueError
        elif not isinstance(value, str) or len(value) > 500:
            raise ValueError
        elif kind == "email" and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
            raise ValueError
        elif kind == "date" and datetime.date.fromisoformat(value).isoformat() != value:
            raise ValueError
        row[f["name"]] = value
    return row


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, status, obj, html=False):
        nonce = secrets.token_hex(24)
        if html:
            obj = obj.replace(b"<script>", b'<script nonce="' + nonce.encode() + b'">')
        body = obj if html else json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", ("text/html" if html else "application/json") + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Security-Policy", "default-src 'none'; connect-src 'self'; "
                         "frame-ancestors 'none'; base-uri 'none'; form-action 'none'; "
                         "style-src 'unsafe-inline'; script-src 'nonce-" + nonce + "'")
        self.end_headers()
        self.wfile.write(body)

    def dispatch(self):
        port = self.server.server_port
        host = self.headers.get("Host")
        if self.headers.get("Sec-Fetch-Site") == "cross-site":
            return self.reply(403, "Origem inválida")
        if host not in (f"127.0.0.1:{port}", f"localhost:{port}") or (
                self.headers.get("Origin") not in (None, "http://" + host)):
            return self.reply(403, "Origem inválida")
        path = urlsplit(self.path).path
        verb = self.command
        if verb == "GET" and path == "/":
            return self.reply(200, (ROOT / "index.html").read_bytes(), True)
        if verb == "GET" and path == "/api":
            return self.reply(200, SPEC)
        route = re.fullmatch(r"/api/([a-z0-9_]+)(?:/([1-9][0-9]{0,17}))?", path)
        if not route or route[1] not in ENTITIES:
            return self.reply(404, "Rota ausente")
        name, key = route.groups()
        db = self.server.db
        if verb == "GET" and not key:
            rows = db.execute("SELECT id, body FROM records WHERE entity=? ORDER BY id", (name,))
            return self.reply(200, [dict(json.loads(body), id=i) for i, body in rows])
        if (verb == "POST" and not key) or (verb == "PUT" and key):
            if self.headers.get_content_type() != "application/json":
                return self.reply(415, "Use JSON")
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 1 <= size <= 65536:
                    raise ValueError
                row = clean(ENTITIES[name], json.loads(self.rfile.read(size)))
            except (ValueError, RecursionError):
                return self.reply(400, "Confira os campos e os tipos informados")
            with db:
                if not key:
                    result = db.execute("INSERT INTO records(entity,body) VALUES (?,?)",
                                        (name, json.dumps(row)))
                    return self.reply(201, dict(row, id=result.lastrowid))
                result = db.execute("UPDATE records SET body=? WHERE entity=? AND id=?",
                                    (json.dumps(row), name, key))
                if result.rowcount:
                    return self.reply(200, dict(row, id=int(key)))
        elif verb == "DELETE" and key:
            with db:
                if db.execute("DELETE FROM records WHERE entity=? AND id=?", (name, key)).rowcount:
                    return self.reply(200, {"removed": True})
        else:
            return self.reply(405, "Método inválido")
        return self.reply(404, "Registro ausente")

    do_GET = do_POST = do_PUT = do_DELETE = dispatch


def run(port=8000):
    with HTTPServer(("127.0.0.1", port), Handler) as server:
        server.db = sqlite3.connect(ROOT / "local.sqlite")
        server.db.execute("CREATE TABLE IF NOT EXISTS records(id INTEGER PRIMARY KEY, entity TEXT, body TEXT)")
        print(f"http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        finally:
            server.db.close()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000)
    run(parser.parse_args().port)

"""Temporary, loopback-only human review. No write routes on the public site."""

import argparse
import hashlib
import json
import secrets
import threading
import time
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import queue_art as q
import release


def cards():
    result = []
    for b in reversed(q.batches()):
        m = q.load(b)
        state = q.status(b)
        if state == "rejected":
            continue
        if state == "submitted":
            state = {"MERGED": "merged", "CLOSED": "closed"}.get(
                release.read(b / "pr.json").get("state"), "submitted"
            )
        result.append(
            {
                "id": m["id"],
                "state": state,
                "token": q.digest(b / "manifest.json"),
                "title": m["zh"]["title"],
                "en": m["title"],
                "alt": m["zh"]["alt"],
                "enAlt": m["alt"],
                "device": q.DEVICES[m["device"]],
                "contrast": m["quality"]["contrast"],
                "dark": m["dark_clock"],
                "source": m.get("source_size"),
                "rank": m.get("rank"),
                "direct": q.can_publish(b),
            }
        )
    return sorted(
        result,
        key=lambda r: (
            r["state"] != "pending",
            not r["source"],
            -int(r["id"].split("-")[1][:8]) if r["source"] else 0,
            -(r["rank"] or 0),
        ),
    )


class Review(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self):
        super().__init__(("127.0.0.1", 0), Handler)
        self.origin = "http://127.0.0.1:" + str(self.server_port)
        self.key = secrets.token_urlsafe(32)
        self.url = self.origin + "/#" + self.key
        self.worker = None
        self.last_activity = time.monotonic()

    def trigger(self):
        # Calls serialized by the queue lock. Publishing takes a separate file lock.
        if self.worker and self.worker.is_alive():
            return
        self.worker = threading.Thread(target=release.publish, daemon=False)
        self.worker.start()


class Handler(BaseHTTPRequestHandler):
    def send(self, code, data, mime="application/json"):
        raw = (
            data
            if isinstance(data, bytes)
            else json.dumps(data, ensure_ascii=False).encode()
        )
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; connect-src 'self'; img-src blob:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
        )
        self.end_headers()
        self.wfile.write(raw)

    def trusted(self):
        return "http://" + self.headers.get(
            "Host", ""
        ) == self.server.origin and secrets.compare_digest(
            self.headers.get("Authorization", "").encode(),
            ("Bearer " + self.server.key).encode(),
        )

    def do_GET(self):
        if (
            self.path == "/"
            and "http://" + self.headers.get("Host", "") == self.server.origin
        ):
            return self.send(
                200,
                Path(__file__).with_name("review.html").read_bytes(),
                "text/html; charset=utf-8",
            )
        if not self.trusted():
            return self.send(403, {})
        self.server.last_activity = time.monotonic()
        if self.path == "/queue":
            with q.locked():
                today = datetime.now(q.TZ).date().isoformat()
                last = q.STORE / "last-release.json"
                jobs = q.STORE / f"batch-{today}.json"
                return self.send(
                    200,
                    {
                        "cards": cards(),
                        "used": (q.STORE / f"release-{today}.json").exists(),
                        "active": bool(
                            self.server.worker and self.server.worker.is_alive()
                        ),
                        "report": release.read(jobs) if jobs.exists() else None,
                        "last": release.read(last) if last.exists() else None,
                    },
                )
        for b in q.batches():
            if self.path == "/image/" + b.name + "/" + q.digest(b / "manifest.json"):
                raw = (b / "original.webp").read_bytes()
                if hashlib.sha256(raw).hexdigest() != q.load(b)["sha256"]:
                    return self.send(409, {})
                return self.send(200, raw, "image/webp")
        return self.send(404, {})

    def do_POST(self):
        if (
            not self.trusted()
            or self.headers.get("Origin") != self.server.origin
            or self.headers.get_content_type() != "application/json"
            or self.path != "/decision"
        ):
            return self.send(403, {})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 1024:
                raise ValueError("Invalid size")
            data = json.loads(self.rfile.read(length))
            with q.locked():
                b = next(b for b in q.batches() if b.name == data["id"])
                if data["action"] == "retry":
                    if not q.can_publish(b) or data["token"] != q.digest(
                        b / "manifest.json"
                    ):
                        raise ValueError("Missing publish decision")
                    self.server.trigger()
                elif data["action"] in ("reject", "publish"):
                    q.decide(b, data["action"], data["token"])
                    if data["action"] == "publish":
                        self.server.trigger()
                else:
                    raise ValueError("Unknown action")
        except (ValueError, StopIteration, KeyError, TypeError, FileNotFoundError):
            return self.send(409, {"error": "状态或文件已变化，请刷新后重新核对"})
        self.server.last_activity = time.monotonic()
        return self.send(200, {"ok": True})

    def log_message(self, *args):
        pass


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--open", action="store_true")
    args = p.parse_args()
    with Review() as app:
        print(app.url, flush=True)
        if args.open:
            webbrowser.open(app.url)
        app.timeout = 15
        while time.monotonic() - app.last_activity < 12 * 3600:
            app.handle_request()


if __name__ == "__main__":
    main()

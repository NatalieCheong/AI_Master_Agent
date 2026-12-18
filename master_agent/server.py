"""A small web server for the showcase. Standard library only.

    python -m master_agent.server
"""
from __future__ import annotations

import json
import os
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import models
from .master import StateError, System, reset

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("MASTER_AGENT_DATA_DIR", ROOT / "data"))
LOCK = threading.Lock()


class Handler(SimpleHTTPRequestHandler):
    def _json(self, payload, status=200):
        body = json.dumps(payload, default=str).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/api/status":
            with LOCK:
                return self._json(System(DATA).status())
        if self.path.startswith("/api/"):
            return self._json({"error": "not found"}, 404)
        return super().do_GET()

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length > 10_000:
            return self._json({"error": "request too large"}, 413)
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            return self._json({"error": "invalid JSON"}, 400)
        with LOCK:
            try:
                system = System(DATA)
                if self.path == "/api/run":
                    return self._json(system.run())
                if self.path == "/api/decide":
                    return self._json(system.decide(str(body.get("option"))))
                if self.path == "/api/accept":
                    return self._json(system.accept())
                if self.path == "/api/add_worker":
                    return self._json(system.add_worker(body.get("index")))
                if self.path == "/api/model":
                    return self._json(system.set_model(str(body.get("model"))))
                if self.path == "/api/reset":
                    return self._json(reset(DATA).status())
            except StateError as exc:
                return self._json({"error": str(exc)}, 409)
            except Exception as exc:  # a model or API failure: report it, keep the server up
                return self._json({"error": f"The run failed: {exc}"}, 500)
        return self._json({"error": "not found"}, 404)

    def log_message(self, *args):
        pass


def main():
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer(("127.0.0.1", port), partial(Handler, directory=str(ROOT / "docs")))
    print(f"Company Brain showcase: http://127.0.0.1:{port}  (models: {', '.join(models.available())})")
    server.serve_forever()


if __name__ == "__main__":
    main()

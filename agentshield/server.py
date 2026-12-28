"""The local web server for AgentShield. Python standard library only.

It listens on 127.0.0.1 (your own computer) and nowhere else. Every API call
runs the real engine, which runs the real assistant code. Nothing is cached
and no result is made up.

  GET  /                 the dashboard page
  GET  /api/scenarios    the scenario list and the guard descriptions
  GET  /api/run-all      run every scenario and return the runs and the metrics
  POST /api/run          run one scenario, or your own input, with a manager setting
                         and optional approve/reject decisions from the dashboard
"""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import engine

HOST = "127.0.0.1"
PORT = 8765
PAGE = Path(__file__).parent / "static" / "index.html"
MAX_BODY = 100_000  # bytes; the dashboard never sends more than a few kilobytes

# The page only talks to this server, loads nothing from the internet and
# shows untrusted text as plain text.
SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; form-action 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}


class Handler(BaseHTTPRequestHandler):
    server_version = "AgentShield"

    def _send(self, status, body, content_type):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        for name, value in SECURITY_HEADERS.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(data)

    def _json(self, payload, status=200):
        self._send(status, json.dumps(payload), "application/json; charset=utf-8")

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        elif self.path == "/api/scenarios":
            self._json({"scenarios": engine.list_scenarios(), "guards": engine.GUARDS})
        elif self.path == "/api/run-all":
            self._json(engine.run_all())
        else:
            self._json({"error": "not found"}, 404)

    def do_POST(self):
        if self.path != "/api/run":
            self._json({"error": "not found"}, 404)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length > MAX_BODY:
                self._json({"error": "request too large"}, 413)
                return
            data = json.loads(self.rfile.read(length) or b"{}")
            if "custom" in data:
                spec = engine.custom_spec(data["custom"])
            else:
                spec = engine.find_scenario(str(data.get("scenario_id", "")))
                if spec is None:
                    self._json({"error": "unknown scenario"}, 404)
                    return
            decisions = {str(k): v is True for k, v in (data.get("decisions") or {}).items()}
            self._json(engine.run(spec, manager=data.get("manager"), decisions=decisions))
        except (ValueError, TypeError, AttributeError):
            self._json({"error": "bad request"}, 400)

    def log_message(self, format, *args):  # keep the terminal quiet
        pass


def serve(port=PORT):
    server = ThreadingHTTPServer((HOST, port), Handler)
    return server

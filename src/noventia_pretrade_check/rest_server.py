# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Noventia
"""REST server (standard library). Binds 127.0.0.1 by default.

  GET  /health
  GET  /v1/check_pretrade?mint=...&amount=...[&pay_mint=...]
  POST /v1/check_pretrade   {"mint": "...", "amount": 100, "quote": {...}, "pay_mint": "..."}
"""
import json
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import __version__
from .check import InputError, check_pretrade
from .coingecko import ATTRIBUTION

MAX_BODY = 256 * 1024


def make_handler(simulate_down=()):
    class H(BaseHTTPRequestHandler):
        server_version = f"noventia-pretrade-check/{__version__}"

        def _send(self, code, obj):
            body = json.dumps(obj, indent=2, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, fmt, *args):
            print(f"[rest] {self.address_string()} {fmt % args}", file=sys.stderr, flush=True)

        def _run(self, args):
            try:
                out = check_pretrade(args.get("mint"), args.get("amount"), args.get("quote"), args.get("pay_mint"),
                                     simulate_down=simulate_down)
            except InputError as e:
                return self._send(400, {"error": str(e)})
            except Exception as e:  # fail closed
                return self._send(500, {"error": f"check failed ({type(e).__name__}); treat as stop", "verdict": None})
            self._send(200, out)

        def do_GET(self):
            u = urllib.parse.urlsplit(self.path)
            if u.path == "/health":
                return self._send(200, {"ok": True, "tool": "check_pretrade", "version": __version__,
                                        "attribution": ATTRIBUTION})
            if u.path == "/v1/check_pretrade":
                q = dict(urllib.parse.parse_qsl(u.query))
                return self._run(q)
            self._send(404, {"error": "not found", "endpoints": ["/health", "/v1/check_pretrade"]})

        def do_POST(self):
            if urllib.parse.urlsplit(self.path).path != "/v1/check_pretrade":
                return self._send(404, {"error": "not found"})
            n = int(self.headers.get("Content-Length") or 0)
            if n <= 0 or n > MAX_BODY:
                return self._send(400, {"error": "body missing or too large"})
            try:
                args = json.loads(self.rfile.read(n))
                assert isinstance(args, dict)
            except (ValueError, AssertionError):
                return self._send(400, {"error": "body must be a JSON object"})
            self._run(args)
    return H


def serve(host="127.0.0.1", port=8787, simulate_down=()):
    httpd = ThreadingHTTPServer((host, port), make_handler(simulate_down))
    print(f"noventia-pretrade-check REST on http://{host}:{port} (reads only)", file=sys.stderr, flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()

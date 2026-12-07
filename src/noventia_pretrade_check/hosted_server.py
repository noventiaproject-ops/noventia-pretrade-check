# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Noventia
"""The hosted server: MCP over Streamable HTTP and REST on one port. Standard library only. Reads only.

  GET  /health                  liveness, no source is read
  POST /mcp                     MCP Streamable HTTP (JSON-RPC 2.0, one message per request, JSON answers)
  GET  /v1/check_pretrade       ?mint=...&amount=...[&pay_mint=...]
  POST /v1/check_pretrade       {"mint": "...", "amount": 100, "quote": {...}, "pay_mint": "..."}

Spec: https://modelcontextprotocol.io/specification/2025-06-18/basic/transports (Streamable HTTP). The server
is stateless: no session id, no server-sent stream, so GET /mcp answers 405 as the spec allows.

Limits, per client IP, kept in memory: PRETRADE_CHECKS_PER_MIN (10) and PRETRADE_CHECKS_PER_DAY (300) for calls
that run a check, PRETRADE_REQUESTS_PER_MIN (60) for everything but /health. Over a limit: HTTP 429 with
Retry-After. At most PRETRADE_MAX_CONCURRENT (4) checks run at once; beyond that HTTP 503 with Retry-After.

The CoinGecko key stays on the server (COINGECKO_API_KEY in the environment). It is in no answer and no log.
Log lines carry the time, method, path without its query, status and duration. They carry no request body,
no query string, no mint and no client address.
"""
import json
import os
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import __version__, mcp_server
from .check import InputError, check_pretrade
from .coingecko import ATTRIBUTION
from .net import utc_now

MAX_BODY = 256 * 1024
MAX_TRACKED = 20_000


def _env_int(name, default):
    try:
        return max(1, int(os.environ.get(name, default)))
    except ValueError:
        return default


class Limiter:
    """Fixed windows per key. allow() returns 0 when the call may run, else the seconds to wait."""

    def __init__(self, windows, clock=time.time):
        self.windows, self.clock = windows, clock  # [(seconds, max calls)]
        self.hits, self.lock = {}, threading.Lock()

    def allow(self, key):
        now = self.clock()
        with self.lock:
            if len(self.hits) > MAX_TRACKED:
                longest = max(s for s, _ in self.windows)
                self.hits = {k: v for k, v in self.hits.items() if now - v[-1][0] < longest}
            rows = self.hits.setdefault(key, [[0, 0] for _ in self.windows])
            wait = 0
            for (span, cap), row in zip(self.windows, rows):
                if now - row[0] >= span:
                    row[0], row[1] = now, 0
                if row[1] >= cap:
                    wait = max(wait, int(row[0] + span - now) + 1)
            if wait:
                return wait
            for row in rows:
                row[1] += 1
            return 0


def make_handler(simulate_down=(), trust_proxy=False, limits=None, run_check=None):
    limits = limits or {}
    checks = Limiter([(60, limits.get("checks_per_min", _env_int("PRETRADE_CHECKS_PER_MIN", 10))),
                      (86400, limits.get("checks_per_day", _env_int("PRETRADE_CHECKS_PER_DAY", 300)))])
    requests = Limiter([(60, limits.get("requests_per_min", _env_int("PRETRADE_REQUESTS_PER_MIN", 60)))])
    slots = threading.BoundedSemaphore(limits.get("max_concurrent", _env_int("PRETRADE_MAX_CONCURRENT", 4)))
    run_check = run_check or (lambda a: check_pretrade(a.get("mint"), a.get("amount"), a.get("quote"),
                                                       a.get("pay_mint"), simulate_down=simulate_down))

    class Busy(Exception):
        pass

    def guarded(args):
        if not slots.acquire(blocking=False):
            raise Busy()
        try:
            return run_check(args)
        finally:
            slots.release()

    class H(BaseHTTPRequestHandler):
        server_version = f"noventia-pretrade-check/{__version__}"
        protocol_version = "HTTP/1.1"
        timeout = 30

        def _ip(self):
            if trust_proxy:
                fwd = [p.strip() for p in (self.headers.get("X-Forwarded-For") or "").split(",") if p.strip()]
                if fwd:
                    return fwd[-1]  # the entry the platform's own proxy appended
            return self.client_address[0]

        def _send(self, code, obj=None, headers=None):
            body = b"" if obj is None else json.dumps(obj, ensure_ascii=False).encode()
            self.send_response(code)
            if obj is not None:
                self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            for k, v in (headers or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)
            self._status = code

        def log_message(self, fmt, *args):  # the default access line would carry the query string
            pass

        def _log(self, started):
            path = urllib.parse.urlsplit(self.path).path[:64]
            print(f"[hosted] {utc_now()} {self.command} {path} {getattr(self, '_status', 0)} "
                  f"{int((time.time() - started) * 1000)}ms", file=sys.stderr, flush=True)

        def _limited(self, limiter):
            wait = limiter.allow(self._ip())
            if wait:
                self._send(429, {"error": "rate limit reached for this address", "retryAfterSeconds": wait},
                           {"Retry-After": str(wait)})
            return bool(wait)

        def _body(self):
            try:
                n = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                n = 0
            if n <= 0 or n > MAX_BODY:
                self._send(400, {"error": "body missing or too large"})
                return None
            try:
                obj = json.loads(self.rfile.read(n))
            except ValueError:
                self._send(400, {"error": "body must be JSON"})
                return None
            return obj

        def _rest(self, args):
            if self._limited(checks):
                return
            try:
                out = guarded(args)
            except Busy:
                return self._send(503, {"error": "busy; try again shortly"}, {"Retry-After": "5"})
            except InputError as e:
                return self._send(400, {"error": str(e)})
            except Exception as e:  # fail closed
                return self._send(500, {"error": f"check failed ({type(e).__name__}); treat as stop", "verdict": None})
            self._send(200, out)

        def _mcp(self):
            ver = self.headers.get("MCP-Protocol-Version")
            if ver and ver not in mcp_server.PROTOCOL_VERSIONS:
                return self._send(400, {"error": f"unsupported MCP-Protocol-Version: {ver[:32]}"})
            msg = self._body()
            if msg is None:
                return
            if not isinstance(msg, dict):
                return self._send(400, mcp_server._error(None, -32600, "one JSON-RPC message per request"))
            if msg.get("method") == "tools/call" and msg.get("id") is not None:
                if self._limited(checks):
                    return
                if not slots.acquire(blocking=False):
                    return self._send(503, {"error": "busy; try again shortly"}, {"Retry-After": "5"})
                try:
                    resp = mcp_server.handle(msg, simulate_down, check=lambda mint, amount, quote, pay_mint, **_: run_check(
                        {"mint": mint, "amount": amount, "quote": quote, "pay_mint": pay_mint}))
                finally:
                    slots.release()
            else:
                resp = mcp_server.handle(msg, simulate_down)
            if resp is None:
                return self._send(202)  # a notification or a response: accepted, nothing to answer
            self._send(200, resp)

        def do_GET(self):
            started = time.time()
            try:
                u = urllib.parse.urlsplit(self.path)
                if u.path == "/health":
                    return self._send(200, {"ok": True, "tool": "check_pretrade", "version": __version__,
                                            "transports": {"mcp": "/mcp", "rest": "/v1/check_pretrade"},
                                            "attribution": ATTRIBUTION})
                if self._limited(requests):
                    return
                if u.path == "/v1/check_pretrade":
                    return self._rest(dict(urllib.parse.parse_qsl(u.query)))
                if u.path == "/mcp":
                    return self._send(405, {"error": "POST JSON-RPC messages to /mcp; this server opens no stream"},
                                      {"Allow": "POST"})
                self._send(404, {"error": "not found", "endpoints": ["/health", "/mcp", "/v1/check_pretrade"]})
            finally:
                self._log(started)

        def do_POST(self):
            started = time.time()
            try:
                if self._limited(requests):
                    return
                path = urllib.parse.urlsplit(self.path).path
                if path == "/mcp":
                    return self._mcp()
                if path == "/v1/check_pretrade":
                    args = self._body()
                    if args is None:
                        return
                    if not isinstance(args, dict):
                        return self._send(400, {"error": "body must be a JSON object"})
                    return self._rest(args)
                self._send(404, {"error": "not found"})
            finally:
                self._log(started)

        def do_DELETE(self):
            self._send(405, {"error": "no session to end"}, {"Allow": "POST"})

    return H


def serve(host="0.0.0.0", port=None, simulate_down=(), trust_proxy=None):
    port = port or _env_int("PORT", 8787)
    if trust_proxy is None:
        trust_proxy = os.environ.get("PRETRADE_TRUST_PROXY", "") == "1"
    httpd = ThreadingHTTPServer((host, port), make_handler(simulate_down, trust_proxy))
    httpd.daemon_threads = True
    print(f"noventia-pretrade-check hosted server {__version__} on {host}:{port} (reads only; "
          f"coingecko key {'set' if os.environ.get('COINGECKO_API_KEY', '').strip() else 'not set, keyless roots'})",
          file=sys.stderr, flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()

# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Noventia
"""The hosted server on a local port with the check replaced: no source is read."""
import io
import json
import os
import sys
import threading
import unittest
import urllib.error
import urllib.request
from contextlib import redirect_stderr
from http.server import ThreadingHTTPServer

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from noventia_pretrade_check import hosted_server  # noqa: E402
from noventia_pretrade_check.coingecko import ATTRIBUTION  # noqa: E402

MINT = "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN"
ANSWER = {"verdict": "allow", "complete": True, "summary": "ALLOW", "attribution": ATTRIBUTION, "reasons": []}


class Hosted(unittest.TestCase):
    def start(self, **limits):
        self.calls = []

        def check(args):
            self.calls.append(args)
            return ANSWER
        self.log = io.StringIO()
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), hosted_server.make_handler(limits=limits, run_check=check,
                                                                                      trust_proxy=True))
        self.base = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        self._err = redirect_stderr(self.log)
        self._err.__enter__()
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.addCleanup(self.stop)

    def stop(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self._err.__exit__(None, None, None)

    def call(self, method, path, body=None, headers=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method,
                                     headers=dict({"Content-Type": "application/json",
                                                   "Accept": "application/json, text/event-stream"}, **(headers or {})))
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                raw = r.read()
                return r.status, (json.loads(raw) if raw else None), dict(r.headers)
        except urllib.error.HTTPError as e:
            raw = e.read()
            return e.code, (json.loads(raw) if raw else None), dict(e.headers)

    def rpc(self, method, params=None, id_=1, **kw):
        msg = {"jsonrpc": "2.0", "method": method}
        if id_ is not None:
            msg["id"] = id_
        if params is not None:
            msg["params"] = params
        return self.call("POST", "/mcp", msg, **kw)

    def test_health_reads_nothing(self):
        self.start()
        code, out, _ = self.call("GET", "/health")
        self.assertEqual((code, out["ok"], self.calls), (200, True, []))

    def test_mcp_lifecycle_over_http(self):
        self.start()
        code, out, _ = self.rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                               "clientInfo": {"name": "t", "version": "0"}})
        self.assertEqual((code, out["result"]["protocolVersion"]), (200, "2025-06-18"))
        code, out, _ = self.rpc("notifications/initialized", id_=None)
        self.assertEqual((code, out), (202, None))
        code, out, _ = self.rpc("tools/list", id_=2)
        self.assertEqual([t["name"] for t in out["result"]["tools"]], ["check_pretrade"])
        code, out, _ = self.rpc("tools/call", {"name": "check_pretrade", "arguments": {"mint": MINT, "amount": 200}}, id_=3)
        self.assertEqual((code, out["result"]["structuredContent"]["verdict"], out["result"]["isError"]), (200, "allow", False))
        self.assertEqual(self.calls, [{"mint": MINT, "amount": 200, "quote": None, "pay_mint": None}])
        self.assertEqual(self.call("GET", "/mcp")[0], 405)
        self.assertEqual(self.rpc("ping", headers={"MCP-Protocol-Version": "1999-01-01"})[0], 400)

    def test_rest_get_and_post(self):
        self.start()
        self.assertEqual(self.call("GET", f"/v1/check_pretrade?mint={MINT}&amount=200")[1]["verdict"], "allow")
        self.assertEqual(self.call("POST", "/v1/check_pretrade", {"mint": MINT, "amount": 200})[1]["verdict"], "allow")
        self.assertEqual(self.call("POST", "/v1/check_pretrade", [1])[0], 400)
        self.assertEqual(self.call("GET", "/nothing")[0], 404)

    def test_check_limit_per_ip(self):
        self.start(checks_per_min=2)
        a = {"X-Forwarded-For": "203.0.113.7"}
        for _ in range(2):
            self.assertEqual(self.call("POST", "/v1/check_pretrade", {"mint": MINT, "amount": 1}, a)[0], 200)
        code, out, headers = self.rpc("tools/call", {"name": "check_pretrade", "arguments": {"mint": MINT, "amount": 1}}, headers=a)
        self.assertEqual(code, 429)
        self.assertGreaterEqual(int(headers["Retry-After"]), 1)
        self.assertEqual(len(self.calls), 2)
        # another address still runs, and the lifecycle calls of the limited one are not check calls
        self.assertEqual(self.call("POST", "/v1/check_pretrade", {"mint": MINT, "amount": 1}, {"X-Forwarded-For": "203.0.113.8"})[0], 200)
        self.assertEqual(self.rpc("tools/list", headers=a)[0], 200)

    def test_request_limit_per_ip(self):
        self.start(requests_per_min=3)
        codes = [self.rpc("ping")[0] for _ in range(4)]
        self.assertEqual(codes, [200, 200, 200, 429])
        self.assertEqual(self.call("GET", "/health")[0], 200)

    def test_log_has_no_body_query_or_address(self):
        self.start()
        self.call("GET", f"/v1/check_pretrade?mint={MINT}&amount=200", headers={"X-Forwarded-For": "203.0.113.9"})
        self.call("POST", "/v1/check_pretrade", {"mint": MINT, "amount": 200})
        log = self.log.getvalue()
        self.assertIn("GET /v1/check_pretrade 200", log)
        for hidden in (MINT, "amount", "203.0.113.9", "127.0.0.1"):
            self.assertNotIn(hidden, log)


if __name__ == "__main__":
    unittest.main()

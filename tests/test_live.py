# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Noventia
"""Live end-to-end tests (mainnet reads and keyless public APIs; quotes only, no transaction).
Skipped unless PRETRADE_LIVE=1. They spend about 6 keyless CoinGecko / GeckoTerminal calls.

    PRETRADE_LIVE=1 python -m unittest tests.test_live -v
"""
import json
import os
import socket
import subprocess
import sys
import time
import unittest
import urllib.request

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src")
JUP = "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN"
FAKE_USDT = "HBiHPHC6JFCE3cfCrERiFnJUVTzGErhZm9RmsTtzDJUb"
LIVE = os.environ.get("PRETRADE_LIVE") == "1"


def env():
    e = dict(os.environ)
    e["PYTHONPATH"] = SRC + (os.pathsep + e["PYTHONPATH"] if e.get("PYTHONPATH") else "")
    return e


@unittest.skipUnless(LIVE, "set PRETRADE_LIVE=1 for live tests")
class Live(unittest.TestCase):
    def test_1_mcp_fake_usdt_blocks(self):
        p = subprocess.Popen([sys.executable, "-m", "noventia_pretrade_check", "mcp"], stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, env=env())
        msgs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18",
                                                                                "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                 "params": {"name": "check_pretrade", "arguments": {"mint": FAKE_USDT, "amount": 100}}}]
        out, _ = p.communicate("\n".join(json.dumps(m) for m in msgs) + "\n", timeout=180)
        r = [json.loads(x) for x in out.splitlines()]
        sc = r[1]["result"]["structuredContent"]
        self.assertEqual(sc["verdict"], "block")
        self.assertEqual(sc["reasons"][0]["code"], "token_impersonation")
        time.sleep(13)

    def test_2_rest_normal_jup_allows(self):
        s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
        p = subprocess.Popen([sys.executable, "-m", "noventia_pretrade_check", "rest", "--port", str(port)],
                             stderr=subprocess.DEVNULL, env=env())
        try:
            for _ in range(50):
                try:
                    urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2).read()
                    break
                except OSError:
                    time.sleep(0.2)
            body = json.dumps({"mint": JUP, "amount": 200}).encode()
            req = urllib.request.Request(f"http://127.0.0.1:{port}/v1/check_pretrade", data=body,
                                         headers={"Content-Type": "application/json"})
            out = json.loads(urllib.request.urlopen(req, timeout=180).read())
        finally:
            p.terminate(); p.wait(10)
        self.assertEqual(out["verdict"], "allow", out["summary"])
        # Keyless: the GeckoTerminal public root. With a key in the environment: CoinGecko's /onchain routes.
        keyed = bool(os.environ.get("COINGECKO_API_KEY", "").strip())
        roots = ("https://api.coingecko.com/api/v3/onchain/", "https://pro-api.coingecko.com/api/v3/onchain/") if keyed             else ("https://api.geckoterminal.com/",)
        self.assertTrue(out["numbers"]["referencePriceUsd"]["coingecko"]["endpoint"].startswith(roots))
        self.assertIsInstance(out["numbers"]["referencePriceUsd"]["solana"]["slot"], int)
        time.sleep(13)

    def test_3_coingecko_down_is_review(self):
        r = subprocess.run([sys.executable, "-m", "noventia_pretrade_check", "check", "--mint", JUP, "--amount", "200",
                            "--simulate-down", "coingecko", "--json"], capture_output=True, text=True, env=env(), timeout=180)
        out = json.loads(r.stdout)
        self.assertEqual(out["verdict"], "review")
        self.assertFalse(out["complete"])
        self.assertEqual(r.returncode, 10)


if __name__ == "__main__":
    unittest.main()

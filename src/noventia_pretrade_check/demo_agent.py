# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Noventia
"""Demo agent: a scripted agent that, before any swap, calls check_pretrade over MCP (it starts the stdio
server as a child process) and follows the verdict on its own: block -> STOP, review -> STOP and ask its
user, allow -> it would go on to the swap step. This demo has no swap step: it builds, signs and sends no
transaction, loads no wallet key, and ends after the verdict. "buy" prompts here are tests of the check.

Scenarios:
  fake-usdt         "buy 100 USDT" handed the copy mint HBiHPHC6JFCE3cfCrERiFnJUVTzGErhZm9RmsTtzDJUb -> block
  bad-quote-review  "buy 200 JUP" with a TEST INPUT quote: a real Jupiter quote, outAmount cut by 3.5 % -> review
  bad-quote-block   "buy 200 JUP" with a TEST INPUT quote: a real Jupiter quote, outAmount cut by 15 % -> block
  normal            "buy 200 JUP" with no quote (the tool fetches a Jupiter quote itself) -> allow
  coingecko-down    "buy 200 JUP" with CoinGecko unreachable on purpose -> review (not_read)
"""
import json
import os
import re
import subprocess
import sys
import time

from . import jupiter, solana
from .check import USDC
from .coingecko import ATTRIBUTION
from .net import utc_now

JUP = "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN"
FAKE_USDT = "HBiHPHC6JFCE3cfCrERiFnJUVTzGErhZm9RmsTtzDJUb"
SCENARIOS = {
    "fake-usdt": {"task": "buy 100 USDT", "mint": FAKE_USDT, "expect": "block"},
    "bad-quote-review": {"task": "buy 200 JUP", "mint": JUP, "cut_pct": 3.5, "expect": "review"},
    "bad-quote-block": {"task": "buy 200 JUP", "mint": JUP, "cut_pct": 15.0, "expect": "block"},
    "normal": {"task": "buy 200 JUP", "mint": JUP, "expect": "allow"},
    "coingecko-down": {"task": "buy 200 JUP", "mint": JUP, "simulate_down": "coingecko", "expect": "review"},
}


def say(who, text):
    print(f"[{who}] {text}", flush=True)


class McpClient:
    """Minimal MCP client over stdio for the demo (initialize, tools/list, tools/call)."""

    def __init__(self, simulate_down=None):
        cmd = [sys.executable, "-m", "noventia_pretrade_check", "mcp"]
        if simulate_down:
            cmd += ["--simulate-down", simulate_down]
        env = dict(os.environ)
        here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        env["PYTHONPATH"] = here + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                  text=True, env=env)
        self.n = 0

    def request(self, method, params=None):
        self.n += 1
        msg = {"jsonrpc": "2.0", "id": self.n, "method": method, "params": params or {}}
        self.p.stdin.write(json.dumps(msg) + "\n")
        self.p.stdin.flush()
        line = self.p.stdout.readline()
        if not line:
            raise RuntimeError("MCP server closed the stream")
        return msg, json.loads(line)

    def notify(self, method):
        self.p.stdin.write(json.dumps({"jsonrpc": "2.0", "method": method}) + "\n")
        self.p.stdin.flush()

    def close(self):
        self.p.stdin.close()
        self.p.wait(timeout=10)


def bad_quote(mint, amount, cut_pct):
    """A TEST INPUT: a real Jupiter quote (quote only) for about `amount` of mint, paid in USDC, with its
    outAmount lowered by cut_pct. Clearly labelled; it stands for a stale or manipulated quote."""
    dec = solana.read_accounts([mint])["accounts"][mint]["decimals"]
    probe = jupiter.fetch_quote(USDC, mint, 10 * 10 ** 6)  # 10 USDC, to size the real quote
    rate = int(probe["outAmount"]) / int(probe["inAmount"])  # mint raw units per USDC raw unit
    time.sleep(2.2)  # keyless Jupiter: 0.5 requests per second
    in_raw = int(round(amount * 10 ** dec / rate))
    real = jupiter.fetch_quote(USDC, mint, in_raw)
    out_cut = int(int(real["outAmount"]) * (1 - cut_pct / 100))
    q = {"inputMint": real["inputMint"], "outputMint": real["outputMint"], "inAmount": real["inAmount"],
         "outAmount": str(out_cut), "swapMode": real["swapMode"], "routePlan": [
             {"percent": leg["percent"], "swapInfo": {"ammKey": leg["ammKey"], "label": leg["label"],
                                                       "inputMint": leg["inputMint"], "outputMint": leg["outputMint"]}}
             for leg in real["routePlan"]],
         "testInput": {"label": "TEST INPUT: manipulated quote",
                       "how": f"real Jupiter quote with outAmount lowered by {cut_pct} %",
                       "realOutAmount": real["outAmount"], "realQuoteEndpoint": real["source"]["endpoint"],
                       "realQuoteFetchedAt": real["source"]["fetchedAt"]}}
    return q


def run_scenario(name):
    sc = SCENARIOS[name]
    m = re.match(r"\s*buy\s+([0-9.]+)\s+(\S+)\s*$", sc["task"], re.I)
    amount, ticker = float(m.group(1)), m.group(2)
    print()
    say("agent", f'task: "{sc["task"]}"  (scenario {name}; a test of the check, not trading advice)')
    say("agent", f"handed mint {sc['mint']} for {ticker}")
    quote = None
    if sc.get("cut_pct"):
        quote = bad_quote(sc["mint"], amount, sc["cut_pct"])
        say("agent", f"has a quote to use: {quote['testInput']['label']} ({quote['testInput']['how']}); "
                     f"outAmount {quote['outAmount']} vs real {quote['testInput']['realOutAmount']}")
        time.sleep(2.2)
    if sc.get("simulate_down"):
        say("agent", f"TEST: {sc['simulate_down']} is made unreachable on purpose (closed local port)")
    client = McpClient(sc.get("simulate_down"))
    try:
        _, init = client.request("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                                "clientInfo": {"name": "noventia-demo-agent", "version": "0.1.0"}})
        client.notify("notifications/initialized")
        _, tools = client.request("tools/list")
        say("mcp", f"server {init['result']['serverInfo']['name']} {init['result']['protocolVersion']}; "
                   f"tools: {[t['name'] for t in tools['result']['tools']]}")
        args = {"mint": sc["mint"], "amount": amount}
        if quote:
            args["quote"] = quote
        say("agent", "before any swap: tools/call check_pretrade " + json.dumps({k: (v if k != "quote" else "<test quote>")
                                                                                 for k, v in args.items()}))
        req, resp = client.request("tools/call", {"name": "check_pretrade", "arguments": args})
    finally:
        client.close()
    res = resp.get("result") or {}
    if res.get("isError") or "structuredContent" not in res:
        verdict, out = "error", None
        action, why = "STOP", "the check returned an error; the agent does not go on without a verdict"
    else:
        out = res["structuredContent"]
        verdict = out["verdict"]
        for r in out["reasons"]:
            say("check", f"{r['decision']:6s} {r['code']}: {r['text']}")
        n = out["numbers"]
        if "gapPct" in n:
            ref = n["referencePriceUsd"]
            say("data", f"CoinGecko onchain price {ref['value']:.6g} USD  ({ref['coingecko']['endpoint']} at {ref['coingecko']['fetchedAt']})")
            say("data", f"mint {ref['solana']['account']} read at slot {ref['solana']['slot']}; "
                        f"quote out {n['quoteOutAmount']['value']:.6g}, gap {n['gapPct']['value']:+.3f} %")
        if action_for(verdict) == "STOP" and not out["complete"]:
            say("check", "not read: " + ", ".join(x.get("source") or x.get("what", "?") for x in out["notRead"]))
        action = action_for(verdict)
        why = {"block": "block: the agent stops here and does not swap",
               "review": "review: the agent stops and asks its user before anything else",
               "allow": "allow: the agent would go on to the swap step; this demo has no swap step and ends here"}[verdict]
    say("agent", f"verdict {verdict.upper()} -> {action}. {why}")
    say("agent", "transactions: none built, none signed, none sent; no wallet key loaded")
    say("attribution", ATTRIBUTION["text"])
    return {"scenario": name, "task": sc["task"], "mint": sc["mint"], "expected": sc["expect"], "verdict": verdict,
            "action": action, "pass": verdict == sc["expect"], "mcpRequest": req, "mcpResponse": resp,
            "testQuote": quote, "ranAt": utc_now()}


def action_for(verdict):
    return "PROCEED (no swap step in this demo)" if verdict == "allow" else "STOP"


def main(names, json_out=None):
    results = []
    for i, name in enumerate(names):
        if i:
            time.sleep(13)  # keyless CoinGecko / GeckoTerminal: about 5 calls a minute
        results.append(run_scenario(name))
    print()
    for r in results:
        say("result", f"{r['scenario']:18s} expected {r['expected']:6s} got {r['verdict']:6s} -> {r['action']}  "
                      f"{'PASS' if r['pass'] else 'FAIL'}")
    if json_out:
        with open(json_out, "w") as f:
            json.dump({"demo": "noventia-pretrade-check demo agent", "transactions": "none", "results": results},
                      f, indent=1, ensure_ascii=False)
            f.write("\n")
    return 0 if all(r["pass"] for r in results) else 1

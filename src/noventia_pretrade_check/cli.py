# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Noventia
"""Command line: pretrade-check {check,rest,serve,mcp,demo}. Reads only."""
import argparse
import json
import sys

from . import __version__
from .check import InputError, check_pretrade

SOURCES = ("coingecko", "jupiter", "solana")


def render(out):
    """A short human view of a check_pretrade answer; the JSON has everything."""
    lines = [f"check_pretrade {out['input']['amount']:g} of {out['input']['mint']}  (paid in {out['input']['payMint']})",
             f"VERDICT: {out['verdict'].upper()}   complete: {out['complete']}"]
    for r in out["reasons"]:
        lines.append(f"  {r['decision']:6s} {r['code']}: {r['text']}")
    ti = (out.get("priceGap") or {}).get("quote", {}).get("testInput")
    if ti:
        lines.append(f"  quote: {ti['label']} ({ti['how']}; real quote {ti['realQuoteFetchedAt']})")
    n = out["numbers"]
    for k in ("referencePriceUsd", "payReferencePriceUsd", "referenceReserveUsd", "quoteInAmount", "quoteOutAmount", "gapPct"):
        if k in n:
            v = n[k]
            src = v.get("coingecko") or v.get("source") or {}
            sol = v.get("solana") or {}
            where = []
            if src.get("endpoint"):
                where.append(f"{src['endpoint'].split('?')[0]} @ {src['fetchedAt']}")
            elif src.get("provider"):
                where.append(src["provider"])
            if sol.get("slot"):
                acct = sol.get("account") or ",".join(sol.get("accounts") or [])
                where.append(f"slot {sol['slot']} {acct[:12]}..")
            if v.get("derivedFrom"):
                where.append("from " + " / ".join(v["derivedFrom"]))
            val = f"{v['value']:+.3f}" if k == "gapPct" else f"{v['value']:.6g}"
            lines.append(f"  {k:22s} {val:>14s} {v['unit']:<16s} " + " | ".join(where))
    if out["notRead"]:
        lines.append("  not read: " + "; ".join(f"{x.get('source') or x.get('what')}: {x.get('detail')}" for x in out["notRead"]))
    lines.append(f"  transactions: {out['transactions']}")
    lines.append(f"  {out['attribution']['text']} ({', '.join(out['attribution']['links'])})")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="pretrade-check", description="check_pretrade for Solana swaps (reads only)")
    ap.add_argument("--version", action="version", version=__version__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="run check_pretrade once")
    c.add_argument("--mint", required=True)
    c.add_argument("--amount", required=True, type=float)
    c.add_argument("--quote", help="path to a Jupiter quote JSON file (optional)")
    c.add_argument("--pay-mint")
    c.add_argument("--json", action="store_true", help="print the full JSON answer")
    c.add_argument("--simulate-down", choices=SOURCES, action="append", default=[],
                   help="treat a source as unreachable (shows the fail-closed path)")
    r = sub.add_parser("rest", help="serve REST on 127.0.0.1")
    r.add_argument("--host", default="127.0.0.1")
    r.add_argument("--port", type=int, default=8787)
    r.add_argument("--simulate-down", choices=SOURCES, action="append", default=[])
    h = sub.add_parser("serve", help="hosted server: MCP over Streamable HTTP at /mcp and REST, rate-limited per IP")
    h.add_argument("--host", default="0.0.0.0")
    h.add_argument("--port", type=int, help="default: PORT from the environment, else 8787")
    h.add_argument("--simulate-down", choices=SOURCES, action="append", default=[])
    m = sub.add_parser("mcp", help="serve MCP over stdio")
    m.add_argument("--simulate-down", choices=SOURCES, action="append", default=[])
    d = sub.add_parser("demo", help="run the demo agent")
    d.add_argument("--scenario", action="append", help="one of fake-usdt, bad-quote-review, bad-quote-block, normal, "
                                                         "coingecko-down (default: all)")
    d.add_argument("--json", help="write the MCP requests and answers to this file")
    a = ap.parse_args(argv)

    if a.cmd == "check":
        quote = None
        if a.quote:
            with open(a.quote) as f:
                quote = json.load(f)
        try:
            out = check_pretrade(a.mint, a.amount, quote, a.pay_mint, simulate_down=a.simulate_down)
        except InputError as e:
            print(f"input error: {e}", file=sys.stderr)
            return 2
        print(json.dumps(out, indent=2, ensure_ascii=False) if a.json else render(out))
        return {"allow": 0, "review": 10, "block": 20}[out["verdict"]]
    if a.cmd == "rest":
        from .rest_server import serve
        serve(a.host, a.port, a.simulate_down)
        return 0
    if a.cmd == "serve":
        from .hosted_server import serve
        serve(a.host, a.port, a.simulate_down)
        return 0
    if a.cmd == "mcp":
        from .mcp_server import serve
        serve(simulate_down=a.simulate_down)
        return 0
    if a.cmd == "demo":
        from .demo_agent import SCENARIOS, main as demo_main
        names = a.scenario or list(SCENARIOS)
        bad = [n for n in names if n not in SCENARIOS]
        if bad:
            print(f"unknown scenario: {bad}", file=sys.stderr)
            return 2
        return demo_main(names, a.json)
    return 2


if __name__ == "__main__":
    sys.exit(main())

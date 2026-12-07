#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Noventia
"""Render recorded terminal output (docs/recorded/demo/*.log) to PNG screenshots with Playwright.
The text is the recorded output as it was printed; only line selection is done here.

    python scripts/render_screenshots.py      # needs: pip install playwright && playwright install chromium
"""
import html
import os
import re

from playwright.sync_api import sync_playwright

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
REC = os.path.join(ROOT, "docs", "recorded", "demo")
OUT = os.path.join(ROOT, "docs", "screenshots")


def lines(name):
    with open(os.path.join(REC, name)) as f:
        return f.read().rstrip("\n").split("\n")


def demo_excerpt():
    ls = lines("demo-run.log")
    first = ls[2:ls.index("", 3)]  # the fake-usdt scenario
    results = [x for x in ls if x.startswith("[result]")]
    return ["$ pretrade-check demo"] + first + ["", "... four more scenarios (recorded in demo-run.log) ...", ""] + results


SHOTS = [
    ("01-demo-agent-fake-usdt-block.png", "demo agent: buy 100 USDT with the copy mint", demo_excerpt),
    ("02-cli-test-quote-block.png", "check_pretrade on a TEST INPUT quote (outAmount cut by 15 %)",
     lambda: ["$ pretrade-check check --mint JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN --amount 200 "
              "--quote examples/test-quote-jup-outamount-cut-15pct.json"] + lines("cli-test-quote-block.log")),
    ("03-rest-normal-allow.png", "REST: POST /v1/check_pretrade, a normal JUP order", lambda: lines("rest-normal-jup-excerpt.log")),
    ("04-mcp-sdk-client.png", "MCP: the official MCP Python SDK lists and calls check_pretrade",
     lambda: ["$ python scripts/mcp_sdk_client.py HBiHPHC6JFCE3cfCrERiFnJUVTzGErhZm9RmsTtzDJUb 100"] + lines("mcp-sdk-client.log")),
]


def colour(line):
    e = html.escape(line)
    e = re.sub(r"\b(BLOCK|block)\b", r'<span class="b">\1</span>', e)
    e = re.sub(r"\b(REVIEW|review)\b", r'<span class="r">\1</span>', e)
    e = re.sub(r"\b(ALLOW|allow|PASS|pass)\b", r'<span class="a">\1</span>', e)
    if line.startswith("$ "):
        e = f'<span class="cmd">{e}</span>'
    if "Powered by CoinGecko" in line:
        e = f'<span class="attr">{e}</span>'
    return e


PAGE = """<!doctype html><html><head><meta charset="utf-8"><style>
body {{ margin:0; background:#e9ecef; font-family: 'DejaVu Sans Mono', monospace; }}
.win {{ margin:24px; border-radius:10px; overflow:hidden; box-shadow:0 6px 24px rgba(0,0,0,.25); width:1280px; }}
.bar {{ background:#2d333b; color:#cdd9e5; font: 14px 'DejaVu Sans', sans-serif; padding:10px 14px; }}
.dot {{ display:inline-block; width:12px; height:12px; border-radius:6px; margin-right:6px; }}
pre {{ margin:0; background:#1c2128; color:#e6edf3; font-size:14px; line-height:1.45; padding:16px 18px;
       white-space:pre-wrap; overflow-wrap:break-word; word-break:normal; }}
.b {{ color:#ff7b72; font-weight:bold; }} .r {{ color:#e3b341; font-weight:bold; }} .a {{ color:#7ee787; font-weight:bold; }}
.cmd {{ color:#79c0ff; }} .attr {{ color:#a5d6ff; }}
.foot {{ background:#2d333b; color:#adbac7; font: 13px 'DejaVu Sans', sans-serif; padding:8px 14px; }}
.foot a {{ color:#a5d6ff; }}
</style></head><body><div class="win">
<div class="bar"><span class="dot" style="background:#ff5f56"></span><span class="dot" style="background:#ffbd2e"></span><span class="dot" style="background:#27c93f"></span>&nbsp; {title}</div>
<pre>{body}</pre>
<div class="foot">Recorded 2 Dec 2026, keyless, quotes only. Powered by CoinGecko API &middot; Price data by <a href="https://www.coingecko.com/en/api">CoinGecko</a> &middot; On-chain data provided by <a href="https://www.geckoterminal.com">GeckoTerminal</a></div>
</div></body></html>"""


def main():
    os.makedirs(OUT, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1330, "height": 400}, device_scale_factor=1)
        for name, title, fn in SHOTS:
            pg.set_content(PAGE.format(title=html.escape(title), body="\n".join(colour(x) for x in fn())))
            pg.locator(".win").screenshot(path=os.path.join(OUT, name))
            print(name)
        b.close()


if __name__ == "__main__":
    main()

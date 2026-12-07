#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Noventia
"""Summarise survey files into the table used for the thresholds (markdown to stdout)."""
import json
import sys

from collections import defaultdict


def main(paths):
    runs = [json.load(open(p)) for p in paths]
    for p, d in zip(paths, runs):
        print(f"- `{p}`: {d['startedAt']} to {d['finishedAt']} (UTC), mint accounts read at slot {d['solana']['slot']}")
    print()
    sizes = [100, 1000, 10000, 100000]
    cells = defaultdict(list)
    for d in runs:
        for r in d["rows"]:
            if "gapPct" in r:
                cells[(r["token"], r["sizeUsd"])].append(r["gapPct"])
    tokens = list(dict.fromkeys(r["token"] for r in runs[0]["rows"]))
    print("| Token | " + " | ".join(f"${s:,}" for s in sizes) + " |")
    print("|---|" + "---:|" * len(sizes))
    for t in tokens:
        print(f"| {t} | " + " | ".join(" / ".join(f"{g:+.2f}" for g in cells[(t, s)]) or "n/a" for s in sizes) + " |")
    print()
    print("| Size | quotes | max abs gap % | above 2 % | above 5 % |")
    print("|---|---:|---:|---:|---:|")
    for s in sizes:
        g = [x for t in tokens for x in cells[(t, s)]]
        print(f"| ${s:,} | {len(g)} | {max(abs(x) for x in g):.2f} | {sum(x > 2 for x in g)} | {sum(x > 5 for x in g)} |")


if __name__ == "__main__":
    main(sys.argv[1:])

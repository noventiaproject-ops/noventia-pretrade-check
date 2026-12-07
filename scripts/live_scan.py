# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Noventia
"""Live scan: Solana tokens that use the name or ticker of a coin CoinGecko lists on Solana, at another mint.

    python scripts/live_scan.py --out docs/live-scan

What it does, in order:
  1. Targets: USDT, USDC, JUP, SOL and the coins of CoinGecko's category xstocks-ecosystem that have a Solana
     mint in /coins/list?include_platform=true.
  2. Candidates: CoinGecko's onchain pool search (/onchain/search/pools, network solana) for each target's ticker
     and name, the first --pages pages of each query. A pool token is a candidate when its ticker or name, as
     CoinGecko's onchain data shows it, equals a target's (exactly, or after the look-alike folding of the check)
     and CoinGecko does not list its mint for any coin. The row keeps that target as `searchTarget`: it says which
     query found the token, and no more. A common word (MAX, the ticker of Mastercard xStock and of other small
     listed coins) finds unrelated tokens this way.
  3. Each candidate mint is read on Solana mainnet (finalized) and judged by the same code path as the check
     (token_impersonation.evaluate): the verdict rests on the on-chain name and ticker, not on the search result.
     `matchedListedCoins` lists every listed coin the check matched, with its market cap.
  4. Liquidity: total reserve of the token's pools in US dollars (/onchain/networks/solana/tokens/multi).
  5. First transaction of the mint address: the oldest signature Solana RPC returns for it, with slot and block time.

The scan is a floor: it sees what the pool search returns in the pages read. It is no census of Solana.
Read-only. COINGECKO_API_KEY comes from the environment and is sent as a header only. No wallet is named.
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from noventia_pretrade_check import solana, token_impersonation as ti  # noqa: E402
from noventia_pretrade_check.coingecko import ATTRIBUTION, CoinGecko  # noqa: E402
from noventia_pretrade_check.net import SourceUnavailable, get_with_retry, utc_now  # noqa: E402

FIXED_TARGETS = ["tether", "usd-coin", "jupiter-exchange-solana", "wrapped-solana", "solana"]
XSTOCKS_CATEGORY = "xstocks-ecosystem"
EXTRA_QUERIES = {"wrapped-solana": ["SOL", "Solana"], "solana": ["SOL", "Solana"]}
SIG_PAGE = 1000


def oldest_signature(mint, max_pages, pause):
    """The oldest signature of the mint address: (slot, blockTime ISO, pages read) or a not-read record."""
    before, last, pages = None, None, 0
    while pages < max_pages:
        opts = {"limit": SIG_PAGE, "commitment": "finalized"}
        if before:
            opts["before"] = before
        out, _, _ = get_with_retry(solana.rpc_url(), label="Solana RPC getSignaturesForAddress",
                                   body={"jsonrpc": "2.0", "id": 1, "method": "getSignaturesForAddress",
                                         "params": [mint, opts]})
        if "error" in out:
            raise SourceUnavailable("Solana RPC getSignaturesForAddress: " + str(out["error"].get("message")))
        rows = out["result"]
        pages += 1
        time.sleep(pause)
        if rows:
            last, before = rows[-1], rows[-1]["signature"]
        if len(rows) < SIG_PAGE:
            if last is None:
                return {"notRead": "the RPC returned no signature for this address"}
            bt = last.get("blockTime")
            return {"slot": last["slot"],
                    "blockTime": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(bt)) if bt else None,
                    "signaturesRead": (pages - 1) * SIG_PAGE + len(rows)}
    return {"notRead": f"more than {max_pages * SIG_PAGE:,} signatures; the oldest was not reached"}


FLAGGED = ("block", "review")


def age_class(row, cutoff):
    """sinceCutoff, beforeCutoff or unknown. A token whose first transaction was not read is unknown: it is
    counted on neither side of the cutoff."""
    bt = (row.get("firstTransaction") or {}).get("blockTime")
    if not bt:
        return "unknown"
    return "sinceCutoff" if bt[:10] >= cutoff else "beforeCutoff"


def summarise(rows, cutoff):
    """Totals of a scan, from its rows alone."""
    by_verdict, age = {}, {"sinceCutoff": 0, "beforeCutoff": 0, "unknown": 0}
    not_raised = {"total": 0, "tickerSharedByListedCoins": 0, "oneListedCoin": 0, "noListedCoin": 0}
    liquid = other_target = 0
    for r in rows:
        by_verdict[r["verdict"]] = by_verdict.get(r["verdict"], 0) + 1
        if r["verdict"] in FLAGGED:
            age[age_class(r, cutoff)] += 1
            liquid += (r.get("liquidityUsd") or 0) > 1000
            # native SOL has no Solana mint in the coin list; the SOL rule anchors it to Wrapped SOL
            label = {"solana": "wrapped-solana"}.get(r.get("searchTarget"), r.get("searchTarget"))
            other_target += (r.get("matchedCoin") or {}).get("coingeckoId") != label
        elif r["verdict"] == "reason_not_raised":
            n = len(r.get("matchedListedCoins") or [])
            not_raised["total"] += 1
            not_raised["tickerSharedByListedCoins" if n > 1 else "oneListedCoin" if n == 1 else "noListedCoin"] += 1
    return {"byVerdict": by_verdict, "withLiquidityAbove1000Usd": liquid, "flaggedAge": age, "ageCutoff": cutoff,
            "notRaised": not_raised, "flaggedOtherThanSearchTarget": other_target}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default="docs/live-scan")
    ap.add_argument("--pages", type=int, default=10, help="pages of the pool search read per query")
    ap.add_argument("--sig-pages", type=int, default=5, help="pages of 1,000 signatures read per mint")
    ap.add_argument("--pause", type=float, default=0.4, help="seconds between requests")
    ap.add_argument("--limit", type=int, default=0, help="judge at most this many candidates (0: all)")
    ap.add_argument("--recent-since", default="2026-11-05", help="date (UTC) that splits the flagged tokens by age")
    a = ap.parse_args()

    started = utc_now()
    cg = CoinGecko()
    coins, list_meta = cg.coins_list()
    on_sol = {c["id"]: c for c in coins if (c.get("platforms") or {}).get("solana")}
    listed_mints = {c["platforms"]["solana"].strip() for c in on_sol.values()}
    by_id = {c["id"]: c for c in coins}
    xs, xs_meta = cg.category_markets(XSTOCKS_CATEGORY)
    target_ids = [i for i in FIXED_TARGETS if i in by_id] + [x["id"] for x in xs if x["id"] in on_sol]
    targets = [by_id[i] for i in dict.fromkeys(target_ids)]

    exact_sym, exact_name, near_sym, near_name = {}, {}, {}, {}
    queries = {}
    for c in targets:
        exact_sym.setdefault(ti.norm_symbol(c["symbol"]), c["id"])
        exact_name.setdefault(ti.norm_name(c["name"]), c["id"])
        near_sym.setdefault(ti.near_symbol(c["symbol"])[0], c["id"])
        near_name.setdefault(ti.near_name(c["name"])[0], c["id"])
        for q in [c["symbol"].upper(), c["name"]] + EXTRA_QUERIES.get(c["id"], []):
            queries.setdefault(q, c["id"])

    # ---- candidates from the pool search ----
    cands, search_log = {}, []
    for q, tid in queries.items():
        pages_read = pools_seen = 0
        for page in range(1, a.pages + 1):
            try:
                out, _ = cg.search_pools(q, page)
            except SourceUnavailable as e:
                search_log.append({"query": q, "page": page, "notRead": str(e)})
                break
            time.sleep(a.pause)
            pages_read += 1
            data = out.get("data") or []
            pools_seen += len(data)
            for t in out.get("included") or []:
                if t.get("type") != "token":
                    continue
                at = t["attributes"]
                mint = at["address"]
                if mint in listed_mints or not solana.valid_address(mint):
                    continue
                s, n = at.get("symbol"), at.get("name")
                hit = (exact_sym.get(ti.norm_symbol(s)) or exact_name.get(ti.norm_name(n))
                       or near_sym.get(ti.near_symbol(s)[0]) or near_name.get(ti.near_name(n)[0]))
                if hit:
                    cands.setdefault(mint, {"mint": mint, "searchName": n, "searchSymbol": s, "searchTarget": hit,
                                            "foundByQuery": q})
            if len(data) < 20:
                break
        search_log.append({"query": q, "target": tid, "pagesRead": pages_read, "poolsSeen": pools_seen})
        print(f"search {q!r}: {pages_read} pages, {pools_seen} pools, {len(cands)} candidates so far", flush=True)

    mints = list(cands)
    if a.limit:
        mints = mints[:a.limit]

    # ---- liquidity ----
    for i in range(0, len(mints), 30):
        chunk = mints[i:i + 30]
        try:
            out, rec = cg.tokens_multi(chunk)
            for t in out.get("data") or []:
                at = t["attributes"]
                v = at.get("total_reserve_in_usd")
                cands[at["address"]]["liquidityUsd"] = float(v) if v not in (None, "") else None
                cands[at["address"]]["liquidityFetchedAt"] = rec["fetchedAt"]
        except SourceUnavailable as e:
            for m in chunk:
                cands[m]["liquidityNotRead"] = str(e)
        time.sleep(a.pause)

    # ---- on-chain read and verdict, per mint ----
    os.makedirs(a.out, exist_ok=True)
    rows = []
    for k, mint in enumerate(mints, 1):
        row = dict(cands[mint])
        try:
            r = ti.evaluate(mint, cg)
            m = r.get("mintAccount") or {}
            md = m.get("metadata") or {}
            row.update(onChain={"exists": m.get("exists"), "isMint": m.get("isMint"), "slot": m.get("slot"),
                                "tokenProgram": r.get("tokenProgram"), "name": md.get("name"),
                                "symbol": md.get("symbol"), "metadataSource": md.get("source")},
                       verdict=r["verdict"], why=r.get("why"),
                       matchedListedCoins=[{"coingeckoId": c["id"], "name": c["name"], "symbol": c["symbol"],
                                            "matchKind": c["matchKind"], "matchedOn": c["matchedOn"],
                                            "marketCapUsd": c["marketCapUsd"]}
                                           for c in r.get("matchedListedCoins") or []])
            ro = r.get("reasonObject")
            if ro:
                p = ro["params"]
                row.update(reason={"code": ro["code"], "decision": ro["decision"], "messageCode": ro["messageCode"],
                                   "text": ro["text"]},
                           matchedCoin={"coingeckoId": p["coingeckoId"], "name": p["coin"], "matchKind": p["matchKind"],
                                        "matchedOn": p["matchedOn"], "canonicalMint": p["canonical"],
                                        "marketCapUsd": r["matchedCoin"]["marketCapUsd"]})
            if r.get("notRead"):
                row["notRead"] = r["notRead"]
        except (SourceUnavailable, KeyError, ValueError) as e:
            row.update(verdict="not_read", why=f"{type(e).__name__}: {e}")
        time.sleep(a.pause)
        if (row.get("onChain") or {}).get("isMint"):
            try:
                row["firstTransaction"] = oldest_signature(mint, a.sig_pages, a.pause)
            except SourceUnavailable as e:
                row["firstTransaction"] = {"notRead": str(e)}
        rows.append(row)
        print(f"{k}/{len(mints)} {mint} {row['verdict']}", flush=True)

    finished = utc_now()
    totals = summarise(rows, a.recent_since)
    tally = totals["byVerdict"]
    endpoints = sorted({c["endpoint"].split("?")[0].rsplit("/multi/", 1)[0] for c in cg.calls})
    doc = {
        "scan": {"startedAt": started, "finishedAt": finished, "coingeckoPlan": cg.plan,
                 "solanaRpc": solana.public_rpc_name(solana.rpc_url()), "commitment": "finalized",
                 "searchPagesPerQuery": a.pages, "signaturePagesPerMint": a.sig_pages,
                 "coinList": {k: list_meta[k] for k in ("endpoint", "fetchedAt", "cached", "stale")},
                 "xstocksCategory": xs_meta["endpoint"], "coingeckoRequests": len(cg.calls),
                 "endpoints": endpoints + ["Solana RPC getAccountInfo", "Solana RPC getSignaturesForAddress"]},
        "targets": [{"coingeckoId": c["id"], "name": c["name"], "symbol": c["symbol"],
                     "solanaMint": (c.get("platforms") or {}).get("solana")} for c in targets],
        "searches": search_log,
        "totals": dict({"queries": len(queries), "candidates": len(cands), "judged": len(rows)}, **totals),
        "tokens": rows,
        "attribution": ATTRIBUTION,
    }
    day = started[:10]
    jpath = os.path.join(a.out, f"live-scan-{day}.json")
    with open(jpath, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=1, ensure_ascii=False)

    def money(v):
        return "no data" if v is None else f"${v:,.0f}"
    flagged = sorted((r for r in rows if r["verdict"] in ("block", "review")),
                     key=lambda r: -(r.get("liquidityUsd") or 0))
    md = [f"# Live scan, {day}", "",
          f"Started {started}, finished {finished} (UTC). CoinGecko plan: {cg.plan}. "
          f"Solana RPC: {doc['scan']['solanaRpc']}, commitment finalized.", "",
          "## Totals", "",
          f"- Targets: {len(targets)} coins CoinGecko lists on Solana ({len(queries)} search queries, "
          f"{a.pages} pages each at most).",
          f"- Candidates from the pool search: {len(cands)}. Read on-chain and judged: {len(rows)}.",
          "- Verdicts: " + ", ".join(f"{k} {v}" for k, v in sorted(tally.items())) + ".",
          f"- Flagged tokens with more than $1,000 of pool reserves: {totals['withLiquidityAbove1000Usd']}.",
          f"- Age of the flagged tokens, by the first transaction of the mint address: {totals['flaggedAge']['sinceCutoff']} "
          f"on or after {a.recent_since}, {totals['flaggedAge']['beforeCutoff']} before it, "
          f"{totals['flaggedAge']['unknown']} age unknown (the first transaction was not read).",
          f"- Not raised: {totals['notRaised']['total']}. {totals['notRaised']['tickerSharedByListedCoins']} of them carry a "
          "name or ticker that several listed coins share (a common word such as MAX); the search label of such a "
          f"row names one of those coins and says nothing about what the token copies. "
          f"{totals['notRaised']['oneListedCoin']} match one listed coin under the market cap floor.",
          f"- Flagged rows whose matched coin differs from the search label: {totals['flaggedOtherThanSearchTarget']} "
          "(the check decides by the on-chain name and ticker against the whole coin list).",
          f"- CoinGecko requests: {len(cg.calls)}.", "",
          "The scan is a floor: it sees what the pool search returns in the pages read.", "",
          "## Endpoints", ""] + [f"- `{e}`" for e in doc["scan"]["endpoints"]] + ["",
          "## Flagged tokens, by pool reserves", "",
          "| Mint | On-chain name | Ticker | Uses the name or ticker of | Verdict | Pool reserves | First transaction (slot, UTC) |",
          "|---|---|---|---|---|---:|---|"]
    for r in flagged:
        oc, ft = r.get("onChain") or {}, r.get("firstTransaction") or {}
        first = f"{ft['slot']:,}, {ft.get('blockTime') or 'no block time'}" if "slot" in ft else "age unknown"
        cell = lambda s: (s or "").replace("|", "/").replace("\n", " ").strip()  # noqa: E731
        md.append(f"| `{r['mint']}` | {cell(oc.get('name'))} | {cell(oc.get('symbol'))} | "
                  f"{(r.get('matchedCoin') or {}).get('name', '')} | {r['verdict']} | "
                  f"{money(r.get('liquidityUsd'))} | {first} |")
    md += ["", "## Not raised", "",
           "| Mint | On-chain name | Ticker | Listed coins with that name or ticker (market cap) | Pool reserves |",
           "|---|---|---|---|---:|"]
    cell = lambda s: (s or "").replace("|", "/").replace("\n", " ").strip()  # noqa: E731
    for r in sorted((r for r in rows if r["verdict"] == "reason_not_raised"), key=lambda r: -(r.get("liquidityUsd") or 0)):
        oc = r.get("onChain") or {}
        coins_txt = ", ".join(f"{c['name']} ({money(c['marketCapUsd'])})" for c in r.get("matchedListedCoins") or [])
        md.append(f"| `{r['mint']}` | {cell(oc.get('name'))} | {cell(oc.get('symbol'))} | {cell(coins_txt)} | "
                  f"{money(r.get('liquidityUsd'))} |")
    md += ["", f"Every row is in `live-scan-{day}.json` with the slot of the on-chain read.", "", ATTRIBUTION["text"], ""]
    with open(os.path.join(a.out, f"live-scan-{day}.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    print("written", jpath, json.dumps(doc["totals"]))


if __name__ == "__main__":
    main()

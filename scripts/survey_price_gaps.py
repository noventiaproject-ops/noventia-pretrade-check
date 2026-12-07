#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Noventia
"""Survey of price gaps between Jupiter quotes and CoinGecko onchain prices, used to propose the
price_gap thresholds (review above X %, block above Y %). Keyless, quotes only, no transactions.

For each liquid Solana mint and each size (USDC paid in), one Jupiter quote (USDC -> mint) is fetched and
the value received is compared with the value paid, both at CoinGecko onchain USD prices:
    gap % = 100 * (1 - outUi * price(mint) / (inUi * price(USDC)))
A positive gap means the quote gives less value than CoinGecko's reference price.

    python3 scripts/survey_price_gaps.py --out docs/recorded/price-gap-survey.json
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from noventia_pretrade_check import jupiter, solana  # noqa: E402
from noventia_pretrade_check.coingecko import ATTRIBUTION, CoinGecko  # noqa: E402
from noventia_pretrade_check.net import SourceUnavailable, utc_now  # noqa: E402

USDC = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
# Mint addresses: each is checked against CoinGecko's onchain token record (coingecko_coin_id) in the output.
MINTS = {
    "SOL (wrapped)": "So11111111111111111111111111111111111111112",
    "JUP": "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN",
    "USDT": "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB",
    "BONK": "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",
    "WIF": "EKpQGSJtjMFqKZ9KQanSqYXRcF8fBopzLHYxdM65zcjm",
    "JTO": "jtojtomepa8beP8AuQc6eXt5FriJwfFMwQx2v2f9mCL",
    "PYTH": "HZ1JovNiVvGrGNiiYvEozEVgZ58xaU3RKwX8eACQBCt3",
    "RAY": "4k3Dyjzvzp8eMZWUXbBCjEvwSkkk59S5iCNLY3QrkX6R",
    "mSOL": "mSoLzYCxHdYgdzU16g5QSh3i5K3z3KZK7ytfqcJm7So",
    "JitoSOL": "J1toso1uCk3RLmjorhTtrVwY9HJ7X8V9yYac6Y7kGCPn",
    "ORCA": "orcaEKTdK7LKz57vaAYr9QeNsVEPfiu6QeMU1kektZE",
    "W": "85VBFQZC9TZkfaptBWjvUw7YbZjy52A6mjtPGjstQAmQ",
    "RENDER": "rndrizKT3MK1iimdxRdWabcF7Zg7AR5T4nud4EkHBof",
    "POPCAT": "7GCihgDB8fe6KNjn2MYtkzZcRjQy3t9GHdC8uHYmW2hr",
    "HNT": "hntyVP6YFm1Hg25TN9WGLqM12b8TQmcknKrdu1oxWux",
    "JLP": "27G8MtK7VtTcCHkpASjSDdkWWYfoqT6ggEuKidVJidD4",
    "TRUMP": "6p6xgHyF7AeE6TZkSmFsko444wqoP15icUSqi2jfGiPN",
}
SIZES_USD = [100, 1_000, 10_000, 100_000]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--pause", type=float, default=2.2, help="seconds between Jupiter calls (keyless: 0.5 req/s)")
    a = ap.parse_args()
    cg = CoinGecko()
    started = utc_now()
    acc = solana.read_accounts([USDC] + list(MINTS.values()))
    # Which coin CoinGecko's onchain token record ties each mint to (one request for all mints).
    ident, ident_rec = cg._get(cg.onchain_root, "/networks/solana/tokens/multi/" + ",".join(MINTS.values()),
                               label="CoinGecko onchain")
    ids = {t["attributes"]["address"]: {"symbol": t["attributes"]["symbol"], "name": t["attributes"]["name"],
                                        "coingeckoCoinId": t["attributes"].get("coingecko_coin_id")}
           for t in ident.get("data", [])}
    rows, prices_by_round = [], []
    for size in SIZES_USD:
        try:
            prices = cg.onchain_prices([USDC] + list(MINTS.values()))
        except SourceUnavailable as e:
            print(f"price read failed: {e}", file=sys.stderr)
            return 4
        prices_by_round.append({"sizeUsd": size, "source": next(iter(prices.values()))["source"],
                                "prices": {m: v["priceUsd"] for m, v in prices.items()},
                                "reserves": {m: v["totalReserveUsd"] for m, v in prices.items()}})
        p_usdc = prices[USDC]["priceUsd"]
        for label, mint in MINTS.items():
            row = {"token": label, "mint": mint, "sizeUsd": size}
            dec = acc["accounts"][mint].get("decimals")
            if mint not in prices or dec is None:
                row["skipped"] = "no CoinGecko onchain price or no decimals"
                rows.append(row)
                continue
            try:
                q = jupiter.fetch_quote(USDC, mint, size * 10 ** 6)
            except SourceUnavailable as e:
                row["skipped"] = str(e)
                rows.append(row)
                time.sleep(a.pause)
                continue
            in_ui = int(q["inAmount"]) / 10 ** 6
            out_ui = int(q["outAmount"]) / 10 ** dec
            gap = 100 * (1 - out_ui * prices[mint]["priceUsd"] / (in_ui * p_usdc))
            row.update(inUi=in_ui, outUi=out_ui, priceUsd=prices[mint]["priceUsd"], usdcPriceUsd=p_usdc,
                       gapPct=round(gap, 4), jupiterPriceImpactPct=q.get("priceImpactPct"),
                       router=q.get("router"), route=[r["label"] for r in q["routePlan"]],
                       quoteFetchedAt=q["source"]["fetchedAt"], priceFetchedAt=prices[mint]["source"]["fetchedAt"],
                       totalReserveUsd=prices[mint]["totalReserveUsd"])
            rows.append(row)
            print(f"{label:14s} ${size:>7,}  gap {gap:+.3f} %", flush=True)
            time.sleep(a.pause)
    out = {"survey": "price gap, Jupiter quote vs CoinGecko onchain price", "startedAt": started,
           "finishedAt": utc_now(), "keyless": True, "transactions": "none (quotes only)",
           "attribution": ATTRIBUTION, "formula": "gapPct = 100 * (1 - outUi*price(mint) / (inUi*price(USDC)))",
           "solana": {k: acc[k] for k in ("slot", "readAt", "commitment", "method", "rpc")},
           "mintAccounts": {m: acc["accounts"][m] for m in [USDC] + list(MINTS.values())},
           "coingeckoTokenRecords": {"source": ident_rec, "byMint": ids},
           "priceRounds": prices_by_round, "rows": rows}
    with open(a.out, "w") as f:
        json.dump(out, f, indent=1)
        f.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

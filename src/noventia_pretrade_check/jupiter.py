# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Noventia
"""Jupiter quotes, quote only.

GET https://api.jup.ag/swap/v2/order without `taker` returns a routed quote and `transaction: null`
(https://developers.jup.ag/docs/swap: "No API key and no wallet are needed for a quote"). This module never
sends `taker`, never calls /execute, /build or any submit endpoint, and drops any transaction field it sees.
"""
import urllib.parse

from .net import SourceUnavailable, get_with_retry

ORDER_URL = "https://api.jup.ag/swap/v2/order"
FORBIDDEN_PARAMS = ("taker", "payer")


def fetch_quote(input_mint, output_mint, amount_raw, simulate_down=False):
    params = {"inputMint": input_mint, "outputMint": output_mint, "amount": str(int(amount_raw))}
    assert not any(k in params for k in FORBIDDEN_PARAMS)
    base = "http://127.0.0.1:9/swap/v2/order" if simulate_down else ORDER_URL
    url = base + "?" + urllib.parse.urlencode(params)
    out, fetched, http_date = get_with_retry(url, label="Jupiter /swap/v2/order", backoff=(3, 6, 12))
    if not isinstance(out, dict) or "outAmount" not in out:
        raise SourceUnavailable(f"Jupiter /swap/v2/order: no quote ({(out or {}).get('error') if isinstance(out, dict) else 'unexpected answer'})")
    q = normalise_quote(out)
    q["source"] = {"provider": "Jupiter Swap API (quote only, keyless)", "endpoint": url, "fetchedAt": fetched,
                   "httpDate": http_date, "suppliedBy": "fetched by check_pretrade"}
    return q


def normalise_quote(raw):
    """Accepts a Jupiter quote object (v2 /order or v1 /quote shape) and keeps only what the check reads.
    Any transaction in it is dropped: this package never signs or sends one."""
    if not isinstance(raw, dict):
        raise ValueError("quote must be an object")
    for f in ("inputMint", "outputMint", "inAmount", "outAmount"):
        if f not in raw:
            raise ValueError(f"quote is missing {f}")
    route = []
    for leg in raw.get("routePlan") or []:
        si = leg.get("swapInfo") or {}
        route.append({"ammKey": si.get("ammKey"), "label": si.get("label"), "inputMint": si.get("inputMint"),
                      "outputMint": si.get("outputMint"), "percent": leg.get("percent")})
    q = {"inputMint": raw["inputMint"], "outputMint": raw["outputMint"], "inAmount": str(raw["inAmount"]),
         "outAmount": str(raw["outAmount"]), "swapMode": raw.get("swapMode", "ExactIn"),
         "priceImpactPct": raw.get("priceImpactPct"), "router": raw.get("router"), "routePlan": route,
         "contextSlot": raw.get("contextSlot"), "transactionDropped": raw.get("transaction") is not None}
    if raw.get("testInput"):
        q["testInput"] = raw["testInput"]
    return q

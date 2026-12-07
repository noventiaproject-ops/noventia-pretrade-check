# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Noventia
"""check_pretrade: the one tool. Inputs: mint, amount, optional Jupiter quote. Output: allow, review or block,
with reasons and proofs. Reads only: no transaction is built, signed or sent; no wallet key is loaded.

Verdict rule: any block -> block; else any review or any source not read -> review; else allow.
A source that could not be read never yields allow (fail closed).
"""
import math

from . import __version__, jupiter, price_gap, solana, token_impersonation
from .coingecko import ATTRIBUTION, CoinGecko
from .net import SourceUnavailable, utc_now

USDC = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
WSOL = "So11111111111111111111111111111111111111112"
NOTE = ("check_pretrade reads public data only. It builds, signs and sends no transaction, and the caller decides "
        "what to do with the verdict.")


class InputError(ValueError):
    pass


def _num(value, unit, source=None, solana_ref=None, derived_from=None):
    n = {"value": value, "unit": unit}
    if source:
        n["coingecko" if "CoinGecko" in source.get("provider", "") else "source"] = {
            k: source[k] for k in ("provider", "endpoint", "fetchedAt", "field") if k in source}
    if solana_ref:
        n["solana"] = solana_ref
    if derived_from:
        n["derivedFrom"] = derived_from
    return n


def _reason(code, decision, text, message_code=None, proofs=None, params=None):
    r = {"code": code, "decision": decision, "messageCode": message_code or code, "text": text}
    if params:
        r["params"] = params
    r["proofs"] = proofs or []
    return r


def _not_read(code, what, detail):
    return _reason(f"not_read.{code}", "review",
                   f"{what} could not be read ({detail}). A check that could not be finished is not an allow.",
                   message_code=f"not_read.{code}", params={"source": code, "detail": detail})


def validate(mint, amount, quote, pay_mint):
    if not solana.valid_address(mint or ""):
        raise InputError("mint: not a Solana address")
    if pay_mint is not None and not solana.valid_address(pay_mint):
        raise InputError("pay_mint: not a Solana address")
    try:
        amt = float(amount)
    except (TypeError, ValueError):
        raise InputError("amount: not a number") from None
    if not math.isfinite(amt) or amt <= 0:
        raise InputError("amount: must be a positive number")
    if quote is not None:
        try:
            q = jupiter.normalise_quote(quote)
        except ValueError as e:
            raise InputError(f"quote: {e}") from None
        for f in ("inAmount", "outAmount"):
            if not str(q[f]).isdigit() or int(q[f]) <= 0:
                raise InputError(f"quote.{f}: must be a positive integer string (raw units)")
    return amt


def check_pretrade(mint, amount, quote=None, pay_mint=None, simulate_down=(), cg=None):
    """mint: the token to receive. amount: how many of it (UI units). quote: optional Jupiter quote object
    for paying pay_mint (default USDC) and receiving mint. simulate_down: names of sources to treat as down
    (coingecko, jupiter, solana) to show the fail-closed path."""
    amt = validate(mint, amount, quote, pay_mint)
    simulate_down = set(simulate_down or ())
    if quote is not None and pay_mint is None:
        pay_mint = quote["inputMint"]
    pay_mint = pay_mint or (USDC if mint != USDC else WSOL)
    cg = cg or CoinGecko(simulate_down="coingecko" in simulate_down)
    started = utc_now()
    reasons, not_read, numbers, proofs_common = [], [], {}, {}

    # 1. Solana: both mints at one finalized slot (owner program, decimals).
    mints_read = None
    try:
        mints_read = solana.read_accounts([mint, pay_mint],
                                          url="http://127.0.0.1:9" if "solana" in simulate_down else None)
    except SourceUnavailable as e:
        r = _not_read("solana_rpc", "The Solana mint accounts", str(e))
        reasons.append(r); not_read.append(r["params"])
    if mints_read:
        ref = lambda a: {"account": a, "slot": mints_read["slot"], "commitment": "finalized",  # noqa: E731
                         "readAt": mints_read["readAt"], "rpc": mints_read["rpc"]}
        proofs_common["mintAccounts"] = {a: dict(mints_read["accounts"][a], slot=mints_read["slot"])
                                         for a in (mint, pay_mint)}
        for a, role in ((mint, "mint"), (pay_mint, "pay_mint")):
            info = mints_read["accounts"][a]
            if not info.get("exists") or not info.get("isMint"):
                reasons.append(_reason("not_a_token_mint", "block",
                                       f"The {role} {a} is not a token mint on Solana mainnet at slot {mints_read['slot']}.",
                                       proofs=[{"kind": "solana-account", **ref(a), "exists": info.get("exists"),
                                                "owner": info.get("owner")}]))
            else:
                numbers[f"{role}Decimals"] = _num(info["decimals"], "decimals", solana_ref=ref(a))
                if info["tokenProgram"] != "spl-token":
                    reasons.append(_reason("token_program_not_supported", "review",
                                           f"The {role} is a Token-2022 mint. This check clears classic SPL Token mints only.",
                                           proofs=[{"kind": "solana-account", **ref(a), "owner": info["owner"]}]))

    # 2. token_impersonation (ported from the 1 Dec prototype).
    ti = None
    if "solana" not in simulate_down:
        try:
            ti = token_impersonation.evaluate(mint, cg)
        except SourceUnavailable as e:
            r = _not_read("solana_rpc", "The Solana mint metadata", str(e))
            reasons.append(r); not_read.append(r["params"])
    if ti:
        if ti.get("reasonObject"):
            ro = ti["reasonObject"]
            reasons.append(_reason(ro["code"], ro["decision"], ro["text"], ro["messageCode"], ro["proofs"], ro.get("params")))
        if ti.get("verdict") in ("reason_not_raised", "not_applicable") and ti.get("complete", True):
            lst = ti.get("coingeckoList") or {}
            reasons.append(_reason("token_impersonation", "allow", ti.get("why") or "not raised",
                                   "token_impersonation.not_raised",
                                   [{"kind": "coingecko-coin-list", "endpoint": lst.get("endpoint"),
                                     "fetchedAt": lst.get("fetchedAt"), "cached": lst.get("cached")}] if lst else [],
                                   {"listedAs": ti.get("listedAs")} if ti.get("listedAs") else None))
        if ti.get("notReadReason"):
            nr = ti["notReadReason"]
            reasons.append(_reason(nr["code"], "review", nr["text"], nr["messageCode"],
                                   params={"source": nr["code"].split(".", 1)[1], "detail": ti["notRead"][0]["detail"]}))
            not_read.append(ti["notRead"][0])
    ti_summary = None if ti is None else {k: ti.get(k) for k in ("verdict", "why", "complete", "coingeckoList", "listedAs",
                                                                  "tokenProgram") if ti.get(k) is not None}

    # 3. price_gap: CoinGecko onchain prices for both mints, then the quote (supplied or fetched).
    pg = {"thresholds": {"reviewAbovePct": price_gap.REVIEW_PCT, "blockAbovePct": price_gap.BLOCK_PCT,
                         "minReferenceReserveUsd": price_gap.MIN_RESERVE_USD}}
    prices = None
    try:
        prices = cg.onchain_prices([mint, pay_mint])
        missing = [m for m in (mint, pay_mint) if m not in prices]
        if missing:
            raise SourceUnavailable("no CoinGecko onchain price for " + ", ".join(missing))
    except SourceUnavailable as e:
        prices = None
        r = _not_read("coingecko_onchain_price", "CoinGecko's onchain price", str(e))
        r["code"] = "price_gap"; r["messageCode"] = "price_gap.not_read"
        reasons.append(r); not_read.append(r["params"])
    q = None
    if prices and mints_read and "mintDecimals" in numbers and "pay_mintDecimals" in numbers:
        dec_out, dec_in = numbers["mintDecimals"]["value"], numbers["pay_mintDecimals"]["value"]
        p_out, p_in = prices[mint], prices[pay_mint]
        numbers["referencePriceUsd"] = _num(p_out["priceUsd"], "USD per token", p_out["source"], ref(mint))
        numbers["payReferencePriceUsd"] = _num(p_in["priceUsd"], "USD per token", p_in["source"], ref(pay_mint))
        numbers["referenceReserveUsd"] = _num(p_out["totalReserveUsd"], "USD in pools",
                                              dict(p_out["source"], field=f"data.attributes.total_reserve_in_usd.{mint}"),
                                              ref(mint))
        if quote is not None:
            q = jupiter.normalise_quote(quote)
            q["source"] = {"provider": "Jupiter quote object supplied by the caller", "endpoint": None,
                           "fetchedAt": None, "suppliedBy": "caller"}
            if q["outputMint"] != mint or q["inputMint"] != pay_mint:
                reasons.append(_reason("price_gap", "block",
                                       f"The quote is for {q['inputMint']} -> {q['outputMint']}, not {pay_mint} -> {mint}.",
                                       "price_gap.quote_mismatch"))
                q = None
        else:
            pay_ui = amt * p_out["priceUsd"] / p_in["priceUsd"]
            pay_raw = int(round(pay_ui * 10 ** dec_in))
            numbers["quoteSizing"] = _num(pay_ui, "pay_mint tokens sent to Jupiter as amount",
                                          derived_from=["amount", "referencePriceUsd", "payReferencePriceUsd"])
            try:
                q = jupiter.fetch_quote(pay_mint, mint, pay_raw, simulate_down="jupiter" in simulate_down)
            except SourceUnavailable as e:
                r = _not_read("jupiter_quote", "The Jupiter quote", str(e))
                r["code"] = "price_gap"; r["messageCode"] = "price_gap.not_read"
                reasons.append(r); not_read.append(r["params"])
        if q:
            # The route's pool accounts, read on chain: they exist and which program owns them.
            route_read = None
            keys = [leg["ammKey"] for leg in q["routePlan"] if leg.get("ammKey") and solana.valid_address(leg["ammKey"])]
            if keys:
                try:
                    route_read = solana.read_accounts(keys)
                except SourceUnavailable as e:
                    route_read = {"error": str(e)}
            in_ui, out_ui, gap = price_gap.gap_pct(q["inAmount"], dec_in, q["outAmount"], dec_out,
                                                   p_in["priceUsd"], p_out["priceUsd"])
            qsrc = q["source"]
            qref = {"accounts": keys, "slot": route_read.get("slot") if route_read else None,
                    "readAt": route_read.get("readAt") if route_read else None,
                    "jupiterContextSlot": q.get("contextSlot")}
            numbers["quoteInAmount"] = _num(in_ui, "pay_mint tokens", qsrc, qref)
            numbers["quoteOutAmount"] = _num(out_ui, "mint tokens", qsrc, qref)
            numbers["valuePaidUsd"] = _num(in_ui * p_in["priceUsd"], "USD at CoinGecko onchain price",
                                           derived_from=["quoteInAmount", "payReferencePriceUsd"])
            numbers["valueReceivedUsd"] = _num(out_ui * p_out["priceUsd"], "USD at CoinGecko onchain price",
                                               derived_from=["quoteOutAmount", "referencePriceUsd"])
            numbers["gapPct"] = _num(round(gap, 4), "%", derived_from=["valuePaidUsd", "valueReceivedUsd"])
            decision, mcode, text = price_gap.decide(gap, p_out["totalReserveUsd"])
            proofs = [{"kind": "coingecko-onchain-price", "mint": m, "priceUsd": prices[m]["priceUsd"],
                       "endpoint": prices[m]["source"]["endpoint"], "fetchedAt": prices[m]["source"]["fetchedAt"]}
                      for m in (mint, pay_mint)]
            proofs.append({"kind": "jupiter-quote", **{k: qsrc.get(k) for k in ("provider", "endpoint", "fetchedAt", "suppliedBy")},
                           "inAmount": q["inAmount"], "outAmount": q["outAmount"],
                           **({"testInput": q["testInput"]} if q.get("testInput") else {})})
            proofs += [{"kind": "solana-account", "account": a, "slot": mints_read["slot"], "role": role,
                        "decimals": mints_read["accounts"][a].get("decimals")} for a, role in ((mint, "mint"), (pay_mint, "pay_mint"))]
            if route_read and "accounts" in route_read:
                proofs += [{"kind": "solana-account", "account": k, "slot": route_read["slot"], "role": "route pool",
                            "exists": route_read["accounts"][k].get("exists"), "owner": route_read["accounts"][k].get("owner")}
                           for k in keys]
            elif route_read:
                proofs.append({"kind": "solana-account", "role": "route pool", "notRead": route_read["error"]})
            reasons.append(_reason("price_gap", decision, text, mcode, proofs,
                                   {"gapPct": round(gap, 4), "reviewAbovePct": price_gap.REVIEW_PCT,
                                    "blockAbovePct": price_gap.BLOCK_PCT}))
            pg["quote"] = {k: q.get(k) for k in ("inputMint", "outputMint", "inAmount", "outAmount", "swapMode", "router",
                                                 "priceImpactPct", "routePlan", "contextSlot", "transactionDropped", "testInput")
                           if q.get(k) is not None}

    decisions = [r["decision"] for r in reasons]
    verdict = "block" if "block" in decisions else ("review" if ("review" in decisions or not_read) else "allow")
    if verdict == "allow" and not any(r["code"] == "price_gap" and r["decision"] == "allow" for r in reasons):
        verdict = "review"  # fail closed: allow needs a price_gap that was read and cleared
    for r in reasons:
        if r["decision"] == "allow":
            r["decision"] = "pass"
    order = {"block": 0, "review": 1, "pass": 2}
    reasons.sort(key=lambda r: order.get(r["decision"], 3))
    return {
        "tool": "check_pretrade", "version": __version__, "checkedAt": started,
        "input": {"mint": mint, "amount": amt, "payMint": pay_mint, "quoteSupplied": quote is not None,
                  **({"simulateDown": sorted(simulate_down)} if simulate_down else {})},
        "verdict": verdict,
        "complete": not not_read,
        "summary": _summary(verdict, reasons),
        "reasons": reasons,
        "notRead": not_read,
        "numbers": numbers,
        "priceGap": pg,
        "tokenImpersonation": ti_summary,
        "proofs": proofs_common,
        "coingeckoPlan": cg.plan,
        "attribution": ATTRIBUTION,
        "transactions": "none: no transaction was built, signed or sent",
        "note": NOTE,
    }


def _summary(verdict, reasons):
    top = [r for r in reasons if r["decision"] in ("block", "review")]
    if verdict == "allow":
        return "allow: " + next(r["text"] for r in reasons if r["code"] == "price_gap")
    if not top:
        return f"{verdict}: the price check did not clear the quote."
    return f"{verdict}: " + " ".join(r["text"] for r in top[:2])

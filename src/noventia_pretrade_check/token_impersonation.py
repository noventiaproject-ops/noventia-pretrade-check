# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Noventia
"""Reason `token_impersonation`: the token's on-chain name or ticker is that of a coin CoinGecko lists on Solana,
and the mint is not the one CoinGecko lists for that coin.

Ported from the 1 Dec 2026 prototype, examples/token-impersonation/check_mint.py on the branch
token-impersonation (last change in commit daf3dde, 2026-12-01 22:00:31 +0100). What changed in the port:
the HTTP, RPC and CoinGecko clients are the package's shared ones (net.py, solana.py, coingecko.py), the
fetch record is `endpoint` + `fetchedAt`, and the command-line entry point is gone (check.py calls evaluate()).
The matching rules, texts and thresholds are the prototype's.
"""
import base64
import unicodedata

from . import solana
from .net import SourceUnavailable
from .solana import TOKEN_2022_PROGRAM, TOKEN_PROGRAM, b58decode, find_pda

METADATA_PROGRAM = "metaqbxxUerdq28cj1RbAWkYQm3ybzjb6a8bt518x1s"
# Wormhole Token Bridge on Solana. Every wrapped asset it creates has as mint authority the program-derived
# address of ["mint_signer"] under this program; that address is computed below, not copied.
WORMHOLE_TOKEN_BRIDGE = "wormDTUJ6AWPNvk59vGQbDvGJmqbDTdgWgAqcLBCgUb"

# SOL is protected by exact match only. CoinGecko's coin list gives native SOL no Solana mint, so the names
# below are tied here to the Wrapped SOL mint. A token whose on-chain name or ticker is exactly one of them
# (case-folded, after trim) at any other mint raises the reason, whatever the market cap of the listed coins
# that share the ticker. No near-match and no partial match: mSOL, jitoSOL, bSOL and the like stay apart.
WRAPPED_SOL_MINT = "So11111111111111111111111111111111111111112"
SOL_EXACT = ("sol", "solana", "wrapped sol")


def sol_exact(s):
    return (s or "").strip().casefold() in SOL_EXACT


REASON_CODE = "token_impersonation"
MESSAGE_CODE = "verdict.recipient.token_impersonation"
REASON_TEXT = ("This token uses the name or ticker of {label}. "
               "The Solana mint CoinGecko lists for {coin} is {canonical}.")
REASON_TEXT_BRIDGE = ("This token uses the name or ticker of {label} and is minted by the Wormhole token bridge. "
                      "The Solana mint CoinGecko lists for {coin} is {canonical}.")
MESSAGE_CODE_BRIDGE = "verdict.recipient.token_impersonation_bridged"
REASON_TEXT_NEAR = ("This token's name or ticker looks like that of {label}. "
                    "The Solana mint CoinGecko lists for {coin} is {canonical}.")
MESSAGE_CODE_NEAR = "verdict.recipient.token_impersonation_near"
VERDICT_NOTE = "A verdict does not stop a transfer: Noventia holds no funds and signs for no one."
# Fail closed: when CoinGecko cannot be read, the reason is not raised AND the answer names what was not read.
NOT_READ_TEXT = {
    "coingecko_list": "CoinGecko's coin list could not be read, so this token was not compared with it.",
    "coingecko_markets": "CoinGecko's market data could not be read, so it is not known whether the matched coin is protected.",
}


def _rpc(method, params):
    return solana.rpc(method, params)[0]


_ZERO_WIDTH = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff\u00ad"), None)


def norm_name(s):
    if not s:
        return ""
    s = unicodedata.normalize("NFKC", s).translate(_ZERO_WIDTH).replace("\x00", "")
    return " ".join(s.split()).casefold()


def norm_symbol(s):
    s = norm_name(s).replace(" ", "")
    return s[1:] if s.startswith("$") else s


# ---------- near-match (second tier, decision review) ----------
# A curated table of Cyrillic, Greek and letter-like characters that render like Latin letters. It is in the
# spirit of the Unicode confusables of UTS #39 and is not that data file. Keys are the case-folded forms,
# because folding runs after case-fold (Cyrillic "Т" folds to "т" first).
CONFUSABLE = {
    # Cyrillic
    "а": "a", "в": "b", "с": "c", "ԁ": "d", "е": "e", "һ": "h", "н": "h", "і": "i", "ј": "j", "к": "k",
    "ӏ": "l", "м": "m", "о": "o", "р": "p", "ԛ": "q", "ѕ": "s", "т": "t", "у": "y", "ԝ": "w", "х": "x",
    # Greek
    "α": "a", "β": "b", "ε": "e", "ζ": "z", "η": "h", "ι": "i", "κ": "k", "μ": "m", "ν": "n", "ο": "o",
    "ρ": "p", "τ": "t", "υ": "y", "χ": "x",
    # letter-like symbols that NFKC leaves alone
    "\u212e": "e",  # ESTIMATED SYMBOL, drawn like a Latin e
}


def _is_latin_letter(ch):
    return ch.isalpha() and "LATIN" in unicodedata.name(ch, "")


def fold_confusables(normed, original):
    """Fold look-alike letters to Latin, only in a string that also has a Latin letter (mixed script).
    A string written wholly in Cyrillic or Greek is left as it is. `normed` is the case-folded form,
    `original` the NFKC form before case-fold, used to name the characters. Returns (folded, [changes])."""
    if not any(_is_latin_letter(ch) for ch in normed) or not any(ch in CONFUSABLE for ch in normed):
        return normed, []
    src = unicodedata.normalize("NFKC", original or "")
    changes = [{"char": ch, "codepoint": f"U+{ord(ch):04X}", "name": unicodedata.name(ch, "?"),
                "as": CONFUSABLE[ch.casefold()]}
               for ch in dict.fromkeys(ch for ch in src if ch.casefold() in CONFUSABLE)]
    return "".join(CONFUSABLE.get(ch, ch) for ch in normed), changes


def _drop_punct_space(s):
    # Unicode punctuation (categories P*) and whitespace go. Symbols such as "+" stay, so "USDC+" stays apart.
    return "".join(ch for ch in s if not ch.isspace() and not unicodedata.category(ch).startswith("P"))


def near_name(s):
    f, ch = fold_confusables(norm_name(s), s)
    return _drop_punct_space(f), ch


def near_symbol(s):
    f, ch = fold_confusables(norm_symbol(s), s)
    return _drop_punct_space(f), ch


# ---------- on-chain reads ----------
def read_mint(mint):
    res = _rpc("getAccountInfo", [mint, {"encoding": "jsonParsed", "commitment": "finalized"}])
    slot = res["context"]["slot"]
    acc = res["value"]
    if acc is None:
        return {"exists": False, "slot": slot}
    parsed = acc["data"].get("parsed") if isinstance(acc["data"], dict) else None
    info = {"exists": True, "slot": slot, "owner": acc["owner"],
            "isMint": bool(parsed and parsed.get("type") == "mint")}
    if not info["isMint"]:
        return info
    p = parsed["info"]
    # Whether an authority is set, without its address: the output names no wallet.
    info.update({"decimals": p.get("decimals"), "supply": p.get("supply"),
                 "mintAuthoritySet": p.get("mintAuthority") is not None,
                 "freezeAuthoritySet": p.get("freezeAuthority") is not None})
    # A bridge program's derived address is no wallet, so it may be shown.
    wh = find_pda([b"mint_signer"], WORMHOLE_TOKEN_BRIDGE)
    if p.get("mintAuthority") == wh:
        info["mintAuthorityIsWormholeTokenBridge"] = {"program": WORMHOLE_TOKEN_BRIDGE, "seeds": ["mint_signer"],
                                                      "address": wh}
    for ext in p.get("extensions") or []:
        if ext.get("extension") == "tokenMetadata":
            st = ext.get("state") or {}
            info["metadata"] = {"source": "token-2022 tokenMetadata extension", "address": mint,
                                "slot": slot, "name": st.get("name"), "symbol": st.get("symbol")}
    if "metadata" not in info:
        pda = find_pda([b"metadata", b58decode(METADATA_PROGRAM), b58decode(mint)], METADATA_PROGRAM)
        md = _rpc("getAccountInfo", [pda, {"encoding": "base64", "commitment": "finalized"}])
        if md["value"] is not None:
            raw = base64.b64decode(md["value"]["data"][0])
            o = 1 + 32 + 32
            nl = int.from_bytes(raw[o:o + 4], "little"); name = raw[o + 4:o + 4 + nl]; o += 4 + nl
            sl = int.from_bytes(raw[o:o + 4], "little"); sym = raw[o + 4:o + 4 + sl]
            info["metadata"] = {"source": "Metaplex metadata account", "address": pda,
                                "slot": md["context"]["slot"],
                                "name": name.decode("utf-8", "replace").rstrip("\x00"),
                                "symbol": sym.decode("utf-8", "replace").rstrip("\x00")}
    return info



def _not_read(out, what, detail):
    out.update(verdict="reason_not_raised", complete=False,
               why=f"{what} could not be read; the reason is not raised and the answer says so",
               notRead=[{"what": what, "reason": "source_unavailable", "detail": detail}],
               notReadReason={"code": f"not_read.{what}", "decision": "review",
                              "messageCode": f"verdict.not_read.{what}", "text": NOT_READ_TEXT[what], "params": {}})
    return out


def evaluate(mint, cg, min_mcap=10_000_000):
    out = {"mint": mint, "reason": REASON_CODE, "complete": True}
    m = read_mint(mint)
    out["mintAccount"] = m
    if not m["exists"] or not m.get("isMint"):
        out.update(verdict="not_applicable", why="not a token mint on chain" if m["exists"] else "no account")
        return out
    out["tokenProgram"] = {TOKEN_PROGRAM: "SPL Token (classic)", TOKEN_2022_PROGRAM: "Token-2022"}.get(m["owner"], m["owner"])
    md = m.get("metadata") or {}
    if not md:
        out.update(verdict="not_applicable", why="no on-chain name or symbol found")
        return out

    try:
        coins, list_meta = cg.coins_list()
    except SourceUnavailable as e:
        return _not_read(out, "coingecko_list", str(e))
    out["coingeckoList"] = {k: list_meta[k] for k in ("plan", "endpoint", "fetchedAt", "cached", "stale")}
    on_sol = [c for c in coins if (c.get("platforms") or {}).get("solana")]
    by_mint = {}
    for c in on_sol:
        by_mint.setdefault(c["platforms"]["solana"].strip(), []).append(c)
    if mint in by_mint:
        c = by_mint[mint][0]
        out.update(verdict="reason_not_raised",
                   why=f"CoinGecko lists this mint as the Solana mint of {c['name']} ({c['symbol'].upper()}), id {c['id']}.",
                   listedAs=[{"id": x["id"], "name": x["name"], "symbol": x["symbol"]} for x in by_mint[mint]])
        return out

    s_on, n_on = norm_symbol(md.get("symbol")), norm_name(md.get("name"))
    (s_near, s_fold), (n_near, n_fold) = near_symbol(md.get("symbol")), near_name(md.get("name"))
    matches = []
    sol_how = [k for k, v in (("symbol", md.get("symbol")), ("name", md.get("name"))) if sol_exact(v)]
    wsol = (by_mint.get(WRAPPED_SOL_MINT) or [None])[0]
    if sol_how and wsol is None:
        # The rule does not depend on CoinGecko listing Wrapped SOL: the mint is fixed above.
        wsol = {"id": "wrapped-solana", "symbol": "wsol", "name": "Wrapped SOL", "platforms": {"solana": WRAPPED_SOL_MINT}}
        on_sol = on_sol + [wsol]
    for c in on_sol:
        how, near = [], []
        if c is wsol and sol_how:
            matches.append((c, sol_how, []))
            continue
        if s_on and s_on == norm_symbol(c["symbol"]):
            how.append("symbol")
        if n_on and n_on == norm_name(c["name"]):
            how.append("name")
        if not how:
            if s_near and s_near == near_symbol(c["symbol"])[0]:
                near.append("symbol")
            if n_near and n_near == near_name(c["name"])[0]:
                near.append("name")
        if how or near:
            matches.append((c, how, near))
    if not matches:
        out.update(verdict="reason_not_raised", why="the on-chain name and symbol match no coin CoinGecko lists on Solana, exactly or as a near-match")
        return out

    ids = [c["id"] for c, _, _ in matches[:250]]
    try:
        mk, mk_meta = cg.coins_markets(ids)
    except SourceUnavailable as e:
        return _not_read(out, "coingecko_markets", str(e))
    caps = {x["id"]: x for x in mk}
    cands = []
    for c, how, near in matches:
        x = caps.get(c["id"], {})
        cands.append({"id": c["id"], "name": c["name"], "symbol": c["symbol"],
                      "matchKind": "exact" if how else "near", "matchedOn": how or near,
                      "canonicalMint": c["platforms"]["solana"].strip(),
                      "marketCapUsd": x.get("market_cap"), "marketCapRank": x.get("market_cap_rank"),
                      "volume24hUsd": x.get("total_volume"), "lastUpdated": x.get("last_updated")})
    cands.sort(key=lambda r: -(r["marketCapUsd"] or 0))
    out["matchedListedCoins"] = cands
    out["marketsRead"] = mk_meta
    protected = [r for r in cands if (r["marketCapUsd"] or 0) >= min_mcap]
    # Exact matches decide first (block). A near-match on a protected coin gives review.
    anchor = next((r for r in protected if r["matchKind"] == "exact"), None) or next(iter(protected), None)
    if sol_how:
        # SOL by exact match: Wrapped SOL is the anchor, with no market cap floor.
        anchor = next(r for r in cands if r["canonicalMint"] == WRAPPED_SOL_MINT)
        anchor["protectedBy"] = "sol_exact"
    if anchor is None:
        out.update(verdict="reason_not_raised",
                   why=f"the name or symbol matches listed coins, none with a market cap of {min_mcap:,.0f} US dollars or more")
        return out
    near_tier = anchor["matchKind"] == "near"

    canon = _rpc("getAccountInfo", [anchor["canonicalMint"], {"encoding": "base64", "commitment": "finalized", "dataSlice": {"offset": 0, "length": 0}}])
    # The ticker as the token writes it when it equals CoinGecko's symbol ignoring case, else CoinGecko's symbol upper-cased.
    exact_ticker = norm_symbol(md.get("symbol")) == norm_symbol(anchor["symbol"])
    ticker = md.get("symbol").strip() if exact_ticker else anchor["symbol"].upper()
    label = anchor["name"] if norm_name(anchor["name"]) == norm_name(ticker) else f"{anchor['name']} ({ticker})"
    bridged = m.get("mintAuthorityIsWormholeTokenBridge")
    # Exact match: block. Near-match, or an exact match on a Wormhole-wrapped mint (a real bridged copy
    # that CoinGecko does not list on Solana, or a wrapped copy of some other token): review.
    decision = "review" if (near_tier or bridged) else "block"
    out["verdict"] = decision
    out["matchedCoin"] = anchor
    params = {"coin": anchor["name"], "ticker": ticker, "canonical": anchor["canonicalMint"],
              "coingeckoId": anchor["id"], "matchKind": anchor["matchKind"], "matchedOn": anchor["matchedOn"],
              "onchainName": md.get("name"), "onchainSymbol": md.get("symbol")}
    if near_tier:
        params["folded"] = {"symbol": s_near, "name": n_near,
                            "lookAlikeCharacters": list({x["codepoint"]: x for x in s_fold + n_fold}.values())[:20]}
    if bridged:
        params["bridge"] = "wormhole"
    if near_tier:
        mcode, tmpl = MESSAGE_CODE_NEAR, REASON_TEXT_NEAR
    elif bridged:
        mcode, tmpl = MESSAGE_CODE_BRIDGE, REASON_TEXT_BRIDGE
    else:
        mcode, tmpl = MESSAGE_CODE, REASON_TEXT
    out["reasonObject"] = {
        "code": REASON_CODE, "decision": decision, "messageCode": mcode,
        "text": tmpl.format(label=label, coin=anchor["name"], canonical=anchor["canonicalMint"]),
        "params": params,
        "proofs": [
            {"kind": "coingecko-coin", "coingeckoId": anchor["id"], "platform": "solana",
             "canonicalMint": anchor["canonicalMint"], "source": list_meta["endpoint"], "fetchedAt": list_meta["fetchedAt"],
             "plan": list_meta["plan"]},
            {"kind": "solana-account", "address": anchor["canonicalMint"], "slot": canon["context"]["slot"]},
            {"kind": "solana-account", "address": mint, "slot": m["slot"]},
        ] + ([{"kind": "solana-account", "address": md["address"], "slot": md["slot"]}] if md.get("address") != mint else [])
          + ([{"kind": "derived-address", "program": bridged["program"], "seeds": bridged["seeds"],
               "address": bridged["address"], "role": "mint authority of this mint, read at the mint's slot"}] if bridged else []),
    }
    return out


# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Noventia
"""Mainnet reads over public JSON-RPC. Read-only methods only: getAccountInfo, getMultipleAccounts.

base58, the ed25519 on-curve test and find_pda are ported from the 1 Dec token_impersonation prototype
(examples/token-impersonation/check_mint.py, commit daf3dde, 2026-12-01).
"""
import hashlib
import os
import urllib.parse

from .net import SourceUnavailable, get_with_retry

DEFAULT_RPC = "https://api.mainnet-beta.solana.com"
TOKEN_PROGRAM = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
TOKEN_2022_PROGRAM = "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"
# The only RPC methods this package sends. A test checks that nothing else is ever sent.
READ_METHODS = ("getAccountInfo", "getMultipleAccounts")

B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def rpc_url():
    return os.environ.get("SOLANA_RPC_URL", DEFAULT_RPC)


def public_rpc_name(url):
    """The RPC as shown in output: scheme and host only, so a key in a provider URL is never printed."""
    p = urllib.parse.urlsplit(url)
    return f"{p.scheme}://{p.hostname}" if p.hostname else "custom"


def b58decode(s):
    n = 0
    for c in s:
        n = n * 58 + B58.index(c)
    raw = n.to_bytes((n.bit_length() + 7) // 8, "big") if n else b""
    pad = len(s) - len(s.lstrip("1"))
    return b"\x00" * pad + raw


def b58encode(b):
    n = int.from_bytes(b, "big")
    out = ""
    while n:
        n, r = divmod(n, 58)
        out = B58[r] + out
    pad = len(b) - len(b.lstrip(b"\x00"))
    return "1" * pad + out


def valid_address(s):
    try:
        return isinstance(s, str) and 32 <= len(s) <= 44 and all(c in B58 for c in s) and len(b58decode(s)) == 32
    except ValueError:
        return False


_P = 2 ** 255 - 19
_D = (-121665 * pow(121666, _P - 2, _P)) % _P


def _on_curve(b):
    """True when 32 bytes decode to a point on ed25519 (a PDA must not)."""
    y = int.from_bytes(b, "little") & ((1 << 255) - 1)
    if y >= _P:
        return False
    y2 = y * y % _P
    u = (y2 - 1) % _P
    v = (_D * y2 + 1) % _P
    x2 = u * pow(v, _P - 2, _P) % _P
    if x2 == 0:
        return True
    return pow(x2, (_P - 1) // 2, _P) == 1


def find_pda(seeds, program_id):
    prog = b58decode(program_id)
    for bump in range(255, -1, -1):
        h = hashlib.sha256(b"".join(seeds) + bytes([bump]) + prog + b"ProgramDerivedAddress").digest()
        if not _on_curve(h):
            return b58encode(h)
    raise ValueError("no PDA")


def rpc(method, params, url=None):
    if method not in READ_METHODS:
        raise ValueError(f"{method} is not a read method this package sends")
    url = url or rpc_url()
    out, fetched, _ = get_with_retry(url, label=f"Solana RPC {method}",
                                     body={"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
    if "error" in out:
        raise SourceUnavailable(f"Solana RPC {method}: {out['error'].get('message')}")
    return out["result"], fetched


def read_accounts(addresses, url=None):
    """getMultipleAccounts (jsonParsed, finalized). Returns {slot, readAt, rpc, accounts: {addr: info}}.
    For a token mint, info has the token program and decimals. No wallet is named in the output."""
    addresses = list(dict.fromkeys(addresses))
    res, fetched = rpc("getMultipleAccounts", [addresses, {"encoding": "jsonParsed", "commitment": "finalized"}], url)
    slot = res["context"]["slot"]
    accounts = {}
    for addr, acc in zip(addresses, res["value"]):
        if acc is None:
            accounts[addr] = {"exists": False}
            continue
        info = {"exists": True, "owner": acc["owner"]}
        data = acc.get("data")
        parsed = data.get("parsed") if isinstance(data, dict) else None
        if parsed and parsed.get("type") == "mint" and acc["owner"] in (TOKEN_PROGRAM, TOKEN_2022_PROGRAM):
            p = parsed["info"]
            info.update(isMint=True, decimals=p.get("decimals"), supply=p.get("supply"),
                        tokenProgram="spl-token" if acc["owner"] == TOKEN_PROGRAM else "token-2022")
        accounts[addr] = info
    return {"slot": slot, "readAt": fetched, "commitment": "finalized", "method": "getMultipleAccounts",
            "rpc": public_rpc_name(url or rpc_url()), "accounts": accounts}

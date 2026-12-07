# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Noventia
"""token_impersonation.evaluate with the chain read and CoinGecko replaced offline. The coin list entries
here are a SYNTHETIC excerpt in CoinGecko's /coins/list?include_platform=true shape."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from noventia_pretrade_check import token_impersonation as ti  # noqa: E402
from noventia_pretrade_check.net import SourceUnavailable  # noqa: E402

USDT = "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"
COPY = "HBiHPHC6JFCE3cfCrERiFnJUVTzGErhZm9RmsTtzDJUb"
WSOL = "So11111111111111111111111111111111111111112"
# Liquid staking and other SOL-named tokens CoinGecko lists on Solana: (mint, name, ticker, id).
SOL_NAMED = [
    ("mSoLzYCxHdYgdzU16g5QSh3i5K3z3KZK7ytfqcJm7So", "Marinade Staked SOL", "mSOL", "msol"),
    ("J1toso1uCk3RLmjorhTtrVwY9HJ7X8V9yYac6Y7kGCPn", "Jito Staked SOL", "JitoSOL", "jito-staked-sol"),
    ("bSo13r4TkiE4KumL71LsHTPpL2euBYLFx6h9HP3piy1", "BlazeStake Staked SOL", "bSOL", "blazestake-staked-sol"),
    ("jupSoLaHXQiZZTSfEWMTRRgpnyFm8f6sZdosWBjx93v", "Jupiter Staked SOL", "JupSOL", "jupiter-staked-sol"),
    ("7dHbWXmci3dT8UFYWYZweBLXgycu7Y3iL6trKn1Y7ARj", "Lido Staked SOL", "stSOL", "lido-staked-sol"),
    ("5oVNBeEEQvYi1cX3ir8Dx5n1P7pdxydbGF2X4TxVusJm", "Infinity", "INF", "socean-staked-sol"),
]
LIST = [{"id": "tether", "symbol": "usdt", "name": "Tether", "platforms": {"solana": USDT}},
        {"id": "wrapped-solana", "symbol": "wsol", "name": "Wrapped SOL", "platforms": {"solana": WSOL}},
        {"id": "solana", "symbol": "sol", "name": "Solana", "platforms": {}},
        # a small listed coin that shares the ticker SOL, under the market cap floor
        {"id": "small-sol", "symbol": "sol", "name": "Small Sol Coin", "platforms": {"solana": "SmaLL11111111111111111111111111111111111111"}},
        ] + [{"id": i, "symbol": s.lower(), "name": n, "platforms": {"solana": m}} for m, n, s, i in SOL_NAMED]
META = {"source": "endpoint", "endpoint": "https://api.coingecko.com/api/v3/coins/list?include_platform=true",
        "fetchedAt": "2026-12-02T07:00:00.000Z", "plan": "keyless", "cached": False, "stale": False}


class CG:
    plan = "keyless"

    def __init__(self, down=False):
        self.down = down

    def coins_list(self):
        if self.down:
            raise SourceUnavailable("CoinGecko /coins/list: not reachable (test)")
        return LIST, META

    def coins_markets(self, ids):
        caps = {"tether": 180e9, "wrapped-solana": 5e6, "small-sol": 2e5}
        return [{"id": i, "market_cap": caps.get(i, 1e9), "market_cap_rank": 3, "total_volume": 1e9,
                 "last_updated": "2026-12-02T06:59:00.000Z"} for i in ids], dict(META, endpoint="https://api.coingecko.com/api/v3/coins/markets")


def mint(addr, name, symbol):
    return {"exists": True, "slot": 476476000, "owner": ti.TOKEN_PROGRAM, "isMint": True, "decimals": 6,
            "metadata": {"source": "Metaplex metadata account", "address": "Meta111111111111111111111111111111111111111",
                         "slot": 476476000, "name": name, "symbol": symbol}}


class Evaluate(unittest.TestCase):
    def ev(self, m, cg=None):
        with mock.patch.object(ti, "read_mint", return_value=m), \
                mock.patch.object(ti, "_rpc", return_value={"context": {"slot": 476476001}, "value": None}):
            return ti.evaluate(m.get("_addr", COPY), cg or CG())

    def test_copy_blocks(self):
        out = self.ev(mint(COPY, "Tether USD", "USDT"))
        self.assertEqual(out["verdict"], "block")
        self.assertIn(USDT, out["reasonObject"]["text"])

    def test_sol_exact_blocks_at_another_mint(self):
        # Wrapped SOL is given a market cap under the floor here: the SOL rule has no floor.
        for name, symbol in (("Solana", "SOL"), ("My Coin", "sol"), ("  SOLANA ", "XYZ"), ("Wrapped SOL", "ABC"),
                             ("Anything", "Wrapped Sol"), ("Sol", "SOLX")):
            out = self.ev(mint(COPY, name, symbol))
            self.assertEqual(out["verdict"], "block", (name, symbol))
            self.assertEqual(out["reasonObject"]["params"]["canonical"], WSOL)
            self.assertIn(WSOL, out["reasonObject"]["text"])

    def test_wrapped_sol_itself_is_silent(self):
        m = mint(WSOL, "Wrapped SOL", "SOL"); m["_addr"] = WSOL
        self.assertEqual(self.ev(m)["verdict"], "reason_not_raised")

    def test_listed_sol_named_tokens_stay_silent(self):
        for addr, name, symbol, _ in SOL_NAMED:
            m = mint(addr, name, symbol); m["_addr"] = addr
            out = self.ev(m)
            self.assertEqual(out["verdict"], "reason_not_raised", symbol)
            self.assertIn("listedAs", out)

    def test_sol_rule_has_no_partial_or_near_match(self):
        # Unlisted mints whose name only contains SOL, or spells it with a look-alike letter: the SOL rule is silent.
        for name, symbol in (("Super Staked SOL", "ssSOL"), ("Solana Dog", "SOLDOG"), ("Sоl", "SОL"),
                             ("SOL.", "SOL+"), ("Wrapped SOL 2", "WSOL2")):
            out = self.ev(mint(COPY, name, symbol))
            self.assertNotEqual(out["verdict"], "block", (name, symbol))
            self.assertNotEqual((out.get("matchedCoin") or {}).get("protectedBy"), "sol_exact", (name, symbol))

    def test_listed_mint_not_raised(self):
        m = mint(USDT, "USDT", "USDT"); m["_addr"] = USDT
        out = self.ev(m)
        self.assertEqual(out["verdict"], "reason_not_raised")

    def test_near_match_reviews(self):
        out = self.ev(mint(COPY, "Some Coin", "USD\u0422"))  # synthetic: Cyrillic TE in the ticker only
        self.assertEqual(out["verdict"], "review")

    def test_list_down_is_not_read(self):
        out = self.ev(mint(COPY, "Tether USD", "USDT"), CG(down=True))
        self.assertFalse(out["complete"])
        self.assertEqual(out["notReadReason"]["decision"], "review")


if __name__ == "__main__":
    unittest.main()

# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Noventia
"""Offline stand-ins for the network sources, so the unit tests make no network call."""
from noventia_pretrade_check.net import SourceUnavailable

USDC = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
JUP = "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN"
FAKE_USDT = "HBiHPHC6JFCE3cfCrERiFnJUVTzGErhZm9RmsTtzDJUb"
POOL = "Et6HnPjetV8AzmxNAfzKJ6ax5VM82ZB7phY465Ns5iZW"
SRC = {"endpoint": "https://api.geckoterminal.com/api/v2/simple/networks/solana/token_price/x", "fetchedAt": "2026-12-02T07:00:00.000Z",
       "provider": "CoinGecko onchain data via the GeckoTerminal public API (keyless)", "plan": "keyless"}


class FakeCG:
    plan = "keyless"

    def __init__(self, prices=None, down=False, reserves=None):
        self.prices = prices if prices is not None else {USDC: 1.0, JUP: 0.25, FAKE_USDT: 1.0}
        self.reserves = reserves or {}
        self.down = down

    def onchain_prices(self, mints):
        if self.down:
            raise SourceUnavailable("CoinGecko onchain: not reachable (test)")
        return {m: {"priceUsd": self.prices[m], "totalReserveUsd": self.reserves.get(m, 5_000_000.0),
                    "volume24hUsd": None, "marketCapUsd": None, "source": dict(SRC, field=m)}
                for m in mints if m in self.prices}


def accounts(mints, token_program="spl-token", decimals=6):
    return {"slot": 476476000, "readAt": "2026-12-02T07:00:00.000Z", "commitment": "finalized",
            "method": "getMultipleAccounts", "rpc": "https://api.mainnet-beta.solana.com",
            "accounts": {m: ({"exists": True, "owner": "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA", "isMint": True,
                              "decimals": decimals, "supply": "1", "tokenProgram": token_program}
                             if m != POOL else {"exists": True, "owner": "ZERoFiProgram1111111111111111111111111111"})
                         for m in mints}}


def quote(out_amount="200000000", in_amount="50000000", out_mint=JUP, in_mint=USDC, **extra):
    q = {"inputMint": in_mint, "outputMint": out_mint, "inAmount": in_amount, "outAmount": out_amount,
         "swapMode": "ExactIn", "routePlan": [{"percent": 100, "swapInfo": {"ammKey": POOL, "label": "Test",
                                                                             "inputMint": in_mint, "outputMint": out_mint}}]}
    q.update(extra)
    return q


TI_LISTED = {"verdict": "reason_not_raised", "complete": True, "why": "CoinGecko lists this mint as the Solana mint of Jupiter (JUP).",
             "listedAs": [{"id": "jupiter-exchange-solana"}],
             "coingeckoList": {"plan": "keyless", "endpoint": "https://api.coingecko.com/api/v3/coins/list?include_platform=true",
                               "fetchedAt": "2026-12-02T07:00:00.000Z", "cached": False, "stale": False}}
TI_BLOCK = {"verdict": "block", "complete": True,
            "reasonObject": {"code": "token_impersonation", "decision": "block", "messageCode": "verdict.recipient.token_impersonation",
                             "text": "This token uses the name or ticker of Tether (USDT).", "params": {},
                             "proofs": [{"kind": "solana-account", "address": FAKE_USDT, "slot": 1}]}}
TI_NOT_READ = {"verdict": "reason_not_raised", "complete": False,
               "notRead": [{"what": "coingecko_list", "reason": "source_unavailable", "detail": "test"}],
               "notReadReason": {"code": "not_read.coingecko_list", "decision": "review",
                                 "messageCode": "verdict.not_read.coingecko_list", "text": "not read", "params": {}}}

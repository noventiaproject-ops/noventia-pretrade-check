# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Noventia
"""The totals of scripts/live_scan.py, from synthetic rows. No network call."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import live_scan  # noqa: E402


def row(verdict, first=None, matched=None, target="tether", coins=(), liq=0):
    r = {"verdict": verdict, "searchTarget": target, "liquidityUsd": liq,
         "matchedListedCoins": [{"coingeckoId": c, "marketCapUsd": 1} for c in coins]}
    if first is not None:
        r["firstTransaction"] = first
    if matched:
        r["matchedCoin"] = {"coingeckoId": matched}
    return r


class Summary(unittest.TestCase):
    def test_age_unknown_is_on_neither_side_of_the_cutoff(self):
        rows = [row("block", {"slot": 1, "blockTime": "2026-11-05T00:00:00Z"}, "tether"),
                row("block", {"slot": 1, "blockTime": "2026-11-04T23:59:59Z"}, "tether"),
                row("block", {"notRead": "more than 5,000 signatures; the oldest was not reached"}, "tether"),
                row("block", {"slot": 1, "blockTime": None}, "tether"),
                row("block", None, "tether")]
        t = live_scan.summarise(rows, "2026-11-05")
        self.assertEqual(t["flaggedAge"], {"sinceCutoff": 1, "beforeCutoff": 1, "unknown": 3})
        self.assertEqual(sum(t["flaggedAge"].values()), t["byVerdict"]["block"])

    def test_common_word_ticker_is_told_apart(self):
        # "MAX" at an unrelated mint: found by the search for Mastercard xStock, matched by four small listed coins.
        rows = [row("reason_not_raised", target="mastercard-xstock", coins=("mastercard-xstock", "max-2", "max-3", "max-coin")),
                row("reason_not_raised", target="berkshire-hathaway-xstock", coins=("berkshire-hathaway-xstock",))]
        self.assertEqual(live_scan.summarise(rows, "2026-11-05")["notRaised"],
                         {"total": 2, "tickerSharedByListedCoins": 1, "oneListedCoin": 1, "noListedCoin": 0})

    def test_matched_coin_other_than_the_search_label_is_counted(self):
        rows = [row("block", matched="world-mobile-token", target="walmart-xstock", liq=1500),
                row("block", matched="tether", target="tether", liq=10),
                row("block", matched="wrapped-solana", target="solana", liq=10)]
        t = live_scan.summarise(rows, "2026-11-05")
        self.assertEqual((t["flaggedOtherThanSearchTarget"], t["withLiquidityAbove1000Usd"]), (1, 1))


if __name__ == "__main__":
    unittest.main()

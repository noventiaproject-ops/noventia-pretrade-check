#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Noventia
"""
Unit tests of the name and symbol normaliser. Every string here is SYNTHETIC: typed in this file to show
what the normaliser does. None is a recorded on-chain case.
Ported from the 1 Dec prototype (examples/token-impersonation/test_normalise.py, commit daf3dde).
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from noventia_pretrade_check.token_impersonation import near_name, near_symbol, norm_name, norm_symbol  # noqa: E402


class Exact(unittest.TestCase):
    def test_trim_and_case(self):
        self.assertEqual(norm_name("  Tether   USD "), "tether usd")  # synthetic
        self.assertEqual(norm_symbol("usdt"), "usdt")
        self.assertEqual(norm_symbol("$USDC"), "usdc")

    def test_zero_width_and_nul(self):
        self.assertEqual(norm_symbol("US\u200bDC\x00\x00"), "usdc")  # synthetic

    def test_fullwidth(self):
        self.assertEqual(norm_symbol("\uff35\uff33\uff24\uff23"), "usdc")  # synthetic, NFKC

    def test_punctuation_is_not_exact(self):
        self.assertNotEqual(norm_name("USD Coin."), norm_name("USD Coin"))  # synthetic


class Near(unittest.TestCase):
    def test_trailing_punctuation(self):
        self.assertEqual(near_name("USD Coin.")[0], near_name("USD Coin")[0])  # synthetic

    def test_cyrillic_in_latin_word(self):
        self.assertEqual(near_symbol("USD\u0421")[0], "usdc")  # synthetic: Cyrillic capital ES
        self.assertEqual(near_name("\u0422ether")[0], "tether")  # synthetic: Cyrillic capital TE

    def test_letterlike_e(self):
        self.assertEqual(near_name("T\u212eth\u212er")[0], "tether")  # synthetic: ESTIMATED SYMBOL

    def test_whole_cyrillic_word_left_alone(self):
        self.assertEqual(near_symbol("\u0421\u041e\u041a")[0], "\u0441\u043e\u043a")  # synthetic, no Latin letter

    def test_bridge_suffixes_stay_apart(self):
        for s in ("USDC.e", "USDCet", "USDCbs", "USDCpo", "USDC+", "jlUSDC"):  # synthetic strings
            self.assertNotEqual(near_symbol(s)[0], "usdc", s)


if __name__ == "__main__":
    unittest.main()

# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Noventia
"""check_pretrade with every network source replaced by an offline stand-in. No network call is made."""
import io
import json
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from noventia_pretrade_check import check, jupiter, mcp_server, price_gap, solana, token_impersonation  # noqa: E402
from noventia_pretrade_check.net import SourceUnavailable  # noqa: E402
import fakes as F  # noqa: E402


def run(mint=F.JUP, amount=200, q=None, cg=None, ti=F.TI_LISTED, fetched=None, tp="spl-token", rpc_down=False, **kw):
    fetched = fetched or dict(jupiter.normalise_quote(F.quote()), source={
        "provider": "Jupiter Swap API (quote only, keyless)", "endpoint": "https://api.jup.ag/swap/v2/order?x",
        "fetchedAt": "2026-12-02T07:00:01.000Z", "suppliedBy": "fetched by check_pretrade"})

    def ra(addrs, url=None):
        if rpc_down:
            raise SourceUnavailable("Solana RPC: not reachable (test)")
        return F.accounts(addrs, token_program=tp)
    with mock.patch.object(solana, "read_accounts", side_effect=ra), \
            mock.patch.object(token_impersonation, "evaluate", return_value=ti), \
            mock.patch.object(jupiter, "fetch_quote", return_value=fetched) as fq:
        out = check.check_pretrade(mint, amount, q, cg=cg or F.FakeCG(), **kw)
    return out, fq


class Verdicts(unittest.TestCase):
    def test_allow_when_quote_matches_reference(self):
        out, fq = run()  # 50 USDC -> 200 JUP at 0.25: gap 0 %
        self.assertEqual(out["verdict"], "allow")
        self.assertTrue(out["complete"])
        self.assertEqual(out["numbers"]["gapPct"]["value"], 0.0)
        fq.assert_called_once()

    def test_review_between_thresholds(self):
        out, _ = run(q=F.quote(out_amount="193000000"))  # 3.5 % less
        self.assertEqual(out["verdict"], "review")
        self.assertAlmostEqual(out["numbers"]["gapPct"]["value"], 3.5, places=3)

    def test_block_above_block_threshold(self):
        out, _ = run(q=F.quote(out_amount="170000000"))  # 15 % less
        self.assertEqual(out["verdict"], "block")
        self.assertEqual(out["reasons"][0]["messageCode"], "price_gap.block")

    def test_quote_far_above_reference_is_review(self):
        out, _ = run(q=F.quote(out_amount="230000000"))  # 15 % more than the reference
        self.assertEqual(out["verdict"], "review")
        self.assertEqual(out["reasons"][0]["messageCode"], "price_gap.quote_above_reference")

    def test_impersonation_blocks_even_with_a_clean_price(self):
        out, _ = run(mint=F.FAKE_USDT, amount=100, ti=F.TI_BLOCK,
                     fetched=dict(jupiter.normalise_quote(F.quote(out_mint=F.FAKE_USDT, out_amount="100000000", in_amount="100000000")),
                                  source={"provider": "Jupiter", "endpoint": "e", "fetchedAt": "t", "suppliedBy": "fetched"}))
        self.assertEqual(out["verdict"], "block")
        self.assertEqual(out["reasons"][0]["code"], "token_impersonation")

    def test_quote_for_another_mint_blocks(self):
        out, _ = run(q=F.quote(out_mint=F.FAKE_USDT))
        self.assertEqual(out["verdict"], "block")
        self.assertEqual(out["reasons"][0]["messageCode"], "price_gap.quote_mismatch")

    def test_thin_reference_is_review(self):
        out, _ = run(cg=F.FakeCG(reserves={F.JUP: 40_000.0}))
        self.assertEqual(out["verdict"], "review")
        self.assertTrue(any(r["messageCode"] == "price_gap.thin_reference" for r in out["reasons"]))

    def test_token_2022_is_review(self):
        out, _ = run(tp="token-2022")
        self.assertEqual(out["verdict"], "review")
        self.assertTrue(any(r["code"] == "token_program_not_supported" for r in out["reasons"]))


class FailClosed(unittest.TestCase):
    def test_coingecko_price_down_is_review_not_allow(self):
        out, fq = run(cg=F.FakeCG(down=True))
        self.assertEqual(out["verdict"], "review")
        self.assertFalse(out["complete"])
        self.assertEqual(out["notRead"][0]["source"], "coingecko_onchain_price")
        fq.assert_not_called()

    def test_missing_price_for_the_mint_is_review(self):
        out, _ = run(cg=F.FakeCG(prices={F.USDC: 1.0}))
        self.assertEqual(out["verdict"], "review")
        self.assertIn("no CoinGecko onchain price", out["notRead"][0]["detail"])

    def test_coin_list_not_read_is_review_even_with_clean_price(self):
        out, _ = run(ti=F.TI_NOT_READ)
        self.assertEqual(out["verdict"], "review")
        self.assertFalse(out["complete"])

    def test_jupiter_down_is_review(self):
        with mock.patch.object(solana, "read_accounts", side_effect=lambda a, url=None: F.accounts(a)), \
                mock.patch.object(token_impersonation, "evaluate", return_value=F.TI_LISTED), \
                mock.patch.object(jupiter, "fetch_quote", side_effect=SourceUnavailable("Jupiter: HTTP 503")):
            out = check.check_pretrade(F.JUP, 200, cg=F.FakeCG())
        self.assertEqual(out["verdict"], "review")
        self.assertEqual(out["notRead"][0]["source"], "jupiter_quote")

    def test_solana_down_is_review(self):
        out, _ = run(rpc_down=True)
        self.assertIn(out["verdict"], ("review", "block"))
        self.assertNotEqual(out["verdict"], "allow")
        self.assertFalse(out["complete"])


class Proofs(unittest.TestCase):
    def test_every_number_has_its_source(self):
        out, _ = run()
        for name, n in out["numbers"].items():
            has = any(k in n for k in ("coingecko", "source", "solana", "derivedFrom"))
            self.assertTrue(has, name)
        ref = out["numbers"]["referencePriceUsd"]
        self.assertTrue(ref["coingecko"]["endpoint"].startswith("https://"))
        self.assertTrue(ref["coingecko"]["fetchedAt"].endswith("Z"))
        self.assertEqual(ref["solana"]["account"], F.JUP)
        self.assertIsInstance(ref["solana"]["slot"], int)
        self.assertEqual(out["numbers"]["quoteOutAmount"]["solana"]["accounts"], [F.POOL])

    def test_attribution_and_no_transaction(self):
        out, _ = run()
        self.assertIn("Powered by CoinGecko", out["attribution"]["text"])
        self.assertTrue(out["transactions"].startswith("none"))

    def test_supplied_quote_transaction_is_dropped(self):
        out, _ = run(q=F.quote(transaction="AQAB"))
        self.assertTrue(out["priceGap"]["quote"]["transactionDropped"])
        self.assertNotIn("AQAB", json.dumps(out))


class Inputs(unittest.TestCase):
    def test_bad_inputs(self):
        for args in (("notamint", 1), (F.JUP, 0), (F.JUP, -1), (F.JUP, "x"), (F.JUP, float("nan"))):
            with self.assertRaises(check.InputError):
                check.validate(args[0], args[1], None, None)
        with self.assertRaises(check.InputError):
            check.validate(F.JUP, 1, {"inputMint": F.USDC}, None)
        with self.assertRaises(check.InputError):
            check.validate(F.JUP, 1, F.quote(out_amount="-5"), None)


class Thresholds(unittest.TestCase):
    def test_decide(self):
        self.assertEqual(price_gap.decide(0.5, 1e6)[0], "allow")
        self.assertEqual(price_gap.decide(2.0, 1e6)[0], "allow")
        self.assertEqual(price_gap.decide(2.01, 1e6)[0], "review")
        self.assertEqual(price_gap.decide(5.0, 1e6)[0], "review")
        self.assertEqual(price_gap.decide(5.01, 1e6)[0], "block")
        self.assertEqual(price_gap.decide(-6, 1e6)[0], "review")
        self.assertEqual(price_gap.decide(0.1, 50_000)[0], "review")
        self.assertEqual(price_gap.decide(0.1, None)[0], "review")

    def test_gap_math(self):
        _, _, g = price_gap.gap_pct("100000000", 6, "380000000", 6, 1.0, 0.25)
        self.assertAlmostEqual(g, 5.0)


class ReadOnly(unittest.TestCase):
    def test_only_read_rpc_methods(self):
        for m in ("sendTransaction", "requestAirdrop", "simulateTransaction"):
            with self.assertRaises(ValueError):
                solana.rpc(m, [])

    def test_jupiter_quote_never_sends_taker(self):
        seen = []

        def fake(url, **kw):
            seen.append(url)
            return {"inputMint": F.USDC, "outputMint": F.JUP, "inAmount": "1", "outAmount": "4", "transaction": None}, "t", "d"
        with mock.patch.object(jupiter, "get_with_retry", side_effect=fake):
            jupiter.fetch_quote(F.USDC, F.JUP, 1_000_000)
        self.assertTrue(seen[0].startswith("https://api.jup.ag/swap/v2/order?"))
        self.assertNotIn("taker", seen[0])

    def test_key_from_env_goes_in_a_header_only(self):
        from noventia_pretrade_check import coingecko
        fake_key = "test-placeholder-not-a-key"
        calls = []

        def fake(url, headers=None, **kw):
            calls.append((url, headers))
            return {"data": {"attributes": {"token_prices": {F.JUP: "0.25"}}}}, "2026-12-02T07:00:00.000Z", "d"
        with mock.patch.dict(os.environ, {"COINGECKO_API_KEY": fake_key, "COINGECKO_API_PLAN": "demo"}), \
                mock.patch.object(coingecko, "get_with_retry", side_effect=fake):
            cg = coingecko.CoinGecko()
            res = cg.onchain_prices([F.JUP])
        self.assertEqual(calls[0][1], {"x-cg-demo-api-key": fake_key})
        self.assertNotIn(fake_key, calls[0][0])
        self.assertNotIn(fake_key, json.dumps(res) + json.dumps(cg.calls))
        self.assertTrue(calls[0][0].startswith("https://api.coingecko.com/api/v3/onchain/"))


class Mcp(unittest.TestCase):
    def roundtrip(self, msgs):
        out = io.StringIO()
        mcp_server.serve(io.StringIO("\n".join(json.dumps(m) for m in msgs) + "\n"), out)
        return [json.loads(x) for x in out.getvalue().splitlines()]

    def test_lifecycle_and_tools_list(self):
        r = self.roundtrip([{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
                            {"jsonrpc": "2.0", "method": "notifications/initialized"},
                            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                            {"jsonrpc": "2.0", "id": 3, "method": "nope"}])
        self.assertEqual(len(r), 3)
        self.assertEqual(r[0]["result"]["protocolVersion"], "2025-06-18")
        self.assertEqual([t["name"] for t in r[1]["result"]["tools"]], ["check_pretrade"])
        self.assertTrue(r[1]["result"]["tools"][0]["annotations"]["readOnlyHint"])
        self.assertEqual(r[2]["error"]["code"], -32601)

    def test_tools_call_input_error_is_tool_error(self):
        r = self.roundtrip([{"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                             "params": {"name": "check_pretrade", "arguments": {"mint": "bad", "amount": 1}}}])
        self.assertTrue(r[0]["result"]["isError"])

    def test_tools_call_structured(self):
        with mock.patch.object(mcp_server, "check_pretrade", side_effect=lambda *a, **k: run()[0]):
            r = self.roundtrip([{"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                 "params": {"name": "check_pretrade", "arguments": {"mint": F.JUP, "amount": 200}}}])
        self.assertEqual(r[0]["result"]["structuredContent"]["verdict"], "allow")
        self.assertIn("Powered by CoinGecko", r[0]["result"]["content"][0]["text"])


if __name__ == "__main__":
    unittest.main()

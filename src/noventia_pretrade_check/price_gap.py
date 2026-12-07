# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Noventia
"""Reason `price_gap` (new, built 2 Dec 2026): a Jupiter quote compared with CoinGecko's onchain USD prices.

    gapPct = 100 * (1 - outUi * price(outputMint) / (inUi * price(inputMint)))

A positive gap is value the quote gives up against CoinGecko's reference. review above REVIEW_PCT,
block above BLOCK_PCT. A quote that beats the reference by more than BLOCK_PCT gives review (the reference
or the quote is off). When a price, the quote or the Solana read is missing, the reason is not_read and the
decision is review: a missing source never yields allow.
"""
# Thresholds proposed from the keyless survey of 2 Dec 2026 (docs/price-gap-thresholds.md).
REVIEW_PCT = 2.0
BLOCK_PCT = 5.0
# CoinGecko's onchain reference for the token must rest on at least this much pool reserve (USD), else review.
MIN_RESERVE_USD = 100_000.0

TEXT = {
    "block": "The quote gives {gap:.2f} % less value than CoinGecko's onchain price (block above {block:.1f} %).",
    "review": "The quote gives {gap:.2f} % less value than CoinGecko's onchain price (review above {review:.1f} %).",
    "review_better": ("The quote gives {abs_gap:.2f} % more value than CoinGecko's onchain price; the reference or "
                      "the quote is off (review beyond {block:.1f} %)."),
    "review_thin": ("CoinGecko's onchain price for this token rests on {reserve:,.0f} US dollars of pool reserves, "
                    "under {min_reserve:,.0f}; the reference is too thin to clear a quote."),
    "ok": "The quote is within {review:.1f} % of CoinGecko's onchain price ({gap:+.2f} %).",
}


def decide(gap_pct, reserve_usd, review_pct=REVIEW_PCT, block_pct=BLOCK_PCT, min_reserve=MIN_RESERVE_USD):
    """Returns (decision, messageCode, text). decision is allow, review or block."""
    if gap_pct > block_pct:
        return "block", "price_gap.block", TEXT["block"].format(gap=gap_pct, block=block_pct)
    if gap_pct > review_pct:
        return "review", "price_gap.review", TEXT["review"].format(gap=gap_pct, review=review_pct)
    if gap_pct < -block_pct:
        return "review", "price_gap.quote_above_reference", TEXT["review_better"].format(abs_gap=-gap_pct, block=block_pct)
    if reserve_usd is None or reserve_usd < min_reserve:
        return "review", "price_gap.thin_reference", TEXT["review_thin"].format(reserve=reserve_usd or 0, min_reserve=min_reserve)
    return "allow", "price_gap.within", TEXT["ok"].format(gap=gap_pct, review=review_pct)


def gap_pct(in_raw, in_decimals, out_raw, out_decimals, price_in, price_out):
    in_ui = int(in_raw) / 10 ** in_decimals
    out_ui = int(out_raw) / 10 ** out_decimals
    return in_ui, out_ui, 100.0 * (1.0 - (out_ui * price_out) / (in_ui * price_in))

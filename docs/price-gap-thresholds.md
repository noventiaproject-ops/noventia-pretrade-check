# price_gap thresholds: review above 2 %, block above 5 %

Proposed from two keyless survey runs on 2 December 2026 (`scripts/survey_price_gaps.py`). For each of 17
liquid Solana mints and four sizes, one Jupiter quote (USDC in, the mint out; quote only) was compared with
CoinGecko's onchain USD prices (GeckoTerminal public API, `simple/networks/solana/token_price`):

    gap % = 100 * (1 - outUi * price(mint) / (inUi * price(USDC)))

A positive gap is value the quote gives up against CoinGecko's reference. Decimals come from the mint
accounts read on Solana mainnet (`getMultipleAccounts`, finalized). The mint addresses were matched to
CoinGecko coins through CoinGecko's onchain token records (`coingecko_coin_id`, saved in each survey file).

Runs (times in UTC):

- `docs/recorded/survey/price-gap-survey-1.json`: 2026-12-02T06:55:11.972Z to 2026-12-02T06:58:46.101Z (UTC), mint accounts read at slot 476475224
- `docs/recorded/survey/price-gap-survey-2.json`: 2026-12-02T07:03:07.808Z to 2026-12-02T07:06:42.799Z (UTC), mint accounts read at slot 476477463

| Token | $100 | $1,000 | $10,000 | $100,000 |
|---|---:|---:|---:|---:|
| SOL (wrapped) | -0.09 / -0.15 | -0.09 / -0.19 | -0.12 / -0.20 | -0.18 / -0.19 |
| JUP | -0.15 / -0.20 | -0.13 / -0.15 | -0.09 / -0.13 | +0.40 / +0.38 |
| USDT | -0.59 / -0.66 | -0.59 / -0.66 | -0.66 / -0.66 | -0.66 / -0.66 |
| BONK | +0.32 / +0.02 | +0.32 / -0.01 | +0.26 / -0.02 | +2.96 / +2.92 |
| WIF | +0.21 / -0.24 | +0.06 / -0.31 | +0.11 / +0.03 | +4.64 / +4.86 |
| JTO | +0.69 / +0.63 | +0.82 / +0.63 | +1.65 / +1.65 | +8.55 / +8.52 |
| PYTH | -0.35 / +0.31 | -0.47 / +0.26 | +0.17 / +0.30 | +6.13 / +6.20 |
| RAY | -0.25 / -0.00 | -0.24 / -0.08 | -0.01 / +0.16 | +0.82 / +1.17 |
| mSOL | +0.11 / +0.05 | +0.09 / +0.00 | +0.06 / +0.03 | +0.06 / +0.02 |
| JitoSOL | -0.31 / -0.37 | -0.33 / -0.46 | -0.35 / -0.39 | -0.37 / -0.41 |
| ORCA | -0.14 / +0.05 | -0.15 / -0.17 | -0.09 / +0.12 | +3.05 / +2.89 |
| W | -0.25 / -0.29 | -0.07 / -0.17 | +3.23 / +3.19 | +44.66 / +44.65 |
| RENDER | -0.49 / -0.72 | -0.54 / -0.79 | -0.45 / -0.70 | +5.22 / +5.36 |
| POPCAT | -0.39 / -0.52 | -0.39 / -0.55 | -0.20 / -0.44 | +6.15 / +6.11 |
| HNT | +0.15 / -0.10 | +0.22 / -0.11 | +0.93 / +1.07 | +36.83 / +40.31 |
| JLP | -0.36 / -0.13 | -0.37 / -0.11 | -0.19 / -0.12 | -0.09 / -0.07 |
| TRUMP | -0.23 / -0.20 | -0.02 / -0.33 | -0.25 / +0.04 | +2.20 / +2.42 |

| Size | quotes | max abs gap % | above 2 % | above 5 % |
|---|---:|---:|---:|---:|
| $100 | 34 | 0.72 | 0 | 0 |
| $1,000 | 34 | 0.82 | 0 | 0 |
| $10,000 | 34 | 3.23 | 2 | 0 |
| $100,000 | 34 | 44.66 | 20 | 12 |

Each cell is run 1 / run 2, in %.

## Proposal

- review above **2 %** (X). At $100 and $1,000 all 68 quotes were within 0.82 % of the reference, so 2 %
  leaves more than twice the observed spread before an agent is stopped on a normal-size order. At $10,000
  it marks W (about 3.2 %), where the order size itself moves the price.
- block above **5 %** (Y). No quote up to $10,000 came near it. At $100,000, 12 of 34 quotes were above 5 %
  (JTO, PYTH, RENDER, POPCAT, W, HNT), all from the size of the order against the pools; an agent should not
  go through with those on its own.
- A quote that beats the reference by more than 5 % gives review: the quote or the reference is off.
- The reference must rest on at least 100,000 US dollars of pool reserves (`total_reserve_in_usd`), else
  review. The smallest reserve in the survey was HNT, about 207,000 US dollars; the USDT copy of the demo
  has about 43,000.

## What the data does not show (unverified)

- Two runs eight minutes apart on one morning. The spread will differ on volatile days.
- The keyless onchain price for USDC, JUP and JTO was the same to six digits in all eight reads between
  06:55 and 07:06 UTC (SOL moved by 0.001 %). A read of JUP's pools at 07:10 UTC
  (`/networks/solana/tokens/{mint}/pools`) showed the token price equal to `base_token_price_usd` of its top
  pool (C8Gr6AUuq9..., JUP / SOL, 20 trades in the last hour), so the reference moves when that pool trades.
  How old the reference can get for a quiet token is not verified; part of the small-size gap may be
  reference age. A keyed (Analyst) rerun is the next check.
- USDT shows a steady -0.6 % to -0.7 %: the reference prices USDC at 0.9985 and USDT a little above it.

<sub>Powered by CoinGecko API. Price data by [CoinGecko](https://www.coingecko.com/en/api); on-chain data provided by [GeckoTerminal](https://www.geckoterminal.com).</sub>

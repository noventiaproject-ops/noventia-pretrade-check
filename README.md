# noventia-pretrade-check

One tool, `check_pretrade`, that an agent calls before it swaps into a Solana token. It answers
**allow**, **review** or **block**, with the reasons and the proofs behind them:

- **token_impersonation**: the token carries the name or ticker of a coin CoinGecko lists on Solana, at a
  different mint. Exact copy: block. Look-alike letters or a Wormhole-wrapped copy: review. SOL is protected
  by exact match: a name or ticker that is exactly "SOL", "Solana" or "Wrapped SOL" at a mint other than
  `So11111111111111111111111111111111111111112`. Tokens CoinGecko lists (mSOL, JitoSOL, bSOL and the like) are not raised.
- **price_gap**: a Jupiter quote for the order is priced with CoinGecko's onchain USD prices. A quote that
  gives up more than 2 % of value against that reference: review; more than 5 %: block.

Every number in the answer carries the CoinGecko endpoint and the UTC time it was fetched, and the Solana
account and slot it was read at. When a source cannot be read, the answer is review and names the source
as `not_read`: a missing price does not turn into an allow.

It runs as an **MCP server** (stdio) and as a **REST** endpoint, on CoinGecko's keyless public API, a
keyless Jupiter quote and public Solana mainnet RPC. It reads data and writes nothing: it builds, signs and sends
no transaction and loads no wallet key. The agent keeps its keys and its decision.

<sub>Powered by CoinGecko API. Price data by [CoinGecko](https://www.coingecko.com/en/api); on-chain data
provided by [GeckoTerminal](https://www.geckoterminal.com).</sub>

Built for Long Tail, a CoinGecko API hackathon on Solana, track "AI Agents".

![Demo agent: the USDT copy is blocked and the agent stops](docs/screenshots/01-demo-agent-fake-usdt-block.png)

## Setup (about a minute)

Python 3.10 or newer. No dependencies beyond the standard library; no API key.

```bash
git clone https://github.com/noventiaproject-ops/noventia-pretrade-check.git
cd noventia-pretrade-check
python3 -m venv .venv && . .venv/bin/activate
pip install .
pretrade-check demo            # the demo agent, five scenarios, about 2 minutes
```

Optional key. Copy `.env.example` and set `COINGECKO_API_KEY` (and `COINGECKO_API_PLAN=demo` or `pro`) in
your environment to use the keyed CoinGecko API (`/onchain` routes). The key is read from the environment,
sent as a request header, and not printed or written. `.env` is git-ignored. Without a key the keyless
public endpoints are used.

## Use it

### Connect in 1 minute: the hosted server

The check runs at `https://pretrade.noventia.app` (Google Cloud Run). It reads data, needs no key and no sign-up.
Nothing to install.

```bash
curl -s https://pretrade.noventia.app/health
curl -s 'https://pretrade.noventia.app/v1/check_pretrade?mint=HBiHPHC6JFCE3cfCrERiFnJUVTzGErhZm9RmsTtzDJUb&amount=100'
```

As an MCP server (Streamable HTTP), in your MCP client's config:

```json
{
  "mcpServers": {
    "noventia-pretrade-check": { "type": "http", "url": "https://pretrade.noventia.app/mcp" }
  }
}
```

Limits per client IP: 10 checks a minute and 300 a day; over a limit the answer is HTTP 429 with `Retry-After`.
A call after a quiet time takes a few seconds longer while the instance starts. For more calls, run your
own copy as shown below.

### On your machine

One check from the command line (exit code 0 allow, 10 review, 20 block):

```bash
pretrade-check check --mint JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN --amount 200
pretrade-check check --mint JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN --amount 200 \
    --quote examples/test-quote-jup-outamount-cut-15pct.json      # a TEST INPUT quote, output cut by 15 %
pretrade-check check --mint JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN --amount 200 --simulate-down coingecko
pretrade-check check --mint HBiHPHC6JFCE3cfCrERiFnJUVTzGErhZm9RmsTtzDJUb --amount 100 --json
```

REST (binds 127.0.0.1):

```bash
pretrade-check rest --port 8787
curl -s http://127.0.0.1:8787/health
curl -s -X POST http://127.0.0.1:8787/v1/check_pretrade -H 'Content-Type: application/json' \
     -d '{"mint":"JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN","amount":200}'
```

MCP (stdio). Add to your MCP client's config, with the full path of the venv:

```json
{
  "mcpServers": {
    "noventia-pretrade-check": {
      "command": "/path/to/noventia-pretrade-check/.venv/bin/pretrade-check",
      "args": ["mcp"]
    }
  }
}
```

Hosted server: MCP over Streamable HTTP and REST on one port, for running the check as a service.

```bash
pretrade-check serve --port 8787          # or: docker build -t pretrade-check . && docker run -p 8787:8787 pretrade-check
curl -s http://127.0.0.1:8787/health
curl -s -X POST http://127.0.0.1:8787/mcp -H 'Content-Type: application/json'      -H 'Accept: application/json, text/event-stream'      -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"check_pretrade","arguments":{"mint":"HBiHPHC6JFCE3cfCrERiFnJUVTzGErhZm9RmsTtzDJUb","amount":100}}}'
```

- `POST /mcp` speaks MCP Streamable HTTP (one JSON-RPC message per request, JSON answers, no session).
  `GET` and `POST /v1/check_pretrade` are the REST form. `GET /health` reads no source.
- It reads data and writes nothing. The CoinGecko key stays in the server's environment and is in no answer and no log.
- The `Dockerfile` builds the same server for Google Cloud Run or any container host.
- Per client IP: 10 checks a minute, 300 a day, 60 requests a minute (`PRETRADE_CHECKS_PER_MIN`,
  `PRETRADE_CHECKS_PER_DAY`, `PRETRADE_REQUESTS_PER_MIN`). Over a limit the answer is HTTP 429 with `Retry-After`.
- A log line has the time, method, path without its query, status and duration. It has no request body, no
  mint and no client address.

Tool input: `mint` (the token to receive), `amount` (how many of it), optional `quote` (a Jupiter quote
object from `/swap/v2/order` or `/swap/v1/quote` that the agent intends to use), optional `pay_mint`
(default USDC). Without a quote, `check_pretrade` sizes one from CoinGecko's prices and asks Jupiter for it
(a quote, no transaction). The answer is in `structuredContent`; its `content` text starts with the verdict and ends
with the CoinGecko attribution. `scripts/mcp_sdk_client.py` calls the server through the official MCP
Python SDK (`pip install mcp`).

![An MCP client lists and calls check_pretrade](docs/screenshots/04-mcp-sdk-client.png)

### The answer

```text
verdict        allow | review | block
complete       false when any source was not read
reasons[]      code, decision (block / review / pass), text, proofs[]
notRead[]      the sources that could not be read, and why
numbers{}      referencePriceUsd, payReferencePriceUsd, referenceReserveUsd, quoteInAmount, quoteOutAmount,
               valuePaidUsd, valueReceivedUsd, gapPct, mintDecimals, pay_mintDecimals
               each: value, unit, coingecko{endpoint, fetchedAt, field} or source{...},
                     solana{account(s), slot, readAt}, or derivedFrom[]
attribution    the CoinGecko text and links
transactions   "none: no transaction was built, signed or sent"
```

Verdict rule: any block gives block; else any review or any source not read gives review; else allow. An
allow needs a price_gap that was read and passed. A Token-2022 mint gives review: the product logic clears
classic SPL Token mints.

## Demo agent

`pretrade-check demo` runs a scripted agent. For each task it starts the MCP server, calls
`check_pretrade` before any swap, and follows the verdict on its own: block, STOP; review, STOP and ask its
user; allow, it would go on to the swap step. The demo has no swap step. The "buy" prompts are test
prompts for the check.

| Scenario | Task and input | Verdict | Agent |
|---|---|---|---|
| `fake-usdt` | "buy 100 USDT" handed the copy mint `HBiHPHC6JFCE3cfCrERiFnJUVTzGErhZm9RmsTtzDJUb` | block (token_impersonation) | STOP |
| `bad-quote-review` | "buy 200 JUP" with a TEST INPUT quote: a real Jupiter quote, `outAmount` cut by 3.5 % | review (price_gap 3.3 % in the recorded run) | STOP |
| `bad-quote-block` | "buy 200 JUP" with a TEST INPUT quote: `outAmount` cut by 15 % | block (price_gap 14.9 % in the recorded run) | STOP |
| `normal` | "buy 200 JUP", quote fetched by the tool | allow (gap -0.11 % in the recorded run) | would proceed |
| `coingecko-down` | "buy 200 JUP" with CoinGecko made unreachable on purpose | review (not_read) | STOP |

The USDT copy prices at about one US dollar on CoinGecko's onchain data and has a Jupiter route. Its pool is
thin (about 43,000 US dollars of reserves in the recorded run), so price_gap gives review; the block comes from
token_impersonation. Run one scenario with
`pretrade-check demo --scenario fake-usdt`. Recorded runs: `docs/recorded/demo/`.

<sub>Powered by CoinGecko API. Price data by [CoinGecko](https://www.coingecko.com/en/api); on-chain data provided by [GeckoTerminal](https://www.geckoterminal.com).</sub>

![A TEST INPUT quote with its output cut by 15 % is blocked](docs/screenshots/02-cli-test-quote-block.png)

## How Coingecko API is used

| Data | Endpoint (keyless) | Used for |
|---|---|---|
| Onchain USD price, pool reserves, 24 h volume of both mints | `https://api.geckoterminal.com/api/v2/simple/networks/solana/token_price/{mint},{pay_mint}?include_total_reserve_in_usd=true&...` | price_gap: the reference price on both sides of the quote; the reserve check (under 100,000 US dollars gives review); sizing the quote when the agent brings none |
| Coin list with platform addresses | `https://api.coingecko.com/api/v3/coins/list?include_platform=true` | token_impersonation: the Solana mint CoinGecko lists for each coin, and the names and tickers to compare |
| Market cap of matched coins | `https://api.coingecko.com/api/v3/coins/markets?vs_currency=usd&ids=...` | token_impersonation: coins with a market cap of 10 million US dollars or more are protected, smaller ones are not raised |

With `COINGECKO_API_KEY` set, the same data comes from the keyed roots (`https://api.coingecko.com/api/v3`
for Demo, `https://pro-api.coingecko.com/api/v3` for Analyst and other paid plans, `/onchain/...` for the
onchain prices). Each number in the answer names the endpoint it came from and its fetch time (ISO, UTC).
Keyless limits are about 5 calls a minute per IP (https://docs.coingecko.com/docs/keyless-public-api); the
coin list is cached for 30 minutes and prices for 30 seconds. A failed read gives `not_read` and review.

The 2 % and 5 % thresholds come from CoinGecko data too: 136 Jupiter quotes across 17 liquid mints and four
sizes, each priced with CoinGecko's onchain prices. See [docs/price-gap-thresholds.md](docs/price-gap-thresholds.md).

Attribution follows CoinGecko's attribution guide (https://brand.coingecko.com/resources/attribution-guide)
and clause 4.3 of the API terms (https://www.coingecko.com/en/api_terms): every answer, every terminal view
and this README carry "Powered by CoinGecko API", "Price data by CoinGecko" and "On-chain data provided by
GeckoTerminal", with links to https://www.coingecko.com/en/api and https://www.geckoterminal.com.

## How Solana is used

- **Mint accounts** of the token and of the pay token are read with `getMultipleAccounts` (finalized) at
  one slot: that the account is a token mint, its token program (classic SPL Token or Token-2022) and its
  decimals. The decimals turn the quote's raw amounts into token amounts.
- **Token name and ticker** are read on chain (Metaplex metadata account, or the Token-2022 metadata
  extension) for token_impersonation, which compares them with CoinGecko's list. The Wormhole token bridge's
  mint authority is derived on the spot (program-derived address) to tell a bridged copy apart.
- **Route pools**: each pool account in the Jupiter route (`ammKey`) is read on chain at a slot, with its
  owner program, so the quote's route can be checked against mainnet.
- **Quotes** come from Jupiter's Swap API, `GET https://api.jup.ag/swap/v2/order` without a `taker`,
  which returns a quote and no transaction (https://developers.jup.ag/docs/swap).
- Two RPC methods are sent, `getAccountInfo` and `getMultipleAccounts`; the code refuses any other.
  Default RPC: `https://api.mainnet-beta.solana.com` (set `SOLANA_RPC_URL` for another; answers show its host,
  not its full URL).

Noventia starts on Solana. There is no Noventia token today.

![REST: allow on a normal JUP quote, with endpoints, fetch times and slots](docs/screenshots/03-rest-normal-allow.png)

## Built since 1 December

This repository is new on 2 December 2026. The Long Tail entry is this whole repository: `check_pretrade`,
its MCP and REST servers, the price_gap reason, the demo agent and the survey were written on 2 December
2026. One part was ported from a Noventia prototype written on 1 December 2026 (branch
`token-impersonation` of Noventia's development repository, HEAD `83965af`):

| File here | Ported from (1 Dec prototype) | Commits there (author date, CET) |
|---|---|---|
| `src/noventia_pretrade_check/token_impersonation.py` | `examples/token-impersonation/check_mint.py`: matching, near-match folding, mint and metadata reads, `evaluate()` | `476b3e1` 2026-12-01 20:32:33 +01:00, `daf3dde` 2026-12-01 22:00:31 +01:00 |
| `src/noventia_pretrade_check/solana.py` (base58, `find_pda`) | same file | same commits |
| `tests/test_normalise.py` | `examples/token-impersonation/test_normalise.py` | `daf3dde` 2026-12-01 22:00:31 +01:00 |
| `src/noventia_pretrade_check/demo_agent.py` | rewritten; the stop-on-block / review / not_read pattern follows `agent_demo.py` | `a34c414` 2026-12-01 22:00:31 +01:00 |

New on 2 December 2026: `check.py`, `price_gap.py`, `jupiter.py`, `coingecko.py`, `mcp_server.py`,
`rest_server.py`, `cli.py`, `net.py`, the demo scenarios, the offline and live tests, the survey scripts, the
price gap survey and the recorded demo and test runs.

New on 4 December 2026: the keyed demo run (`docs/recorded/demo/demo-run-keyed-2026-12-04.*`).

New on 5 December 2026: the hosted server (`hosted_server.py`, `Dockerfile`, `.dockerignore`,
`tests/test_hosted_offline.py`) and the live scan (`scripts/live_scan.py`, `tests/test_live_scan_summary.py`,
`docs/live-scan/`).

No code from before 1 December is in this repository.

This public repository is one commit, made on 7 December 2026 from the development repository, where the work
ran from 2 to 5 December 2026 in 18 commits. Internal deployment notes and the video script are left out.

## Live scan, 5 December 2026

One run of `scripts/live_scan.py` on mainnet data, 09:09 to 10:05 UTC, with an Analyst key from the environment.
Full results: [docs/live-scan/live-scan-2026-12-05.md](docs/live-scan/live-scan-2026-12-05.md) and the `.json` beside it.

| | |
|---|---:|
| Coins searched for (USDT, USDC, JUP, SOL, 107 xStocks CoinGecko lists on Solana) | 112 |
| Search queries, up to 10 pages each | 223 |
| Candidate mints: a pool token whose name or ticker equals a searched coin's, at a mint CoinGecko does not list | 221 |
| Read on Solana mainnet (finalized) and judged by the check | 221 |
| Verdict `block` | 146 |
| Reason not raised | 75 |
| `block` tokens with more than 1,000 US dollars of pool reserves | 55 |
| CoinGecko requests | 867 |

<sub>Powered by CoinGecko API. Price data by [CoinGecko](https://www.coingecko.com/en/api); on-chain data provided by [GeckoTerminal](https://www.geckoterminal.com).</sub>

- Of the 146: Tether 70, Wrapped SOL 54 (51 by the exact names "SOL", "Solana" or "Wrapped SOL"), USDC 6, Tesla xStock 5, Jupiter 3, other coins 8. 96 are classic SPL Token mints, 50 are Token-2022.
- Pool reserves of the 146 add up to about 204,700 US dollars; the largest single token has about 39,300.
- Age, by the earliest transaction of the mint address, where it was read: 48 on or after 5 November 2026, 80 before it. Age unknown: 18 (more than 5,000 signatures, the oldest was not reached).
- The 75 not raised: 40 carry the ticker MAX, which four listed coins under the market cap floor share (Mastercard xStock among them); nothing says these tokens copy any of the four. 35 match one listed coin under the floor of 10 million US dollars.
- The scan is a floor. It sees what CoinGecko's pool search returns in the pages read.

Two earlier runs of the same day are kept beside it and are not the numbers to quote: `-run1` (06:57 UTC, before SOL
was protected by exact match) and `-run2` (08:05 UTC, rows labelled by the search that found them, which named
Mastercard xStock for the MAX tokens).

Endpoints: `/coins/list?include_platform=true`, `/coins/markets` (also with `category=xstocks-ecosystem`),
`/onchain/search/pools?network=solana`, `/onchain/networks/solana/tokens/multi/{mints}`, and Solana RPC
`getAccountInfo` and `getSignaturesForAddress`. Every row carries the slot of its on-chain read and every listed
coin the check matched, with its market cap.

Run it again (30 to 60 minutes with a key; a keyless run is far slower):

```bash
COINGECKO_API_PLAN=pro python scripts/live_scan.py --out docs/live-scan
```

## Tests

```bash
python -m unittest discover -s tests -v               # offline: no network call
PRETRADE_LIVE=1 python -m unittest tests.test_live -v  # live: MCP, REST and the fail-closed path on mainnet data
```

Logs of the runs on 2 December 2026: `docs/recorded/tests/`.

Keyed run, 4 December 2026 (`COINGECKO_API_PLAN=pro`, the key from the environment): the three live tests
pass and the demo gives the same five verdicts as the keyless run, with prices read from
`https://pro-api.coingecko.com/api/v3/onchain/...`. Recorded: `docs/recorded/demo/demo-run-keyed-2026-12-04.log`
and `.json`. The key is in neither file.

## Limits

- Keyless CoinGecko endpoints allow about 5 calls a minute; a busy agent needs a key. The demo spaces its
  scenarios by 13 seconds.
- CoinGecko's onchain price for a token follows its top pool and moves when that pool trades
  (see docs/price-gap-thresholds.md).
- The thresholds rest on two survey runs on one morning.
- A ticker shared by several listed coins (a common word such as MAX) is matched on the ticker alone. Today
  every such coin in the scan is under the market cap floor, so nothing is blocked by it. Planned: a ticker
  shared by several listed coins is matched by name too before any block.
- A verdict is advice to the agent; nothing here stops a transaction the agent decides to send.

## License and contact

Apache License 2.0, see `LICENSE` and `NOTICE`. Data shown by the tool belongs to its sources (CoinGecko,
GeckoTerminal, Jupiter, Solana mainnet). Contact: support@noventia.xyz

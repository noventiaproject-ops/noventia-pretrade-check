# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Noventia
"""CoinGecko reads: onchain token prices (GeckoTerminal) and the coin list / markets for token_impersonation.

Keyless by default: the public endpoints CoinGecko lists at https://docs.coingecko.com/docs/keyless-public-api
  - CoinGecko:      https://api.coingecko.com/api/v3
  - onchain (DEX):  https://api.geckoterminal.com/api/v2
With COINGECKO_API_KEY set in the environment, the keyed roots are used instead (COINGECKO_API_PLAN=demo or pro):
  - demo: https://api.coingecko.com/api/v3 (+ /onchain), header x-cg-demo-api-key
  - pro:  https://pro-api.coingecko.com/api/v3 (+ /onchain), header x-cg-pro-api-key (Analyst and other paid plans)
The key is read from the environment only, sent as a header, and never printed, logged, cached or put in a URL.
"""
import json
import os
import time
import urllib.parse

from .net import SourceUnavailable, get_with_retry

KEYLESS_CG = "https://api.coingecko.com/api/v3"
KEYLESS_ONCHAIN = "https://api.geckoterminal.com/api/v2"
KEYED = {
    "demo": {"root": "https://api.coingecko.com/api/v3", "header": "x-cg-demo-api-key"},
    "pro": {"root": "https://pro-api.coingecko.com/api/v3", "header": "x-cg-pro-api-key"},
}
# Attribution, from https://brand.coingecko.com/resources/attribution-guide (read 2026-12-02) and clause 4.3 of
# https://www.coingecko.com/en/api_terms ("Powered by CoinGecko").
ATTRIBUTION = {
    "text": "Powered by CoinGecko API. Price data by CoinGecko; on-chain data provided by GeckoTerminal.",
    "links": ["https://www.coingecko.com/en/api", "https://www.geckoterminal.com"],
}
DOWN_ROOT = "http://127.0.0.1:9"  # a closed local port: used only to show the not_read path on purpose
PRICE_TTL_S = 30  # the public endpoints answer with cache-control max-age=30
LIST_TTL_S = 1800  # /coins/list cache time for Demo / keyless, from CoinGecko's docs (as in the 1 Dec prototype)
MAX_STALE_S = 6 * 3600


class CoinGecko:
    def __init__(self, simulate_down=False, cache_dir=None):
        key = os.environ.get("COINGECKO_API_KEY", "").strip()
        plan = os.environ.get("COINGECKO_API_PLAN", "demo").strip().lower()
        if key:
            if plan not in KEYED:
                raise ValueError("COINGECKO_API_PLAN must be demo or pro")
            self.plan = plan
            self.cg_root = KEYED[plan]["root"]
            self.onchain_root = KEYED[plan]["root"] + "/onchain"
            self._headers = {KEYED[plan]["header"]: key}
        else:
            self.plan = "keyless"
            self.cg_root, self.onchain_root, self._headers = KEYLESS_CG, KEYLESS_ONCHAIN, {}
        del key
        if simulate_down:
            self.cg_root = self.onchain_root = DOWN_ROOT
        self.simulate_down = simulate_down
        self.cache_dir = cache_dir or os.path.join(os.environ.get("TMPDIR", "/tmp"), "noventia-pretrade-cache")
        self._price_cache = {}
        self.calls = []

    def _get(self, root, path, params=None, label="CoinGecko"):
        q = ("?" + urllib.parse.urlencode(params)) if params else ""
        url = root + path + q  # the key is never in the URL
        out, fetched, http_date = get_with_retry(url, headers=self._headers, label=f"{label} {path.split('?')[0]}",
                                                 backoff=(15, 30, 45))
        rec = {"endpoint": url, "fetchedAt": fetched, "httpDate": http_date, "plan": self.plan}
        self.calls.append(rec)
        return out, rec

    # ---------- onchain price ----------
    def onchain_prices(self, mints):
        """USD prices of Solana mints from CoinGecko's onchain data, one request for all mints.
        Returns {mint: {priceUsd, totalReserveUsd, volume24hUsd, marketCapUsd, source}}; a mint with no
        price is absent. Raises SourceUnavailable when the endpoint cannot be read."""
        mints = list(dict.fromkeys(mints))
        key = ",".join(sorted(mints))
        hit = self._price_cache.get(key)
        if hit and time.time() - hit[0] < PRICE_TTL_S:
            return hit[1]
        path = "/simple/networks/solana/token_price/" + ",".join(mints)
        out, rec = self._get(self.onchain_root, path, {"include_market_cap": "true", "include_24hr_vol": "true",
                                                         "include_total_reserve_in_usd": "true"},
                             label="CoinGecko onchain")
        try:
            a = out["data"]["attributes"]
        except (KeyError, TypeError):
            raise SourceUnavailable("CoinGecko onchain token_price: unexpected answer") from None
        provider = ("CoinGecko onchain data via the GeckoTerminal public API (keyless)" if self.plan == "keyless"
                    else f"CoinGecko API /onchain ({self.plan} key from env)")
        res = {}
        for m in mints:
            p = (a.get("token_prices") or {}).get(m)
            if p in (None, "", "0"):
                continue

            def num(field):
                v = (a.get(field) or {}).get(m)
                return float(v) if v not in (None, "") else None
            res[m] = {"priceUsd": float(p), "totalReserveUsd": num("total_reserve_in_usd"),
                      "volume24hUsd": num("h24_volume_usd"), "marketCapUsd": num("market_cap_usd"),
                      "source": dict(rec, provider=provider, field=f"data.attributes.token_prices.{m}")}
        self._price_cache[key] = (time.time(), res)
        return res

    # ---------- coin list and markets (token_impersonation) ----------
    def coins_list(self):
        """/coins/list?include_platform=true, cached on disk LIST_TTL_S; if a refresh fails, the last good copy
        while younger than MAX_STALE_S (marked stale). Otherwise SourceUnavailable (the caller fails closed)."""
        os.makedirs(self.cache_dir, exist_ok=True)
        path = os.path.join(self.cache_dir, f"coins_list_platform.{self.plan}.json")
        age = time.time() - os.path.getmtime(path) if os.path.exists(path) else None

        def load(stale):
            with open(path) as f:
                c = json.load(f)
            return c["response"], dict(c["meta"], cached=True, stale=stale, ageSeconds=int(age))
        if age is not None and age < LIST_TTL_S and not self.simulate_down:
            return load(False)
        try:
            data, rec = self._get(self.cg_root, "/coins/list", {"include_platform": "true"})
        except SourceUnavailable:
            if age is not None and age <= MAX_STALE_S and not self.simulate_down:
                return load(True)
            raise
        if not isinstance(data, list) or not data:
            raise SourceUnavailable("CoinGecko /coins/list: empty or unexpected answer")
        meta = dict(rec, cached=False, stale=False, ageSeconds=0)
        tmp = path + ".tmp"
        with open(tmp, "w") as f:
            json.dump({"meta": meta, "response": data}, f)
        os.replace(tmp, path)
        return data, meta

    def coins_markets(self, ids):
        return self._get(self.cg_root, "/coins/markets", {"vs_currency": "usd", "ids": ",".join(ids), "per_page": 250})

    # ---------- reads of the live scan (scripts/live_scan.py) ----------
    def category_markets(self, category):
        return self._get(self.cg_root, "/coins/markets", {"vs_currency": "usd", "category": category, "per_page": 250})

    def search_pools(self, query, page=1):
        """Pools on Solana whose tokens match a text query, with both tokens' names and symbols."""
        return self._get(self.onchain_root, "/search/pools", {"query": query, "network": "solana",
                                                              "include": "base_token,quote_token", "page": page},
                         label="CoinGecko onchain")

    def tokens_multi(self, mints):
        """Token data of up to 30 Solana mints in one request: total reserve of the token's pools, in US dollars."""
        return self._get(self.onchain_root, "/networks/solana/tokens/multi/" + ",".join(mints), label="CoinGecko onchain")

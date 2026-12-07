# Live scan, 2026-12-05, first run (before the SOL rule)

Started 2026-12-05T06:57:57.498Z, finished 2026-12-05T07:27:39.557Z (UTC). CoinGecko plan: pro. Solana RPC: https://api.mainnet-beta.solana.com, commitment finalized.

## Totals

- Targets: 112 coins CoinGecko lists on Solana (223 search queries, 10 pages each at most).
- Candidates from the pool search: 221. Read on-chain and judged: 221.
- Verdicts: block 100, reason_not_raised 121.
- Flagged tokens with more than $1,000 of pool reserves: 33.
- CoinGecko requests: 866.

The scan is a floor: it sees what the pool search returns in the pages read.

## Endpoints

- `https://pro-api.coingecko.com/api/v3/coins/list`
- `https://pro-api.coingecko.com/api/v3/coins/markets`
- `https://pro-api.coingecko.com/api/v3/onchain/networks/solana/tokens`
- `https://pro-api.coingecko.com/api/v3/onchain/search/pools`
- `Solana RPC getAccountInfo`
- `Solana RPC getSignaturesForAddress`

## Flagged tokens, by pool reserves

| Mint | On-chain name | Ticker | Uses the name or ticker of | Verdict | Pool reserves | First transaction (slot, UTC) |
|---|---|---|---|---|---:|---|
| `HBiHPHC6JFCE3cfCrERiFnJUVTzGErhZm9RmsTtzDJUb` | Tether USD | USDT | Tether | block | $39,765 | not read |
| `2emevHVYhFur9eG3mpoherBzH54LCFpp2FK7VvWfLoat` | Tether | USD0 | Tether | block | $19,833 | 477,346,994, 2026-12-04T10:52:21Z |
| `8gZQy4uAD7e3kAYaQ8ZmGRnHMKriwvSTGJ1xMKx9sz4A` | Tether USDT | USDT | Tether | block | $19,660 | 476,299,385, 2026-12-01T20:26:05Z |
| `GSXTmUVxbESVjmD2HfXpt9fkBwW4y9bsFAixgQ17pump` | Ultra Sized Double Cups | USDC | USDC | block | $3,257 | not read |
| `JBPdFjaT46m2fYgU45vWxLdBAM71zZUKBGM8CD3Ppump` | Tether USDT | USDT | Tether | block | $3,179 | 468,247,112, 2026-11-11T19:51:35Z |
| `7Z53AWXFKqV1VaLi5PPdB6Q9qgJq82DRQ6Xg8asrWQcj` | Up Side Down Tesla | USDT | Tether | block | $3,142 | 457,447,999, 2026-10-16T01:06:35Z |
| `8bBqGgz3pNPg7KhWfMRYM14EA8vdDcx4P6racZnAja1o` | Tesla xStock | TSLAx | Tesla xStock | block | $2,604 | 475,760,191, 2026-11-30T12:21:53Z |
| `3J4ahJ8T43mk8kG9XKo6yDSjEN8y2BFupWUMV4Hgpump` | Up Side Down Tesla | USDT | Tether | block | $2,453 | 475,493,038, 2026-11-29T20:29:14Z |
| `4G5J3mMN6mfbjrVFQrgPwauoRPKCF3bNhgZFpzif6szH` | Nasdaq-100 | QQQX | Nasdaq xStock | block | $2,075 | 453,756,755, 2026-10-06T01:42:53Z |
| `8nmTdnGYhtPbYKSa7CrDLPCvW2rkDoczkdym2yDAUray` | Tether USD | USDT | Tether | block | $2,047 | 431,117,119, 2026-07-06T07:18:15Z |
| `DT3q95UfRwdhpFTJZ55LDTj8ktcFzHSuwS79yTYcpump` | Tether | USDT | Tether | block | $2,041 | not read |
| `FhaReArU2hY9i9UgDmdX9HRdT4XjJXxScBodRfFj5NZv` | Tether | USDT | Tether | block | $1,912 | 477,558,073, 2026-12-04T23:27:44Z |
| `CNov588rn8213b7dJbMNi7q8PWC7yjdnQSRiNVxGyE33` | Wrapped Sol | wSOL | Wrapped SOL | block | $1,714 | not read |
| `9wejGUQnzkPfJzsrvRYkvMficjJMAyJ4MxrWSnnG3iKo` | Wrapped Sol | wSOL | Wrapped SOL | block | $1,704 | not read |
| `LWNdXg7y4V7a31EhoLXq6koCV8F8ajwkP5TrTk8pump` | Wrapped Sol | wsol | Wrapped SOL | block | $1,642 | 476,253,304, 2026-12-01T17:41:02Z |
| `JCLaUyXTfHJTgyZGz9Nnj1GEeB5tTW3Qwotrbf64pump` | World Mobile Token X | WMTX | World Mobile Token | block | $1,635 | 302,671,468, 2024-11-21T05:18:28Z |
| `5zrXm7bEnwRz1hWRxTpYspDRakfxFPEqS9kcset9pump` | Tether USDT | USDT | Tether | block | $1,622 | 473,315,910, 2026-11-24T10:46:09Z |
| `2kK3uwWkxxCk8m1yrTtNNQ5iH5MtoZBYRBykeogdpump` | Wrapped SOL | wSOL | Wrapped SOL | block | $1,610 | 476,590,247, 2026-12-02T13:45:52Z |
| `2B1j1hLc2zdMBhaSkfwjyL3yYi3No2AXcydPoALapump` | Wrapped Solana | wSOL | Wrapped SOL | block | $1,605 | 476,718,354, 2026-12-02T21:24:19Z |
| `6r3frkhRUgPx3VvoUCvp8wMvMzqLkpcyYg7aBCdqpump` | USDT TETHER | USDT | Tether | block | $1,580 | 475,291,730, 2026-11-29T08:32:11Z |
| `CwFT1dAtFTo39s83b6omHcQmQQyQ3i8YsKNeDL6pump` | Tether | USDT | Tether | block | $1,542 | 477,152,466, 2026-12-03T23:17:44Z |
| `HhQQrJeLWeDmfqpFZctKX3DzraQUPLvdZrwf8Mu8pump` | Tether | USDT | Tether | block | $1,527 | 437,222,681, 2026-08-04T18:06:11Z |
| `A2WJnWh1rXvXaHWtEKtkyki8WRTZwomjKZikLmnnpump` | Tether USDT | USDt | Tether | block | $1,509 | 476,542,106, 2026-12-02T10:54:05Z |
| `Fscqubuahf1jVJeJs3T3kucisxVUURm8yR8SAtzVpump` | Tether | USDT | Tether | block | $1,502 | 381,652,245, 2025-11-22T00:17:04Z |
| `81UPuJsdvWNj5TPGXL9uwYyMqw1iYw7gMjcE9mtUpump` | Tether | USDT | Tether | block | $1,494 | 477,352,316, 2026-12-04T11:11:16Z |
| `6HaWCaUyhkdQcSJDiScXpmGNVCCoCDfMvCSDEeY2pump` | Tether USD | USDT | Tether | block | $1,492 | 477,120,641, 2026-12-03T21:24:06Z |
| `HD79uvVhjELYmyZo6TQ7UfvkvizcT2T3A2WAZo4wpump` | Tether | USDT | Tether | block | $1,487 | 477,351,403, 2026-12-04T11:08:01Z |
| `6UMi1n4zGUuSJCwGkdjGYwq7gAGFVzBsjAk49D5ipump` | Tether USD | USDT | Tether | block | $1,477 | 475,160,368, 2026-11-29T00:45:51Z |
| `b8kCN61YxtqXuCiG6HspKT9vYpaafuqTm3ii1eBpump` | wrapped sol | wSOL | Wrapped SOL | block | $1,456 | 477,522,880, 2026-12-04T21:21:37Z |
| `C2mhi7HfXK1MY6gnQQJUoRBv4Ud59fmFRrKWkyzsTFU7` | Wrapped Sol | wSOL | Wrapped SOL | block | $1,419 | 476,591,931, 2026-12-02T13:51:53Z |
| `B7UhikDML5K9PmbXYkBodjyuvPZQDoiib8JPmDPNfibJ` | Tether | TETHER | Tether | block | $1,314 | 477,567,512, 2026-12-05T00:01:26Z |
| `2HKpwpiKdqW2ryD7Sd8ujaXPPstc4vCwULRUNrfPpump` | jupiter | jupiter | Jupiter | block | $1,269 | 477,651,258, 2026-12-05T05:00:01Z |
| `EEv5gooa1vu96TCrehCaJotTDz5SHp1GGr5WjC7spump` | crouclox | CRCLX | Circle xStock | block | $1,234 | 476,606,523, 2026-12-02T14:44:02Z |
| `BCZa9zH6GxnQTtKs6Ztikv8tzSCRAqXQC8QacdFMpump` | What If | WSOL | Wrapped SOL | block | $483 | 436,564,689, 2026-08-01T12:51:49Z |
| `65gmjydgPezTchndygs9ceiqtUh7EtsNXiuzh3Wi26pR` | Tether USD | USDT | Tether | block | $245 | 469,632,901, 2026-11-15T06:42:16Z |
| `6cWW2FXGMACpy3LZMk2p1WkpVx1eRGNzvq7TZFMrda75` | Tether | USDT | Tether | block | $223 | 404,794,963, 2026-03-07T10:20:26Z |
| `G8KhLpeBPRhM6tMroEVC72H4Fv23KtwYzU1LZK6YE4rR` | USDC | ERC20-USDC | USDC | block | $95 | 414,433,400, 2026-04-20T07:56:51Z |
| `64a4KJHyXJXM7wgarz6sWnt5zWUBy6hzASZSukqjirFu` | Tether USDT | USDT | Tether | block | $85 | 425,621,631, 2026-06-10T20:50:51Z |
| `5vJmAfBjsS6wEHcgQGNm69P3fbyPmUU1dVfE5j1rraVZ` | USD Coin | USDC | USDC | block | $78 | 409,563,581, 2026-03-29T03:12:06Z |
| `2QFByLagahAHSuNGbx734Z5NHqjxWBTXdNgjdKCaacJL` | Tether USD | USDT | Tether | block | $76 | 470,123,313, 2026-11-16T11:58:48Z |
| `DW57wjgMZcBQrA4Zohr5koksNWeJjCivks4gGS4uHaRH` | Tether | USDT | Tether | block | $74 | 329,753,468, 2025-03-28T14:53:59Z |
| `7ZBzZ6f1i65RzzQ3iJtQWuDXxh3WNgsmT4rVWxkrtA8w` | Tether | USDT | Tether | block | $59 | 405,717,285, 2026-03-11T14:57:33Z |
| `8ru8EnAh6g8S2rQWji5xtvbGzh7p8v66hrtkAa85Cvxz` | USDC Token | USDC | USDC | block | $47 | 353,167,022, 2025-07-14T03:52:58Z |
| `Dbm4jn2zaADWM7dH8r5CgBuotC1VnPA43gpuyxmQY9NL` | Tether | USDT | Tether | block | $35 | 476,198,350, 2026-12-01T14:24:46Z |
| `Ccu2fMccqASWYnoydMwD33JNBYmB2AbhLWfYm4rZCLnj` | Tether USDT | USDT | Tether | block | $34 | 425,186,068, 2026-06-08T20:48:02Z |
| `JUPrJXKV6MyLkbFgZMDXPn7mYR4yqMNn5Pwg27zcyyG` | JUP | JUP | Jupiter | block | $32 | 420,540,766, 2026-05-18T11:04:46Z |
| `TsXirBSUhpKTA8uB9QCQKjakZgLW5BQGtty9f2jfTM8` | Tether | USDT | Tether | block | $29 | 406,217,173, 2026-03-13T21:23:23Z |
| `2NyvfcjP3Hg2qzVdkP1aB3y1EocYPeZvB8FKjAkwvyow` | Tether | USDT | Tether | block | $29 | 396,715,693, 2026-01-29T14:34:13Z |
| `Bp7We4xy6iJ4yYD1sgQWv3opUyDVEN7rCstmZgN6Ce93` | WSOL | WSOL | Wrapped SOL | block | $23 | 425,744,751, 2026-06-11T10:24:51Z |
| `AiE5XR4Xu9Yj8UPxV5Na6Se56PkYJtqqSWWEqoLcmuNq` | Tether | USDT | Tether | block | $20 | 429,946,707, 2026-06-30T20:09:25Z |
| `9io91YQfnNwCM8joTwihSgK2ZmbL1fyiTQXo22bBDrSW` | USD Coin | USDC | USDC | block | $19 | 442,320,339, 2026-08-28T10:33:51Z |
| `DWoTdtBYLkRUqCPV2F7UmkcSpeZXeZpmCj56TzMCuaTo` | Tether USDT | USDT | Tether | block | $18 | 463,057,579, 2026-10-29T22:58:22Z |
| `CDEHLCi63JF6PeaJkqP5cafhhWDTfcVA2R6Likojpump` | Tesla xStock | TSLAx | Tesla xStock | block | $17 | 477,225,800, 2026-12-04T03:39:40Z |
| `5vdigFJffrzwdq6xzmx4A42yANjNzVPasNv4U2VFD3de` | Tether | USDT | Tether | block | $15 | 413,280,850, 2026-04-15T01:17:36Z |
| `ry5tGVyUoz6Uq9rVvrBWoVdWtxHcDhcda7SZ9yoJfQ3` | SpaceX xStock | SPCXx | SpaceX xStock | block | $15 | 476,016,352, 2026-12-01T03:36:06Z |
| `F2UrKHHhzatP7ygEp2CrhaL13AFFjQmnKvxiM5Vhzp8S` | Tether USD | USDT | Tether | block | $14 | 311,770,768, 2025-01-04T06:39:42Z |
| `9XDesu71hEJBRX45ZGDBaFUFBpFeV88FK8LE7BmabVkS` | USDC | USDC | USDC | block | $13 | 461,910,785, 2026-10-27T03:02:20Z |
| `t3skAjsxeAnWj5j8Vy9KWqsoqExfPDw2S8NjGdrMZ1W` | Tether USD | USDT | Tether | block | $9 | 401,309,481, 2026-02-19T12:33:06Z |
| `Ht8hFahc5AQBWnTUuNFbtCK1e8FtC5LJYje9nJRxBTZe` | Tether | USD­𖩋 | Tether | block | $9 | 413,703,857, 2026-04-16T23:45:35Z |
| `8BvynQkar4K2ErLt7Vb3ZPZhLpsitZ1639XYKe195od5` | Tether | USDT | Tether | block | $8 | 381,989,193, 2025-11-23T13:15:00Z |
| `BCZdJQBFnQq8Evkro7Z9h7wGSUoHoUbv1KVALUvhzUwz` | Tether | USDT | Tether | block | $8 | 401,254,703, 2026-02-19T06:35:05Z |
| `wDWNQ95d3Bog6M5qLm6kiGg4NsY668MHPBKujSB2wnb` | Tether USD | USDT | Tether | block | $8 | 414,861,457, 2026-04-22T07:06:53Z |
| `7wNovYLM2rhoZiKxewHr92RG8gNHNTmg8kMxAVUNb4Pb` | Tether | USDT | Tether | block | $6 | not read |
| `C6CcpdULNDSQRmvGmRjCjdzoCCV82fm4q25hke8u23R9` | Tether USD | USDT | Tether | block | $6 | 459,791,199, 2026-10-21T22:04:08Z |
| `2e3aPf9hxrcvV69JmPo8UvwL2czcrmcxLDsJshTQeA5N` | Tether | USDT | Tether | block | $6 | 404,247,946, 2026-03-04T22:23:27Z |
| `58388MWABtheYtpZcf9bbZkGeBE9CAZgFKJg47vcZLJw` | Tether | USDT | Tether | block | $5 | not read |
| `EBM3ffifckDzjoa7EnJC8KW15obGh8fF1VhLVwdv2oJi` | TetherUS | USDT | Tether | block | $5 | 390,914,080, 2026-01-02T22:14:39Z |
| `6FGCTuE2F74QX1YZtnWpCUyqbWbjKLKfCZQgfmNVcRwk` | Tether USD | USDT | Tether | block | $5 | 474,725,650, 2026-11-27T22:56:39Z |
| `HMUb5z3gWAViHZHauBH4yD98p6NWi29FuaE4R2X3ENCP` | Tether USD | USDT | Tether | block | $5 | 476,184,840, 2026-12-01T13:36:38Z |
| `6C74t73oEPHRyWCBrcMndctidUNBcZpY9vnxyHXsVJXY` | Tether USD | USDT | Tether | block | $5 | 432,497,628, 2026-07-12T19:51:36Z |
| `4T1wAcD8mci5wqZURvZSQkbrgyDwSeTFpM7f7Y34sXdJ` | Tether USD | USDT | Tether | block | $5 | 285,170,684, 2024-08-22T15:34:37Z |
| `DkTzm4s7WEwLBB6yQHDB5fBV3EwcdenkpaRtAZ8s1etb` | Tether | USDT | Tether | block | $4 | 400,535,198, 2026-02-16T00:11:22Z |
| `CCwb5AB2DQf7QuTFTBHyfik7s2a4QDoZxHFo88gnLTJ7` | Tether | USDT | Tether | block | $4 | 440,527,679, 2026-08-20T18:48:08Z |
| `44NtssE4miUssr6vdEi4Te75X19SUrS5amAd8pPLfWoT` | Circle xStock | CRCLX | Circle xStock | block | $4 | 474,688,532, 2026-11-27T20:43:35Z |
| `B6HQ6NwupFCSzsyzrNwtCkhTAtP3U93feTh285nCeW66` | Tether | USDT | Tether | block | $3 | 434,002,348, 2026-07-20T00:59:38Z |
| `8pecE5a3uFAz4TjrL4P3mnjopfDx3ojH2KPLVhi4PQyn` | Tether USD | USDT | Tether | block | $3 | 416,491,485, 2026-04-29T18:23:01Z |
| `Cf2RrfagTtSkE96u1BdkQd9zMbY3sHsL8UR2cbFV67gj` | Tether | USDT | Tether | block | $2 | 461,481,614, 2026-10-26T01:42:27Z |
| `9vUoXNjgpdyzwk8GUUTVWFbn4gf2cwisA2MeXbEfC5Lp` | Tether | USDT | Tether | block | $2 | 406,437,858, 2026-03-14T21:28:36Z |
| `5Kj6Q1GthhvyhxPZ56THqA5PEWdxMMMWqoLxciDmxLBg` | Tether USDT | USDT | Tether | block | $2 | 250,836,790, 2024-02-27T19:20:23Z |
| `85yc9c5w6fuaxhJhwmafvRbmddsGgWiygK1qN7CeJzty` | Tether | USDT | Tether | block | $2 | 378,335,300, 2025-11-06T16:39:55Z |
| `DJr9dJAJxNEjacAyrXJ8bAc2TcRB31DwbcPy1Xxmsaea` | Tether | ՍSDT | Tether | block | $2 | 386,268,989, 2025-12-12T20:31:17Z |
| `G6sVhPtTSrji6GAsyvij39cQsDxHMnhna9dFye68j7d3` | Tether | USDT | Tether | block | $2 | not read |
| `9kAbZ5GWAxihEEKqFReH6zKv4oV5MiHZYToXPy57x7z3` | Jupiter | JPU | Jupiter | block | $2 | 430,270,937, 2026-07-02T08:27:48Z |
| `9wdNYSL29BdqGG8LSG65PL7CdQZdKzEBwC8J8dmnMsc1` | Tether USD | USDT | Tether | block | $1 | 304,867,892, 2024-12-02T03:08:27Z |
| `DtuTRYKKAUudhCbjADsJZRNNMPWy9bYsXZskdjXRHBVf` | Tether | USDT | Tether | block | $1 | 450,377,703, 2026-09-25T14:19:49Z |
| `BgYzr6zaZjiHoekRE8TNqNwcJBkgMyBnMJhkWu8UQksq` | Tether | USDT | Tether | block | $1 | 416,702,704, 2026-04-30T17:29:22Z |
| `3y1q5kEhvBy2Qkkt1nduLv6uSY5At9yhvWsLdjEiFUKL` | Tether | USDT | Tether | block | $1 | 432,464,360, 2026-07-12T16:04:07Z |
| `GgpMCmiE3RDLu2jxbv6mTd9C2CN6QTAwYdzkTgT3wNYB` | Tether | USDT | Tether | block | $1 | 437,433,567, 2026-08-05T18:52:28Z |
| `FzfzATkiwb9aS8LKtL2N5msgoHwjeWhG7QHfzJQ88G3s` | Apple xStock | AAPLx | Apple xStock | block | $0 | 464,779,464, 2026-11-03T05:22:44Z |
| `EfJC81GDwFoQdCCAWT1B3VowPc6gvqRv45d7Rj5rTNyb` | Tether | UЅDT | Tether | block | $0 | not read |
| `J3NT4zdJgGS8zULrjXHFMpGyWrZHiHCUJYMZLK3gBiYa` | Tether | USDT | Tether | block | $0 | 456,468,674, 2026-10-13T14:05:22Z |
| `H6VueZa3US9Rj4KctA3aXgVWP3gpT8GKxFp1hA7ZAfNe` | Tesla xStock | TSLAx | Tesla xStock | block | $0 | 385,587,966, 2025-12-09T18:45:29Z |
| `6mYz2VTmg3Mw7fjokbRiYhJpk7b6DDsDEACgoSeZcHDy` | NVIDIA xStock | NVDAX | NVIDIA xStock | block | $0 | 477,472,413, 2026-12-04T18:20:40Z |
| `7FT4vPZ4nfz18TcP2yHBGBukK4EaBoeTPoNPVkPof4Xe` | Tether | USDT | Tether | block | $0 | 473,767,908, 2026-11-25T13:45:32Z |
| `DvuYmbb5no6XV93eyJvu5x3cXogMMk5yh7hwucXa4zXe` | Tether | USDT | Tether | block | $0 | 383,852,985, 2025-12-01T23:04:08Z |
| `DLs8LjTJunMYhDH2PAZXCMkMrjKFN3U5iYpdGGGiGFF` | Tether | USDT | Tether | block | $0 | 464,567,088, 2026-11-02T16:45:05Z |
| `Fed12CrFu3VRKKXh2gaPmqAd1j6mVeqrLRiPyRR4iRdQ` | Tether USD | USDT | Tether | block | $0 | 476,146,960, 2026-12-01T11:21:54Z |
| `GHbm967qR27vutgewjw7kzyypicwKQmvDqXiVYXoH2G4` | Tesla xStock | TSLAx | Tesla xStock | block | $0 | 370,799,658, 2025-10-02T23:42:14Z |
| `3NPvMURyFk21wmc1vU9mGKcRzQc6J6Ynwwu4KfUJxRth` | SP500 xStock | SPY | SP500 xStock | block | $0 | not read |
| `GVBArQsm3umYgEY46Fgpp7xBKoihDZsqoPZQxN7W9nJM` | Tether | USDT | Tether | block | $0 | 406,844,853, 2026-03-16T18:02:18Z |

Every row is in `live-scan-2026-12-05-run1.json` with the slot of the on-chain read.

Powered by CoinGecko API. Price data by CoinGecko; on-chain data provided by GeckoTerminal.

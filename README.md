# Launchpad Survival Study — Solana

**Superteam Earn × CoinGecko "Long Tail" hackathon — Analytics, Data & Media track.**

Of the tokens launched on Solana launchpads, how many still have real liquidity
and trading activity after **7 days** — broken down by launchpad? And what
happens when we ask the same question at 30 days? This dashboard answers both
with data collected end-to-end from the CoinGecko API. Full method:
[METHODOLOGY.md](METHODOLOGY.md).

> Status: real data collected 2026-12-09 (`data.json`, generated
> 2026-12-09T07:20Z). An earlier SAMPLE placeholder dataset is kept in
> `data.sample.json` for reference only; the dashboard renders `data.json`.

**Live demo:** https://letiggo.github.io/solana-launchpad-survival/ ·
**Repository:** https://github.com/letiggo/solana-launchpad-survival

## Findings

- **7-day survival (headline study):** a census of every token launched in
  three fixed 1-hour slices on 2 Dec 2026 — **3,699 unique tokens**, counted
  exhaustively. On Pump.fun, **11 of 3,126 tokens (0.4%)** were still alive
  after 7 days (alive = aggregate reserve ≥ $1,000 **and** 24h volume ≥ $100).
  2,643 were dormant and 472 dead. Meteora DBC: 0 of 138 alive, 124 dead.
- **Liquidity remains, trading dies:** 81.9% of the 7-day sample still passes
  a reserve-only test (≥ $100 sitting in pools/curves), but requiring actual
  trading cuts survival to 0.4%. The money mostly stays; the market leaves.
- **After 30 days, even the index forgets:** the same census cannot be run at
  30 days. A full-window megafilter probe over all pools created on
  8–9 Nov 2026 returned only **408 pools (379 tokens)** before exhausting —
  versus ~1,750 pools in a single launch *hour* at 7 days — and the residue
  is survivor-skewed (83 of 408 pools are PumpSwap, the graduation venue).
  We therefore report 30-day **index visibility** as a finding in itself and
  deliberately publish **no 30-day survival rate**: its denominator no longer
  exists in the index. See the dated amendments in METHODOLOGY.md.

## Setup

No backend and no build step. You need Python 3 (only for the collector and
for serving the static site locally).

```bash
# 1. Get a CoinGecko Pro API key (hackathon builders: free Analyst plan
#    via the Long Tail access form) and register it with the secure
#    connector — the collector reads it from there, never from a file.
#    .env.example documents the variable name (COINGECKO_API_KEY).
#    Never commit a key.

# 2. Collect real data (writes data.json; see METHODOLOGY.md)
python3 collect_driver.py

# 3. Serve the dashboard
python3 -m http.server 8000
# open http://localhost:8000
```

## How CoinGecko API is used

Base URL `https://pro-api.coingecko.com/api/v3`, header `x-cg-pro-api-key`
(the key is supplied to `collect_driver.py` through the secure connector —
see Setup; the static site itself holds no key and only renders the
collected `data.json`).

- **Pools Megafilter** — `GET /onchain/pools/megafilter` (**Analyst plan**):
  enumerates the 7-day launch cohort with `networks=solana`,
  `sort=pool_created_at_desc` and `pool_created_hour_min/max` set to three
  fixed 1-hour slices at ~7 days of pool age, paginated to exhaustion
  (38 / 96 / 175 pages); also used for the full-window 30-day index-visibility
  probe (pool age 720–745 h, 21 pages, exhausted at 408 pools).
- **Tokens (aggregate, batch)** — `GET /onchain/networks/solana/tokens/multi/{addresses}`:
  each sampled token's current total reserve and 24h volume across all its
  pools, used for the Alive / Dormant / Dead classification. (This batch
  endpoint exposes no aggregate transaction count, so the Alive definition
  has no tx-count gate — see the 2026-12-09 amendments in METHODOLOGY.md.)
- **Token Info** — `GET /onchain/networks/solana/tokens/{address}/info`:
  category ids and `launchpad_details` (graduation status) corroborate the
  launchpad grouping; also GT Score and mint/freeze authority.
- **DEX list** — `GET /onchain/networks/solana/dexes`: the launchpad/AMM
  universe used for grouping.

"Alive", "Dormant", "Dead" and survival % are **our computed labels** from
those responses (definitions and sensitivity grid in METHODOLOGY.md), not
CoinGecko fields. Data by CoinGecko API.

## How Solana is used

Everything measured is Solana on-chain activity: launch pools created on
Solana DEXes/launchpads (Pump.fun, LetsBonk, Raydium LaunchLab, Meteora DBC,
Boop.fun, Moonshot…), identified by Solana mint addresses, with liquidity and
trading volume from Solana pools — including Pump.fun tokens whose liquidity
migrated on-chain to PumpSwap after graduation, which the token-level
aggregation correctly keeps counting as alive.

## Screenshots

![Headline findings — 0.4% of Pump.fun tokens alive after 7 days](docs/screenshot-hero.png)

*The headline: 0.4% of Pump.fun tokens still alive after 7 days, out of a
3,699-token exhaustive census.*

![Survival by launchpad and threshold sensitivity](docs/screenshot-table.png)

*Survival after 7 days by launchpad — and why the definition matters:
81.9% look alive on liquidity alone, 0.4% once real trading is required.*

![After 30 days, even the index forgets](docs/screenshot-index-memory.png)

*The 30-day finding: only 408 pools from that launch day remain visible in
the index, skewed toward graduated winners — so no 30-day survival rate is
published.*

## Rules honoured

Built during the hackathon (from 1 Dec 2026). The API key is never stored
in the repo: it is supplied to the collector through the secure connector;
the repo ships `.env.example` documenting the variable name with a
placeholder. No fabricated numbers: every figure is computed by the
collection driver (`collect_driver.py`) from CoinGecko API responses. The
raw API responses are retained by the author locally — too large to ship,
and `raw/` is git-ignored, so they are **not** in this repo; the published
aggregates in `data.json`, the full methodology and the collector code
make every figure reproducible. The methodology documents its own
amendments with dates, and the one number we
refuse to publish — a 30-day survival rate — is refused on the record, with
the probe data that justifies the refusal included in `data.json`
(`index_memory`).

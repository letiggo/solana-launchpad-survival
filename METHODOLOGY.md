# Launchpad Survival Study — Methodology

Track: Superteam Earn × CoinGecko **Long Tail** — Analytics, Data & Media with CoinGecko Data.
Question: *Of the tokens launched on Solana launchpads, what share still have real
liquidity and trading activity 7 days later — broken down by launchpad?* A second,
30-day question was reframed after the real collection run: at ~30 days the
CoinGecko index no longer returns a census of that day's launches, so the 30-day
result is reported as an **index-memory finding**, not a survival rate. See
*Amendments — 2026-12-09* below.

Every number on the dashboard must be traceable to a CoinGecko API response stored
during collection. Nothing is estimated, modelled, or hand-entered. See §8.

---

## 1. Unit of analysis

- The unit is the **token** (base token of a launch pool), not the pool.
  Reason: successful pump.fun tokens *graduate* — liquidity migrates from the
  bonding-curve pool to PumpSwap. Judging survival on the original pool alone
  would mark graduated winners as "dead". Survival is therefore evaluated on
  the token's **current aggregate** liquidity and volume across all its pools.
- Each token enters exactly one cohort (§2) and one launchpad group (§3).

## 2. Cohorts

Collection runs once, at time `T` (recorded in `data.json` as `generated_at`).

| Cohort | Pool age at T (megafilter `pool_created_hour_min/max`) | Meaning |
|---|---|---|
| `d7`  | 168 h ≤ age < 192 h  (7–8 days old)  | "still alive after ~7 days" |
| `d30` | 720 h ≤ age < 744 h  (30–31 days old) | "still alive after ~30 days" |

- Pools are enumerated with megafilter, `networks=solana`,
  `sort=pool_created_at_desc`, `include=base_token,quote_token,dex,network`,
  paginated at 20 pools/page (API page size).
- **Time-slice sampling (pre-registered, not cherry-picked):** pump.fun alone
  launches thousands of tokens per day, so enumerating a full 24 h cohort is
  neither feasible nor necessary. We take **three fixed 1-hour slices** inside
  each cohort window — the hours starting 00:00, 08:00 and 16:00 UTC on the
  cohort day — implemented by narrowing `pool_created_hour_min/max`, and we
  paginate each slice **exhaustively** (until an empty/short page). The sample
  is therefore "every launch in those hours", a contiguous census of the
  slices, not a hand-picked subset. Slice boundaries are published in
  `data.json` (`cohorts[].slices`) so a judge can reproduce them exactly.
- Exclusions (applied before counting, and reported as `excluded` in data):
  quote token is not SOL / USDC / USDT (exotic pairs distort launch counts);
  duplicate pools for the same base token (keep the earliest `pool_created_at`);
  pools whose base token is a known stablecoin / wrapped SOL.
- Target sample: ≥ 300 tokens per launchpad × cohort cell where the launchpad
  has that volume; smaller launchpads are reported with their real (smaller) N
  and flagged `small_sample: true` when N < 50. **No cell is dropped silently.**

## 3. Launchpad identification — VERIFIED feasible

There is **no standalone `launchpad` field on the pool object**. Launchpad
identity comes from three corroborating API signals, in priority order:

1. **DEX id of the launch pool** — `relationships.dex.data.id` on the pool
   (megafilter: via `include=dex`). CoinGecko's own docs state the pattern:
   *"Launchpad data — use /pools/megafilter, set `sort=pool_created_at_desc`
   and filter by DEX"*; launchpads are listed as DEXes. Verified live on the
   free GeckoTerminal API (same data backend), Solana `new_pools`, 2026-12-09:
   dex ids seen include `pump-fun` (33/40 pools across 2 pages),
   `pumpswap`, `letsbonk-fun`, `meteora-dbc`, `meteora-damm-v2`, `bags-fm`.
2. **Token info categories / launchpad details** — CoinGecko Pro
   `/onchain/networks/solana/tokens/{address}/info` (GeckoTerminal equivalent
   verified): `gt_category_ids` e.g. `["pump-fun"]`, and
   `launchpad_details = { graduation_percentage, completed, completed_at,
   migrated_destination_pool_address }`.
3. **Mint-address suffix heuristic** (cross-check only, never sole evidence):
   pump.fun mints end in `pump` (12/20 on page 1 of the check above).

### Grouping table (dex id → displayed group)

| Group (UI label) | Dex ids counted at launch |
|---|---|
| Pump.fun | `pump-fun` |
| PumpSwap (graduated)* | — not a launch group; see note |
| LetsBonk | `letsbonk-fun` |
| Raydium LaunchLab | `raydium-launchlab` |
| Meteora DBC | `meteora-dbc` |
| Boop.fun | `boop-fun` |
| Moonshot / Moonit | `moonshot`, `moonit` |
| Bags.fm | `bags-fm` |
| Other launchpad | `daos-fun`, `wavebreak`, `token-mill`, `memefun`, `stonkfun`, `easya-kickstart`, `printr-v2`, `clanker-solana`, `virtuals-solana`, `heaven` … (enumerated from `/networks/solana/dexes` at build time) |
| Plain AMM (not a launchpad) | `raydium`, `orca`, `meteora`, `meteora-damm-v2`, `meteora-dlmm-pro`, `pancakeswap-v3-solana`, … → **excluded from headline stats**, counted separately as `amm_baseline` for context |

\* A token *launches* on pump-fun; `pumpswap` is where it lands after
graduation. Tokens whose first pool dex is `pumpswap` are treated as Pump.fun
graduates whose bonding-curve pool predates indexing and are reported in the
Pump.fun group with `graduated: true` when `launchpad_details.completed` —
the collector records the raw dex id either way so the choice is auditable.

**Fallback if a dex id is ambiguous:** group by raw DEX id exactly as returned
and label the table "by launch venue (DEX)". The study never invents a
launchpad name that the API did not return.

## 4. "Alive" — definition

Evaluated per token at collection time T, from CoinGecko Pro
`/onchain/networks/solana/tokens/{address}` (aggregate across pools:
`total_reserve_in_usd`, `volume_usd.h24`) — one call per sampled token.

| Tier | Rule (all values from that one response) |
|---|---|
| **Alive** | `total_reserve_in_usd ≥ $1,000` **AND** `volume_usd.h24 ≥ $100` (amended 2026-12-09: the originally planned third condition, ≥ 10 h24 transactions, was dropped — see Amendments (b)) |
| **Dormant** | Not alive, but `total_reserve_in_usd ≥ $100` or `volume_usd.h24 > $0` |
| **Dead** | Everything else (liquidity effectively gone / no trading) |

Headline "survival %" = Alive / launched in cell.

**Why these thresholds:** $1,000 reserve is roughly the minimum at which a
buyer can trade a small position without catastrophic slippage; $100/day of
volume excludes one-bot wash blips. They are *our* thresholds — per KIT.md
§5, computed labels are ours, not CoinGecko fields, and the UI says so.

**Sensitivity (mandatory in output):** `data.json` also reports survival for
the grid reserve ∈ {$100, $1,000, $10,000} × volume24h ∈ {$0, $100, $1,000},
so any judge can see the headline is not a threshold artefact. The dashboard
shows the primary definition and a small sensitivity table.

Also reported per cell: median reserve of alive tokens, median reserve of all
tokens (dead tokens drag it to ~$0 — that contrast is part of the story), and
graduation rate for Pump.fun (`launchpad_details.completed` share).

## 5. Endpoints the real build uses (once the Analyst key is wired)

Base: `https://pro-api.coingecko.com/api/v3`, header `x-cg-pro-api-key`.

| Step | Endpoint | Plan |
|---|---|---|
| Enumerate cohort pools | `GET /onchain/pools/megafilter?networks=solana&sort=pool_created_at_desc&pool_created_hour_min=…&pool_created_hour_max=…&include=base_token,quote_token,dex,network&page=N` | **Analyst+** |
| (Alt./fallback enumeration) | `GET /onchain/networks/solana/new_pools` (last 48 h only — only useful for a "today" cohort, not d7/d30) | All |
| Token survival snapshot | `GET /onchain/networks/solana/tokens/{address}` (`total_reserve_in_usd`, `volume_usd.h24`, top pools) | All |
| Launchpad corroboration + safety | `GET /onchain/networks/solana/tokens/{address}/info` (`gt_category_ids`, `launchpad_details`, GT Score, mint/freeze authority, holders) | All |
| DEX universe for grouping | `GET /onchain/networks/solana/dexes` | All |
| Optional depth for alive tokens | `GET /onchain/networks/solana/tokens/{address}/top_holders`, `…/holders_chart` | **Analyst+** |
| Optional price history for charts | `GET /onchain/networks/solana/pools/{pool}/ohlcv/day` | All |

Budget: slices ≈ 3 h × 2 cohorts; even at 2,000 pools/hour enumerated that is
~600 megafilter pages worst-case + 1 token call per unique token (sampled to a
pre-registered cap of 1,500 tokens/cohort, first-N by creation time if the cap
binds, disclosed in data). Well inside Analyst limits (500k calls, 500 RPM).
The free GeckoTerminal API (`api.geckoterminal.com/api/v2`, same response
shapes, no key) was used only to sanity-check schemas during development —
**all published numbers come from the Pro API run**.

Safety note from KIT.md: megafilter's `no_honeypot` check is not supported on
Solana — we do not use it; if safety checks are added, use
`checks=good_gt_score` + token-info mint/freeze authority.

## 6. Known limitations (stated on the dashboard, not hidden)

1. **Indexing lag / survivorship in the source:** pools deleted before T may
   not be returned by megafilter at all, which would *overstate* survival.
   We mitigate by also counting, per slice, pools returned with near-zero
   reserve (they are returned — verified pattern on GeckoTerminal new-pool
   data) and by stating the direction of the possible bias in the UI.
   **Measured, not hypothetical (2026-12-09):** at ~7 days of pool age the
   index still returned full slice censuses (see Amendments (a)); at ~30 days
   coverage collapses almost entirely (Amendments (c)). The 7-day headline is
   therefore a census of its slices; no equivalent census exists at 30 days,
   and none is claimed.
2. **Migration:** a token may trade mainly in a pool created later; handled by
   token-level aggregation (§1), but a token whose every pool was removed is
   counted Dead even if it trades off-DEX (CEX) — out of scope, stated.
3. **Time-of-day slices** may not represent the full day; three slices spread
   across the UTC day reduce, not eliminate, this. Full-day census is listed
   as future work.
4. **Wash trading** can keep a token technically "alive"; thresholds reduce
   but cannot prove organic activity. We do not claim "real users".
5. Token-info `launchpad_details` was verified on a pump.fun token; coverage
   on smaller launchpads may be partial — dex id remains the primary signal.

## 7. Reproducibility

`collect_driver.py` checkpoints every raw API response under `raw/run1/`
and logs progress; no key material ever reaches a file or a log (the key is
injected per request by the secure connector). `raw/` is git-ignored for
size, so the raw records are retained locally by the author rather than
shipped in the repo; they are regenerable by re-running the collector, and
the published `data.json` aggregates plus this methodology make every
figure reproducible. `data.json` carries `generated_at`, cohort windows,
slices, thresholds and API base, so the dashboard is a pure rendering of
that file.

## 8. Anti-fabrication rules

- Every displayed number is computed by `collect_driver.py` from stored API
  responses. No hand-typed statistics anywhere in the site.
- Sample/placeholder data (before the first real run) is labelled **SAMPLE**
  in the data file (`"sample": true`) and in a banner in the UI.
- Computed labels (Alive/Dormant/Dead, survival %) are presented as *our*
  definitions, with this methodology linked from the dashboard.
- "Data by CoinGecko API" attribution appears wherever data is shown.
- The API key is supplied through the secure connector and never written
  to any file; repo ships `.env.example` documenting the variable name.

---

## Amendments — 2026-12-09 (after the real collection run)

The real run finished 2026-12-09 (`data.json` `generated_at`
2026-12-09T07:20:34Z, 240 API calls in the final run). Four things changed
relative to the plan above; all are recorded here rather than silently edited
into the original text.

### (a) The 7-day slices ran exhaustive — final counts

The three pre-registered d7 slices (2026-12-02, hours starting 00:00, 08:00,
16:00 UTC) were paginated to exhaustion, ending on an all-older-than-slice
page or a short page:

| Slice (UTC) | Megafilter pages | Result |
|---|---|---|
| 00:00–01:00 | 38 | census complete |
| 08:00–09:00 | 96 | census complete |
| 16:00–17:00 | 175 | census complete |

Final d7 sample: **3,699 unique tokens**, with **407 excluded** by the §2
rules and **398 plain-AMM tokens** counted separately as baseline (outside
the headline). Token snapshots were retrieved in batches of 30 via
`/onchain/networks/solana/tokens/multi/{addresses}`; **2 tokens** were
missing from the snapshot responses and are counted in
`snapshot_missing_tokens` (classified Dead: no aggregate reserve or volume
is visible for them anywhere).

Headline result: **Pump.fun — 3,126 launched, 11 alive (0.4%), 2,643 dormant,
472 dead**; median reserve $1,576.09 across all its tokens vs $1,690.69 for
the alive ones. Liquidity largely *remains* (81.9% of d7 tokens pass a
reserve-only ≥ $100 test); trading is what dies (0.4% pass reserve ≥ $1,000
**and** 24h volume ≥ $100).

One reporting caveat: `graduation_pct` is the share with
`launchpad_details.completed`. That flag's semantics differ per launchpad —
for Meteora DBC it reads 86.2% while 124 of its 138 tokens are Dead — so
graduation is only interpreted for Pump.fun (1.4%) and is not a headline
column for other launchpads.

### (b) The transaction-count criterion was dropped

§4 originally required ≥ 10 h24 transactions on top of reserve and volume.
The collector's snapshot source — the batch token endpoint
`/onchain/networks/solana/tokens/multi/{addresses}` — exposes aggregate
`total_reserve_in_usd` and `volume_usd.h24` per token but **no aggregate h24
transaction count**. Rather than approximating the count from the launch
pool (which would systematically misjudge graduated tokens, whose trading
moved to a later pool), the criterion was dropped. The applied definition is
exactly what `data.json.thresholds` records: **Alive = reserve ≥ $1,000 AND
24h volume ≥ $100**; Dormant = not alive but reserve ≥ $100 or volume > $0;
Dead = everything else. The sensitivity grid (§4) is unchanged and still
published, so the effect of the volume gate is fully visible.

### (c) The 30-day cohort is not a census — reframed as an index-memory finding

The three d30 slices returned only 33 tokens in total — implausibly few. To
test whether this was a slicing artefact, we ran a **full-window probe**:
megafilter over the entire 720–745 h pool-age window (pools created
2026-11-08T06:24Z–2026-11-09T07:12Z), paginated to exhaustion. Result:
**408 pools / 379 unique tokens in 21 pages — then nothing.** For contrast,
a single 1-hour slice at 7 days of age (2026-12-02 16:00 UTC) took 175
pages (~1,750 pools in that hour's window).

A 30-day "survival rate" computed from those 408 pools would be indefensible:

- **Coverage collapse:** the index no longer holds the day's launches; the
  denominator of any survival fraction is unknowable from this endpoint.
- **Survivor skew:** 83 of the 408 pools still visible (20.3%) are PumpSwap
  pools — the graduation destination, near-zero share at launch — alongside
  205 pump-fun, 24 manifest, 24 raydium, 23 raydium-launchlab, 19
  meteora-damm-v2 and a tail of others. What remains visible is enriched for
  winners and for pools that still trade.

**Decision:** the d30 slice data stays in `data.json` for audit, marked
`"presentation": "index_visibility_only_not_a_census"`, and is **never**
presented as a survival result (its Pump.fun cell, n = 18, is exactly the
kind of small, biased sample §2 promised to flag). The dashboard instead
reports the probe itself as a finding — *after 30 days, even the index
forgets*: only 408 pools of that launch day remain visible at all, and they
are disproportionately the graduated minority.

### (d) Limitations — updated to match the evidence

- Limitation 1 (§6) is no longer a caveat of unknown size at 30 days: the
  coverage collapse is measured (408 pools per ~25 h window vs ~1,750 pools
  per hour at 7 days). At 7 days the slices are full censuses of their
  hours, so the headline's residual bias is limited to pools removed from
  the index within their first week.
- The §5 budget note is superseded by actuals: 240 API calls in the final
  run, well inside Analyst limits.
- Everything else in §6 stands.

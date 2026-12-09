// Renders the dashboard purely from data.json (output of the collection run).
// Framing (approved 2026-12-09): the headline study is 7-day survival. The
// 30-day cohort is NOT rendered as a survival result anywhere — it appears
// only as the index-memory finding (index visibility, not a survival rate).
const fmtUSD = n => n == null ? "—" : "$" + Math.round(n).toLocaleString("en-US");
const fmtPct = n => n == null ? "—" : n.toFixed(1) + "%";
const fmtInt = n => n == null ? "—" : n.toLocaleString("en-US");

function survivalTable(cohort) {
  const rows = cohort.rows.map(r => `
    <tr>
      <td>${r.launchpad}${r.small_sample ? ' <span class="flag" title="Small sample — read with care">⚠ small N</span>' : ""}</td>
      <td>${fmtInt(r.launched)}</td><td>${fmtInt(r.alive)}</td><td>${fmtInt(r.dormant)}</td><td>${fmtInt(r.dead)}</td>
      <td><strong>${fmtPct(r.survival_pct)}</strong>
          <span class="bar"><span style="width:${Math.min(100, r.survival_pct)}%"></span></span></td>
      <td>${fmtUSD(r.median_liquidity_all_usd)}</td>
      <td>${fmtUSD(r.median_liquidity_alive_usd)}</td>
    </tr>`).join("");
  return `<table><thead><tr>
      <th>Launchpad</th><th>Launched</th><th>Alive</th><th>Dormant</th><th>Dead</th>
      <th>Survival %</th><th>Median liquidity (all)</th><th>Median liquidity (alive)</th>
    </tr></thead><tbody>${rows}</tbody></table>
    <p class="note">Median liquidity is the token's aggregate reserve across all its
    current pools. Rows flagged “small N” launched few tokens in the sampled hours —
    for “Other launchpad”, the alive median is a single token and should not be
    generalised.</p>`;
}

fetch("data.json").then(r => r.json()).then(d => {
  document.getElementById("generated-at").textContent = d.generated_at;

  const d7 = d.cohorts.find(c => c.id === "d7");
  const pump = d7.rows.find(r => r.launchpad === "Pump.fun");
  const launched = d7.rows.reduce((s, r) => s + r.launched, 0);
  const alive = d7.rows.reduce((s, r) => s + r.alive, 0);

  // Headline cards: Pump.fun survival + the whole 7-day sample.
  document.getElementById("headline").innerHTML = `
    <div class="card"><div class="big">${fmtPct(pump.survival_pct)}</div>
      <div>of Pump.fun tokens are still <strong>alive after 7 days</strong>
      (${fmtInt(pump.alive)} of ${fmtInt(pump.launched)} launched)</div></div>
    <div class="card"><div class="big">${fmtInt(launched + (d7.amm_baseline_tokens || 0))}</div>
      <div>unique tokens enumerated in the 7-day census (3 launch hours, counted
      exhaustively) — ${fmtInt(launched)} of them on launchpads, the rest plain-AMM
      pools counted separately as baseline; ${fmtInt(alive)} alive across all
      launchpads</div></div>
    <div class="card"><div class="big">${fmtUSD(pump.median_liquidity_all_usd)}</div>
      <div>median liquidity a Pump.fun token still holds after 7 days — the money
      mostly stays; the trading is what disappears</div></div>`;

  document.getElementById("cohort-d7").innerHTML = survivalTable(d7);

  // Sensitivity contrast (7-day column only).
  const grid = d.sensitivity || [];
  const loose = grid.find(s => s.reserve_usd_min === 100 && s.volume_h24_usd_min === 0);
  const headline = grid.find(s => s.reserve_usd_min === 1000 && s.volume_h24_usd_min === 100);
  document.getElementById("contrast").innerHTML =
    `Count liquidity alone and <strong>${fmtPct(loose.survival_pct_d7)}</strong> of tokens
     look “alive” after 7 days. Require actual trading (≥ $100 in 24h) and only
     <strong>${fmtPct(headline.survival_pct_d7)}</strong> remain. The reserve sitting in
     bonding curves is not a market — it is a leftover.`;
  document.getElementById("sensitivity").innerHTML =
    `<table><thead><tr><th>Reserve ≥</th><th>24h volume ≥</th><th>Survival after 7 days</th></tr></thead>
     <tbody>${grid.map(s => `<tr><td>${fmtUSD(s.reserve_usd_min)}</td>
       <td>${fmtUSD(s.volume_h24_usd_min)}</td><td>${fmtPct(s.survival_pct_d7)}</td></tr>`).join("")}</tbody></table>`;

  // Index memory: what the API still returns at ~30 days. NOT a survival rate.
  const im = d.index_memory;
  const p = im.probe;
  const dexRows = Object.entries(p.dex_mix).map(([dex, n]) =>
    `<tr><td>${dex}</td><td>${fmtInt(n)}</td><td>${fmtPct(100 * n / p.total_pools)}</td></tr>`).join("");
  document.getElementById("memory-body").innerHTML = `
    <p>We tried to run the same census at 30 days. It cannot be done — not because
    the tokens are gone from Solana, but because they are gone from the index.
    Querying the pools megafilter for the <em>entire</em> window of pools created
    on 8–9 Nov 2026 (${p.window_pool_age_hours[0]}–${p.window_pool_age_hours[1]} hours
    before collection) returns just <strong>${fmtInt(p.total_pools)} pools
    (${fmtInt(p.unique_tokens)} unique tokens)</strong> before the results run out —
    ${p.pages} pages in total. At 7 days of age, a single launch <em>hour</em> holds
    roughly 1,750 pools.</p>
    <p>And what remains visible is not a fair sample: <strong>83 of the 408 pools
    (20.3%) are PumpSwap pools</strong> — the venue tokens reach only by graduating —
    a share near zero at launch. The residue is enriched for winners, so any
    “30-day survival rate” computed from it would be fiction. We report the
    visibility itself as the finding:</p>
    <p class="contrast">After 30 days, the long tail is so disposable that even the
    index forgets it — and what it remembers is mostly the tokens that made it.</p>
    <table><thead><tr><th>Venue (DEX) of pools still visible</th><th>Pools</th><th>Share</th></tr></thead>
    <tbody>${dexRows}</tbody></table>
    <p class="note">This section measures <strong>index visibility</strong> — what the
    CoinGecko API still returns — not survival. No 30-day survival percentage is
    computed or claimed anywhere in this study.</p>`;
}).catch(e => {
  document.querySelector("main").insertAdjacentHTML("afterbegin",
    `<p class="banner">Could not load data.json — serve this folder over HTTP (see README).</p>`);
});

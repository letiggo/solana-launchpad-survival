#!/usr/bin/env python3
"""Real collector v1 for Launchpad Survival Study.

Uses the registered custom.coingecko connector credential via
dynamic_credentials (no .env, no key in files/logs). Follows METHODOLOGY.md
with one documented amendment (2026-12-09): the batch token endpoint exposes
aggregate reserve + h24 volume but not an aggregate h24 transaction count,
so the Alive gate is reserve >= $1000 AND volume_h24 >= $100 (the tx-count
criterion is dropped rather than approximated from the launch pool, which
would misjudge graduated tokens). Sensitivity grid is still reported.
Checkpoints every page under raw/run1/ so a rerun resumes.
"""
import json, os, sys, time, math, statistics, urllib.request, urllib.error
from datetime import datetime, timedelta, timezone

sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
from dynamic_credentials import add_surrogate_to_request, read_json_response

BASE = "https://pro-api.coingecko.com/api/v3"
ROOT = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(ROOT, "raw", "run1")
os.makedirs(RAW, exist_ok=True)
LOG = open(os.path.join(RAW, "driver.log"), "a")

def log(*a):
    msg = " ".join(str(x) for x in a)
    print(msg, flush=True); print(msg, file=LOG, flush=True)

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise RuntimeError("redirect refused")

CALLS = 0
def get(path, tries=15):
    global CALLS
    last = None
    for i in range(tries):
        req = urllib.request.Request(BASE + path, headers={"accept": "application/json"})
        add_surrogate_to_request(req, "custom.coingecko", allowed_hosts=["pro-api.coingecko.com"])
        try:
            with urllib.request.build_opener(NoRedirect()).open(req, timeout=120) as r:
                CALLS += 1
                return read_json_response(r)
        except Exception as e:
            last = e
            wait = min(60, 5 * (2 ** i))
            log("retry", i + 1, type(e).__name__, str(e)[:120], "wait", wait)
            time.sleep(wait)
    raise RuntimeError(f"GET failed after {tries} tries: {path[:80]}: {last}")

GROUPS = {
    "pump-fun": "Pump.fun",
    "letsbonk-fun": "LetsBonk",
    "raydium-launchlab": "Raydium LaunchLab",
    "meteora-dbc": "Meteora DBC",
    "boop-fun": "Boop.fun",
    "moonshot": "Moonshot / Moonit",
    "moonit": "Moonshot / Moonit",
    "bags-fm": "Bags.fm",
    "daos-fun": "Other launchpad",
    "wavebreak": "Other launchpad",
    "token-mill": "Other launchpad",
    "memefun": "Other launchpad",
    "stonkfun": "Other launchpad",
    "heaven": "Other launchpad",
    "virtuals-solana": "Other launchpad",
    "clanker-solana": "Other launchpad",
    "printr-v2": "Other launchpad",
}
AMM = {"raydium", "orca", "meteora", "meteora-damm-v2", "meteora-dlmm-pro",
       "meteora-damm", "pancakeswap-v3-solana", "pumpswap", "raydium-clmm",
       "orca-2", "lifinity", "fluxbeam", "openbook"}
QUOTE_OK = {"So11111111111111111111111111111111111111112",
            "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",
            "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"}
BASE_EXCLUDE = set(QUOTE_OK)

def fnum(x):
    try: return float(x or 0)
    except Exception: return 0.0

def collect_slice(cohort_id, slice_start):
    """slice_start: aware datetime (UTC), 1-hour slice. Returns token dict."""
    tag = f"{cohort_id}_{slice_start.strftime('%Y%m%dT%H')}"
    T = datetime.now(timezone.utc)
    age_max = math.ceil((T - slice_start).total_seconds() / 3600)
    age_min = math.floor((T - (slice_start + timedelta(hours=1))).total_seconds() / 3600)
    tokens = {}
    excluded = 0
    page = 1
    while page <= 200:
        ck = os.path.join(RAW, f"{tag}_p{page}.json")
        if os.path.exists(ck):
            data = json.load(open(ck))
        else:
            # No include: token/dex addresses and ids are already inside
            # relationships (id format "solana_<address>"), and dropping the
            # included token objects shrinks each page a lot — the full-include
            # pages kept timing out on the proxy (2026-12-09, slice2 p13 died
            # 15x in a row while small calls went through).
            path = (f"/onchain/pools/megafilter?networks=solana&sort=pool_created_at_desc"
                    f"&pool_created_hour_min={age_min}&pool_created_hour_max={age_max}"
                    f"&page={page}")
            data = get(path)
            json.dump(data, open(ck, "w"))
            time.sleep(0.3)
        rows = data.get("data") or []
        if not rows:
            break
        # Early stop: pages are sorted by creation desc, so once every row on
        # a page is older than the slice start, no later page can re-enter it.
        page_created = []
        for r in rows:
            try:
                page_created.append(datetime.fromisoformat((r.get("attributes") or {}).get("pool_created_at", "").replace("Z", "+00:00")))
            except Exception:
                pass
        if page_created and max(page_created) < slice_start:
            log(tag, "page", page, "all rows older than slice, stop")
            break
        inc_tokens = {}
        for inc in data.get("included") or []:
            if inc.get("type") == "token":
                inc_tokens[inc["id"]] = (inc.get("attributes") or {}).get("address")
        for r in rows:
            a = r.get("attributes") or {}
            created = a.get("pool_created_at") or ""
            try:
                cdt = datetime.fromisoformat(created.replace("Z", "+00:00"))
            except Exception:
                continue
            if not (slice_start <= cdt < slice_start + timedelta(hours=1)):
                continue
            rel = r.get("relationships") or {}
            bt_id = ((rel.get("base_token") or {}).get("data") or {}).get("id", "")
            qt_id = ((rel.get("quote_token") or {}).get("data") or {}).get("id", "")
            base = inc_tokens.get(bt_id) or bt_id.split("_")[-1]
            quote = inc_tokens.get(qt_id) or qt_id.split("_")[-1]
            dex = (((rel.get("dex") or {}).get("data") or {}).get("id")) or "unknown"
            if quote not in QUOTE_OK or base in BASE_EXCLUDE:
                excluded += 1
                continue
            if base in tokens:
                if created < tokens[base]["created"]:
                    tokens[base]["created"] = created
                    tokens[base]["dex"] = dex
                continue
            tokens[base] = {"address": base, "dex": dex, "created": created}
        log(tag, "page", page, "rows", len(rows), "tokens_so_far", len(tokens))
        if len(rows) < 20:
            break
        page += 1
    return tokens, excluded

def snapshots(addresses):
    out = {}
    for i in range(0, len(addresses), 30):
        chunk = addresses[i:i + 30]
        ck = os.path.join(RAW, f"snap_{chunk[0][:8]}_{len(chunk)}.json")
        if os.path.exists(ck):
            data = json.load(open(ck))
        else:
            data = get("/onchain/networks/solana/tokens/multi/" + ",".join(chunk))
            json.dump(data, open(ck, "w"))
            time.sleep(0.3)
        for t in data.get("data") or []:
            a = t.get("attributes") or {}
            addr = a.get("address")
            if not addr:
                continue
            ld = a.get("launchpad_details") or {}
            out[addr] = {
                "reserve": fnum(a.get("total_reserve_in_usd")),
                "vol24": fnum((a.get("volume_usd") or {}).get("h24")),
                "graduated": bool(ld.get("completed")),
            }
        log("snapshot chunk", i // 30 + 1, "got", len(data.get("data") or []), "of", len(chunk))
    return out

def classify(reserve, vol):
    if reserve >= 1000 and vol >= 100:
        return "alive"
    if reserve >= 100 or vol > 0:
        return "dormant"
    return "dead"

def main():
    T = datetime.now(timezone.utc)
    cohorts_cfg = []
    for cid, days in (("d7", 7), ("d30", 30)):
        day = (T - timedelta(days=days)).date()
        slices = [datetime(day.year, day.month, day.day, h, tzinfo=timezone.utc) for h in (0, 8, 16)]
        cohorts_cfg.append((cid, days, slices))
    result_cohorts = []
    sens = {}  # (cid) -> list of token (reserve, vol)
    for cid, days, slices in cohorts_cfg:
        all_tokens = {}
        excluded_total = 0
        for s in slices:
            toks, exc = collect_slice(cid, s)
            excluded_total += exc
            for k, v in toks.items():
                all_tokens.setdefault(k, v)
        log(cid, "unique tokens", len(all_tokens), "excluded", excluded_total)
        snaps = snapshots(list(all_tokens.keys()))
        groups = {}
        amm_count = 0
        sens[cid] = []
        missing = 0
        for addr, tok in all_tokens.items():
            snap = snaps.get(addr)
            if snap is None:
                missing += 1
                reserve, vol, grad = 0.0, 0.0, False
            else:
                reserve, vol, grad = snap["reserve"], snap["vol24"], snap["graduated"]
            dex = tok["dex"]
            if dex in AMM:
                amm_count += 1
                continue
            label = GROUPS.get(dex, "Other launchpad")
            g = groups.setdefault(label, {"launchpad": label, "launched": 0, "alive": 0,
                                          "dormant": 0, "dead": 0, "reserves_all": [],
                                          "reserves_alive": [], "graduated": 0})
            tier = classify(reserve, vol)
            g["launched"] += 1
            g[tier] += 1
            g["reserves_all"].append(reserve)
            if tier == "alive":
                g["reserves_alive"].append(reserve)
            if grad:
                g["graduated"] += 1
            sens[cid].append((reserve, vol))
        rows = []
        for g in sorted(groups.values(), key=lambda x: -x["launched"]):
            launched = g["launched"]
            rows.append({
                "launchpad": g["launchpad"],
                "launched": launched,
                "alive": g["alive"],
                "dormant": g["dormant"],
                "dead": g["dead"],
                "survival_pct": round(100.0 * g["alive"] / launched, 1) if launched else 0,
                "median_liquidity_all_usd": round(statistics.median(g["reserves_all"]), 2) if g["reserves_all"] else 0,
                "median_liquidity_alive_usd": round(statistics.median(g["reserves_alive"]), 2) if g["reserves_alive"] else 0,
                "graduation_pct": round(100.0 * g["graduated"] / launched, 1) if launched else 0,
                "small_sample": launched < 50,
            })
        result_cohorts.append({
            "id": cid,
            "label": f"Launched ~{days} days ago",
            "age_hours": [days * 24, days * 24 + 24],
            "slices": [s.strftime("%Y-%m-%d %H:00-%H:59 UTC").replace(s.strftime("%H:59"), (s + timedelta(hours=1)).strftime("%H:00")) for s in slices],
            "rows": rows,
            "excluded": excluded_total,
            "amm_baseline_tokens": amm_count,
            "snapshot_missing_tokens": missing,
        })
        log(cid, "rows", json.dumps(rows)[:400])
    sensitivity = []
    for rmin in (100, 1000, 10000):
        for vmin in (0, 100, 1000):
            entry = {"reserve_usd_min": rmin, "volume_h24_usd_min": vmin}
            for cid in ("d7", "d30"):
                tv = sens[cid]
                alive = sum(1 for rv, vv in tv if rv >= rmin and vv >= vmin)
                entry[f"survival_pct_{cid}"] = round(100.0 * alive / len(tv), 1) if tv else 0
            sensitivity.append(entry)
    out = {
        "sample": False,
        "generated_at": T.isoformat().replace("+00:00", "Z"),
        "network": "solana",
        "api_base": BASE,
        "cohorts": result_cohorts,
        "thresholds": {
            "alive": {"reserve_usd_min": 1000, "volume_h24_usd_min": 100},
            "note": "Alive/Dormant/Dead are our computed labels (see METHODOLOGY.md), not CoinGecko fields. Amendment 2026-12-09: no tx-count gate; the batch token endpoint exposes aggregate reserve and h24 volume but not aggregate h24 transactions.",
        },
        "sensitivity": sensitivity,
        "api_calls_this_run": CALLS,
    }
    json.dump(out, open(os.path.join(ROOT, "data.json"), "w"), indent=1)
    log("DONE calls", CALLS)

if __name__ == "__main__":
    main()

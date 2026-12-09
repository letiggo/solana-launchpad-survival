#!/usr/bin/env python3
"""Probe: how many pools does megafilter return for the FULL 24h window
720-745h ago (the d30 cohort day, no time slices)? Checkpoints per page.
Prints total pools, unique base tokens and dex mix."""
import json, os, sys, time, urllib.request, urllib.error, collections
sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
from dynamic_credentials import add_surrogate_to_request, read_json_response

BASE = "https://pro-api.coingecko.com/api/v3"
RAW = os.path.join(os.path.dirname(os.path.abspath(__file__)), "raw", "probe_d30full")
os.makedirs(RAW, exist_ok=True)

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise RuntimeError("redirect refused")

def get(path, tries=15):
    last = None
    for i in range(tries):
        req = urllib.request.Request(BASE + path, headers={"accept": "application/json"})
        add_surrogate_to_request(req, "custom.coingecko", allowed_hosts=["pro-api.coingecko.com"])
        try:
            with urllib.request.build_opener(NoRedirect()).open(req, timeout=120) as r:
                return read_json_response(r)
        except Exception as e:
            last = e
            wait = min(60, 5 * (2 ** i))
            print("retry", i + 1, type(e).__name__, "wait", wait, flush=True)
            time.sleep(wait)
    raise RuntimeError(f"failed: {last}")

total = 0
tokens = set()
dex = collections.Counter()
page = 1
while page <= 200:
    ck = os.path.join(RAW, f"p{page}.json")
    if os.path.exists(ck):
        data = json.load(open(ck))
    else:
        data = get(f"/onchain/pools/megafilter?networks=solana&sort=pool_created_at_desc&pool_created_hour_min=720&pool_created_hour_max=745&page={page}")
        json.dump(data, open(ck, "w"))
        time.sleep(0.3)
    rows = data.get("data") or []
    if not rows:
        break
    total += len(rows)
    for r in rows:
        rel = r.get("relationships") or {}
        bt = (((rel.get("base_token") or {}).get("data") or {}).get("id")) or ""
        tokens.add(bt.split("_")[-1])
        dex[(((rel.get("dex") or {}).get("data") or {}).get("id")) or "unknown"] += 1
    print("page", page, "rows", len(rows), "total_pools", total, "unique_tokens", len(tokens), flush=True)
    if len(rows) < 20:
        break
    page += 1
print("RESULT total_pools", total, "unique_tokens", len(tokens), "pages", page)
print("DEX", dex.most_common(12))

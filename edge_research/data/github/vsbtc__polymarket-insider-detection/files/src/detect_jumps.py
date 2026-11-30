"""Stage 2 - detect discrete pre-resolution price jumps (the 'reveal' signature).

For every liquid candidate market we pull the winning outcome's price history
(one light CLOB call) and measure how sharply / how late the winning side
re-priced toward $1. Markets where the winning side was cheap and then jumped in
a short window near resolution are where informed/insider trading is *possible*;
the wallet-level stage then decides whether it is *probable*.

This is a permissive funnel: it keeps the opportunity markets and discards
efficient ones (those that drifted to certainty gradually, e.g. Trump-Nobel +0.03).

Output: data/processed/market_jumps.csv   (resumable; safe to re-run)
Usage:  python src/detect_jumps.py [min_volume] [max_markets]
"""
import sys
import csv
import time
import threading
import datetime as dt
from concurrent.futures import ThreadPoolExecutor, as_completed

import pandas as pd
import config as C
from util import get_json

HORIZON_H = 6        # window (hours) over which we measure a 'sharp' rise
JUMP_MIN = 0.15      # min sharp rise to call a market a reveal
PRE_MAX = 0.90       # winning side must have been < this before the jump (else already efficient)
WORKERS = 8

_lock = threading.Lock()


def fetch_series(token, close_ts):
    """Return [{t,p}] for the winning token near resolution, trying fidelity combos
    that respect CLOB's points-per-request cap."""
    for days, fid in [(30, 60), (20, 30), (10, 15), (45, 180), (7, 10)]:
        try:
            d = get_json(f"{C.CLOB}/prices-history", params={
                "market": token,
                "startTs": int(close_ts - days * 86400),
                "endTs": int(close_ts),
                "fidelity": fid,
            }, retries=3)
        except Exception:
            d = None
        h = (d or {}).get("history") or []
        if len(h) > 5:
            return h
    return []


def jump_features(h, close_ts):
    ts = [p["t"] for p in h]
    ps = [p["p"] for p in h]
    n = len(ps)
    max_jump, t_star, pre = 0.0, None, ps[0]
    for i in range(n):
        local_max = ps[i]
        k = i + 1
        while k < n and ts[k] - ts[i] <= HORIZON_H * 3600:
            if ps[k] > local_max:
                local_max = ps[k]
            k += 1
        rise = local_max - ps[i]
        if rise > max_jump:
            max_jump, t_star, pre = rise, ts[i], ps[i]
    min_before = min([ps[i] for i in range(n) if t_star is None or ts[i] <= t_star] or ps)
    return {
        "n_points": n,
        "first_price": round(ps[0], 4),
        "min_price": round(min(ps), 4),
        "final_price": round(ps[-1], 4),
        "max_jump": round(max_jump, 4),
        "pre_jump_price": round(pre, 4),
        "min_price_before_jump": round(min_before, 4),
        "upside_captured": round(ps[-1] - pre, 4),
        "jump_ts": int(t_star) if t_star else "",
        "jump_time": dt.datetime.utcfromtimestamp(t_star).strftime("%Y-%m-%d %H:%M") if t_star else "",
        "hours_jump_to_close": round((close_ts - t_star) / 3600, 1) if t_star else "",
        "reveal_flag": bool(max_jump >= JUMP_MIN and pre <= PRE_MAX),
    }


FIELDS = ["conditionId", "question", "eventTitle", "tags", "volume", "winning_outcome",
          "closedTime", "n_points", "first_price", "min_price", "final_price", "max_jump",
          "pre_jump_price", "min_price_before_jump", "upside_captured", "jump_ts",
          "jump_time", "hours_jump_to_close", "reveal_flag"]


def process(row):
    token = row["winning_token"]
    try:
        cts = int(float(row["close_ts"]))
    except (TypeError, ValueError):
        return None
    if not token or token == "nan":
        return None
    h = fetch_series(token, cts)
    base = {k: row.get(k) for k in ["conditionId", "question", "eventTitle", "tags",
                                    "volume", "winning_outcome", "closedTime"]}
    if not h:
        base.update({k: "" for k in FIELDS if k not in base})
        base["reveal_flag"] = False
        base["n_points"] = 0
        return base
    base.update(jump_features(h, cts))
    return base


def main():
    min_vol = float(sys.argv[1]) if len(sys.argv) > 1 else C.CANDIDATE_MIN_VOLUME
    max_markets = int(sys.argv[2]) if len(sys.argv) > 2 else None

    df = pd.read_csv(C.PROC / "markets_universe.csv", dtype=str)
    df["volnum"] = pd.to_numeric(df["volume"], errors="coerce").fillna(0)
    cand = df[(df.binary == "True") & (df.decisive == "True") &
              (df.in_window == "True") & (df.volnum >= min_vol)].copy()
    cand = cand.sort_values("volnum", ascending=False)
    if max_markets:
        cand = cand.head(max_markets)

    out_path = C.PROC / "market_jumps.csv"
    done = set()
    if out_path.exists():
        try:
            done = set(pd.read_csv(out_path, dtype=str)["conditionId"])
        except Exception:
            done = set()
    todo = [r for _, r in cand.iterrows() if r["conditionId"] not in done]
    print(f"Stage 2: scanning {len(todo)} markets (min_vol=${min_vol:,.0f}, {len(done)} already done)")

    new_file = not out_path.exists()
    f = open(out_path, "a", newline="", encoding="utf-8")
    w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
    if new_file:
        w.writeheader()

    count, reveals = 0, 0
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        futs = {ex.submit(process, r): r for r in todo}
        for fut in as_completed(futs):
            res = fut.result()
            if res is None:
                continue
            with _lock:
                w.writerow(res)
                count += 1
                if res.get("reveal_flag"):
                    reveals += 1
                if count % 100 == 0:
                    f.flush()
                    print(f"  {count}/{len(todo)} scanned, {reveals} reveals so far", flush=True)
    f.flush(); f.close()
    print(f"Done. Scanned {count}, reveals flagged: {reveals}. -> {out_path}")


if __name__ == "__main__":
    main()

"""Ground-truth validation: run the full detection pipeline on a known, named case
and check whether our heuristics independently surface the documented insider.

Usage: python src/validate.py <question_keyword> [expected_username_substring]
  e.g. python src/validate.py d4vd raccoon
"""
import sys
import pandas as pd
import config as C
from detect_jumps import fetch_series, jump_features
from collect_trades import pull_market_trades, save_tape, TRADES_DIR
from build_features import features_for_market


def validate(keyword, name_sub=None):
    df = pd.read_csv(C.PROC / "markets_universe.csv", dtype=str)
    sub = df[df.question.str.contains(keyword, case=False, na=False)].copy()
    if sub.empty:
        print("No market matches", keyword); return
    sub["v"] = pd.to_numeric(sub.volume, errors="coerce").fillna(0)
    d = sub.sort_values("v", ascending=False).iloc[0]
    cond, tok, cts = d["conditionId"], d["winning_token"], int(float(d["close_ts"]))
    print("Market :", d["question"])
    print(f"  cond {cond}\n  winning='{d['winning_outcome']}'  volume=${float(d['volume']):,.0f}")

    h = fetch_series(tok, cts)
    jf = jump_features(h, cts)
    print(f"  reveal jump +{jf['max_jump']:.2f} at {jf['jump_time']} (pre {jf['pre_jump_price']:.2f} -> final {jf['final_price']:.2f})")

    p = TRADES_DIR / f"{cond}.csv"
    if not p.exists():
        save_tape(cond, pull_market_trades(cond))

    meta = {"winning_outcome": d["winning_outcome"], "jump_ts": jf["jump_ts"],
            "final_price": jf["final_price"], "volume": d["volume"], "question": d["question"],
            "eventTitle": d["eventTitle"], "tags": d["tags"], "jump_time": jf["jump_time"],
            "max_jump": jf["max_jump"], "pre_jump_price": jf["pre_jump_price"]}
    gf = features_for_market(cond, meta).sort_values("paper_edge", ascending=False).reset_index(drop=True)
    gf["rank"] = gf.index + 1
    show = ["rank", "username", "entry_cash", "avg_entry_price", "paper_edge",
            "mkt_share", "one_sided", "lead_time_h"]
    pd.set_option("display.width", 200)
    print(f"\nTop pre-reveal buyers of the winning side ({len(gf)} total):")
    print(gf.head(12)[show].to_string(index=False))

    if name_sub:
        m = gf[gf.username.str.contains(name_sub, case=False, na=False)]
        print(f"\n>>> Ground-truth account containing {name_sub!r}:")
        print(m[show].to_string(index=False) if len(m) else "   NOT in pre-reveal winning buyers")


if __name__ == "__main__":
    kw = sys.argv[1] if len(sys.argv) > 1 else "d4vd"
    nm = sys.argv[2] if len(sys.argv) > 2 else None
    validate(kw, nm)

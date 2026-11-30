#!/usr/bin/env python3
"""Recompute the committed sample and refuse a drifted or invented result."""

from __future__ import annotations

import json
import math
import sys
from fractions import Fraction
from pathlib import Path

NOTE = Path(__file__).resolve().parent
ENGINE = NOTE.parents[1] / "integrations" / "quantitative_engine"
sys.path.insert(0, str(ENGINE))

from replay import replay_all
from validation import evaluate


def same_evaluation(fresh: dict, saved: dict) -> bool:
    """Keep exact equality except for libm rounding in Fisher's probabilities.

    Validate BOTH probabilities against an independent integer-combination oracle,
    rather than accepting two approximately equal results. The archived tables
    are small, so exact rational hypergeometric sums are inexpensive. Allow at
    most 16 float steps from that oracle for the log-gamma implementation; counts,
    permutations, thresholds, decisions and all other fields remain exact.
    """
    copies = [json.loads(json.dumps(value)) for value in (fresh, saved)]
    for value in copies:
        try:
            for name in value["family"]:
                arm = value["tests"][name]["validation"]
                a, b, c, d = [arm[k] for k in ("signal_moves", "signal_non_moves", "control_moves", "control_non_moves")]
                if any(type(n) is not int or n < 0 for n in (a, b, c, d)):
                    return False
                p = arm.pop("fisher_one_sided")
                if not (a + b and c + d):
                    if p is not None:
                        return False
                    continue
                numerator = sum(math.comb(a + c, k) * math.comb(b + d, a + b - k)
                                for k in range(max(a, a + b - (b + d)), min(a + b, a + c) + 1))
                exact = float(Fraction(numerator, math.comb(a + b + c + d, a + b)))
                if type(p) is not float or not math.isfinite(p) or not 0 <= p <= 1:
                    return False
                if abs(p - exact) > 16 * math.ulp(exact):
                    return False
        except (KeyError, TypeError, ValueError):
            return False
    # JSON equality also refuses bool/int substitutions (True == 1 in Python).
    return json.dumps(copies[0], sort_keys=True, allow_nan=False) == json.dumps(copies[1], sort_keys=True, allow_nan=False)


def main() -> None:
    rows = [
        json.loads(line)
        for line in (NOTE / "data" / "scored_prints.jsonl").read_text(encoding="utf-8").splitlines()
        if line
    ]
    saved = json.loads((NOTE / "data" / "results.json").read_text(encoding="utf-8"))
    fresh = json.loads(json.dumps(evaluate(rows)))
    if not same_evaluation(fresh, saved["evaluation"]):
        raise SystemExit("evaluation does not match scored_prints.jsonl")
    if saved["prints"] != len(rows):
        raise SystemExit("print count does not match the jsonl")
    if fresh["patterns_passing_validation"] != []:
        raise SystemExit("a pattern passed after recomputation; update the report before publishing")
    if saved["alerts"]["emitted"] != 0 or saved["alerts"]["live_claim"] is not False:
        raise SystemExit("alert record is not the withheld archive replay")
    if json.loads(json.dumps(replay_all(()))) != saved["historical_cases"]:
        raise SystemExit("historical coverage record drifted")
    if any(row["wallet"] is not None or row["chain_receipt_checked"] for row in rows):
        raise SystemExit("a print was given a wallet or a chain receipt it does not have")
    inca = json.loads((NOTE / "data" / "inca_prejump.json").read_text(encoding="utf-8"))
    analysis = inca["analysis"]
    if analysis["prospective_detector"] is not False or analysis["insider_probability"] is not None:
        raise SystemExit("the selected-cohort tape was promoted to a detector")
    if analysis["decision"] != "NOT_DISCRIMINANT":
        raise SystemExit("the tape decision changed")
    if analysis["other_large_wallets"] != 12 or analysis["prejump_wallets"] != 328:
        raise SystemExit("the tape population counts changed")
    full = json.loads((NOTE / "data" / "inca_full.json").read_text(encoding="utf-8"))
    if full["israel_tape"]["decision"] != "NO_ALERT":
        raise SystemExit("the frozen monitor decision changed")
    if full["trade_hashes_found_in_polygon_receipts"] != 0:
        raise SystemExit("receipt overlap changed")
    if full["receipts"]["log_families"].get("ERC20_TRANSFER") != full["receipts"]["receipt_files"]:
        raise SystemExit("a receipt contained an OrderFilled log that this pass did not record")
    draw = json.loads((NOTE / "data" / "sampling_draw.json").read_text(encoding="utf-8"))
    if draw["seed"] != 20261113 or draw["frozen_ignitions_on_api_grid"] != 0:
        raise SystemExit("the public-sample ignition count changed")
    if draw["drawn"] < 300:
        raise SystemExit("the draw fell below 300 markets")
    passed = json.loads((NOTE / "data" / "pass4_metrics.json").read_text(encoding="utf-8"))
    if passed["return_threshold_locked_on_discovery"] != 0.001:
        raise SystemExit("the discovery threshold changed")
    new = passed["splits"]["validation_new"]
    if new["markets"] != 100 or new["horizons"]["1h"]["coverage"].get("sufficient") != 73:
        raise SystemExit("the later validation coverage changed")
    behavior = json.loads((NOTE / "data" / "pass5_metrics.json").read_text(encoding="utf-8"))
    if behavior["complete_only"] is not True or behavior["cutoff"] != "2026-11-14T00:00:00Z":
        raise SystemExit("the trade score mixed incomplete tapes or crossed the cutoff")
    if behavior["period_filter_trusted"] is not False:
        raise SystemExit("the period filter was marked trusted")
    coverage = behavior["coverage"]
    if coverage["discovery"] != {"complete": 33, "incomplete": 27, "empty": 0}:
        raise SystemExit("the discovery trade coverage changed")
    if coverage["validation_new"] != {"complete": 34, "incomplete": 39, "empty": 0}:
        raise SystemExit("the validation trade coverage changed")
    level = behavior["market_level"]["validation_new"]
    fresh = level["new_wallet"]["24h"]
    if (fresh["markets"], fresh["markets_alerting"], fresh["markets_moving"], fresh["markets_hit"]) != (34, 20, 8, 5):
        raise SystemExit("the out-of-sample wallet rule changed")
    if level["volume"]["24h"]["markets_hit"] != 2 or level["concentration"]["24h"]["markets_hit"] != 2:
        raise SystemExit("the volume or concentration hits changed")
    if level["sync"]["24h"]["markets_alerting"] != 1 or level["sync"]["24h"]["markets_hit"] != 0:
        raise SystemExit("the synchronization result changed")
    if level["price_rule"]["24h"]["markets_hit"] != 0:
        raise SystemExit("the price-rule comparison changed")
    if behavior["market_level"]["discovery"]["volume"]["24h"]["markets_moving"] != 0:
        raise SystemExit("discovery gained a price-move target")
    if behavior["splits"]["validation_new"]["new_wallet"]["24h"]["alerts"] != 225:
        raise SystemExit("the overlapping alert count changed")
    print(f"ok prints={len(rows)} passing=0 inca={analysis['decision']} monitor={full['israel_tape']['decision']} draw={draw['drawn']} later={new['markets']} tapes={coverage['validation_new']['complete']}")


if __name__ == "__main__":
    main()

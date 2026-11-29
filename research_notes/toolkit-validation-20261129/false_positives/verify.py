"""False positives of the co-timing null test of compare_traders on time-shifted negative controls, and its detection of
injected synchronisations, on the published activity rows of the ledger benchmark.

    python3 -B research_notes/toolkit-validation-20261129/false_positives/verify.py              # recompute, exit 1 on any difference (about 80 s)
    python3 -B research_notes/toolkit-validation-20261129/false_positives/verify.py --write      # recompute and write the outputs
    python3 -B research_notes/toolkit-validation-20261129/false_positives/verify.py --uncapped   # the shifts on every pair, no row cap (about 13 min)

--uncapped (with or without --write) recomputes uncapped_pairs.csv and uncapped_summary.json instead of the main outputs.
Reads investigations/ledger-benchmark-20261128/sources/data/api_rows (never writes there). Every figure is recomputed with
the working-tree phi_forensics.calibration and phi_forensics.compare.
"""
import csv
import gzip
import hashlib
import io
import json
import random
import sys
from itertools import combinations
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
ARCHIVES = REPO / "investigations" / "ledger-benchmark-20261128" / "sources" / "data" / "api_rows"
sys.path.insert(0, str(REPO))   # the working-tree package
from phi_forensics import calibration  # noqa: E402

MAX_ROWS = 3500                 # accounts with more activity rows are left out of the main run, for run time only
THRESHOLDS = (0.05, 0.01)       # compare.py names no threshold; 0.05 is the conventional level
SCALES = ((601, 3600, 20261129), (3601, 86400, 20261130), (86401, 604800, 20261131))   # (low, high, seed) of the shift
NEAR = (121, 600, 20261132)     # a shift of minutes: past the 60 s window, but buys repeated over minutes can still meet
POSITIVE_SCALE = 1              # injections are made into the 3601 to 86400 s controls
STRENGTHS = ((1, 30), (2, 30), (3, 30), (5, 30), (5, 300))   # (buys injected, spread in seconds)
COLUMNS = ("kind", "shift_low_s", "shift_high_s", "a", "b", "seed", "offset_s", "injected", "spread_s", "injection_seed",
           "statistic", "p_value", "flagged_at_0.05", "flagged_at_0.01")


def load():
    """({account: activity rows}, [{path, sha256, bytes, activity_rows}]) of every published archive."""
    rows, listed = {}, []
    for path in sorted(ARCHIVES.glob("0x*.json.gz")):
        body = path.read_bytes()
        record = json.loads(gzip.decompress(body))
        rows[record["account"]] = record["activity"]["rows"]
        listed.append({"path": str(path.relative_to(REPO)), "sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body),
                       "activity_rows": len(record["activity"]["rows"])})
    return rows, listed


def bought(rows):
    return {(r["condition_id"], r.get("outcome_index")) for r in rows if r.get("type") == "TRADE" and r.get("side") == "BUY"}


def tally(results):
    """Counts and rates of a list of measured pairs at every threshold."""
    out = {"pairs": len(results), "statistic_above_0": sum(r["statistic"] > 0 for r in results)}
    for t in THRESHOLDS:
        flagged = sum(r["p_value"] <= t for r in results)
        low, high = calibration.clopper_pearson(flagged, len(results))
        out[f"at_{t}"] = {"flagged": flagged, "rate": round(flagged / len(results), 6), "exact_95": [round(low, 6), round(high, 6)]}
    return out


class Run:
    """The table of measured pairs and the summary, filled one set of pairs at a time."""

    def __init__(self, rows, pairs):
        self.rows, self.pairs, self.table = rows, pairs, []
        self.summary = {"pairs": len(pairs), "accounts_used": len({x for p in pairs for x in p}), "thresholds": THRESHOLDS,
                        "null_simulations": 199, "smallest_p_value": 1 / 200}

    def record(self, kind, scale, pairs):
        """Run compare_test on the pairs, add them to the table and return their tally and results."""
        results = calibration.measure(calibration.compare_test, pairs, 0.05)["results"]
        for r in results:
            self.table.append({"kind": kind, "shift_low_s": scale[0] if scale else "", "shift_high_s": scale[1] if scale else "",
                               "a": r["a"], "b": r["b"], "seed": r.get("seed", ""), "offset_s": r.get("offset_s", 0),
                               "injected": r.get("injected", 0), "spread_s": r.get("spread_s", ""), "injection_seed": r.get("injection_seed", ""),
                               "statistic": r["statistic"], "p_value": r["p_value"], **{f"flagged_at_{t}": r["p_value"] <= t for t in THRESHOLDS}})
        return tally(results), results

    def shifts(self):
        """Every scale of negative control, and the near shift apart; returns the controls of each scale."""
        controls, found = {}, {}
        self.summary["negative_controls"] = {}
        for i, (low, high, seed) in enumerate(SCALES):
            controls[i] = calibration.negative_controls(self.rows, self.pairs, seed, low, high)
            self.summary["negative_controls"][f"shift_{low}_to_{high}_s"], found[i] = self.record("negative", (low, high), controls[i])
        self.summary["negative_controls"]["pooled"] = tally([r for f in found.values() for r in f])
        low, high, seed = NEAR
        self.summary[f"near_shift_{low}_to_{high}_s_not_a_clean_control"], _ = self.record(
            "near_shift", (low, high), calibration.negative_controls(self.rows, self.pairs, seed, low, high))
        return controls, found


def main_run(rows):
    accounts = sorted(a for a in rows if len(rows[a]) <= MAX_ROWS)
    outcomes = {a: bought(rows[a]) for a in accounts}
    run = Run(rows, [(a, b) for a, b in combinations(accounts, 2) if outcomes[a] & outcomes[b]])
    run.summary.update(accounts_read=len(rows), rule=f"accounts with at most {MAX_ROWS} activity rows; every pair of them that bought one same outcome")
    real = [{"a": a, "b": b, "rows": {a: rows[a], b: rows[b]}} for a, b in run.pairs]
    run.summary["unshifted_pairs_not_controls"], _ = run.record("unshifted_not_a_control", None, real)
    controls, found = run.shifts()
    most = max(k for k, _ in STRENGTHS)
    chosen = [n for n, c in enumerate(controls[POSITIVE_SCALE]) if len(calibration.anchors(c)) >= most]
    low, high, _ = SCALES[POSITIVE_SCALE]
    positive = run.summary["positive_controls"] = {
        "base": f"the {low} to {high} s controls whose account a has at least {most} outcomes to synchronise on",
        "without_injection": tally([found[POSITIVE_SCALE][n] for n in chosen])}
    for k, spread in STRENGTHS:
        injected = [calibration.inject(controls[POSITIVE_SCALE][n], k, spread, 1000 + n) for n in chosen]
        positive[f"{k}_buys_within_{spread}_s"], _ = run.record("positive", (low, high), injected)
    return run


def uncapped_run(rows):
    outcomes = {a: bought(r) for a, r in rows.items()}
    run = Run(rows, [(a, b) for a, b in combinations(sorted(rows), 2) if outcomes[a] & outcomes[b]])
    run.summary.update(accounts_read=len(rows), rule="every pair of published accounts that bought one same outcome, no row cap")
    run.shifts()
    # The exploratory run, before calibration.negative_controls required more than 120 s: the same draws from 61 s, where a
    # buy pair up to 60 s apart can be brought back within 60 s by an offset under 121 s.
    rng, low, high, seed = random.Random(NEAR[2]), 61, NEAR[1], NEAR[2]
    early = []
    for a, b in run.pairs:
        offset = rng.randint(low, high) * rng.choice((-1, 1))
        early.append({"a": a, "b": b, "seed": seed, "offset_s": offset, "rows": {a: rows[a], b: calibration.shifted(rows[b], offset)}})
    run.summary[f"exploratory_shift_{low}_to_{high}_s_not_a_clean_control"], _ = run.record("exploratory_near_shift", (low, high), early)
    return run


def render(run, listed, prefix):
    text = io.StringIO()
    writer = csv.DictWriter(text, COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(run.table)
    out = {f"{prefix}pairs.csv": text.getvalue(), f"{prefix}summary.json": _json(run.summary)}
    if not prefix:
        used = {x for p in run.pairs for x in p}
        out["inputs.json"] = _json({"root": "repository", "files": [{**f, "used": Path(f["path"]).name[:-8] in used} for f in listed]})
    return out


def _json(value):
    return json.dumps(value, indent=1, sort_keys=True) + "\n"


def main(argv):
    rows, listed = load()
    # inputs.json holds the SHA-256 of every archive read: a changed archive makes it differ
    outputs = render(uncapped_run(rows), listed, "uncapped_") if "--uncapped" in argv else render(main_run(rows), listed, "")
    if "--write" in argv:
        for name, text in outputs.items():
            (HERE / name).write_text(text)
        print("written:", ", ".join(outputs))
        return 0
    differing = [name for name, text in outputs.items() if not (HERE / name).exists() or (HERE / name).read_text() != text]
    print("differ:" if differing else "identical:", ", ".join(differing or outputs))
    return 1 if differing else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

"""Offline sensitivity of the archived 84-pair co-timing check. No identity or trading inference."""
import argparse
import csv
import gzip
import hashlib
import io
import json
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

STUDY = Path("research_notes/toolkit-validation-20261129/false_positives")
INPUTS = "c335e79baa0db1e5c035b73c50aa2f730dbe7990e80b9bfca4c8fa51116ca7a8"
PAIRS = "d41f546a2d03688ca10f303b40de8c574ae9fca4cc478a8c6faeb95e50514ae7"
WINDOW = 60
BINS = (86400, 3600, 900, 300)
NOMINAL = re.compile(r"btc-updown-(5|15)m-(\d{10})")
DRAWS = 49_999
SEED = 20261215


def union(intervals):
    """Disjoint intervals. Endpoints have zero mass under continuous phase shifts."""
    merged = []
    for lo, hi in sorted(intervals):
        if hi <= lo:
            continue
        if merged and lo <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], hi))
        else:
            merged.append((lo, hi))
    return merged


def wrap(lo, hi, period):
    """Translate a phase interval onto [0, period)."""
    length = hi - lo
    if length <= 0:
        return []
    if length >= period:
        return [(0, period)]
    start = lo % period
    stop = start + length
    if stop <= period:
        return [(start, stop)]
    return [(start, period), (0, stop - period)]


def circular_bound(x, y, window=WINDOW):
    """One common outcome, retaining the archived span and train structure.

    If two rotated times are linearly close they must be circularly close.
    The relative phase of independent uniform rotations is uniform.
    """
    span = max(window * 20, max(max(x), max(y)) - min(min(x), min(y)) + window)
    arcs = []
    for a in x:
        for b in y:
            arcs.extend(wrap(a - b - window, a - b + window, span))
    return sum(hi - lo for lo, hi in union(arcs)) / span


def bucket_arcs(x, y, period, window):
    """Phases of wallet y making at least one buy on this outcome close to a fixed buy of x."""
    arcs = []
    for a in x:
        for b in y:
            start = b // period * period
            lo, hi = max(a - window, start), min(a + window, start + period)
            arcs.extend(wrap(lo - b, hi - b, period))
    return union(arcs)


def joint_tail(groups, observed, period, window=WINDOW):
    """Exact tail under one phase shared by every buy of the second wallet.

    Every time stays in its own UTC bucket. The sweep counts each outcome once
    for each phase, even when several buy pairs of that outcome qualify.
    """
    if not observed:
        return 1.0
    events = Counter()
    for x, y in groups:
        for lo, hi in bucket_arcs(x, y, period, window):
            events[lo] += 1
            events[hi] -= 1
    current = last = length = 0
    for point in sorted(events):
        if current >= observed:
            length += point - last
        current += events[point]
        last = point
    return length / period


def checked(path, expected):
    content = path.read_bytes()
    if hashlib.sha256(content).hexdigest() != expected:
        raise ValueError(f"source digest mismatch: {path.name}")
    return content


def archive(repo):
    study = repo / STUDY
    records = csv.DictReader(io.StringIO(checked(study / "pairs.csv", PAIRS).decode("utf-8")))
    pairs = [r for r in records if r["kind"] == "unshifted_not_a_control"]
    ids = {w for r in pairs for w in (r["a"], r["b"])}
    if len(pairs) != 84 or len({tuple(sorted((p["a"], p["b"]))) for p in pairs}) != 84 or len(ids) != 46:
        raise ValueError("unexpected archived family")
    rows = {}
    manifest = json.loads(checked(study / "inputs.json", INPUTS))
    for item in manifest["files"]:
        if item["used"]:
            account = json.loads(gzip.decompress(checked(repo / item["path"], item["sha256"])))
            if account["activity"]["complete"] is not True:
                raise ValueError("incomplete account")
            rows[account["account"]] = account["activity"]["rows"]
    if set(rows) != ids:
        raise ValueError("account list differs from the frozen pair table")
    return pairs, rows


def groups_for_pair(a, b, rows, bought_in, units):
    shared = bought_in[a] & bought_in[b]
    touched = set()
    prices = defaultdict(set)
    buys = []
    by_event = {}
    for wallet in (a, b):
        by_outcome = defaultdict(set)
        for r in rows[wallet]:
            if r.get("type") != "TRADE" or r.get("side") != "BUY":
                continue
            key = (r["condition_id"], str(r["outcome_index"]))
            if r["transaction_hash"].lower() in shared:
                touched.add(key)
                continue
            if not 0 < units(r.get("usdc_size") or 0) <= units(r.get("size") or 0):
                continue
            by_outcome[key].add(r["timestamp"])
            prices[key].add(float(r["price"]))
            slug = r.get("event_slug")
            if by_event.setdefault(key, slug) != slug:
                raise ValueError("conflicting event names for the same outcome")
        buys.append(by_outcome)
    x, y = buys
    keys = sorted(x.keys() & y.keys())
    groups = [(x[k], y[k]) for k in keys]
    # One deterministic closest pair per outcome for concentration diagnostics.
    hits, hit_keys = [], set()
    for key, (ax, by) in zip(keys, groups):
        gap, when = min((abs(t - s), min(t, s)) for t in ax for s in by)
        if gap <= WINDOW:
            hits.append((gap, when, by_event[key]))
            hit_keys.add(key)
    extra = {"shared_buy_transactions": len(shared), "hits_touched_by_shared_buys": len(hit_keys & touched),
             "hits_where_all_retained_buys_cost_one_cent": sum(prices[k] == {0.01} for k in hit_keys)}
    return groups, hits, [(by_event[k], k[1]) for k in keys], [k not in touched for k in keys], extra


def aligned(groups, labels, seed, draws=DRAWS):
    """Permute wallet B's buy-time trains across comparable BTC rounds within UTC days.

    Both the 60-second outcome count and an exploratory same-second count
    use the same draws. Nonmatching contracts and singleton strata stay fixed.
    """
    strata = defaultdict(list)
    for i, ((x, y), (slug, side)) in enumerate(zip(groups, labels)):
        match = NOMINAL.fullmatch(slug or "")
        start = int(match[2]) if match else 0
        key = (match[1], side, start // 86400) if match else ("fixed", i)
        strata[key].append(([a - start for a in x], [b - start for b in y]))
    matrices = []
    obs60 = obs0 = fixed60 = fixed0 = movable = 0
    for trains in strata.values():
        dist = [[min(abs(a - b) for a in x for b in y) for _, y in trains] for x, _ in trains]
        n = len(dist)
        obs60 += sum(dist[i][i] <= WINDOW for i in range(n))
        obs0 += sum(dist[i][i] == 0 for i in range(n))
        if n == 1:
            fixed60 += dist[0][0] <= WINDOW
            fixed0 += dist[0][0] == 0
        else:
            matrices.append((dist, list(range(n))))
            movable += n
    ge60 = ge0 = 0
    if obs60 == fixed60 and obs0 == fixed0:
        ge60 = ge0 = draws
    else:
        rng = random.Random(seed)
        for _ in range(draws):
            c60, c0 = fixed60, fixed0
            for matrix, order in matrices:
                rng.shuffle(order)
                for row, col in zip(matrix, order):
                    dt = row[col]
                    c60 += dt <= WINDOW
                    c0 += dt == 0
            ge60 += c60 >= obs60
            ge0 += c0 >= obs0
    return {"movable": movable, "obs60": obs60, "obs0": obs0, "ge60": ge60, "ge0": ge0,
            "p60": (1 + ge60) / (draws + 1), "p0": (1 + ge0) / (draws + 1)}


def audit(repo):
    sys.path.insert(0, str(repo))
    from phi_forensics import compare, stats
    from phi_forensics.ledger import units
    pairs, rows = archive(repo)
    bought_in = {w: compare._trading(rs)["bought_in"] for w, rs in rows.items()}
    probabilities = defaultdict(list)
    diagnostics = []
    aligned_tests, trimmed_tests = [], []
    for i, pair in enumerate(pairs):
        groups, hits, labels, keep, extra = groups_for_pair(pair["a"], pair["b"], rows, bought_in, units)
        count = len(hits)
        if count != int(pair["statistic"]):
            raise ValueError("reconstructed co-timing statistic differs from archive")
        aligned_tests.append(aligned(groups, labels, SEED + i))
        if all(keep):
            trimmed_tests.append(aligned_tests[-1].copy())
        else:
            trimmed_tests.append(aligned([g for g, ok in zip(groups, keep) if ok],
                                         [l for l, ok in zip(labels, keep) if ok], SEED + i))
        probabilities["archived_199"].append(float(pair["p_value"]))
        bound = stats.poisson_binomial_tail(count, [circular_bound(x, y) for x, y in groups])
        probabilities["independent_upper_bound"].append(bound)
        for period in BINS:
            reverse = [(y, x) for x, y in groups]
            p = max(joint_tail(groups, count, period), joint_tail(reverse, count, period))
            probabilities[f"common_phase_{period}s"].append(p)
        diagnostics.append({**extra, "hits": count, "common_outcomes": len(groups),
                            "distinct_known_events": len({e for _, _, e in hits if e}),
                            "missing_events": sum(not e for _, _, e in hits),
                            "btc_5m": sum(bool(re.fullmatch(r"btc-updown-5m-\d{10}", e or "")) for _, _, e in hits),
                            "within_10s_of_nominal_end": sum(abs(t - int(m[2]) - int(m[1]) * 60) <= 10
                                                             for _, t, e in hits if (m := NOMINAL.fullmatch(e or ""))),
                            "days": len({t // 86400 for _, t, _ in hits}),
                            "hours": len({t // 3600 for _, t, _ in hits}),
                            "minutes": len({t // 60 for _, t, _ in hits}),
                            "same_second": sum(dt == 0 for dt, _, _ in hits)})
    adjusted = {k: stats.holm(p) for k, p in probabilities.items()}
    summary = {k: {"raw_le_0.05": sum(x <= 0.05 for x in p), "holm_le_0.05": sum(x <= 0.05 for x in adjusted[k]),
                   "min_holm": min(adjusted[k])} for k, p in probabilities.items()}
    candidates = [i for i, p in enumerate(adjusted["independent_upper_bound"]) if p <= 0.05]
    selected = {w for i in candidates for w in (pairs[i]["a"], pairs[i]["b"])}
    family = stats.holm([r[k] for r in aligned_tests + trimmed_tests for k in ("p60", "p0")])
    for i, r in enumerate(aligned_tests + trimmed_tests):
        r.update(holm60=family[2*i], holm0=family[2*i+1])
    for i in candidates:
        diagnostics[i]["holm"] = {name: p[i] for name, p in adjusted.items()}
        diagnostics[i]["aligned"] = aligned_tests[i]
        diagnostics[i]["aligned_without_touched_outcomes"] = trimmed_tests[i]
    return {"pairs": len(pairs), "wallets": len(rows), "closest_buy_window_s": WINDOW, "tests": summary,
            "aligned": {"draws": DRAWS, "seed": SEED, "holm_family_size": len(family),
                        "pairs_with_movable_rounds": sum(r["movable"] > 0 for r in aligned_tests),
                        "within_60s_holm_le_0.05": sum(r["holm60"] <= 0.05 for r in aligned_tests),
                        "same_second_holm_le_0.05": sum(r["holm0"] <= 0.05 for r in aligned_tests),
                        "trimmed_within_60s_holm_le_0.05": sum(r["holm60"] <= 0.05 for r in trimmed_tests),
                        "trimmed_same_second_holm_le_0.05": sum(r["holm0"] <= 0.05 for r in trimmed_tests)},
            "wallets_in_bound_rejections": len(selected),
            "bound_rejections": sorted((diagnostics[i] for i in candidates), key=lambda r: r["hits"]),
            "all_models_below_0.05_after_holm": sum(all(v[i] <= 0.05 for v in adjusted.values())
                                                   for i in range(len(pairs))),
            "all_analytical_sensitivities_below_0.05_after_holm": sum(
                all(v[i] <= 0.05 for k, v in adjusted.items() if k != "archived_199") for i in range(len(pairs)))}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    cli = parser.parse_args()
    print(json.dumps(audit(cli.repo.resolve()), indent=2, sort_keys=True))

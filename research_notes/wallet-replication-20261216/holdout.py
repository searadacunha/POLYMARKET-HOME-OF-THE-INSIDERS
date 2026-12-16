"""Replication on pairs sharing no wallet with the capped 84 pairs. Read-only and offline."""
import argparse
import gzip
import json
import sys
from itertools import combinations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "wallet-timing-20261216"))
from sensitivity import (BINS, DRAWS, INPUTS, SEED, STUDY, aligned, archive, checked, circular_bound,
                         groups_for_pair, joint_tail)


def select(rows, seen):
    """Apply the same raw BUY selection before filtering shared transactions and cash."""
    if set(rows) & set(seen):
        raise ValueError("the two wallet sets overlap")
    buys = {a: {(r["condition_id"], r["outcome_index"]) for r in account
                if r.get("type") == "TRADE" and r.get("side") == "BUY"} for a, account in rows.items()}
    return [(a, b) for a, b in combinations(sorted(buys), 2) if buys[a] & buys[b]]


def summarize(p, holm):
    corrected = holm(p)
    return {"raw_le_0.05": sum(x <= 0.05 for x in p), "holm_le_0.05": sum(x <= 0.05 for x in corrected),
            "min_holm": min(corrected)}


def repeat(repo):
    sys.path.insert(0, str(repo))
    from phi_forensics import compare, stats
    from phi_forensics.ledger import units
    discovery, seen = archive(repo)
    rows = {}
    manifest = json.loads(checked(repo / STUDY / "inputs.json", INPUTS))
    for item in manifest["files"]:
        if item["used"]:
            continue
        account = json.loads(gzip.decompress(checked(repo / item["path"], item["sha256"])))
        data = account["activity"]
        if data["complete"] is not True or len(data["rows"]) != item["activity_rows"] or account["account"] in rows:
            raise ValueError("unexpected archive status")
        rows[account["account"]] = data["rows"]
    if len(rows) + len(seen) != len(manifest["files"]):
        raise ValueError("unexpected account count")
    pairs = select(rows, seen)
    wallets = {w for pair in pairs for w in pair}
    bought = {w: compare._trading(rows[w])["bought_in"] for w in wallets}
    main_markets = {r["condition_id"] for account in seen.values() for r in account
                    if r.get("type") == "TRADE" and r.get("side") == "BUY"}
    check_markets = {r["condition_id"] for w in wallets for r in rows[w]
                     if r.get("type") == "TRADE" and r.get("side") == "BUY"}
    tests = {"independent_upper_bound": [], **{f"common_phase_{period}s": [] for period in BINS}}
    permutations = {"standard": [], "trimmed": []}
    observations = []
    seed = SEED + len(discovery)
    for i, (a, b) in enumerate(pairs):
        groups, hits, labels, keep, _ = groups_for_pair(a, b, rows, bought, units)
        count = len(hits)
        tests["independent_upper_bound"].append(
            stats.poisson_binomial_tail(count, [circular_bound(x, y) for x, y in groups]))
        reverse = [(y, x) for x, y in groups]
        for period in BINS:
            tests[f"common_phase_{period}s"].append(
                max(joint_tail(groups, count, period), joint_tail(reverse, count, period)))
        full = aligned(groups, labels, seed + i)
        masked = full.copy() if all(keep) else aligned(
            [x for x, k in zip(groups, keep) if k], [x for x, k in zip(labels, keep) if k], seed + i)
        permutations["standard"].append(full)
        permutations["trimmed"].append(masked)
        observations.append({"shared_outcomes": len(groups), "hits": count,
                             "same_second": sum(dt == 0 for dt, _, _ in hits),
                             "trimmed_shared_outcomes": sum(keep)})
    family = [(version, endpoint, i, r[endpoint]) for version, results in permutations.items()
              for endpoint in ("p60", "p0") for i, r in enumerate(results)]
    adjusted = stats.holm([p for _, _, _, p in family])
    aligned_summaries = {}
    for version, results in permutations.items():
        aligned_summaries[version] = {"pairs_with_movable_rounds": sum(r["movable"] > 0 for r in results)}
        for ep in ("p60", "p0"):
            corrected = [a for (v, endpoint, _, _), a in zip(family, adjusted) if version == v and endpoint == ep]
            aligned_summaries[version][ep] = {"raw_le_0.05": sum(r[ep] <= 0.05 for r in results),
                                             "holm_le_0.05": sum(p <= 0.05 for p in corrected),
                                             "min_holm": min(corrected)}
    return {"pairs": len(pairs), "wallets": len(wallets), "candidate_wallets": len(rows),
            "wallet_overlap": len(wallets & set(seen)),
            "buy_markets": len(check_markets), "buy_markets_also_seen_in_main": len(main_markets & check_markets),
            "observations": {k: sum(r[k] for r in observations) for k in observations[0]},
            "tests": {k: summarize(p, stats.holm) for k, p in tests.items()},
            "aligned": {"draws": DRAWS, "seed": seed, "holm_family_size": len(family), **aligned_summaries}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    print(json.dumps(repeat(parser.parse_args().repo.resolve()), indent=2, sort_keys=True))

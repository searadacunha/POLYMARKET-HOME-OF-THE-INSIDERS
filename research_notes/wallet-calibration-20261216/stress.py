"""Synthetic co-timing stress tests. All accounts and schedules are simulated."""
import argparse
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "wallet-timing-20261216"))
from sensitivity import BINS, aligned, circular_bound, joint_tail

N = 200
ROUNDS = 20
DRAWS = 1999
SEED = 1447901
UTC_MIDNIGHT = 20000 * 86400
CASES = ("uniform", "last_minute", "common_public_event", "ten_copies")


def synthetic(case, rng):
    groups, labels = [], []
    for i in range(ROUNDS):
        start = UTC_MIDNIGHT + i * 300
        if case == "uniform":
            x, y = rng.randrange(300), rng.randrange(300)
        elif case == "last_minute":
            x, y = rng.randrange(240, 300), rng.randrange(240, 300)
        elif case == "common_public_event":
            public = rng.randrange(298)
            x, y = public + rng.randrange(3), public + rng.randrange(3)
        elif case == "ten_copies":
            x = rng.randrange(300)
            y = x if i % 2 == 0 else rng.randrange(300)
        else:
            raise ValueError("unknown scenario")
        groups.append(([start + x], [start + y]))
        labels.append((f"btc-updown-5m-{start}", "0"))
    return groups, labels


def run(repo):
    sys.path.insert(0, str(repo))
    from phi_forensics import stats
    summary = {}
    for number, case in enumerate(CASES):
        flags = {}
        for i in range(N):
            seed = SEED + number * N + i
            groups, labels = synthetic(case, random.Random(seed))
            perm = aligned(groups, labels, seed + len(CASES) * N, draws=DRAWS)
            obs = perm["obs60"]
            probabilities = {"independent_bound": stats.poisson_binomial_tail(
                obs, [circular_bound(x, y) for x, y in groups]), "aligned60": perm["p60"], "aligned0": perm["p0"]}
            reverse = [(y, x) for x, y in groups]
            for period in BINS:
                probabilities[f"common_phase_{period}s"] = max(joint_tail(groups, obs, period),
                                                              joint_tail(reverse, obs, period))
            for k, p in probabilities.items():
                flags[k] = flags.get(k, 0) + int(p <= 0.05)
        scenario = {"error_kind": "false_negative" if case == "ten_copies" else "false_positive"}
        for k, flagged in flags.items():
            errors = N - flagged if case == "ten_copies" else flagged
            scenario[k] = {"flags": flagged, "errors": errors, "rate": errors / N,
                           "wilson95": [round(x, 6) for x in stats.wilson(errors, N)]}
        summary[case] = scenario
    return {"pairs_per_case": N, "rounds_per_pair": ROUNDS, "draws": DRAWS, "seed": SEED,
            "threshold": 0.05, "multiplicity": "unadjusted_per_pair", "scenarios": summary}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    print(json.dumps(run(parser.parse_args().repo.resolve()), indent=2, sort_keys=True))

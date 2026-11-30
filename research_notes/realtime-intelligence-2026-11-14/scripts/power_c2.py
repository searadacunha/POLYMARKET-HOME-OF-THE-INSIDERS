"""Power of the prospective test of C2 (DORMANT_REACTIVATION) over 104 weeks. Offline, standard library, Python 3.12.

    python3 -I scripts/power_c2.py            prints the tables, writes data/power_c2.json
    python3 -I scripts/power_c2.py --check    self-tests, reproduces the published numbers, compares with data/power_c2.json

Reads only published tables of this note:
    data/study_export/alerts.jsonl      the 154 alert events of C2 on VALIDATION x INFO (price, hours to the scheduled end)
    data/audit_after_results.json       the published rate, null variance and power, to be reproduced
    study/derived/universe_counts.json  events of VALIDATION x INFO (size of the synthetic tables of the positive controls)
No outcome is tested: `win` is read once, to reproduce the published estimate of the excess (0.046477) that the published
power of 0.81 was computed at. Everything else uses counts, prices and rates.

Three numbers per scenario and true advantage d (in probability, added to the price of every alert):
  normal   1 - Phi(z95 - d / sqrt(v0 / N)): the published method (audit_after_results.py), v0 = mean p(1 - p);
  exact    the exact one-sided test T1 of the frozen plan (sum of independent Bernoulli(p_i), reject when the tail is
           under 0.05), on N alert prices that repeat the 154 published ones: P(reject | win_i ~ Bernoulli(p_i + d));
  bound    P(T1 rejects AND the observed excess is 5 points or more): an UPPER bound of the chance of the frozen verdict
           SUPPORTED, which also needs T2 under 0.05 (T2 needs the control entries and is not computed here).
"""
import json, math, os, statistics, sys

HERE = os.path.dirname(os.path.abspath(__file__))
NOTE = os.path.dirname(HERE)
N = statistics.NormalDist()
ALPHA = 0.05
WEEKS = 104
VALIDATION_WEEKS = 214 / 7                 # scheduled ends from 1 April to 31 October 2026, as audit_after_results.py
MIN_EXCESS = 0.05                          # frozen verdict rule: an excess of 5 points or more
DESIGN_EFFECTS = (1.175763, 1.598066)      # checked against audit_after_results.json: day of real close, day of scheduled end
CLS = "C2_DORMANT_REACTIVATION"


def pmf(ps):
    """Distribution of a sum of independent Bernoulli(ps), exact (same recurrence as stats.pb_sf of the frozen study)."""
    dist = [1.0] + [0.0] * len(ps)
    for i, p in enumerate(ps):
        q = 1.0 - p
        for j in range(i + 1, 0, -1):
            dist[j] = dist[j] * q + dist[j - 1] * p
        dist[0] *= q
    return dist


def tail(dist, k):
    return 1.0 if k <= 0 else min(1.0, sum(dist[k:]))


def critical(ps, alpha=ALPHA):
    """Smallest number of wins whose exact one-sided p is under alpha (verdict: p < alpha), and the size reached."""
    dist = pmf(ps); t = 0.0
    for k in range(len(ps), -1, -1):
        if t + dist[k] >= alpha:
            return k + 1, t
        t += dist[k]
    return 0, 1.0


def spread(prices, n):
    """n prices that repeat the published ones: each floor(n / m) times, the rest evenly over the sorted list."""
    s = sorted(prices); m = len(s); q, r = divmod(n, m)
    return s * q + [s[int((j + 0.5) * m / r)] for j in range(r)]


def exact(prices, n, d, n_diluted=0):
    """(power of T1, bound of SUPPORTED, size of T1) for n alerts with advantage d and n_diluted more with none."""
    ps = spread(prices, n) + (spread(prices, n_diluted) if n_diluted else [])
    alt = [min(1.0, p + d) for p in ps[:n]] + ps[n:]
    k, size = critical(ps)
    k5 = math.ceil(sum(ps) + MIN_EXCESS * len(ps) - 1e-9)
    dist = pmf(alt)
    return tail(dist, k), tail(dist, max(k, k5)), size


def normal_power(d, v0, n, alpha=ALPHA):
    return 1 - N.cdf(N.inv_cdf(1 - alpha) - d / math.sqrt(v0 / n))


def compute(notes):
    al = [json.loads(l) for l in open(os.path.join(notes, "data", "study_export", "alerts.jsonl")) if l.strip()]
    xs = [a for a in al if a["population"] == "validation_info" and a["class"] == CLS]
    pp = [a for a in al if a["population"] == "validation_public_process" and a["class"] == CLS]
    prices = [a["price"] for a in xs]
    v0 = sum(p * (1 - p) for p in prices) / len(prices)
    past = sum(a["win"] - a["price"] for a in xs) / len(xs)          # published estimate, reproduced, never tested here
    rate = len(xs) / VALIDATION_WEEKS
    lost = sum(min(a["hours_to_end"] / 168, WEEKS) / WEEKS for a in xs) / len(xs)
    lost52 = sum(min(a["hours_to_end"] / 168, 52) / 52 for a in xs) / len(xs)
    z80 = N.inv_cdf(0.8)
    uni = json.load(open(os.path.join(notes, "study", "derived", "universe_counts.json")))
    out = {"inputs": {"alert_events_validation_info": len(xs), "validation_weeks": round(VALIDATION_WEEKS, 6),
                      "alert_events_per_week": round(rate, 6), "null_variance": round(v0, 6), "past_estimate": round(past, 6),
                      "share_of_alerts_before_the_freeze_104_weeks": round(lost, 6), "weeks": WEEKS, "alpha_one_sided": ALPHA,
                      "min_excess_of_the_verdict": MIN_EXCESS},
           "published_reproduced": {
               "power_for_own_estimate_after_104_weeks_at_0.05": round(normal_power(past, v0, rate * 104), 6),
               "power_for_own_estimate_after_52_weeks_at_0.05": round(normal_power(past, v0, rate * 52), 6),
               "mde_80_at_0.05_after_52_weeks": round((N.inv_cdf(0.95) + z80) * math.sqrt(v0 / (rate * 52)), 6),
               "share_of_alerts_before_the_freeze_52_weeks": round(lost52, 6)},
           "scenarios": [], "dependence": [], "negative_control": {}, "positive_control_sizes": {}}
    central = rate * WEEKS * (1 - lost)
    deltas = (("3", 0.03), ("4.6 (past estimate)", past), ("5", 0.05), ("6.5", 0.065), ("8", 0.08))
    scen = (("published assumption: VALIDATION rate, no alert lost before the freeze", rate * WEEKS, 0, None),
            ("central: VALIDATION rate minus the share made before the freeze", central, 0, None),
            ("rate 25 % lower", 0.75 * central, 0, None),
            ("rate 25 % higher", 1.25 * central, 0, None),
            ("bound, dilution: central, plus as many alert events again with no advantage", central, 1.0, None),
            ("bound, dilution: central, plus a third as many again with no advantage", central, 1 / 3, None),
            ("bound, price mix: central, every price at 0.50 (largest variance)", central, 0, 0.5))
    for name, n_real, extra, flat in scen:
        n = round(n_real); pr = [flat] * len(prices) if flat else prices
        v = flat * (1 - flat) if flat else v0
        n_dil = round(n * extra)
        row = {"scenario": name, "alert_events": n + n_dil, "of_which_with_the_advantage": n,
               "mde_80_T1_normal": round((N.inv_cdf(1 - ALPHA) + z80) * math.sqrt(v / n_real), 6) if not extra else None, "by_advantage": {}}
        for label, d in deltas:
            pw, sup, size = exact(pr, n, d, n_dil)
            # normal approximation with dilution: mean advantage d * n / (n + n_dil) over n + n_dil events
            nz = normal_power(d * n / (n + n_dil), v, n + n_dil) if extra else normal_power(d, v, n_real)
            row["by_advantage"][label] = {"advantage": round(d, 6), "T1_power_normal": round(nz, 4), "T1_power_exact": round(pw, 4),
                                          "supported_upper_bound": round(sup, 4)}
            row["T1_size_exact"] = round(size, 4)
        row["supported_upper_bound_with_nothing_planted"] = round(exact(pr, n, 0.0, n_dil)[1], 5)   # the range the positive controls must stay in
        out["scenarios"].append(row)
    for deff in DESIGN_EFFECTS:
        n_eff = central / deff
        out["dependence"].append({"design_effect": deff, "effective_alert_events": round(n_eff, 1),
                                  "real_size_of_unadjusted_T1_normal": round(1 - N.cdf(N.inv_cdf(1 - ALPHA) / math.sqrt(deff)), 4),
                                  "power_of_an_adjusted_test_normal": {label: round(normal_power(d, v0, n_eff), 4) for label, d in deltas}})
    vpp = sum(a["price"] * (1 - a["price"]) for a in pp) / len(pp)
    npp = len(pp) / VALIDATION_WEEKS * WEEKS
    out["negative_control"] = {"alert_events_validation_public_process": len(pp), "expected_alert_events_104_weeks_no_loss": round(npp, 1),
                               "null_variance": round(vpp, 6), "mde_80_T1_normal_at_0.05": round((N.inv_cdf(0.95) + z80) * math.sqrt(vpp / npp), 6)}
    ev = uni["events_VALIDATION_INFO"]
    out["positive_control_sizes"] = {"events_validation_info": ev, "info_events_expected_104_weeks_at_the_frozen_floors": round(ev / VALIDATION_WEEKS * WEEKS),
                                     "c2_alert_events_central": round(central), "c2_alert_events_low": round(0.75 * central),
                                     "c2_alert_events_high": round(1.25 * central)}
    return out


def show(o):
    i = o["inputs"]
    print(f"C2 on VALIDATION x INFO: {i['alert_events_validation_info']} alert events in {i['validation_weeks']:.2f} weeks of scheduled ends "
          f"= {i['alert_events_per_week']:.3f} a week; null variance {i['null_variance']:.5f}; past estimate {100 * i['past_estimate']:+.2f} points; "
          f"share of alerts made before a freeze at the start of 104 weeks {100 * i['share_of_alerts_before_the_freeze_104_weeks']:.2f} %")
    p = o["published_reproduced"]
    print(f"Published numbers reproduced: power at the past estimate, 104 weeks {p['power_for_own_estimate_after_104_weeks_at_0.05']:.4f}, "
          f"52 weeks {p['power_for_own_estimate_after_52_weeks_at_0.05']:.4f}; detectable after 52 weeks {100 * p['mde_80_at_0.05_after_52_weeks']:.2f} points")
    labels = list(o["scenarios"][0]["by_advantage"])
    for key, title in (("T1_power_exact", "Power of T1, exact test, one-sided 0.05"), ("T1_power_normal", "Power of T1, normal approximation (published method)"),
                       ("supported_upper_bound", "UPPER bound of the chance of SUPPORTED (T1 under 0.05 and observed excess of 5 points or more; T2 not counted)")):
        print(f"\n{title}\n| Scenario | Alert events | " + " | ".join(f"+{l}" for l in labels) + " |\n|---|---:|" + "---:|" * len(labels))
        for r in o["scenarios"]:
            print(f"| {r['scenario']} | {r['alert_events']} | " + " | ".join(f"{r['by_advantage'][l][key]:.2f}" for l in labels) + " |")
    print("\nDetectable at 80 % power by T1 (normal), and exact size of T1:")
    for r in o["scenarios"]:
        if r["mde_80_T1_normal"] is not None:
            print(f"  {r['scenario']}: {100 * r['mde_80_T1_normal']:.1f} points, size {r['T1_size_exact']:.4f}")
    print("\nDependence between events (design effects of STATISTICAL_AUDIT.md, central scenario, normal approximation):")
    for d in o["dependence"]:
        print(f"  design effect {d['design_effect']:.2f}: real size of the unadjusted T1 {d['real_size_of_unadjusted_T1_normal']:.3f} instead of 0.05; "
              f"effective events {d['effective_alert_events']:.0f}; power of an adjusted test " +
              ", ".join(f"+{l}: {v:.2f}" for l, v in d["power_of_an_adjusted_test_normal"].items()))
    n = o["negative_control"]
    print(f"\nNegative control (PUBLIC_PROCESS): {n['alert_events_validation_public_process']} alert events in VALIDATION, about "
          f"{n['expected_alert_events_104_weeks_no_loss']:.0f} over 104 weeks; its T1 detects {100 * n['mde_80_T1_normal_at_0.05']:.1f} points at 80 % power")
    s = o["positive_control_sizes"]
    print(f"Sizes for the positive controls: {s['info_events_expected_104_weeks_at_the_frozen_floors']} INFO events over 104 weeks at the frozen floors "
          f"({s['events_validation_info']} in VALIDATION); C2 alert events {s['c2_alert_events_low']}, {s['c2_alert_events_central']}, {s['c2_alert_events_high']}")


def same(a, b, tol=2e-6):
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k], tol) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(same(x, y, tol) for x, y in zip(a, b))
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        return abs(a - b) <= tol
    return a == b


def check(notes, o):
    assert abs(tail(pmf([0.5] * 4), 2) - 11 / 16) < 1e-12 and abs(tail(pmf([0.2, 0.7]), 2) - 0.14) < 1e-12
    k, size = critical([0.5] * 10)                       # P(W >= 9) = 11/1024 < 0.05 <= P(W >= 8) = 56/1024
    assert k == 9 and abs(size - 11 / 1024) < 1e-12, (k, size)
    assert len(spread([0.1, 0.2, 0.3], 8)) == 8 and sorted(spread([0.1, 0.2, 0.3], 6)) == [0.1, 0.1, 0.2, 0.2, 0.3, 0.3]
    pw0, sup0, s0 = exact([0.3, 0.6], 200, 0.0)          # no advantage: the power is the size, under 0.05
    assert abs(pw0 - s0) < 1e-12 and s0 < ALPHA and sup0 <= pw0
    assert exact([0.3, 0.6], 200, 0.10)[0] > 0.8 > exact([0.3, 0.6], 200, 0.10, 200)[0]      # dilution lowers the power
    pub = json.load(open(os.path.join(notes, "data", "audit_after_results.json")))["classes"][CLS]
    pr, i, r = pub["prospective"], o["inputs"], o["published_reproduced"]
    pairs = ((i["alert_events_per_week"], pr["alert_events_per_week_of_scheduled_ends"]), (i["null_variance"], pub["power"]["null_variance"]),
             (i["past_estimate"], pub["excess"]), (i["share_of_alerts_before_the_freeze_104_weeks"], pr["share_of_alerts_before_the_freeze_104_weeks"]),
             (r["share_of_alerts_before_the_freeze_52_weeks"], pr["share_of_alerts_before_the_freeze_52_weeks"]),
             (r["power_for_own_estimate_after_104_weeks_at_0.05"], pr["power_for_own_estimate_after_104_weeks_at_0.05"]),
             (r["power_for_own_estimate_after_52_weeks_at_0.05"], pr["power_for_own_estimate_after_52_weeks_at_0.05"]),
             (r["mde_80_at_0.05_after_52_weeks"], pr["mde_80_at_0.05_after_52_weeks"]),
             (DESIGN_EFFECTS[0], pub["dependence"]["design_effect_real_close_day"]), (DESIGN_EFFECTS[1], pub["dependence"]["design_effect_scheduled_end_day"]))
    bad = [(a, b) for a, b in pairs if abs(a - b) > 2e-6]
    assert not bad, ("published numbers not reproduced", bad)
    print(f"check: self-tests ok; {len(pairs)} published numbers reproduced (power at 104 weeks {r['power_for_own_estimate_after_104_weeks_at_0.05']:.6f})")
    path = os.path.join(NOTE, "data", "power_c2.json")
    if not os.path.exists(path):
        print("check: power_c2.json not written yet"); return 1
    if not same(o, json.load(open(path))):
        print("check: power_c2.json differs from the recomputation"); return 1
    print("check: power_c2.json identical to the recomputation"); return 0


def main(argv):
    notes = NOTE
    o = compute(notes)
    if "--check" in argv:
        return check(notes, o)
    show(o)
    with open(os.path.join(NOTE, "data", "power_c2.json"), "w") as f:
        json.dump(o, f, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

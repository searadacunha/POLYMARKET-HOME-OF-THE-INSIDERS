"""Dependence between events: what the published design effects (1.18 and 1.60, VALIDATION x INFO) imply for a two-year window.
Offline, standard library. Reads prices, times and hours to the scheduled end of the published C2 alerts ONLY (`win` is never
read); every outcome below is SIMULATED. Nothing here is a test on a real outcome.

Idea: a design effect is 1 + rho * (sum of squared cluster sizes / n - 1). It depends on the cluster sizes, which depend on
the window. VALIDATION (scheduled ends April to October 2026) holds no year-end; DISCOVERY (January 2025 to March 2026) does.
The union of the two published sets (466 C2 alert events over 22 months) is used as a template of a two-year window.
Two dependence models, each calibrated so that it reproduces the published design effect of 1.598 on the VALIDATION
clusters, are then applied to the template: (a) shared uniform inside a day with probability a for each alert,
(b) one-factor Gaussian copula inside a day. Reported: real size of the exact T1, of T1 with the 5-point bar, of D1."""
import collections, datetime as dt, json, math, os, random, statistics

NOTE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))          # written by an independent auditor on 15 November 2026
ND = statistics.NormalDist()
CLS = "C2_DORMANT_REACTIVATION"
Z95 = ND.inv_cdf(0.95)
DEFF_END, DEFF_CLOSE = 1.598066, 1.175763          # published, data/audit_after_results.json


def alerts(pop):
    out = []
    for l in open(os.path.join(NOTE, "data", "study_export", "alerts.jsonl")):
        if l.strip():
            a = json.loads(l)
            if a["class"] == CLS and a["population"] == pop:        # `win` deliberately not copied
                out.append({"p": a["price"], "day": math.floor((a["t"] + a["hours_to_end"] * 3600) / 86400), "h": a["hours_to_end"],
                            "cday": math.floor((a["t"] + a["hours_before_real_close"] * 3600) / 86400)})
    return out


def pmf(ps):
    d = [1.0] + [0.0] * len(ps)
    for i, p in enumerate(ps):
        q = 1 - p
        for j in range(i + 1, 0, -1):
            d[j] = d[j] * q + d[j - 1] * p
        d[0] *= q
    return d


def crit(ps, alpha=0.05):
    d = pmf(ps); t = 0.0
    for k in range(len(ps), -1, -1):
        if t + d[k] >= alpha:
            return k + 1, t
        t += d[k]
    return 0, 1.0


def groups(rows, key="day"):
    g = collections.defaultdict(list)
    for i, a in enumerate(rows):
        g[a[key]].append(i)
    return list(g.values())


def ssq(rows, key="day"):
    return sum(len(g) ** 2 for g in groups(rows, key)) / len(rows)


def s_comonotone(rows):
    """Sum over ordered pairs of one day of min(p, p') - p p' (covariance of two indicators driven by one uniform)."""
    s = 0.0
    for g in groups(rows):
        for i in g:
            for j in g:
                if i != j:
                    s += min(rows[i]["p"], rows[j]["p"]) - rows[i]["p"] * rows[j]["p"]
    return s


def sim(rows, model, par, runs, seed, d_true=0.0):
    """Returns rates: T1 rejects (exact critical value), T1 and 5 points, D1 rejects, D1 and T1 and 5 points; and the model design effect."""
    rng = random.Random(seed); n = len(rows); ps = [a["p"] for a in rows]
    k, _ = crit(ps); k5 = math.ceil(sum(ps) + 0.05 * n - 1e-9); gs = groups(rows)
    q = [min(1.0, p + d_true) for p in ps]; thr = [ND.inv_cdf(x) for x in q]
    mu = sum(q); vq = sum(x * (1 - x) for x in q)
    r1 = r5 = rd = rall = 0; sw = sw2 = 0.0
    a = par; sr, s1 = (math.sqrt(par), math.sqrt(1 - par)) if model == "gauss" else (0, 0)
    for _ in range(runs):
        w = 0; num = 0.0; dv = [0.0] * n
        for g in gs:
            if model == "mix":
                u = rng.random()
                for i in g:
                    win = (u if rng.random() < a else rng.random()) < q[i]
                    w += win; dv[i] = win - ps[i]
            else:
                z = rng.gauss(0.0, 1.0)
                for i in g:
                    win = (sr * z + s1 * rng.gauss(0.0, 1.0)) < thr[i]
                    w += win; dv[i] = win - ps[i]
        m = (w - sum(ps)) / n
        s2 = 0.0
        for g in gs:
            t = 0.0
            for i in g:
                t += dv[i] - m
            s2 += t * t
        d1 = s2 > 0 and m / (math.sqrt(s2) / n) >= Z95
        t1 = w >= k; t5 = w >= max(k, k5)
        r1 += t1; r5 += t5; rd += d1; rall += (t5 and d1); sw += w; sw2 += w * w
    var = sw2 / runs - (sw / runs) ** 2
    return {"runs": runs, "model_design_effect": var / vq, "T1_rejects": r1 / runs, "T1_and_5pts": r5 / runs, "D1_rejects": rd / runs,
            "T1_and_5pts_and_D1": rall / runs, "k_crit": k, "k_5pts": k5, "n": n}


def main():
    out = {}
    val, dis = alerts("validation_info"), alerts("discovery_info")
    uni = val + dis
    day = lambda d: dt.datetime.fromtimestamp(d * 86400, dt.timezone.utc).strftime("%Y-%m-%d")

    def struct(rows, key="day"):
        c = collections.Counter(a[key] for a in rows)
        return {"alerts": len(rows), "days": len(c), "sum_sq_over_n": ssq(rows, key), "largest_days": [[day(d), m] for d, m in c.most_common(6)],
                "share_of_alerts_on_the_largest_day": c.most_common(1)[0][1] / len(rows),
                "alerts_on_31dec_or_1jan": sum(m for d, m in c.items() if day(d)[5:] in ("12-31", "01-01")),
                "alerts_on_30jun_or_1jul": sum(m for d, m in c.items() if day(d)[5:] in ("06-30", "07-01"))}
    out["structure"] = {"validation_info": struct(val), "discovery_info": struct(dis), "union_22_months": struct(uni),
                        "validation_info_by_real_close_day": struct(val, "cday")}
    for k, v in out["structure"].items():
        print(k, json.dumps(v))
    rho_end = (DEFF_END - 1) / (ssq(val) - 1); rho_close = (DEFF_CLOSE - 1) / (ssq(val, "cday") - 1)
    out["implied"] = {"rho_same_scheduled_end_day_from_1.598": rho_end, "rho_same_real_close_day_from_1.176": rho_close,
                      "design_effect_on_union_clusters_with_rho_end": 1 + rho_end * (ssq(uni) - 1),
                      "design_effect_on_union_clusters_with_half_rho_end": 1 + 0.5 * rho_end * (ssq(uni) - 1),
                      "design_effect_on_union_clusters_with_quarter_rho_end": 1 + 0.25 * rho_end * (ssq(uni) - 1),
                      "design_effect_on_discovery_clusters_with_rho_end": 1 + rho_end * (ssq(dis) - 1)}
    print("implied", json.dumps(out["implied"]))
    # the 31 December 2025 cluster: how late were its alerts made (how much of a year-end cluster a freeze 5 weeks before it keeps)
    big = collections.Counter(a["day"] for a in dis).most_common(1)[0][0]
    hs = sorted(a["h"] for a in dis if a["day"] == big)
    out["year_end_cluster"] = {"day": day(big), "alerts": len(hs), "made_in_the_last_5_weeks": sum(h <= 5 * 168 for h in hs),
                               "lead_hours_p25_p50_p75": [hs[len(hs) // 4], hs[len(hs) // 2], hs[3 * len(hs) // 4]]}
    print("year end cluster", json.dumps(out["year_end_cluster"]))

    # calibration of the two models on the VALIDATION clusters, so that each reproduces the published 1.598
    vpq = sum(a["p"] * (1 - a["p"]) for a in val)
    a2 = (DEFF_END - 1) * vpq / s_comonotone(val)
    out["mix_model"] = {"a_squared_needed_on_validation": a2, "reachable": a2 <= 1.0}
    print("mix model", json.dumps(out["mix_model"]))
    a = math.sqrt(min(1.0, a2))
    lo, hi = 0.0, 0.95                                         # Gaussian copula: bisection on the latent correlation
    for _ in range(9):
        mid = (lo + hi) / 2
        de = sim(val, "gauss", mid, 6000, 11)["model_design_effect"]
        lo, hi = (mid, hi) if de < DEFF_END else (lo, mid)
    r = (lo + hi) / 2
    out["gauss_model"] = {"latent_correlation_calibrated_on_validation": r}
    print("gauss model", json.dumps(out["gauss_model"]))
    res = {}
    R = 30000
    for name, rows, model, par in (("validation_clusters_independent", val, "mix", 0.0),
                                   ("validation_clusters_mix_calibrated", val, "mix", a), ("validation_clusters_gauss_calibrated", val, "gauss", r),
                                   ("union_clusters_independent", uni, "mix", 0.0),
                                   ("union_clusters_mix_same_dependence", uni, "mix", a), ("union_clusters_gauss_same_dependence", uni, "gauss", r),
                                   ("union_clusters_mix_half_dependence", uni, "mix", a * math.sqrt(0.5)), ("union_clusters_gauss_half_dependence", uni, "gauss", r / 2)):
        res[name] = sim(rows, model, par, R, 21)
        print(name, json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in res[name].items()}))
    # power side: the same template with the past estimate and with 5 points planted, dependence as calibrated (Gaussian)
    for name, d in (("union_gauss_same_dependence_true_4.65", 0.046477), ("union_gauss_same_dependence_true_5", 0.05), ("union_independent_true_4.65", 0.046477)):
        res[name] = sim(uni, "gauss", r if "same" in name else 0.0, 20000, 31, d_true=d)
        print(name, json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in res[name].items()}))
    out["simulations"] = res
    json.dump(out, open(os.path.join(NOTE, "data", "c2_dependence_stress.json"), "w"), indent=1)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Explains the 11 quantities (of 729) on which scripts/independent_recompute.py differs from the published numbers.

    python3 -I scripts/reconcile_recompute_gaps.py STUDY            writes data/recompute_gaps.json
    python3 -I scripts/reconcile_recompute_gaps.py STUDY --check    recomputes that file from STUDY, exit 1 on any difference
    ... --private DIR   also writes the rows behind the counts (they name wallets) into DIR, outside the repository

STUDY is the frozen study folder (it holds the analytic table, which is not published). It is only read: the frozen
modules tests_lib and stats are imported, no frozen script is run, no bytecode is written.
Descriptive, written after the results: no test and no p-value is computed here, only counts, sums and the means
already published as robustness variants, under the reading of the frozen code and under the other readings of the plan.

Public file: counts, reasons and means only (no wallet, no transaction hash, no condition id, no event id).
"""
import sys
sys.dont_write_bytecode = True
import argparse, hashlib, json, os

P90, G5 = "price_above_0.90", "after_scheduled_end_day"
POPS = {"validation_info": ("VALIDATION", "INFO", "primary"), "validation_public_process": ("VALIDATION", "PUBLIC_PROCESS", "negative_control"),
        "discovery_info": ("DISCOVERY", "INFO", "discovery")}
FOUR = ("C1_FRESH_FUNDED_BET", "C2_DORMANT_REACTIVATION", "C3_OUT_OF_CHARACTER", "R1_S_FRESH_REPLICATION")
# the 11 mismatches of REF/research_notes/realtime-intelligence-2026-11-14/data/independent_recompute.json, key "mismatches"
# (published, recomputed there); the robustness values are RESULTS.md lines 132 (points, one decimal)
ELEVEN_A = [("registry:T1_C7_HEAVY_NEWCOMER_validation_info", 519, 524), ("registry:T2_C7_HEAVY_NEWCOMER_validation_info", 519, 524),
            ("RESULTS.md:primary", 519, 524)]
ELEVEN_B = {"C1_FRESH_FUNDED_BET": ((105, -9.3), (43, -15.906893023255812)), "C2_DORMANT_REACTIVATION": ((58, -1.1), (34, 7.466385294117647)),
            "C3_OUT_OF_CHARACTER": ((104, -0.7), (38, 6.180544736842107)), "R1_S_FRESH_REPLICATION": ((96, -5.3), (41, -20.33729756097561))}
R = lambda x: None if x is None else round(x, 10)
mean = lambda xs: sum(xs) / len(xs) if xs else None
ex = lambda a: a["win"] - a["price"]


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def compute(study):
    sys.path.insert(0, os.path.join(study, "code"))
    import stats, tests_lib as T                      # frozen modules, imported read-only
    D = lambda *p: os.path.join(study, "derived", *p)
    rows = [json.loads(l) for l in open(D("analytic_table.jsonl"))]
    T.fit_m3(rows)                                    # in memory only, as ana_50 / ana_95 / ana_98 do before reading M3
    frozen = json.load(open(D("results_tests.json")))
    checks = []                                       # every place where this script must reproduce a frozen output
    def chk(name, mine, theirs):
        checks.append({"check": name, "ok": mine == theirs, "mine": mine, "frozen": theirs})
    in_base = lambda r: bool(not r["tier1"] or r["evaluated"])          # ana_95_export.py:38 and :49
    pub = {"inputs_sha256": {f: sha(D(*f.split("/"))) for f in ("analytic_table.jsonl", "results_tests.json", "export/alerts.jsonl", "export/class_cells.jsonl")},
           "family_A": {"per_population_and_class": {}, "validation_info_class_cells": {}}, "family_B": {}}
    priv = {"c7_refused_validation_info": [], "family_B_alerts_absent_from_alerts_jsonl": {}}
    parts = {pop: [r for r in rows if r["set"] == s and r["grp"] == g] for pop, (s, g, _) in POPS.items()}

    # ---- A. alerts and refused alerts of every class in every population, against the frozen output
    for pop, (_, _, key) in POPS.items():
        out = pub["family_A"]["per_population_and_class"][pop] = {}
        for cls in T.TESTED + T.BASELINES:
            if cls not in frozen[key]:
                continue
            alerts, controls, refused = T.split(parts[pop], cls)
            n_ev = len(stats.first_per_event(alerts)); f = frozen[key][cls]
            chk(f"{pop}/{cls}/entries_alerted", len(alerts), f["entries_alerted"]); chk(f"{pop}/{cls}/alert_events", n_ev, f["alert_events"])
            chk(f"{pop}/{cls}/refused", refused, f["refused"]); chk(f"{pop}/{cls}/controls", len(controls), f["controls"])
            out[cls] = {"alerted_entries": len(alerts), "alert_events": n_ev,
                        "refused_alerts": {k: v for k, v in sorted(refused.items()) if k != "membership_unknown"},
                        "membership_unknown": refused.get("membership_unknown", 0)}

    # ---- A. what the exported class cells hold (validation_info only: ana_95_export.py:34), class by class
    vi = parts["validation_info"]
    exported = {}
    for l in open(D("export", "class_cells.jsonl")):
        c = json.loads(l); exported[c["class"]] = exported.get(c["class"], 0) + c["n"]
    for cls in T.TESTED + T.BASELINES:
        n = {"alerts_in_base": 0, "alerts_outside_base": 0, "refused_in_base": {}, "refused_outside_base": 0}
        for r in vi:
            if cls in r.get("unknown", ()):
                continue
            a, why = T.alert_of(r, cls)
            if a is not None:
                n["alerts_in_base" if in_base(r) else "alerts_outside_base"] += 1
            elif why is not None:
                if in_base(r):
                    n["refused_in_base"][why] = n["refused_in_base"].get(why, 0) + 1
                else:
                    n["refused_outside_base"] += 1
        cells = n["alerts_in_base"] + sum(n["refused_in_base"].values())
        chk(f"class_cells/{cls}/entries", cells, exported.get(cls, 0))
        published = frozen["primary"][cls]["entries_alerted"]
        n.update({"class_cells_entries_exported": exported.get(cls, 0), "alerted_entries_published": published,
                  "class_cells_minus_alerted": exported.get(cls, 0) - published})
        pub["family_A"]["validation_info_class_cells"][cls] = n

    # ---- A. the refused alerts of C7 on validation_info, one by one
    cls = "C7_HEAVY_NEWCOMER"
    alerts, _, _ = T.split(vi, cls)
    first = {a["event"]: a for a in stats.first_per_event(alerts)}
    c7 = {"n": 0, "first_rule_met_in_alert_of": {}, "rules_broken": {"price_only": 0, "date_only": 0, "both": 0},
          "entry_itself_eligible": 0, "c1_entry": 0, "in_base_cells": 0, "scheduled_end_at_00_utc": 0,
          "event_has_a_counted_c7_alert": 0, "refused_moment_before_the_counted_first_alert_of_its_event": 0,
          "entry_price_at_or_below_0.90_but_price_when_heavy_above": 0, "entry_before_limit_but_heavy_moment_at_or_after_limit": 0,
          "table_rows_with_a_heavy_moment": sum(1 for r in vi if r.get("c7_t") is not None),
          "table_rows_with_a_heavy_moment_and_c7_unknown": sum(1 for r in vi if r.get("c7_t") is not None and cls in r.get("unknown", ()))}
    for r in vi:
        if cls in r.get("unknown", ()):
            continue
        a, why = T.alert_of(r, cls)
        if a is not None or why is None:
            continue
        limit = r["end_ts"] + T.grace(r["end_ts"])
        price_bad, date_bad = r["c7_p"] > T.PRICE_MAX, r["c7_t"] >= limit
        entry_ok = r["price"] <= T.PRICE_MAX and r["t"] < limit
        c7["n"] += 1; c7["first_rule_met_in_alert_of"][why] = c7["first_rule_met_in_alert_of"].get(why, 0) + 1
        c7["rules_broken"]["both" if price_bad and date_bad else "price_only" if price_bad else "date_only"] += 1
        c7["entry_itself_eligible"] += entry_ok; c7["c1_entry"] += bool(r["c1"]); c7["in_base_cells"] += in_base(r)
        c7["scheduled_end_at_00_utc"] += r["end_ts"] % 86400 == 0
        c7["entry_price_at_or_below_0.90_but_price_when_heavy_above"] += r["price"] <= T.PRICE_MAX and price_bad
        c7["entry_before_limit_but_heavy_moment_at_or_after_limit"] += r["t"] < limit and date_bad
        f = first.get(r["event_id"])
        c7["event_has_a_counted_c7_alert"] += f is not None
        c7["refused_moment_before_the_counted_first_alert_of_its_event"] += f is not None and r["c7_t"] < f["t"]
        priv["c7_refused_validation_info"].append({
            "row_id": r["id"], "wallet": r["address"], "event_id": r["event_id"], "condition_id": r["condition_id"], "outcome_index": r["oi"],
            "entry_t": r["t"], "entry_price": r["price"], "entry_usd": r["cash"], "heavy_t": r["c7_t"], "heavy_price": r["c7_p"],
            "end_ts": r["end_ts"], "grace_s": T.grace(r["end_ts"]), "limit_ts": limit, "heavy_t_minus_limit_s": r["c7_t"] - limit,
            "heavy_t_minus_entry_s": r["c7_t"] - r["t"], "reason_given_by_alert_of": why, "price_above_0.90": price_bad, "at_or_after_limit": date_bad,
            "entry_itself_eligible": entry_ok, "tier1": r["tier1"], "evaluated": r["evaluated"], "win": r["win"],
            "stratum_of_the_entry": list(stats.stratum(r["price"], (r["end_ts"] - r["t"]) / 3600.0)),
            "event_counted_first_alert_t": f and f["t"]})
    pub["family_A"]["c7_refused_validation_info"] = c7

    # ---- B. the robustness variants that filter alerts: rule of the frozen code against the other reading of the plan
    exported_alerts = set()
    for l in open(D("export", "alerts.jsonl")):
        a = json.loads(l)
        if a["population"] == "validation_info":
            exported_alerts.add((a["class"], a["event"], a["t"]))
    for cls in T.TESTED:
        alerts, _, _ = T.split(vi, cls)
        one = stats.first_per_event(alerts)
        if not one:
            continue
        fr = frozen["robustness"][cls]
        out = pub["family_B"][cls] = {"alerted_entries": len(alerts), "alert_events": len(one)}
        for name, floor in (("cash_2000", 2000), ("cash_5000", 5000)):
            code = stats.first_per_event([a for a in alerts if a["cash"] >= floor])          # tests_lib.py:164-166
            other = [a for a in one if a["cash"] >= floor]                                    # the unit of the tests, then the filter
            cents = lambda a: round(a["cash"], 2) >= floor                                    # the amount as ana_95_export.py:33 exports it
            other_c, code_c = [a for a in one if cents(a)], stats.first_per_event([a for a in alerts if cents(a)])
            chk(f"robustness/{cls}/{name}", {"n": len(code), "excess": mean([ex(a) for a in code])}, fr[name])
            absent = [a for a in code if (cls, a["event"], a["t"]) not in exported_alerts]
            ne = lambda xs: {"n": len(xs), "excess": R(mean([ex(a) for a in xs]))}
            out[name] = {"alerted_entries_at_or_above_floor_raw_amount": sum(1 for a in alerts if a["cash"] >= floor),
                         "alerted_entries_under_floor_raw_but_at_floor_to_the_cent": sum(1 for a in alerts if a["cash"] < floor and cents(a)),
                         "frozen_code_filter_raw_amount_then_earliest": ne(code),
                         "filter_amount_to_the_cent_then_earliest": ne(code_c),
                         "earliest_then_filter_raw_amount": ne(other),
                         "earliest_then_filter_amount_to_the_cent_as_independent_script": ne(other_c),
                         "earliest_then_filter_alerts_all_kept_as_such_by_frozen_code": all(a in code for a in other),
                         "frozen_code_alerts_absent_from_alerts_jsonl": len(absent)}
            if name == "cash_5000":
                priv["family_B_alerts_absent_from_alerts_jsonl"][cls] = [{"row_id": a["key"], "event_id": a["event"], "t": a["t"]} for a in absent]
        code = stats.first_per_event([a for a in alerts if a["hours_to_end"] > 0])             # tests_lib.py:156
        other = [a for a in one if a["hours_to_end"] > 0]
        chk(f"robustness/{cls}/before_scheduled_end_date", {"n": len(code), "excess": mean([ex(a) for a in code])}, fr["before_scheduled_end_date"])
        out["before_scheduled_end_date"] = {"frozen_code_filter_then_earliest": {"n": len(code), "excess": R(mean([ex(a) for a in code]))},
                                            "other_reading_earliest_then_filter": {"n": len(other), "excess": R(mean([ex(a) for a in other]))}}

    # ---- B. round thresholds on the amount size * price (feat_20_entries.py:65): entries a hair under the floor, per population
    th = pub["threshold_at_the_cent"] = {}
    for floor in (2000, 5000, 10000):
        for pop, part in list(parts.items()) + [("whole_table", rows)]:
            near = [r["cash"] for r in part if r["cash"] < floor and round(r["cash"], 2) >= floor]
            th.setdefault(str(floor), {})[pop] = {
                "entries_under_floor_raw_but_at_floor_to_the_cent": len(near), "largest_gap_usd": R(max((floor - x for x in near), default=None)),
                "entries_exactly_at_floor_raw": sum(1 for r in part if r["cash"] == floor),
                "entries_at_or_above_floor_raw": sum(1 for r in part if r["cash"] >= floor)}
    th["B1_BIG_validation_info"] = {"b1_flag_set": sum(1 for r in vi if r["b1"]),
                                    "b1_flag_not_set_although_10000_to_the_cent": sum(1 for r in vi if not r["b1"] and round(r["cash"], 2) >= 10000)}

    # ---- the 11 quantities
    eleven = []
    a519 = pub["family_A"]["per_population_and_class"]["validation_info"][cls := "C7_HEAVY_NEWCOMER"]
    cc = pub["family_A"]["validation_info_class_cells"][cls]
    for src, published, recomputed in ELEVEN_A:
        eleven.append({"source": src, "where": "validation_info/C7_HEAVY_NEWCOMER", "quantity": "alerted_entries", "published": published,
                       "recomputed_by_the_independent_script": recomputed, "alerts_from_the_frozen_table": a519["alerted_entries"],
                       "class_cells_entries_from_the_frozen_table": cc["class_cells_entries_exported"],
                       "refused_alerts_in_the_class_cells": sum(cc["refused_in_base"].values()),
                       "status": "EXPLAINED" if (a519["alerted_entries"] == published and cc["class_cells_entries_exported"] == recomputed
                                                 and recomputed - published == sum(cc["refused_in_base"].values())) else "UNRESOLVED"})
    for c in FOUR:
        (pn, pe), (rn, re_) = ELEVEN_B[c]; b = pub["family_B"][c]["cash_5000"]
        code, other = b["frozen_code_filter_raw_amount_then_earliest"], b["earliest_then_filter_amount_to_the_cent_as_independent_script"]
        ok_n = code["n"] == pn and other["n"] == rn
        # published: one decimal of a point; independent script: prices rounded to 6 decimals in alerts.jsonl (ana_95_export.py:31),
        # so its mean can differ from the frozen table by 5e-7 at most, that is 5e-5 point
        ok_e = abs(100 * code["excess"] - pe) <= 0.05 + 1e-9 and abs(100 * other["excess"] - re_) <= 5e-5 + 1e-9
        for qty, published, recomputed, ok, key, scale in (("events", pn, rn, ok_n, "n", 1), ("excess_points", pe, re_, ok_e, "excess", 100)):
            eleven.append({"source": "RESULTS.md:robustness/Entry of 5,000 USD or more", "where": "validation_info/" + c, "quantity": qty,
                           "published": published, "recomputed_by_the_independent_script": recomputed,
                           "frozen_code_reading_from_the_frozen_table": R(scale * code[key]), "independent_script_reading_from_the_frozen_table": R(scale * other[key]),
                           "earliest_then_filter_raw_amount_from_the_frozen_table": R(scale * b["earliest_then_filter_raw_amount"][key]),
                           "filter_to_the_cent_then_earliest_from_the_frozen_table": R(scale * b["filter_amount_to_the_cent_then_earliest"][key]),
                           "status": "EXPLAINED" if ok else "UNRESOLVED"})
    pub["eleven_quantities"] = eleven
    pub["self_checks"] = {"n": len(checks), "failed": [c for c in checks if not c["ok"]]}
    return pub, priv


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("study"); ap.add_argument("--check", action="store_true")
    ap.add_argument("--private", help="folder outside the repository for the rows behind the counts; not written when absent")
    a = ap.parse_args()
    pub, priv = compute(os.path.abspath(a.study))
    # the public file must hold no identifier: no 0x string, no event or condition id, no wallet
    text = json.dumps(pub, indent=1, sort_keys=True)
    assert "0x" not in text, "identifier in the public file"
    assert not any(k in text for k in ("event_id", "condition_id", "wallet\"", "address")), "identifier key in the public file"
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "recompute_gaps.json")
    bad = bool(pub["self_checks"]["failed"]) or any(q["status"] == "UNRESOLVED" for q in pub["eleven_quantities"])
    if a.check:
        same = os.path.exists(path) and open(path).read() == text + "\n"
        print(json.dumps({"check": "public file recomputed from STUDY", "identical": same, "self_checks": pub["self_checks"]["n"],
                          "self_checks_failed": len(pub["self_checks"]["failed"]),
                          "statuses": sorted({q["status"] for q in pub["eleven_quantities"]})}))
        sys.exit(0 if same and not bad else 1)
    open(path, "w").write(text + "\n")
    if a.private:
        open(os.path.join(a.private, "recompute_gaps_private.json"), "w").write(json.dumps(priv, indent=1, sort_keys=True) + "\n")
    print(json.dumps({"self_checks": pub["self_checks"]["n"], "self_checks_failed": pub["self_checks"]["failed"]}, indent=1))
    print(json.dumps(pub["family_A"]["c7_refused_validation_info"], indent=1))
    print(json.dumps({c: v for c, v in pub["family_A"]["validation_info_class_cells"].items()}, indent=1))
    print(json.dumps({c: pub["family_B"][c] for c in FOUR}, indent=1))
    print(json.dumps(pub["eleven_quantities"], indent=1))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()

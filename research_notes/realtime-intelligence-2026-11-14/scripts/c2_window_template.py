"""What the calendar of the past 22 months says about a window of scheduled ends from 1 December 2026 to 30 November 2028
with a freeze on 30 November 2026. Outcome-free: reads times, hours to the scheduled end and nothing else (`win` never read).
Template: each published C2 alert event of INFO (validation and discovery, scheduled ends January 2025 to October 2026) is
moved two years later; December 2026 is filled with the alerts whose end falls in December 2025 and November 2028 with
those of November 2025. An alert is lost when it was made before the freeze (moved two years back: 30 November 2024, or
30 November 2025 for the December filler)."""
import collections, datetime as dt, json, math, os

NOTE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))          # written by an independent auditor on 15 November 2026
CLS = "C2_DORMANT_REACTIVATION"
U = dt.timezone.utc
ts = lambda *a: dt.datetime(*a, tzinfo=U).timestamp()

rows = []
for l in open(os.path.join(NOTE, "data", "study_export", "alerts.jsonl")):
    if l.strip():
        a = json.loads(l)
        if a["class"] == CLS and a["population"] in ("validation_info", "discovery_info"):
            rows.append({"t": a["t"], "end": a["t"] + a["hours_to_end"] * 3600, "h": a["hours_to_end"], "pop": a["population"]})
out = {}
ends = sorted(r["end"] for r in rows)
out["span_of_scheduled_ends"] = [dt.datetime.fromtimestamp(ends[0], U).strftime("%Y-%m-%d"), dt.datetime.fromtimestamp(ends[-1], U).strftime("%Y-%m-%d")]
by_month = collections.Counter(dt.datetime.fromtimestamp(r["end"], U).strftime("%Y-%m") for r in rows)
out["alert_events_by_month_of_scheduled_end"] = dict(sorted(by_month.items()))
main = [r for r in rows]                                             # ends January 2025 to October 2026 -> January 2027 to October 2028
kept_main = [r for r in main if r["t"] > ts(2024, 11, 30, 23, 59, 59)]
dec = [r for r in rows if ts(2025, 12, 1) <= r["end"] < ts(2026, 1, 1)]          # filler for December 2026
kept_dec = [r for r in dec if r["t"] > ts(2025, 11, 30, 23, 59, 59)]
nov = [r for r in rows if ts(2025, 11, 1) <= r["end"] < ts(2025, 12, 1)]         # filler for November 2028
total = len(main) + len(dec) + len(nov); kept = len(kept_main) + len(kept_dec) + len(nov)
out["template_24_months"] = {"alert_events_no_loss": total, "first_alert_made_after_the_freeze": kept, "share_lost": 1 - kept / total,
                             "lost_in_the_main_22_months": len(main) - len(kept_main), "december_filler": [len(dec), len(kept_dec)], "november_filler": len(nov),
                             "plan_central": 483, "plan_no_loss": 524, "plan_share_lost": 0.078608}
# with a freeze one week earlier (23 November), the bounds of the plan's freeze dates
kept_main_23 = [r for r in main if r["t"] > ts(2024, 11, 23)]; kept_dec_23 = [r for r in dec if r["t"] > ts(2025, 11, 23)]
out["template_24_months"]["first_alert_after_a_freeze_on_23_november"] = len(kept_main_23) + len(kept_dec_23) + len(nov)
# cluster sizes by UTC day of scheduled end in the template after the loss
day = lambda r, shift: math.floor(r["end"] / 86400) + shift
c = collections.Counter([day(r, 730) for r in kept_main] + [day(r, 365) for r in kept_dec] + [day(r, 1096) for r in nov])
n = sum(c.values()); ssq = sum(v * v for v in c.values()) / n
c7 = collections.Counter()
for d, v in c.items():
    c7[d // 7] += v
rho = (1.598066 - 1) / (3.7142857142857144 - 1)
out["template_clusters_after_loss"] = {"alerts": n, "days": len(c), "largest": sorted(c.values(), reverse=True)[:6], "sum_sq_over_n": ssq,
                                       "design_effect_if_rho_0.22": 1 + rho * (ssq - 1), "design_effect_if_rho_0.11": 1 + rho / 2 * (ssq - 1),
                                       "sum_sq_over_n_by_week_of_scheduled_end": sum(v * v for v in c7.values()) / n,
                                       "largest_week": max(c7.values())}
# how the year-end deadline is written: alerts whose scheduled end falls on 30 December, 31 December or 1 January
ye = collections.Counter(dt.datetime.fromtimestamp(r["end"], U).strftime("%m-%d %H:%M") for r in rows
                         if dt.datetime.fromtimestamp(r["end"], U).strftime("%m-%d") in ("12-30", "12-31", "01-01"))
out["year_end_deadline_as_written"] = dict(ye.most_common(8))
print(json.dumps(out, indent=1))
json.dump(out, open(os.path.join(NOTE, "data", "c2_window_template.json"), "w"), indent=1)

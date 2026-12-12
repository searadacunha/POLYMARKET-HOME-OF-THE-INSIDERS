"""Run predefined, offline experiments from the existing n8n orchestrator."""
import hashlib
import json
import math
import time

from . import analysis, batch, db, protocol
from .classify import EXCLUDE, HIGH
from .config import CFG, PAUSE_FLAG

DAY = 86400
VERSION = 1
MAX_ATTEMPTS = 3
# Use a positive eligibility rule and reject both known exclusion classes and
# conflict terms anywhere in the title or slug, even when another rule matched.
ELIGIBLE_CLASSES = (
    "AWARD_DECIDED_BY_JURY|APPOINTMENT_RESIGNATION|CORPORATE_DECISION|"
    "LEGAL_REGULATORY|GOVERNMENT_DECISION|ELECTION|CENTRAL_BANK|LEGISLATION"
)
VIOLENCE = HIGH[2][1] + r"|\b(armed|terroris\w*|assassin\w*|kill\w*|attack\w*|"
VIOLENCE += r"bomb\w*|shoot\w*|casualt\w*|conflict\w*|strikes|invasions|explosion\w*)\b"
EXCLUDED = "|".join(pattern for _, pattern in EXCLUDE)
COHORT = """
WITH eligible AS (
    SELECT condition_id, event_id,
           epoch(try_cast(end_date AS TIMESTAMPTZ))::BIGINT AS end_ts
    FROM markets
    WHERE closed AND excluded IS FALSE AND nullif(resolved_outcome, '') IS NOT NULL
      AND try_cast(first_seen_utc AS TIMESTAMPTZ) < to_timestamp($cutoff)
      AND try_cast(resolved_utc AS TIMESTAMPTZ) < to_timestamp($cutoff)
      AND try_cast(end_date AS TIMESTAMPTZ) < to_timestamp($cutoff)
      AND regexp_matches(coalesce(asym_reason, ''), $classes)
      AND NOT regexp_matches(lower(concat_ws(' ', question, replace(slug, '-', ' '))), $violence)
      AND NOT regexp_matches(lower(concat_ws(' ', question, replace(slug, '-', ' '))), $excluded)
)
"""
PARAMS = {"classes": ELIGIBLE_CLASSES, "violence": VIOLENCE, "excluded": EXCLUDED}


def coverage(cutoff):
    counts = db.qd(COHORT + """
        , tapes AS (
            SELECT e.condition_id, count(*) AS rows,
                   count(*) FILTER (WHERE t.event_ts > 0 AND t.event_ts <= t.ingest_ts) AS timed,
                   count(*) FILTER (WHERE t.event_ts > 0 AND t.event_ts <= e.end_ts
                                     AND t.event_ts <= t.ingest_ts) AS before_end
            FROM eligible e JOIN trades t USING (condition_id)
            WHERE t.ingest_ts < $cutoff GROUP BY 1
        ), books AS (
            SELECT e.condition_id, count(*) AS rows
            FROM eligible e JOIN market_snapshots s USING (condition_id)
            WHERE s.ts > 0 AND s.ts <= e.end_ts AND s.ts < $cutoff
              AND isfinite(s.liquidity) AND s.liquidity >= 0
              AND s.last_price BETWEEN 0 AND 1 GROUP BY 1
        )
        SELECT count(*) AS eligible_markets, count(t.condition_id) AS with_observed_trades,
               count(*) FILTER (WHERE t.rows > 0 AND t.rows=t.timed) AS with_ordered_trade_timestamps,
               count(*) FILTER (WHERE t.before_end > 0) AS with_trades_before_scheduled_end,
               count(b.condition_id) AS with_pre_end_snapshots,
               count(*) FILTER (WHERE t.before_end > 0 AND b.rows > 0) AS control_candidates,
               (SELECT count(*) FROM markets
                WHERE try_cast(first_seen_utc AS TIMESTAMPTZ) < to_timestamp($cutoff)) AS all_markets
        FROM eligible e LEFT JOIN tapes t USING (condition_id) LEFT JOIN books b USING (condition_id)
    """, {**PARAMS, "cutoff": cutoff})[0]
    return {**counts, "complete_histories": None,
            "decision_for_gpt": "Vérifier la couverture depuis l'ouverture et affecter des horodatages publics indépendants avant tout appariement scientifique.",
            "limits": ["La base ne certifie pas la complétude depuis l'ouverture.",
                       "La fin planifiée sert à l'inventaire. La publication réelle reste à vérifier."]}


def temporal(cutoff):
    result = db.qd(COHORT + """
        SELECT count(*) AS entries, count(DISTINCT e.condition_id) AS markets,
               count(*) FILTER (WHERE x.event_ts IS NULL OR x.feature_available_ts IS NULL
                                  OR x.prediction_ts IS NULL) AS missing_critical_timestamps,
               count(*) FILTER (WHERE x.event_ts > x.prediction_ts OR
                                  x.feature_available_ts > x.prediction_ts OR
                                  x.ingest_ts > x.prediction_ts OR
                                  x.resolution_ts <= x.prediction_ts) AS temporal_violations
        FROM eligible e JOIN entries x USING (condition_id)
        WHERE x.ingest_ts < $cutoff AND (x.event_ts <= e.end_ts OR x.event_ts IS NULL)
    """, {**PARAMS, "cutoff": cutoff})[0]
    result["limits"] = ["Les horodatages reconstitués exigent une provenance indépendante.",
                        "Les marchés absents et les exclusions sont hors dénominateur."]
    return result


def observed_ledger(cutoff):
    """Audit the existing fills and isolate positions that need activity evidence."""
    counts = db.qd(COHORT + """
        , fills AS (
            SELECT e.condition_id, t.wallet, t.token_id,
                   count(*) FILTER (WHERE t.side NOT IN ('BUY','SELL') OR t.side IS NULL
                                     OR NOT coalesce(isfinite(t.size) AND t.size > 0, false)
                                     OR NOT coalesce(isfinite(t.usd) AND t.usd >= 0, false)) AS invalid,
                   sum(CASE t.side WHEN 'BUY' THEN t.size WHEN 'SELL' THEN -t.size END) AS shares
            FROM eligible e JOIN trades t USING (condition_id)
            WHERE t.event_ts > 0 AND t.event_ts <= t.ingest_ts AND t.event_ts <= e.end_ts
              AND t.ingest_ts < $cutoff AND nullif(t.wallet, '') IS NOT NULL
              AND nullif(t.token_id, '') IS NOT NULL GROUP BY 1,2,3
        )
        SELECT count(*) AS observed_positions, count(DISTINCT wallet) AS observed_wallets,
               count(*) FILTER (WHERE invalid > 0) AS invalid_positions,
               count(*) FILTER (WHERE invalid=0 AND shares < -0.000001) AS sell_exceeds_observed_buy
        FROM fills
    """, {**PARAMS, "cutoff": cutoff})[0]
    return {**counts, "reconciled_wallets": None,
            "limits": ["Le relevé des transactions observées ne couvre ni transferts ni rachats. Un solde négatif signale une lacune possible.",
                       "La réconciliation exige l'historique complet et les flux de collatéral à clés événementielles."]}


def controls(_cutoff):
    positive = analysis.binom_sf(10, 10, 0.5)
    negative = analysis.binom_sf(5, 10, 0.5)
    # Exact null rejection rate of this fixture, including the test's discreteness.
    rejected = [k for k in range(11) if analysis.binom_sf(k, 10, 0.5) <= 0.05]
    false_positive = sum(math.comb(10, k) for k in rejected) / 1024
    if abs(positive - 1 / 1024) > 1e-12 or abs(negative - 638 / 1024) > 1e-12:
        raise ValueError("Exact binomial reference mismatch")
    return {"synthetic_controls": 2, "positive_p": positive, "negative_p": negative,
            "synthetic_null_false_positive_rate": false_positive, "real_false_positive_rate": None,
            "limits": ["Dix essais indépendants, probabilité nulle 0,5, test unilatéral.",
                       "Ce taux ne s'applique pas aux données de marché."]}


EXPERIMENTS = (("coverage", (), coverage), ("temporal", ("coverage",), temporal),
               ("ledger", ("coverage",), observed_ledger), ("controls", (), controls))
DDL = """
CREATE TABLE IF NOT EXISTS local_experiments (
    version INTEGER, cutoff BIGINT, name VARCHAR, status VARCHAR,
    attempts INTEGER DEFAULT 0, started BIGINT, finished BIGINT,
    wall_s DOUBLE, cpu_s DOUBLE, peak_bytes BIGINT, result VARCHAR, sha256 VARCHAR, error VARCHAR,
    PRIMARY KEY (version, cutoff, name)
)
"""


def tick():
    if PAUSE_FLAG.exists() or not CFG.get("experiments", {}).get("enabled", True):
        return {"status": "DISABLED"}
    now = db.now_ts()
    cutoff = now - now % DAY
    if not batch.space_available():
        return {"status": "DEFERRED_STORAGE"}
    if batch.peak_rss_bytes() >= CFG.get("batch", {}).get("process_peak_mb", 768) * batch.MIB:
        return {"status": "DEFERRED_MEMORY"}
    with db.transaction():
        con = db.con()
        con.execute(DDL)
        shas = con.execute("SELECT cutoff, name, sha256 FROM local_experiments WHERE version=? AND cutoff>=? AND status='COMPLETED'",
                           [VERSION, cutoff - DAY]).fetchall()
        previous = {name: sha for day, name, sha in shas if day == cutoff - DAY}
        con.execute("""UPDATE local_experiments SET status='EXPIRED', finished=?
                       WHERE (cutoff < ? OR version <> ?) AND status IN ('PENDING','RUNNING')""",
                    [now, cutoff, VERSION])
        for name, _, _ in EXPERIMENTS:
            con.execute("""INSERT INTO local_experiments (version, cutoff, name, status)
                           VALUES (?, ?, ?, 'PENDING') ON CONFLICT DO NOTHING""", [VERSION, cutoff, name])
        # Synthetic references only need to run once for each experiment revision.
        con.execute("""UPDATE local_experiments SET status='SKIPPED_UNCHANGED', finished=?
                       WHERE version=? AND cutoff=? AND name='controls' AND status='PENDING'
                         AND EXISTS (SELECT 1 FROM local_experiments
                           WHERE version=? AND name='controls' AND status='COMPLETED')""",
                    [now, VERSION, cutoff, VERSION])
        rows = con.execute("SELECT name, status, attempts FROM local_experiments WHERE version=? AND cutoff=?",
                           [VERSION, cutoff]).fetchall()
        jobs = {name: (status, attempts) for name, status, attempts in rows}
        for name, dependencies, compute in EXPERIMENTS:
            status, attempts = jobs[name]
            if status not in ("PENDING", "RUNNING"):
                continue
            if attempts >= MAX_ATTEMPTS or any(jobs[d][0] in ("FAILED", "EXPIRED") for d in dependencies):
                con.execute("""UPDATE local_experiments SET status='FAILED', finished=?,
                               error=coalesce(error, 'Retry limit or dependency failure')
                               WHERE version=? AND cutoff=? AND name=?""", [now, VERSION, cutoff, name])
                jobs[name] = ("FAILED", attempts)
                continue
            if any(jobs[d][0] != "COMPLETED" for d in dependencies):
                continue
            key = [VERSION, cutoff, name]
            con.execute("""UPDATE local_experiments SET status='RUNNING', attempts=attempts+1, started=?
                           WHERE version=? AND cutoff=? AND name=?""", [now, *key])
            break
        else:
            return {"status": "UP_TO_DATE"}

    started, cpu_start = time.monotonic(), time.process_time()
    try:
        # Only one experiment per tick. The zero request budget also rejects any
        # accidental HTTP call through the runtime's shared net client.
        with batch.limits({"max_step_cpu_s": 15}, {}, started + 30, "local_experiments.offline"):
            batch.check()
            with db.reader():
                result = compute(cutoff)
            batch.check()
        payload = protocol.canonical(result)
        sha = hashlib.sha256(payload.encode()).hexdigest()
    except Exception as exc:
        # Logs carry only the error class. Query exceptions can include raw data.
        db.q("""UPDATE local_experiments SET status=?, finished=?, error=?
                WHERE version=? AND cutoff=? AND name=?""",
             ["FAILED" if attempts + 1 >= MAX_ATTEMPTS else "PENDING", db.now_ts(), type(exc).__name__, *key])
        return {"status": "ERROR", "name": name, "error": type(exc).__name__}

    db.q("""UPDATE local_experiments SET status='COMPLETED', finished=?, wall_s=?, cpu_s=?, peak_bytes=?,
           result=?, sha256=?, error=NULL WHERE version=? AND cutoff=? AND name=?""",
         [db.now_ts(), time.monotonic() - started, time.process_time() - cpu_start, batch.peak_rss_bytes(),
          payload, sha, *key])
    return {"status": "COMPLETED", "name": name, "sha256": sha,
            "same_aggregate_as_previous_day": previous.get(name) == sha}


def report():
    db.q(DDL)
    now = db.now_ts()
    rows = db.qd("""SELECT name, cutoff, status, attempts, finished, wall_s, cpu_s, peak_bytes, result, sha256, error
                    FROM local_experiments WHERE version=? AND (finished>? OR
                         (cutoff=? AND finished IS NULL)) ORDER BY cutoff, name""",
                 [VERSION, now - DAY, now // DAY * DAY])
    completed = [row for row in rows if row["status"] == "COMPLETED"]
    for row in completed:
        row["result"] = json.loads(row["result"])
    latest_controls = db.q("""SELECT result FROM local_experiments
                             WHERE version=? AND name='controls' AND status='COMPLETED'
                             ORDER BY cutoff DESC LIMIT 1""", [VERSION])
    controls_result = json.loads(latest_controls[0][0]) if latest_controls else {}
    intervals = db.q("""SELECT received_utc, finished_utc FROM missions
                        WHERE mission_id NOT LIKE '%TEST%'
                        ORDER BY received_utc""")
    gaps = []
    previous_end = None
    from .chain import _ts
    for received, finished in intervals:
        start, end = _ts(received), _ts(finished)
        if start is None:
            continue
        end = end or now
        if previous_end is not None and start > max(previous_end, now-DAY):
            gaps.append(start - max(previous_end, now-DAY))
        previous_end = max(previous_end or 0, end)
    if previous_end is not None:
        gaps.append(max(0, now - max(previous_end, now-DAY)))
    return {"experiment_version": VERSION, "experiments": rows,
            "scientific_runtime_seconds": round(sum(row["wall_s"] for row in completed), 3),
            "cpu_process_seconds": round(sum(row["cpu_s"] for row in completed), 3),
            "process_peak_memory_bytes": max((row["peak_bytes"] for row in completed), default=None),
            "experiments_per_hour_24h": round(len(completed) / 24, 3),
            "gpt_mission_gap_seconds_24h": sum(gaps) if previous_end is not None else None,
            "gpt_gap_includes_local_work_and_transport": True,
            "synthetic_controls": controls_result.get("synthetic_controls"),
            "synthetic_false_positive_rate": controls_result.get("synthetic_null_false_positive_rate"),
            "real_false_positive_rate": None, "wallets_fully_reconciled": None,
            "markets_fully_analyzed": None, "hypotheses_tested": 0, "hypotheses_refuted": 0,
            "hypotheses_validated": 0, "local_experiment_http_budget": 0}

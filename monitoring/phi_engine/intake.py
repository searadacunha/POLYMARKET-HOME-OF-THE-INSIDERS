"""Persist RPC results before filtering, decoding or requesting timestamps.

Receipt commits are deliberately separate from processing commits. On failure the
chain cursor does not advance; rereading is safe. These are parsed JSON results,
not HTTP wire bytes or a proof that the provider returned every on-chain log.
"""
import hashlib
import json
import time

from . import store


def canonical(value):
    return json.dumps(value, sort_keys=True, allow_nan=False)


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def observe(con, rpc, role, now=time.time):
    def call(method, params):
        # Never commit an enclosing processing transaction as a side effect.
        if con.in_transaction:
            raise RuntimeError("RPC intake requires a transaction boundary")
        response = rpc(method, params)
        text = canonical(response)
        logs = response if method == "eth_getLogs" and isinstance(response, list) else None
        raw = [(sha(body), body) for body in map(canonical, logs or [])]
        with con:
            read_id = con.execute("insert into source_reads(seen,role,method,params,response,items,response_sha256) values(?,?,?,?,?,?,?)",
                                  (now(), role, method, canonical(params), None if logs is not None else text,
                                   len(logs) if logs is not None else None, sha(text))).lastrowid
            con.executemany("insert or ignore into received_logs values(?,?)", raw)
            con.executemany("insert into read_logs values(?,?,?)", [(read_id, i, key) for i, (key, _) in enumerate(raw)])
            totals = store.checkpoint(con, "intake_totals") or {"reads": 0, "occurrences": 0}
            totals["reads"] += 1; totals["occurrences"] += len(raw)
            store.checkpoint(con, "intake_totals", totals)
        return response
    return call


def audit(con):
    from . import collection, feed
    errors, pending, diagnostic, matched, rejected = [], 0, 0, 0, 0
    reads = con.execute("select count(*) from source_reads").fetchone()[0]
    occurrences = con.execute("select count(*) from read_logs").fetchone()[0]
    totals = store.checkpoint(con, "intake_totals") or {"reads": 0, "occurrences": 0}
    if totals != {"reads": reads, "occurrences": occurrences}:
        errors.append("intake receipt totals mismatch")
    if con.execute("select 1 from read_logs l left join source_reads r on r.id=l.read_id left join received_logs e on e.id=l.log_id where r.id is null or e.id is null limit 1").fetchone():
        errors.append("orphan intake receipt link")
    for r in con.execute("select * from source_reads"):
        if r["items"] is None:
            text = r["response"]
            if r["method"] == "eth_getLogs":
                errors.append(f"non-list log response retained {r['id']}")
        else:
            rows = con.execute("select l.ordinal,e.raw from read_logs l join received_logs e on e.id=l.log_id where l.read_id=? order by l.ordinal", (r["id"],)).fetchall()
            if [x[0] for x in rows] != list(range(r["items"])):
                errors.append(f"intake response ordinals mismatch {r['id']}")
            text = "[" + ", ".join(x[1] for x in rows) + "]"
        if text is None or sha(text) != r["response_sha256"]:
            errors.append(f"intake response hash mismatch {r['id']}")
    for row in con.execute("select * from received_logs"):
        if sha(row["raw"]) != row["id"]:
            errors.append(f"received raw hash mismatch {row['id']}")
        watched = con.execute("select 1 from read_logs l join source_reads r on r.id=l.read_id where l.log_id=? and r.role='watch' limit 1", (row["id"],)).fetchone()
        if not watched:
            diagnostic += 1
            continue
        if con.execute("select 1 from quarantine where id=?", (row["id"],)).fetchone():
            rejected += 1
            continue
        try:
            f = feed._fill(json.loads(row["raw"]))
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            pending += 1
            continue
        kept = con.execute("select body from collected_fills where tx=? and log_index=?", (f["tx"], f["log_index"])).fetchone()
        if kept:
            body = json.loads(kept[0])
            # A missing inline timestamp was obtained from a separately retained
            # block response. All fields present in this event must still match.
            if f["ts"] is None:
                f["ts"] = body["ts"]
            if collection.same_fill(f, body):
                matched += 1
                continue
            errors.append(f"received/processed conflict {f['tx']}#{f['log_index']}")
        pending += 1
    return {"reads": reads, "occurrences": occurrences,
            "unique_payloads": con.execute("select count(*) from received_logs").fetchone()[0],
            "matched_payloads": matched, "quarantined_payloads": rejected,
            "pending_watch": pending, "diagnostic_only": diagnostic, "errors": errors}

"""Durable collection ledger; selection for analysis never deletes an observation."""
import hashlib
import json
import math

from phi_monitor import net
from . import contracts, store

FIELDS = ("tx", "log_index", "block", "ts", "exchange", "wallet", "counterparty", "token_id", "side", "shares", "cash", "fee", "price")


def same_fill(a, b):
    return all(a[k].lower() == b[k].lower() if k == "tx" else a[k] == b[k] for k in FIELDS)


def origin(con):
    value = store.checkpoint(con, "collection_origin")
    if value is None:
        value = {"block": (store.checkpoint(con, "chain") or {}).get("block", -1),
                 "coverage": [list(r) for r in con.execute("select * from coverage order by hour, exchange")],
                 "legacy_rows": con.execute("select count(*) from fills").fetchone()[0]}
        store.checkpoint(con, "collection_origin", value)
    return value


def existing(con, table, fills):
    keys = list({(f["tx"].lower(), f["log_index"]) for f in fills})
    rows = {}
    for offset in range(0, len(keys), 400):
        part = keys[offset:offset + 400]
        query = f"select * from {table} where (lower(tx), log_index) in (values " + ",".join("(?,?)" for _ in part) + ")"
        rows.update({(r["tx"].lower(), r["log_index"]): r for r in con.execute(query, [v for key in part for v in key])})
    return rows


def capture(con, fills, now, replay=False):
    """Called in the same transaction as the projection, coverage and chain cursor.

    Identity is (transaction, log index), not transaction alone. A conflicting
    decoded observation fails the batch instead of silently accepting one copy.
    Legacy coverage is a baseline, never reconstructed from rows it did not retain.
    """
    start = origin(con)
    known = {k: r["body"] for k, r in existing(con, "collected_fills", fills).items()}
    inserts, counted_fills = [], []
    for f in fills:
        key = (f["tx"].lower(), f["log_index"])
        body = json.dumps({k: f[k] for k in FIELDS}, sort_keys=True, allow_nan=False)
        if key in known:
            if not same_fill(json.loads(known[key]), f):
                raise net.SourceError(f"conflicting collected fill {f['tx']}#{f['log_index']}")
            f.update(json.loads(known[key]))  # preserve the first committed representation, including hash case
            continue
        known[key] = body
        raw = json.dumps(f.get("_raw"), sort_keys=True, allow_nan=False)
        counted = int(f["block"] > start["block"] or replay)
        decision = ("unknown_exchange" if f["exchange"] not in contracts.EXCHANGES else
                    "awaiting_entry" if f["side"] == "BUY" and f["cash"] >= contracts.MIN_ENTRY_USD and f["price"] <= contracts.PRICE_MAX else
                    "context_only")
        inserts.append((f["tx"], f["log_index"], f["block"], f["ts"], f["wallet"], body, raw,
                        hashlib.sha256(raw.encode()).hexdigest(), now(), decision, counted, "quarantine" if replay else "chain"))
        if counted:
            counted_fills.append(f)
    con.executemany("insert into collected_fills(tx,log_index,block,ts,wallet,body,raw,raw_sha256,seen,decision,counted,source) values(?,?,?,?,?,?,?,?,?,?,?,?)", inserts)
    return counted_fills


def select(con, fills, now):
    fills = list(fills)
    floor = (con.execute("select max(fetched) from views").fetchone()[0] or 0) + 1e-3
    known = existing(con, "fills", fills)
    inserts = {}
    for f in fills:
        key = (f["tx"].lower(), f["log_index"])
        old = known.get(key)
        if old and not same_fill(old, f):
            raise net.SourceError(f"conflicting selected fill {f['tx']}#{f['log_index']}")
        if not old:
            inserts.setdefault(key, (*[f[k] for k in FIELDS], max(now(), floor)))
    added = con.executemany("insert or ignore into fills values(?,?,?,?,?,?,?,?,?,?,?,?,?,?)", inserts.values()).rowcount
    con.executemany("update collected_fills set selected=1 where tx=? and log_index=? and selected=0", [(f["tx"], f["log_index"]) for f in fills])
    return added


def promote(con, wallet, condition_id, oi, now):
    """Recover context collected before an entry could be opened, atomically with it."""
    e = con.execute("select block, log_index from entries where wallet=? and condition_id=? and oi=?", (wallet, condition_id, oi)).fetchone()
    if not e or e[0] is None or e[1] is None:
        return
    rows = con.execute("select body from collected_fills where wallet=? and (block>? or (block=? and log_index>=?)) order by block, log_index",
                       (wallet, e[0], e[0], e[1])).fetchall()
    select(con, (f for (body,) in rows if (f := json.loads(body))["exchange"] in contracts.EXCHANGES), now)


def decide(con, f, decision):
    con.execute("update collected_fills set decision=? where tx=? and log_index=?", (decision, f["tx"], f["log_index"]))


def audit(con):
    """Read-only reconciliation. Legacy observations missing before the boundary are not invented."""
    start = store.checkpoint(con, "collection_origin")
    errors, expected, decisions = [], {}, {}
    for hour, exchange, n, large, cash in (start or {}).get("coverage", []):
        expected[hour, exchange] = [n, large, cash]
    captured = 0
    for row in con.execute("select * from collected_fills"):
        captured += 1
        f = json.loads(row["body"])
        key = (row["tx"], row["log_index"])
        if hashlib.sha256(row["raw"].encode()).hexdigest() != row["raw_sha256"]:
            errors.append(f"raw hash mismatch {key}")
        if any(row[k] != f[k] for k in ("tx", "log_index", "block", "ts", "wallet")):
            errors.append(f"identity mismatch {key}")
        selected = con.execute("select * from fills where lower(tx)=? and log_index=?", (key[0].lower(), key[1])).fetchone()
        if bool(selected) != bool(row["selected"]):
            errors.append(f"selection receipt mismatch {key}")
        if selected and not same_fill(selected, f):
            errors.append(f"projection mismatch {key}")
        if f["exchange"] in contracts.EXCHANGES and f["cash"] >= contracts.MIN_ENTRY_USD and not selected:
            errors.append(f"missing large fill {key}")
        if row["counted"]:
            c = expected.setdefault((f["ts"] // 3600 * 3600, f["exchange"]), [0, 0, 0.])
            c[0] += 1; c[1] += f["cash"] >= contracts.MIN_ENTRY_USD; c[2] += f["cash"]
        decisions[row["decision"]] = decisions.get(row["decision"], 0) + 1
    actual = {(r[0], r[1]): list(r[2:]) for r in con.execute("select * from coverage")}
    if actual.keys() != expected.keys() or any(actual[k][:2] != v[:2] or not math.isclose(actual[k][2], v[2], rel_tol=1e-12, abs_tol=1e-6) for k, v in expected.items() if k in actual):
        errors.append("coverage does not reconcile with the baseline and unique captured fills")
    for q in con.execute("select id, raw from quarantine"):
        if hashlib.sha256(q["raw"].encode()).hexdigest() != q["id"]:
            errors.append(f"quarantine hash mismatch {q['id']}")
    if con.execute("select 1 from pending_fills p left join fills f on f.rowid=p.rowid_fill where f.rowid is null limit 1").fetchone():
        errors.append("orphan pending fill")
    if con.execute("select 1 from fills group by lower(tx), log_index having count(*)>1 limit 1").fetchone():
        errors.append("duplicate selected event identity (including legacy hash case variants)")
    from . import intake
    receipts = intake.audit(con)
    errors.extend(receipts["errors"])
    return {"captured": captured, "decisions": decisions, "origin": start, "intake": receipts,
            "complete": start is not None and receipts["reads"] > 0 and not errors and not receipts["pending_watch"],
            "quarantined": con.execute("select count(*) from quarantine where replayed is null").fetchone()[0], "errors": errors}

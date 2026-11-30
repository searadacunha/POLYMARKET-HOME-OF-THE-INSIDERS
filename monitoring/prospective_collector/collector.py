#!/usr/bin/env python3
"""Small append-only prospective Polymarket public-market collector."""
import argparse
import hashlib
import json
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

GAMMA = "https://gamma-api.polymarket.com"
PAGE = 100


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def fetch(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": "prospective-market-observer/1.0", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        raw = response.read()
        return raw, json.loads(raw)


def connect(path):
    con = sqlite3.connect(path, timeout=30)
    con.row_factory = sqlite3.Row
    con.execute("pragma journal_mode=WAL")
    con.execute("pragma synchronous=FULL")
    con.executescript("""
    create table if not exists markets(market_id text primary key, event_id text, first_received_utc text not null,
      last_received_utc text not null, raw_json text not null, raw_sha256 text not null);
    create table if not exists observations(seq integer primary key autoincrement, received_utc text not null,
      kind text not null, market_id text, event_id text, payload_json text not null, prev_sha256 text not null,
      sha256 text not null unique);
    create table if not exists errors(seq integer primary key autoincrement, received_utc text not null,
      url text not null, error_type text not null, message text not null);
    create table if not exists runs(run_id integer primary key autoincrement, started_utc text not null,
      ended_utc text, markets_seen integer not null default 0, pages integer not null default 0, status text not null);
    """)
    return con


def hashlib_observation(previous, received, kind, market_id, event_id, body):
    material = "|".join((previous, received, kind, market_id or "", event_id or "", body))
    return hashlib.sha256(material.encode()).hexdigest()


def append_observation(con, received, kind, market_id, event_id, payload):
    body = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    prev = con.execute("select sha256 from observations order by seq desc limit 1").fetchone()
    prev_hash = prev[0] if prev else "0" * 64
    digest = hashlib_observation(prev_hash, received, kind, market_id, event_id, body)
    con.execute("insert into observations(received_utc,kind,market_id,event_id,payload_json,prev_sha256,sha256) values(?,?,?,?,?,?,?)",
                (received, kind, market_id, event_id, body, prev_hash, digest))
    return digest


def verify(con):
    previous = "0" * 64
    count = 0
    for row in con.execute("select * from observations order by seq"):
        digest = hashlib_observation(previous, row["received_utc"], row["kind"], row["market_id"],
                                     row["event_id"], row["payload_json"])
        if row["prev_sha256"] != previous or row["sha256"] != digest:
            return {"ok": False, "checked": count, "broken_seq": row["seq"]}
        previous, count = digest, count + 1
    return {"ok": True, "checked": count, "broken_seq": None}


def record_error(con, url, exc):
    with con:
        con.execute("insert into errors(received_utc,url,error_type,message) values(?,?,?,?)",
                    (utc_now(), url, type(exc).__name__, str(exc)[:1000]))
        append_observation(con, utc_now(), "fetch_error", None, None,
                           {"url": url, "error_type": type(exc).__name__, "message": str(exc)[:1000]})


def collect(db, pages=1, active_only=True, fetcher=fetch):
    con = connect(db)
    started = utc_now()
    with con:
        run_id = con.execute("insert into runs(started_utc,status) values(?,?)", (started, "running")).lastrowid
        append_observation(con, started, "run_started", None, None, {"run_id": run_id, "pages_requested": pages})
    offset = 0
    count = n_pages = 0
    try:
        for _ in range(pages):
            params = {"limit": PAGE, "offset": offset, "closed": "false" if active_only else "true"}
            url = GAMMA + "/markets?" + urllib.parse.urlencode(params)
            try:
                raw, data = fetcher(url)
                if not isinstance(data, list):
                    raise ValueError(f"Gamma response must be a JSON list, received {type(data).__name__}")
            except Exception as exc:
                record_error(con, url, exc)
                raise
            received = utc_now()
            with con:
                append_observation(con, received, "market_page", None, None,
                                   {"url": url, "response_sha256": hashlib.sha256(raw).hexdigest(), "count": len(data)})
                for market in data:
                    if not isinstance(market, dict):
                        continue
                    mid = market.get("id")
                    if mid is None:
                        continue
                    mid = str(mid)
                    events = market.get("events")
                    event_id = None
                    if isinstance(events, list) and events and isinstance(events[0], dict) and events[0].get("id") is not None:
                        event_id = str(events[0]["id"])
                    raw_json = json.dumps(market, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
                    digest = hashlib.sha256(raw_json.encode()).hexdigest()
                    old = con.execute("select raw_sha256 from markets where market_id=?", (mid,)).fetchone()
                    append_observation(con, received, "market", mid, event_id, market)
                    if old is None:
                        con.execute("insert into markets values(?,?,?,?,?,?)", (mid, event_id, received, received, raw_json, digest))
                    else:
                        # Preserve every observation in the log; current projection is the latest raw snapshot.
                        con.execute("update markets set event_id=?,last_received_utc=?,raw_json=?,raw_sha256=? where market_id=?",
                                    (event_id, received, raw_json, digest, mid))
                    count += 1
            n_pages += 1
            if len(data) < PAGE:
                break
            offset += PAGE
        with con:
            con.execute("update runs set ended_utc=?,markets_seen=?,pages=?,status='ok' where run_id=?",
                        (utc_now(), count, n_pages, run_id))
            append_observation(con, utc_now(), "run_finished", None, None,
                               {"run_id": run_id, "markets_seen": count, "pages": n_pages, "status": "ok"})
    except Exception as exc:
        with con:
            con.execute("update runs set ended_utc=?,markets_seen=?,pages=?,status='error' where run_id=?",
                        (utc_now(), count, n_pages, run_id))
            append_observation(con, utc_now(), "run_finished", None, None,
                               {"run_id": run_id, "markets_seen": count, "pages": n_pages, "status": "error"})
        con.close()
        raise
    con.close()
    return {"run_id": run_id, "markets_seen": count, "pages": n_pages}


def status(db):
    con = connect(db)
    out = {"db": str(db), "markets": con.execute("select count(*) from markets").fetchone()[0],
           "observations": con.execute("select count(*) from observations").fetchone()[0],
           "errors": con.execute("select count(*) from errors").fetchone()[0],
           "last_received_utc": (con.execute("select max(last_received_utc) from markets").fetchone()[0]),
           "last_run": dict(con.execute("select * from runs order by run_id desc limit 1").fetchone()) if con.execute("select 1 from runs limit 1").fetchone() else None,
           "integrity": verify(con)}
    con.close()
    return out


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--db", default="prospective_collector/observations.sqlite")
    sub = p.add_subparsers(dest="command", required=True)
    c = sub.add_parser("collect"); c.add_argument("--pages", type=int, default=1); c.add_argument("--all", action="store_true")
    sub.add_parser("status")
    a = p.parse_args(argv)
    if a.command == "collect":
        try:
            print(json.dumps(collect(a.db, max(1, a.pages), not a.all), indent=2))
        except Exception as exc:
            print(json.dumps({"error": type(exc).__name__, "message": str(exc)}), file=sys.stderr)
            return 1
    else:
        print(json.dumps(status(a.db), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""One SQLite file (WAL) holds everything the engine knows. Rows are added or replaced by key, so reading a block, a
wallet or a receipt twice stores nothing twice. Every decoded fill and its raw event are retained in collected_fills.
The fills table is the analysis projection: large fills and the context of watched wallets. Coverage counts unique
collected events; a legacy coverage baseline is kept explicitly. The journal is an append-only chain: each entry commits to the previous
one, to its own time and to its own sequence number, and every alert is also appended to a JSON-lines file, which
reconcile_alert_file brings back in step with the store after a crash. A log that could not be decoded is kept whole
in the quarantine table."""
import hashlib, json, os, sqlite3, time

SCHEMA = """
create table if not exists checkpoints(key text primary key, value text, updated real);
create table if not exists fills(tx text, log_index integer, block integer, ts integer, exchange text, wallet text, counterparty text,
  token_id text, side text, shares real, cash real, fee real, price real, seen real, primary key(tx, log_index));
create index if not exists fills_token_ts on fills(token_id, ts);
create index if not exists fills_wallet on fills(wallet, ts);
create index if not exists fills_identity on fills(lower(tx), log_index);
create table if not exists collected_fills(tx text collate nocase, log_index integer, block integer, ts integer, wallet text,
  body text not null, raw text not null, raw_sha256 text not null, seen real, decision text not null,
  counted integer not null, source text not null, selected integer not null default 0, primary key(tx, log_index));
create index if not exists collected_wallet_block on collected_fills(wallet, block, log_index);
create index if not exists collected_identity on collected_fills(lower(tx), log_index);
create table if not exists source_reads(id integer primary key autoincrement, seen real not null, role text not null,
  method text not null, params text not null, response text, items integer, response_sha256 text not null);
create table if not exists received_logs(id text primary key, raw text not null);
create table if not exists read_logs(read_id integer not null, ordinal integer not null, log_id text not null,
  primary key(read_id, ordinal));
create index if not exists read_logs_log on read_logs(log_id);
create table if not exists tokens(token_id text primary key, condition_id text, oi integer, status text, checked real);
create table if not exists markets(condition_id text primary key, event_slug text, title text, outcomes text, tags text, family text,
  neg_risk integer, version text, end_ts integer, updated real);
create table if not exists entries(wallet text, condition_id text, oi integer, t integer, block integer, price real, cash real, tx text,
  log_index integer, state text, tries integer default 0, next_try real default 0, note text, primary key(wallet, condition_id, oi));
create index if not exists entries_state on entries(state, next_try);
create table if not exists pending_fills(rowid_fill integer primary key, token_id text, first_seen real);
create index if not exists pending_token on pending_fills(token_id);
create table if not exists coverage(hour integer, exchange text, fills integer, large integer, cash real, primary key(hour, exchange));
create table if not exists views(wallet text, condition_id text, oi integer, body text, fetched real, primary key(wallet, condition_id, oi));
create table if not exists deposits(wallet text, tx text, ts integer, usdc real, status text, payer text, via text, block integer, sha256 text,
  primary key(wallet, tx));
create table if not exists addresses(address text primary key, is_contract integer, nonce integer, tags text, tags_status text, fetched real);
create table if not exists inflows(wallet text, tx text, block integer, status text, rows text, primary key(wallet, tx));
create table if not exists hops(address text, block integer, status text, rows text, primary key(address, block));
create table if not exists links(wallet text, root text, kind integer, tx text, ts integer, primary key(wallet, root, tx));
create index if not exists links_root on links(root, ts);
create table if not exists alerts(id text primary key, cls text, t_alert integer, created real, wallet text, condition_id text, oi integer, body text);
create table if not exists journal(seq integer primary key autoincrement, t real, kind text, body text, prev text, hash text);
create table if not exists quarantine(id text primary key, tx text, log_index text, block integer, why text, raw text, seen real, replayed real);
"""


def connect(path):
    con = sqlite3.connect(path, timeout=30)
    con.row_factory = sqlite3.Row
    con.execute("pragma journal_mode=wal"); con.execute("pragma synchronous=full")
    con.executescript(SCHEMA)
    return con


def checkpoint(con, key, value=None):
    if value is None:
        r = con.execute("select value from checkpoints where key=?", (key,)).fetchone()
        return json.loads(r[0]) if r else None
    con.execute("insert or replace into checkpoints values(?,?,?)", (key, json.dumps(value), time.time()))


def audit_collection(con):
    from .collection import audit
    return audit(con)


def journal(con, kind, body, now=None):
    """Append one entry. The hash covers the previous hash, the sequence number, the time, the kind and the body."""
    prev = con.execute("select seq, hash from journal order by seq desc limit 1").fetchone()
    seq, prev_hash = ((prev[0] + 1, prev[1]) if prev else (1, "0" * 64))
    t = time.time() if now is None else now
    text = json.dumps(body, sort_keys=True)
    h = hashlib.sha256(f"{prev_hash}|{seq}|{t!r}|{kind}|{text}".encode()).hexdigest()
    con.execute("insert into journal(seq, t, kind, body, prev, hash) values(?,?,?,?,?,?)", (seq, t, kind, text, prev_hash, h))
    return h


def verify_journal(con):
    """Recompute the chain. Returns (entries, first broken seq or None). A missing sequence number is a break."""
    prev, n, expect = "0" * 64, 0, 1
    for seq, t, kind, body, p, h in con.execute("select seq, t, kind, body, prev, hash from journal order by seq"):
        if seq != expect or p != prev or hashlib.sha256(f"{prev}|{seq}|{t!r}|{kind}|{body}".encode()).hexdigest() != h:
            return n, seq
        prev, n, expect = h, n + 1, seq + 1
    return n, None


def quarantine(con, bad, t):
    """Keep a rejected log whole (bad["raw"]), so that a corrected decoder can read it again: feed.replay_quarantine.
    The id is the hash of the log, so reading the same blocks twice keeps it once. Returns the id."""
    raw = json.dumps(bad["raw"], sort_keys=True); qid = hashlib.sha256(raw.encode()).hexdigest()
    text = lambda x: x if x is None or isinstance(x, str) else json.dumps(x)[:200]     # whatever a node served there, the row is written
    con.execute("insert or ignore into quarantine values(?,?,?,?,?,?,?,null)", (qid, text(bad["tx"]), text(bad["log_index"]), bad["block"], bad["why"], raw, t))
    return qid


def _alert_lines(db_path):
    """(complete lines, torn) of <db>.alerts.jsonl as bytes; torn is what follows the last newline: a write cut short."""
    try:
        with open(db_path + ".alerts.jsonl", "rb") as f:
            lines = f.read().split(b"\n")
    except FileNotFoundError:
        return [], b""
    return lines[:-1], lines[-1]


def _torn(line):
    """A line cut short by a crash: it is never valid JSON."""
    try:
        json.loads(line)
    except ValueError:
        return True
    return False


def _since_whole(lines, end):
    """Hash of lines[k:end], k the last whole line before end, newlines included ("0" * 64 for none): what the line at end
    carries. A torn line carries no hash, so the whole line after a run of them covers the run and the line before it."""
    k = next((i for i in range(end - 1, -1, -1) if not _torn(lines[i])), 0)
    return hashlib.sha256(b"\n".join(lines[k:end])).hexdigest() if end else "0" * 64


def append_alert_file(db_path, body):
    """Alerts are also written to <db>.alerts.jsonl, one JSON object a line, each carrying the hash of the previous line.
    A torn last line is closed first: it stays in the file and the chain goes over it (_since_whole)."""
    path = db_path + ".alerts.jsonl"; lines, torn = _alert_lines(db_path)
    with open(path, "ab") as f:
        if torn:
            f.write(b"\n"); lines.append(torn)
        f.write(json.dumps(dict(body, previous_line_sha256=_since_whole(lines, len(lines))), sort_keys=True).encode() + b"\n")
        f.flush(); os.fsync(f.fileno())
    return path


def _alert_body(i, body):
    """The alert of a row as an object. A body that is not the JSON object of that id (a damaged row, a hand edit) is filed
    under the id of its row, as it is stored: it must neither stop the engine at every start nor be appended again."""
    try:
        j = json.loads(body)
        if isinstance(j, dict) and j.get("id") == i:
            return j
    except (ValueError, TypeError):
        pass
    return {"id": i, "stored_body": body if body is None or isinstance(body, str) else repr(body)}


def reconcile_alert_file(con, db_path, write=True):
    """Make the alert file hold every alert of the store exactly once. An alert row commits first and its line is appended
    afterwards: a crash between the two leaves a row without a line, a crash during the append a torn line. The missing
    lines are appended oldest first; a line whose id the store does not hold is counted, never deleted. With write=False
    nothing is written and "appended" is what would be. Returns {"appended", "torn", "orphans"}."""
    lines, torn = _alert_lines(db_path); filed = set()
    for line in lines + [torn]:                              # a write cut just before its newline left a whole alert: it counts
        try:
            filed.add(json.loads(line)["id"])
        except (ValueError, KeyError, TypeError):
            pass                                             # a torn line: no alert can be read in it
    rows = con.execute("select id, body from alerts order by created, id").fetchall()
    missing = [_alert_body(i, body) for i, body in rows if i not in filed]
    if write:
        for body in missing:
            append_alert_file(db_path, body)
        if torn and not missing:
            with open(db_path + ".alerts.jsonl", "ab") as f:
                f.write(b"\n")
        with con:                                            # what enrich.work compares at every pass: a line that could not be
            checkpoint(con, "alert_file", {"alerts": len(rows)})   # written (a full disk) is written by a later pass, without a restart
    return {"appended": len(missing), "torn": bool(torn), "orphans": len(filed - {i for i, _ in rows})}


def verify_alert_file(db_path):
    """Recompute the chain of the alert file. Returns (lines, index of the first line that does not carry the hash of the
    line before it, or None). A closed torn line carries nothing to check; the whole line after a run of them carries the
    hash of the run and of the whole line before it."""
    lines, _ = _alert_lines(db_path)
    for i, line in enumerate(lines):
        if _torn(line):
            continue
        try:
            carried = json.loads(line)["previous_line_sha256"]
        except (KeyError, TypeError):                        # a whole line without the hash: the engine did not write it
            return len(lines), i
        if carried != _since_whole(lines, i):
            return len(lines), i
    return len(lines), None

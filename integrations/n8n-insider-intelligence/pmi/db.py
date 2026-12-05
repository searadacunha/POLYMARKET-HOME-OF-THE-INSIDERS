"""DuckDB state. One connection, guarded by a lock (DuckDB is single-writer)."""
import duckdb, threading, json, time, datetime
from contextlib import contextmanager
from .config import CFG, DB_PATH
LOCK = threading.RLock()
_CON = None
_READERS = threading.local()
SCHEMA = [
"""CREATE TABLE IF NOT EXISTS checkpoints(name VARCHAR PRIMARY KEY, value VARCHAR, updated_utc VARCHAR)""",
"""CREATE TABLE IF NOT EXISTS markets(condition_id VARCHAR PRIMARY KEY, event_id VARCHAR, event_slug VARCHAR, slug VARCHAR,
   question VARCHAR, tags VARCHAR, asym_class VARCHAR, asym_reason VARCHAR, excluded BOOLEAN, exclude_reason VARCHAR,
   end_date VARCHAR, liquidity DOUBLE, volume DOUBLE, volume24h DOUBLE, token_ids VARCHAR, outcomes VARCHAR,
   outcome_prices VARCHAR, active BOOLEAN, closed BOOLEAN, watch BOOLEAN, first_seen_utc VARCHAR, last_seen_utc VARCHAR,
   resolved_outcome VARCHAR, resolved_utc VARCHAR)""",
"""CREATE TABLE IF NOT EXISTS market_snapshots(condition_id VARCHAR, ts BIGINT, liquidity DOUBLE, best_bid DOUBLE, best_ask DOUBLE, last_price DOUBLE)""",
"""CREATE TABLE IF NOT EXISTS mission_steps(mission_id VARCHAR, cycle_id INTEGER, step_id VARCHAR, status VARCHAR, result VARCHAR, elapsed_s DOUBLE,
   finished_utc VARCHAR, PRIMARY KEY(mission_id, cycle_id, step_id))""",
"""CREATE TABLE IF NOT EXISTS trades(trade_key VARCHAR PRIMARY KEY, tx_hash VARCHAR, condition_id VARCHAR, token_id VARCHAR,
   wallet VARCHAR, side VARCHAR, outcome VARCHAR, outcome_index INTEGER, size DOUBLE, price DOUBLE, usd DOUBLE,
   event_ts BIGINT, ingest_ts BIGINT)""",
"""CREATE TABLE IF NOT EXISTS entries(entry_id VARCHAR PRIMARY KEY, trade_key VARCHAR, condition_id VARCHAR, wallet VARCHAR,
   outcome VARCHAR, side VARCHAR, usd DOUBLE, price DOUBLE, event_ts BIGINT, ingest_ts BIGINT, feature_available_ts BIGINT,
   prediction_ts BIGINT, resolution_ts BIGINT, features VARCHAR, components VARCHAR, anomaly_level DOUBLE, model_version VARCHAR,
   data_missing VARCHAR, alert_id VARCHAR)""",
"""CREATE TABLE IF NOT EXISTS wallet_cache(wallet VARCHAR, at_ts BIGINT, kind VARCHAR, payload VARCHAR, fetched_ts BIGINT,
   PRIMARY KEY(wallet, at_ts, kind))""",
"""CREATE TABLE IF NOT EXISTS alerts(alert_id VARCHAR PRIMARY KEY, group_key VARCHAR, condition_id VARCHAR, wallet VARCHAR,
   outcome VARCHAR, first_ts BIGINT, last_ts BIGINT, total_usd DOUBLE, n_trades INTEGER, anomaly_level DOUBLE,
   model_version VARCHAR, created_utc VARCHAR, emailed BOOLEAN, payload VARCHAR)""",
"""CREATE TABLE IF NOT EXISTS publications(url_hash VARCHAR PRIMARY KEY, url VARCHAR, title VARCHAR, source VARCHAR, author VARCHAR,
   published_utc VARCHAR, lang VARCHAR, query VARCHAR, wallets VARCHAR, numbers VARCHAR, markets VARCHAR,
   verification_status VARCHAR, dedupe_key VARCHAR, first_seen_utc VARCHAR)""",
"""CREATE TABLE IF NOT EXISTS missions(mission_id VARCHAR, cycle_id INTEGER, status VARCHAR, task_sha256 VARCHAR, message_key VARCHAR,
   received_utc VARCHAR, result_id VARCHAR, previous_mission_id VARCHAR, payload VARCHAR, result VARCHAR, finished_utc VARCHAR,
   PRIMARY KEY(mission_id, cycle_id))""",
"""CREATE TABLE IF NOT EXISTS seen_messages(message_key VARCHAR PRIMARY KEY, first_seen_utc VARCHAR, disposition VARCHAR, detail VARCHAR)""",
"""CREATE TABLE IF NOT EXISTS outbox(msg_id VARCHAR PRIMARY KEY, type VARCHAR, subject VARCHAR, body VARCHAR, to_addr VARCHAR,
   status VARCHAR, created_utc VARCHAR, sent_utc VARCHAR, gmail_id VARCHAR, attempts INTEGER, error VARCHAR, dedupe_key VARCHAR)""",
"""CREATE TABLE IF NOT EXISTS errors(ts VARCHAR, module VARCHAR, code VARCHAR, message VARCHAR)""",
"""CREATE TABLE IF NOT EXISTS module_runs(run_id VARCHAR PRIMARY KEY, module VARCHAR, started_utc VARCHAR, finished_utc VARCHAR,
   status VARCHAR, summary VARCHAR)""",
"""CREATE TABLE IF NOT EXISTS paper_trades(pred_id VARCHAR PRIMARY KEY, alert_id VARCHAR, condition_id VARCHAR, outcome VARCHAR,
   entry_price DOUBLE, best_ask DOUBLE, liquidity_usd DOUBLE, fee_bps DOUBLE, stake_usd DOUBLE, model_version VARCHAR,
   created_ts BIGINT, journal_hash VARCHAR, resolved_outcome VARCHAR, pnl_usd DOUBLE, resolved_ts BIGINT)""",
]
def con():
    global _CON
    with LOCK:
        if _CON is None:
            _CON = duckdb.connect(str(DB_PATH), config={
                "threads": str(CFG.get("batch", {}).get("duckdb_threads", 2)),
                "memory_limit": f'{CFG.get("batch", {}).get("duckdb_memory_mb", 256)}MiB',
            })
            for s in SCHEMA: _CON.execute(s)
        return _CON
def q(sql, params=None):
    with LOCK:
        c = con()
        r = c.execute(sql, params or [])
        try: return r.fetchall()
        except Exception: return []
def _rows(c, sql, params):
    r = c.execute(sql, params or [])
    cols = [d[0] for d in r.description] if r.description else []
    return [dict(zip(cols, row)) for row in r.fetchall()]


def qd(sql, params=None):
    reader = getattr(_READERS, 'cursor', None)
    if reader is not None:
        return _rows(reader, sql, params)
    with LOCK:
        return _rows(con(), sql, params)


@contextmanager
def reader():
    """Thread-local cursor for trusted, read-only catalogue operations."""
    with LOCK:
        cursor = con().cursor()
    _READERS.cursor = cursor
    try:
        yield
    finally:
        del _READERS.cursor
        cursor.close()


@contextmanager
def transaction():
    """Serialize a logical write and its checkpoint on the one DuckDB connection."""
    with LOCK:
        c = con()
        c.execute('BEGIN')
        try:
            yield
            c.execute('COMMIT')
        except BaseException:
            c.execute('ROLLBACK')
            raise

def now_utc(): return datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
def now_ts(): return int(time.time())
def ts_utc(ts): return datetime.datetime.fromtimestamp(int(ts), datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
def get_cp(name, default=None):
    r = q("SELECT value FROM checkpoints WHERE name=?", [name])
    return r[0][0] if r else default
def set_cp(name, value):
    q("INSERT INTO checkpoints VALUES (?,?,?) ON CONFLICT(name) DO UPDATE SET value=excluded.value, updated_utc=excluded.updated_utc",
      [name, str(value), now_utc()])
def log_error(module, code, message):
    q("INSERT INTO errors VALUES (?,?,?,?)", [now_utc(), module, code, str(message)[:2000]])
def close():
    global _CON
    with LOCK:
        if _CON is not None:
            try: _CON.execute('CHECKPOINT')
            except Exception: pass
            _CON.close(); _CON = None

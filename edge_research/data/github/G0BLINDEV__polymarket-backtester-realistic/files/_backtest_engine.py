"""
Backtest computation engine — no Qt or matplotlib imports.

This module is imported by subprocess workers via ProcessPoolExecutor.
Keeping it free of PyQt6/matplotlib prevents those heavy frameworks from
being loaded in every spawned worker process, which was causing ~400 MB of
overhead per worker (×cpu_count workers × N sweep configs ≈ tens of GB).
"""

import os, re, sqlite3, json, time, threading, bisect, requests, importlib.util
from datetime import datetime, timezone, timedelta

# ── Paths ─────────────────────────────────────────────────────────────────────

DIR            = os.path.dirname(__file__)
DATA_DIR       = os.path.join(DIR, "data")
POLY_DB        = os.path.join(DATA_DIR, "polymarket_data.db")
BINANCE_DB     = os.path.join(DATA_DIR, "binance_1s.db")
OB_DB          = os.path.join(DATA_DIR, "orderbook_data.db")
RUNS_DIR       = os.path.join(DIR, "backtest_runs")
STRATEGIES_DIR = os.path.join(DIR, "strategies")
RESULTS_DB     = os.path.join(DIR, "backtest_db.db")

os.makedirs(RUNS_DIR, exist_ok=True)

EARLIEST = "2026-02-13T20:30:00Z"   # no reliable 1s data before this

# ── Strategy / simulation constants ──────────────────────────────────────────

MAX_SHARES_PER_PHASE   = 15
MIN_ORDER_SIZE         = 2
BUY_AVG_MULTIPLIER_2M  = 0.70;  BUY_LIMIT_2M  = 0.95
BUY_AVG_MULTIPLIER_1M  = 0.50;  BUY_LIMIT_1M  = 0.99
BUY_AVG_MULTIPLIER_30S = 0.30;  BUY_LIMIT_30S = 0.99

STOP_LOSS_DROP      = 0.7
BTC_STOP_DROP       = 10.0
VOLATILITY_FRACTION = 0.30
MIN_MARGIN_BTC      = 60.0
PHASE_LABELS        = {120: "2m", 60: "1m", 30: "30s"}

# Order latency (realistic-fill mode only). Every order takes PLACE_LATENCY_MS
# to reach the book; orders that cross the book (takers) eat TAKER_LATENCY_MS
# more before they fill against the (by-then moved) book.
PLACE_LATENCY_MS = 30
TAKER_LATENCY_MS = 250

TAKER_FEE_RATE = 0.072

def _fee(size: float, price: float) -> float:
    """Taker fee in USDC for `size` shares matched at `price`."""
    return size * TAKER_FEE_RATE * price * (1.0 - price)


# ── Strategy plugin system ────────────────────────────────────────────────────

class StrategyContext:
    """
    Passed to strategy.on_tick() once per snapshot tick.

    ── Market state ─────────────────────────────────────────────────────────────
    time_remaining  float   Seconds until this market closes (counts down to 0).
    price_up        float   Current UP contract ask price  (0 – 1, cents/share).
    price_down      float   Current DOWN contract ask price.
    btc_diff        float   BTC USD change since session open (+UP bias, -DOWN).
    avg_range       float   Average BTC daily range for this session (USD).
    btc_momentum    float   abs(btc_diff) / avg_range  — signal strength (0..∞).
                            Values >1 mean BTC has moved more than its daily avg.
    is_significant  bool    True when abs(btc_diff) crosses the strategy's
                            MIN_MARGIN_BTC threshold.
    target_side     str     "UP" or "DN" — direction implied by btc_diff sign.
    raw_ask         float   Ask price of the target-side contract right now.

    ── Order / position state ───────────────────────────────────────────────────
    has_position    bool    True when we hold a filled position.
    has_pending     bool    True when a limit order is waiting to be filled.
    position        dict|None  {"side", "price", "size", "entry_btc_diff"} or None.
    pending         dict|None  {"phase", "lim_price", "side", "shares"} or None.
    held_price      float   Current ask price of the side we're holding (0 if flat).
    position_pnl    float   Unrealised gain in cents from fill price to now (0 if flat).
    phase_log       dict    {phase_secs: "filled"|"pending"|"expired"|None}.
    held_bids       list    Bid book [{price, size}, ...] for the held side this
                            snapshot — the liquidity we'd SELL into (empty if flat).
    top_bid         float   Best (highest) bid price for the held side (0 if flat).
    top_bid_size    float   Size resting at that best bid (0 if none).

    ── Take-profit / exit helpers ───────────────────────────────────────────────
    sell_size_at(min_price)        Total bid depth at/above min_price.
    can_sell(min_price, shares=None)  True if `shares` (default whole position)
                            could be sold at min_price or better — use this to
                            confirm a take-profit would actually fill.

    ── Actions ──────────────────────────────────────────────────────────────────
    buy_up(lim_price, shares, phase=0)    Place a limit buy on the UP contract.
    buy_down(lim_price, shares, phase=0)  Place a limit buy on the DOWN contract.
    cancel_order()                        Cancel the pending unfilled order.
    close_position(reason="STOP")         Exit / stop-loss the held position.

    ── Helpers ──────────────────────────────────────────────────────────────────
    phase_filled(phase_secs)  bool  Was this phase already filled this market?

    lim_price notes
    ───────────────
    Prices are fractions in [0, 1].  A lim_price of 0.95 means "fill me at 95¢
    or better."  The engine fills the order when the contract's ask price drops
    to or below lim_price.  Use values near 1.0 for aggressive (near-market)
    orders and lower values to wait for a better price.
    """

    def __init__(self, *, time_remaining, price_up, price_down,
                 btc_diff, avg_range, is_significant, target_side,
                 raw_ask, position, pending, phase_log, held_bids=None):
        self.time_remaining = time_remaining
        self.price_up       = price_up
        self.price_down     = price_down
        self.btc_diff       = btc_diff
        self.avg_range      = avg_range
        self.is_significant = is_significant
        self.target_side    = target_side
        self.raw_ask        = raw_ask
        self.position       = position
        self.pending        = pending
        self.phase_log      = phase_log
        # Bid book ([{price, size}, ...]) for the side we currently hold, taken
        # from this snapshot's orderbook. Empty when flat or no OB data. This is
        # the liquidity we'd SELL into — use it to check whether a take-profit
        # would actually get filled.
        self.held_bids      = held_bids or []
        self._buy         = None
        self._cancel      = False
        self._exit        = False
        self._exit_reason = "STOP"

    @property
    def has_position(self) -> bool:
        return self.position is not None

    @property
    def has_pending(self) -> bool:
        return self.pending is not None

    @property
    def btc_momentum(self) -> float:
        return abs(self.btc_diff) / self.avg_range if self.avg_range else 0.0

    @property
    def held_price(self) -> float:
        if not self.position:
            return 0.0
        return self.price_up if self.position["side"] == "UP" else self.price_down

    @property
    def position_pnl(self) -> float:
        if not self.position:
            return 0.0
        return round((self.held_price - self.position["price"]) * 100, 4)

    @property
    def top_bid(self) -> float:
        """Best (highest) bid price for the held side, 0.0 if flat / no OB."""
        if not self.held_bids:
            return 0.0
        return max(b["price"] for b in self.held_bids)

    @property
    def top_bid_size(self) -> float:
        """Size resting at the best bid of the held side (0.0 if none)."""
        if not self.held_bids:
            return 0.0
        top = max(self.held_bids, key=lambda b: b["price"])
        return top["size"]

    def sell_size_at(self, min_price: float) -> float:
        """Total bid size at or above `min_price` — the depth we could sell into."""
        return sum(b["size"] for b in self.held_bids if b["price"] >= min_price)

    def can_sell(self, min_price: float, shares=None) -> bool:
        """
        True if we could sell `shares` (default: the whole position) at
        `min_price` or better, i.e. there's enough resting bid depth at/above
        that price. Returns False when flat or when no OB data is available.
        """
        if shares is None:
            shares = self.position["size"] if self.position else 0
        if shares <= 0:
            return False
        return self.sell_size_at(min_price) >= shares

    def phase_filled(self, phase_secs: int) -> bool:
        return self.phase_log.get(phase_secs) == "filled"

    def buy_up(self, lim_price: float, shares: int, phase: int = 0):
        self._buy = ("UP", float(lim_price), int(shares), int(phase))

    def buy_down(self, lim_price: float, shares: int, phase: int = 0):
        self._buy = ("DN", float(lim_price), int(shares), int(phase))

    def cancel_order(self):
        self._cancel = True

    def close_position(self, reason: str = "STOP"):
        self._exit        = True
        self._exit_reason = reason

    # Back-compat aliases
    def buy(self, side: str, lim_price: float, shares: int, phase: int = 0):
        self._buy = (side.upper(), float(lim_price), int(shares), int(phase))

    def cancel(self):
        self._cancel = True

    def exit(self, reason: str = "PRICE"):
        self._exit        = True
        self._exit_reason = reason


def _import_strategy(path: str):
    """Import a strategy module from an absolute file path."""
    spec = importlib.util.spec_from_file_location("_strat", path)
    mod  = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_strategies() -> list:
    """Scan strategies/ and return [(display_name, file_path)] sorted by name."""
    if not os.path.isdir(STRATEGIES_DIR):
        return []
    results = []
    for fname in sorted(os.listdir(STRATEGIES_DIR)):
        if not fname.endswith(".py") or fname.startswith("_"):
            continue
        path = os.path.join(STRATEGIES_DIR, fname)
        try:
            mod  = _import_strategy(path)
            if not hasattr(mod, "Strategy"):
                continue
            name = getattr(mod, "NAME", fname[:-3].replace("_", " ").title())
            results.append((name, path))
        except Exception:
            pass
    return results


# ── Feature columns ───────────────────────────────────────────────────────────

TRADE_FEATURE_COLUMNS = [
    # Post-entry trajectory
    ("peak_price",            "REAL"),
    ("peak_t_sec",            "REAL"),
    ("trough_price",          "REAL"),
    ("trough_t_sec",          "REAL"),
    ("time_above_entry_sec",  "REAL"),
    ("time_above_95c_sec",    "REAL"),
    ("time_above_99c_sec",    "REAL"),
    ("max_adverse_excursion", "REAL"),
    ("final_held_price",      "REAL"),
    ("pnl_if_sold_80c",       "REAL"),
    ("pnl_if_sold_85c",       "REAL"),
    ("pnl_if_sold_90c",       "REAL"),
    ("pnl_if_sold_95c",       "REAL"),
    ("pnl_if_sold_98c",       "REAL"),
    ("pnl_if_sold_99c",       "REAL"),
    # BTC dynamics at entry
    ("btc_vel_5s",                   "REAL"),
    ("btc_vel_15s",                  "REAL"),
    ("btc_vel_30s",                  "REAL"),
    ("btc_flips_before_entry",       "INTEGER"),
    ("btc_dist_from_start_at_entry", "REAL"),
    ("session_realized_vol",         "REAL"),
    ("btc_crossed_back",             "INTEGER"),
    ("btc_crossback_t_sec",          "REAL"),
    ("btc_move_entry_to_end",        "REAL"),
    # Orderbook at entry
    ("spread_up",           "REAL"),
    ("spread_dn",           "REAL"),
    ("mid_up",              "REAL"),
    ("mid_dn",              "REAL"),
    ("top_bid_size_up",     "REAL"),
    ("top_ask_size_up",     "REAL"),
    ("top_bid_size_dn",     "REAL"),
    ("top_ask_size_dn",     "REAL"),
    ("ob_imbalance_up",     "REAL"),
    ("ob_imbalance_dn",     "REAL"),
    ("depth_at_95c",        "REAL"),
    ("depth_at_99c",        "REAL"),
    ("counter_token_price", "REAL"),
    # Meta
    ("hour_utc",           "INTEGER"),
    ("weekday",            "INTEGER"),
    ("btc_price_bucket_k", "INTEGER"),
    # Execution
    ("size_requested",      "INTEGER"),
    ("slippage_vs_raw_ask", "REAL"),
    ("slippage_vs_mid",     "REAL"),
    # Position state
    ("cumulative_size_after", "INTEGER"),
    ("position_vwap_after",   "REAL"),
    ("final_position_size",   "INTEGER"),
    ("final_position_vwap",   "REAL"),
]


# ── DB connection helpers ─────────────────────────────────────────────────────

_poly_local    = threading.local()
_ob_local      = threading.local()
_binance_local = threading.local()


def _apply_wal(con: sqlite3.Connection):
    """Enable WAL mode + relaxed sync — allows many workers to read concurrently."""
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")


def _poly_con() -> sqlite3.Connection:
    """Return a thread/process-local read connection to POLY_DB."""
    if not getattr(_poly_local, "con", None):
        con = sqlite3.connect(POLY_DB, check_same_thread=False)
        _apply_wal(con)
        _poly_local.con = con
    return _poly_local.con


def _ob_con() -> sqlite3.Connection | None:
    """Return a thread/process-local read connection to OB_DB, or None if not present."""
    if not os.path.exists(OB_DB):
        return None
    if not getattr(_ob_local, "con", None):
        con = sqlite3.connect(OB_DB, check_same_thread=False)
        _apply_wal(con)
        _ob_local.con = con
    return _ob_local.con


def _binance_con() -> sqlite3.Connection | None:
    """Return a thread/process-local read connection to BINANCE_DB, or None if not present."""
    if not os.path.exists(BINANCE_DB):
        return None
    if not getattr(_binance_local, "con", None):
        con = sqlite3.connect(BINANCE_DB, check_same_thread=False)
        _apply_wal(con)
        _binance_local.con = con
    return _binance_local.con


# ── Data loaders ─────────────────────────────────────────────────────────────

def load_snapshots(market_id: str) -> list[dict]:
    rows = _poly_con().execute("""
        SELECT time, price_up, price_down, btc_price FROM snapshots
        WHERE  market_id = ? ORDER BY time
    """, (market_id,)).fetchall()
    out = []
    for t, pu, pd_, bp in rows:
        dt = parse_ts(t)
        out.append({
            "time":       t,
            "price_up":   pu,
            "price_down": pd_,
            "btc_price":  bp,
            "_dt":        dt,
            "_ms":        parse_ms(t),
        })
    return out


def load_orderbook_lut(market_id: str) -> dict:
    """
    Returns {time_str: {"asks_up": [...], "bids_up": [...],
                         "asks_dn": [...], "bids_dn": [...]}}
    for every snapshot of a market. Returns {} if orderbook_data.db not available.
    Each asks/bids list is [{price, size}, ...].
    """
    try:
        con = _ob_con()
        if con is None:
            return {}
        rows = con.execute(
            "SELECT time, asks_up, bids_up, asks_dn, bids_dn "
            "FROM orderbooks WHERE market_id = ? ORDER BY time",
            (market_id,),
        ).fetchall()
        return {
            r[0]: {
                "asks_up": json.loads(r[1] or "[]"),
                "bids_up": json.loads(r[2] or "[]"),
                "asks_dn": json.loads(r[3] or "[]"),
                "bids_dn": json.loads(r[4] or "[]"),
            }
            for r in rows
        }
    except Exception:
        return {}


# ── Order book helpers ────────────────────────────────────────────────────────

def ob_top_bid(ob_lut: dict, time_key, side: str) -> tuple:
    """
    Best bid (price, size) for the held side at a snapshot, from the orderbook.
    Used by realistic-fill mode: closing/stopping a long SELLS into the bid.
    Returns (None, None) if no orderbook data is available for that snapshot.
    `side` is "UP" or "DN".
    """
    snap = (ob_lut or {}).get(time_key, {})
    bids = snap.get("bids_up" if side == "UP" else "bids_dn", [])
    if not bids:
        return None, None
    top = max(bids, key=lambda b: b["price"])      # best (highest) bid
    return top["price"], top["size"]


def ob_available_size(asks: list, limit_price: float) -> float:
    return sum(a["size"] for a in asks if a["price"] <= limit_price)


def ob_fill_sim(asks: list, limit_price: float, shares_needed: int) -> tuple:
    """
    Walk the ask book to simulate filling `shares_needed` shares at limit_price.
    Fills greedily from cheapest ask upward.

    Returns (filled_shares, avg_fill_price, total_available) where:
      filled_shares   — how many shares actually filled (≤ shares_needed)
      avg_fill_price  — weighted average price paid (0.0 if nothing filled)
      total_available — total size sitting at or below limit_price

    If asks is empty (no OB data for this snapshot) returns (None, None, None)
    to signal "no OB data — fall back to price check".
    """
    if not asks:
        return None, None, None

    eligible = sorted(
        (a for a in asks if a["price"] <= limit_price),
        key=lambda a: a["price"],
    )

    total_avail = sum(a["size"] for a in eligible)
    filled = 0.0
    cost   = 0.0
    for a in eligible:
        take    = min(a["size"], shares_needed - filled)
        filled += take
        cost   += take * a["price"]
        if filled >= shares_needed:
            break

    if filled <= 0:
        return 0, 0.0, total_avail

    return int(min(filled, shares_needed)), cost / filled, total_avail


def ob_sell_fill(bids: list, shares_needed: int) -> tuple:
    """
    Walk the bid book to sell `shares_needed` shares, taking the HIGHEST bids
    first (the mirror of ob_fill_sim, which walks asks for a buy).

    Returns (filled_shares, avg_fill_price, total_available), or
    (None, None, None) when bids is empty (no OB data → caller falls back to
    top-of-book). avg_fill_price is over the filled portion only.
    """
    if not bids:
        return None, None, None

    eligible = sorted(bids, key=lambda b: b["price"], reverse=True)
    total_avail = sum(b["size"] for b in eligible)
    filled = 0.0
    cost   = 0.0
    for b in eligible:
        take    = min(b["size"], shares_needed - filled)
        filled += take
        cost   += take * b["price"]
        if filled >= shares_needed:
            break

    if filled <= 0:
        return 0, 0.0, total_avail

    return int(min(filled, shares_needed)), cost / filled, total_avail


# ── Binance 1s helpers ────────────────────────────────────────────────────────

_live_1s_lock  = threading.Lock()
_live_1s_cache: set = set()

_avg_range_cache: dict[int, float] = {}
_avg_range_lock       = threading.Lock()
_binance_limiter_lock = threading.Lock()
_binance_last = 0.0
BINANCE_MIN_INTERVAL  = 0.25


def _binance_throttle():
    global _binance_last
    with _binance_limiter_lock:
        wait = _binance_last + BINANCE_MIN_INTERVAL - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        _binance_last = time.monotonic()


def _ensure_binance_db_table():
    try:
        con = sqlite3.connect(BINANCE_DB)
        con.execute("""
            CREATE TABLE IF NOT EXISTS btc_1s (
                open_time_ms INTEGER PRIMARY KEY,
                close        REAL
            )
        """)
        con.commit()
        con.close()
    except Exception:
        pass


def _fetch_btc_1s_live(start_ms: int, end_ms: int) -> dict:
    """
    Fetch 1s BTC/USDT klines from Binance for [start_ms, end_ms].
    Pages automatically (1000 candles per request).
    Writes results back to binance_1s.db for future use.
    Returns {open_time_ms: close_price}.
    Only attempts live fetch for data within the last 7 days.
    """
    now_ms = int(time.time() * 1000)
    if start_ms < now_ms - 7 * 24 * 3600 * 1000:
        return {}

    bucket = (start_ms // 60_000, end_ms // 60_000)
    with _live_1s_lock:
        if bucket in _live_1s_cache:
            return {}
        _live_1s_cache.add(bucket)

    result = {}
    cursor = start_ms
    while cursor <= end_ms:
        _binance_throttle()
        try:
            r = requests.get(
                "https://api.binance.com/api/v3/klines",
                params={"symbol": "BTCUSDT", "interval": "1s",
                        "startTime": cursor, "endTime": end_ms, "limit": 1000},
                timeout=10,
            )
            if r.status_code != 200:
                break
            klines = r.json()
            if not klines:
                break
            for k in klines:
                result[int(k[0])] = float(k[4])
            if len(klines) < 1000:
                break
            cursor = int(klines[-1][0]) + 1000
        except Exception:
            break

    if result:
        try:
            _ensure_binance_db_table()
            con = sqlite3.connect(BINANCE_DB)
            con.executemany(
                "INSERT OR IGNORE INTO btc_1s (open_time_ms, close) VALUES (?,?)",
                result.items(),
            )
            con.commit()
            con.close()
        except Exception:
            pass

    return result


def load_btc_lut(start_ms: int, end_ms: int) -> dict:
    result = {}
    try:
        con = _binance_con()
        if con is not None:
            rows = con.execute(
                "SELECT open_time_ms, close FROM btc_1s "
                "WHERE open_time_ms >= ? AND open_time_ms <= ?",
                (start_ms - 5_000, end_ms + 5_000),
            ).fetchall()
            result = {r[0]: r[1] for r in rows}
    except Exception:
        pass

    expected = max(1, (end_ms - start_ms) // 1000)
    if len(result) < expected * 0.5:
        live = _fetch_btc_1s_live(start_ms, end_ms)
        result.update(live)

    return result


def btc_at(ts_ms: int, lut: dict, fallback: float) -> float:
    return lut.get((ts_ms // 1000) * 1000, fallback)


def _ensure_avg_range_table():
    try:
        con = sqlite3.connect(BINANCE_DB)
        con.execute("""
            CREATE TABLE IF NOT EXISTS avg_range_cache (
                window_key INTEGER PRIMARY KEY,
                avg_range  REAL NOT NULL
            )
        """)
        con.commit()
        con.close()
    except Exception:
        pass


def _load_avg_range_db(window_key: int) -> float | None:
    try:
        con = sqlite3.connect(BINANCE_DB)
        row = con.execute(
            "SELECT avg_range FROM avg_range_cache WHERE window_key = ?",
            (window_key,),
        ).fetchone()
        con.close()
        return float(row[0]) if row else None
    except Exception:
        return None


def _save_avg_range_db(window_key: int, val: float):
    try:
        _ensure_avg_range_table()
        con = sqlite3.connect(BINANCE_DB)
        con.execute(
            "INSERT OR REPLACE INTO avg_range_cache (window_key, avg_range) VALUES (?,?)",
            (window_key, val),
        )
        con.commit()
        con.close()
    except Exception:
        pass


def fetch_avg_range(session_start_ms: int) -> float:
    """
    Fetch mean(high-low) of 12 x 5m candles ending just before session_start_ms.
    Cached per 5-minute window in memory and persisted to binance_1s.db so results
    are deterministic across runs even if Binance is rate-limited.
    """
    window_key = (session_start_ms // 300_000) * 300_000
    with _avg_range_lock:
        if window_key in _avg_range_cache:
            return _avg_range_cache[window_key]

    # Check persistent DB cache first — avoids live API call on repeat runs
    cached = _load_avg_range_db(window_key)
    if cached is not None:
        with _avg_range_lock:
            _avg_range_cache[window_key] = cached
        return cached

    _binance_throttle()
    try:
        r = requests.get(
            "https://api.binance.com/api/v3/klines",
            params={"symbol": "BTCUSDT", "interval": "5m",
                    "endTime": session_start_ms, "limit": 13},
            timeout=10,
        )
        if r.status_code == 200:
            klines = r.json()[:-1]
            ranges = [float(k[2]) - float(k[3]) for k in klines]
            val = sum(ranges) / len(ranges) if ranges else 100.0
        else:
            val = 100.0
    except Exception:
        val = 100.0

    # Only persist a real fetch (not the 100.0 fallback) so a transient failure
    # doesn't poison the cache for future runs.
    if val != 100.0:
        _save_avg_range_db(window_key, val)

    with _avg_range_lock:
        _avg_range_cache[window_key] = val
    return val


# ── Utilities ─────────────────────────────────────────────────────────────────

def parse_ts(ts):
    if not ts: return None
    try:
        return datetime.fromisoformat(
            ts.rstrip("Z").split(".")[0]
        ).replace(tzinfo=timezone.utc)
    except Exception:
        return None


def ts_ms(dt) -> int:
    return int(dt.timestamp() * 1000) if dt else 0


def parse_ms(ts) -> int:
    """Epoch milliseconds for an ISO timestamp, preserving sub-second precision.
    parse_ts() truncates the fractional part; the order-latency model needs the
    millisecond digits, so recover them here."""
    dt = parse_ts(ts)
    if not dt:
        return 0
    ms = int(dt.timestamp() * 1000)
    if ts and "." in ts:
        frac = ts.rstrip("Z").split(".", 1)[1]
        frac = (frac + "000")[:3]
        try:
            ms += int(frac)
        except ValueError:
            pass
    return ms


def clean_prices(prices, max_drop=0.35):
    out, last = list(prices), None
    for i, v in enumerate(out):
        if v <= 0:
            if last is not None: out[i] = last
        elif last is not None and last > 0.1 and v < last * (1 - max_drop):
            nxt = next((out[j] for j in range(i+1, len(out)) if out[j] > 0), None)
            if nxt is not None and nxt > last * (1-max_drop):
                out[i] = last; continue
        if out[i] > 0: last = out[i]
    return out


# ── Per-trade feature engineering ─────────────────────────────────────────────

TP_THRESHOLDS = (0.80, 0.85, 0.90, 0.95, 0.98, 0.99)


def _compute_trade_features(tr, entry_idx, snapshots, btc_lut,
                            btc_start, btc_end, start_time, ob_lut, winner):
    """Compute the full set of feature columns for a single entry trade."""
    entry_time  = tr["time"]
    side        = tr["side"]
    entry_price = float(tr["fill"])
    size        = int(tr["size"])
    entry_ms    = ts_ms(entry_time)

    price_key         = "price_up" if side == "UP" else "price_down"
    counter_price_key = "price_down" if side == "UP" else "price_up"

    peak_price    = entry_price
    peak_t_sec    = 0.0
    trough_price  = entry_price
    trough_t_sec  = 0.0
    final_price   = entry_price
    t_above_entry = 0.0
    t_above_95    = 0.0
    t_above_99    = 0.0
    tp_reached    = {th: False for th in TP_THRESHOLDS}

    def _btc_at(ms):
        return btc_lut.get((ms // 1000) * 1000)

    b_now  = _btc_at(entry_ms) or float(tr.get("btc_price") or 0) or btc_start
    b_5s   = _btc_at(entry_ms - 5_000)
    b_15s  = _btc_at(entry_ms - 15_000)
    b_30s  = _btc_at(entry_ms - 30_000)
    vel_5  = (b_now - b_5s)  / 5.0  if b_5s  else 0.0
    vel_15 = (b_now - b_15s) / 15.0 if b_15s else 0.0
    vel_30 = (b_now - b_30s) / 30.0 if b_30s else 0.0

    entry_sign   = 1 if (b_now - btc_start) >= 0 else -1
    crossed_back = 0
    crossback_t  = None

    prev_t = entry_time
    prev_p = entry_price
    for j in range(entry_idx + 1, len(snapshots)):
        s_j  = snapshots[j]
        t_j  = s_j.get("_dt")
        if t_j is None:
            continue
        raw_p = float(s_j.get(price_key) or 0)

        if not crossed_back:
            ms_j = s_j.get("_ms") or 0
            bt = btc_lut.get((ms_j // 1000) * 1000) or float(s_j.get("btc_price") or 0)
            if bt:
                d  = bt - btc_start
                ss = 1 if d > 0 else (-1 if d < 0 else 0)
                if ss != 0 and ss != entry_sign:
                    crossed_back = 1
                    crossback_t  = (t_j - entry_time).total_seconds()

        if raw_p <= 0:
            continue

        dt = (t_j - prev_t).total_seconds()
        if dt > 0:
            if prev_p >= entry_price: t_above_entry += dt
            if prev_p >= 0.95:        t_above_95    += dt
            if prev_p >= 0.99:        t_above_99    += dt

        sec_since = (t_j - entry_time).total_seconds()
        if raw_p > peak_price:
            peak_price, peak_t_sec = raw_p, sec_since
        if raw_p < trough_price:
            trough_price, trough_t_sec = raw_p, sec_since

        for th in TP_THRESHOLDS:
            if not tp_reached[th] and raw_p >= th:
                tp_reached[th] = True

        final_price = raw_p
        prev_t, prev_p = t_j, raw_p

    mae = max(0.0, entry_price - trough_price)

    won_final = None
    w = (winner or "").strip().lower()
    if w in ("up", "down"):
        won_final = (side == "UP") == (w == "up")

    def _pnl_at(th):
        if tp_reached[th]:
            return (th - entry_price) * size
        if won_final is None:
            return 0.0
        return ((1.0 if won_final else 0.0) - entry_price) * size

    tp_pnls = {th: _pnl_at(th) for th in TP_THRESHOLDS}

    flips = 0
    prev_sign = 0
    for j in range(entry_idx):
        s_j = snapshots[j]
        ms_j = s_j.get("_ms") or 0
        if not ms_j: continue
        bt = btc_lut.get((ms_j // 1000) * 1000) or float(s_j.get("btc_price") or 0)
        if not bt: continue
        sign = 1 if (bt - btc_start) > 0 else (-1 if (bt - btc_start) < 0 else 0)
        if sign != 0 and prev_sign != 0 and sign != prev_sign:
            flips += 1
        if sign != 0:
            prev_sign = sign

    btc_dist_at_entry = abs(b_now - btc_start)

    rets = []
    if start_time:
        start_s = ts_ms(start_time) // 1000
        entry_s = entry_ms // 1000
        prev_bt = None
        for sec in range(start_s, entry_s + 1):
            bt = btc_lut.get(sec * 1000)
            if bt is None: continue
            if prev_bt and prev_bt > 0:
                rets.append((bt - prev_bt) / prev_bt)
            prev_bt = bt
    if len(rets) > 1:
        m = sum(rets) / len(rets)
        v = sum((r - m) ** 2 for r in rets) / (len(rets) - 1)
        realized_vol = v ** 0.5
    else:
        realized_vol = 0.0

    btc_move_entry_to_end = (btc_end - b_now) if btc_end else 0.0

    entry_snap = snapshots[entry_idx]
    ob_snap    = (ob_lut or {}).get(entry_snap.get("time"), {}) or {}

    def _best_ask(levels):
        lv = [a for a in levels if a.get("price") and a.get("size")]
        if not lv: return (None, None)
        b = min(lv, key=lambda a: a["price"])
        return (float(b["price"]), float(b["size"]))

    def _best_bid(levels):
        lv = [a for a in levels if a.get("price") and a.get("size")]
        if not lv: return (None, None)
        b = max(lv, key=lambda a: a["price"])
        return (float(b["price"]), float(b["size"]))

    ta_up_p, ta_up_sz = _best_ask(ob_snap.get("asks_up", []))
    tb_up_p, tb_up_sz = _best_bid(ob_snap.get("bids_up", []))
    ta_dn_p, ta_dn_sz = _best_ask(ob_snap.get("asks_dn", []))
    tb_dn_p, tb_dn_sz = _best_bid(ob_snap.get("bids_dn", []))

    spread_up = (ta_up_p - tb_up_p) if (ta_up_p and tb_up_p) else None
    spread_dn = (ta_dn_p - tb_dn_p) if (ta_dn_p and tb_dn_p) else None
    mid_up    = ((ta_up_p + tb_up_p) / 2) if (ta_up_p and tb_up_p) else None
    mid_dn    = ((ta_dn_p + tb_dn_p) / 2) if (ta_dn_p and tb_dn_p) else None

    def _imb(bid_sz, ask_sz):
        if bid_sz is None or ask_sz is None: return None
        tot = bid_sz + ask_sz
        return (bid_sz / tot) if tot > 0 else None

    ob_imb_up = _imb(tb_up_sz, ta_up_sz)
    ob_imb_dn = _imb(tb_dn_sz, ta_dn_sz)

    held_bids = ob_snap.get("bids_up" if side == "UP" else "bids_dn", [])
    depth_95  = sum(float(b["size"]) for b in held_bids
                    if float(b.get("price") or 0) >= 0.95)
    depth_99  = sum(float(b["size"]) for b in held_bids
                    if float(b.get("price") or 0) >= 0.99)

    counter_px = float(entry_snap.get(counter_price_key) or 0) or None

    mid_held    = mid_up if side == "UP" else mid_dn
    raw_ask_at  = float(entry_snap.get(price_key) or 0) or None
    slip_mid    = (entry_price - mid_held)   if mid_held   is not None else None
    slip_raw    = (entry_price - raw_ask_at) if raw_ask_at is not None else None

    hour_utc   = entry_time.hour      if entry_time else None
    weekday    = entry_time.weekday() if entry_time else None
    btc_bucket = int(btc_start // 1000) if btc_start else None

    size_req = int(tr.get("size_requested") or size)

    return {
        "peak_price":            peak_price,
        "peak_t_sec":            peak_t_sec,
        "trough_price":          trough_price,
        "trough_t_sec":          trough_t_sec,
        "time_above_entry_sec":  t_above_entry,
        "time_above_95c_sec":    t_above_95,
        "time_above_99c_sec":    t_above_99,
        "max_adverse_excursion": mae,
        "final_held_price":      final_price,
        "pnl_if_sold_80c":       tp_pnls[0.80],
        "pnl_if_sold_85c":       tp_pnls[0.85],
        "pnl_if_sold_90c":       tp_pnls[0.90],
        "pnl_if_sold_95c":       tp_pnls[0.95],
        "pnl_if_sold_98c":       tp_pnls[0.98],
        "pnl_if_sold_99c":       tp_pnls[0.99],
        "btc_vel_5s":                   vel_5,
        "btc_vel_15s":                  vel_15,
        "btc_vel_30s":                  vel_30,
        "btc_flips_before_entry":       flips,
        "btc_dist_from_start_at_entry": btc_dist_at_entry,
        "session_realized_vol":         realized_vol,
        "btc_crossed_back":             crossed_back,
        "btc_crossback_t_sec":          crossback_t,
        "btc_move_entry_to_end":        btc_move_entry_to_end,
        "spread_up":            spread_up,
        "spread_dn":            spread_dn,
        "mid_up":               mid_up,
        "mid_dn":               mid_dn,
        "top_bid_size_up":      tb_up_sz,
        "top_ask_size_up":      ta_up_sz,
        "top_bid_size_dn":      tb_dn_sz,
        "top_ask_size_dn":      ta_dn_sz,
        "ob_imbalance_up":      ob_imb_up,
        "ob_imbalance_dn":      ob_imb_dn,
        "depth_at_95c":         depth_95,
        "depth_at_99c":         depth_99,
        "counter_token_price":  counter_px,
        "hour_utc":             hour_utc,
        "weekday":              weekday,
        "btc_price_bucket_k":   btc_bucket,
        "size_requested":       size_req,
        "slippage_vs_raw_ask":  slip_raw,
        "slippage_vs_mid":      slip_mid,
    }


def _attach_trade_features(trades, snapshots, btc_lut, btc_start, btc_end,
                           start_time, ob_lut, winner):
    """Compute and merge feature columns into every entry trade (phase > 0) in-place."""
    for tr in trades:
        if tr.get("phase", 0) <= 0:
            continue
        idx = tr.get("_snapshot_idx")
        if idx is None:
            continue
        try:
            feats = _compute_trade_features(
                tr, idx, snapshots, btc_lut, btc_start, btc_end,
                start_time, ob_lut, winner,
            )
            tr.update(feats)
        except Exception:
            pass


# ── Strategy simulation ───────────────────────────────────────────────────────

def simulate(market: dict, snapshots, avg_range: float,
             btc_lut: dict, strategy,
             ob_lut: dict = None, realistic: bool = False) -> dict:
    """
    Run one market simulation using the given strategy instance.
    `strategy` must have an on_tick(ctx: StrategyContext) method.

    realistic=True models execution truthfully: order latency (30ms place,
    +250ms for takers), taker entries filling against the moved ask book,
    maker entries filling at their own limit once the ask crosses, and exits
    selling the whole position by walking the bid book (all with 280ms latency).
    realistic=False keeps the legacy instant-fill behaviour.
    """
    btc_end     = float(market.get("btc_price_end")   or 0)
    start_time  = parse_ts(market.get("start_time"))
    end_time    = parse_ts(market.get("end_time"))
    winner      = (market.get("winner") or "").upper()
    session_dur = ((end_time - start_time).total_seconds()
                   if start_time and end_time else 300.0)

    # Baseline BTC for the momentum signal: the market's recorded start price,
    # else the first BTC price in our own snapshot data. Both come from the same
    # feed as the per-tick price below, so diff = btc_now - btc_start has no
    # cross-source offset.
    btc_start = float(market.get("btc_price_start") or 0)
    if btc_start <= 0:
        for s in snapshots:
            raw = float(s.get("btc_price") or 0)
            if raw > 0:
                btc_start = raw
                break

    safe_margin = MIN_MARGIN_BTC

    def _ffill(key: str) -> list:
        out  = []
        last = 0.0
        for s in snapshots:
            raw = float(s.get(key) or 0)
            if raw > 0:
                last = raw
            out.append(last)
        return out
    up_raw   = _ffill("price_up")
    down_raw = _ffill("price_down")
    btc_raw  = _ffill("btc_price")

    position     = None
    pending      = None
    exit_pending = None      # realistic mode: a taker SELL in flight (latency)
    trades       = []
    phase_log    = {}

    def _close_position(held_price, reason):
        """Close the whole position into `held_price` and return the result dict.
        Reads current loop state (position, t, btc_now, diff, i) live."""
        sl_exit_fee = _fee(position["size"], held_price)
        entry_fees  = sum(float(tr.get("fee") or 0.0) for tr in trades)
        gross_pnl   = (held_price - position["price"]) * position["size"]
        sl_pnl      = gross_pnl - entry_fees - sl_exit_fee
        trades.append({"time": t, "side": position["side"], "fill": held_price,
                       "size": position["size"], "phase": 0,
                       "btc_price": btc_now, "diff": diff, "waited": False,
                       "stop_loss": True, "stop_loss_reason": reason,
                       "_snapshot_idx": i, "fee": sl_exit_fee})
        final_sz = position["size"]
        final_vw = position["price"]
        for _tr in trades:
            _tr.setdefault("final_position_size", final_sz)
            _tr.setdefault("final_position_vwap", final_vw)
        _attach_trade_features(trades, snapshots, btc_lut,
                               btc_start, btc_end, start_time, ob_lut, winner)
        return {"trades": trades, "position": position, "pnl": sl_pnl,
                "result": "STOP_LOSS", "won": False, "market": market,
                "avg_range": avg_range, "safe_margin": safe_margin,
                "phase_log": phase_log, "snapshots": snapshots}

    for i, s in enumerate(snapshots):
        t = s.get("_dt")
        if t is None or end_time is None: continue
        rem = (end_time - t).total_seconds()
        if rem <= 0 or rem > 305: continue

        t_ms    = s.get("_ms") or 0
        # BTC reference comes straight from our own snapshot data (contemporaneous,
        # forward-filled across gaps) — no separate Binance lookup, and no
        # interpolation toward the END price (which would be look-ahead).
        btc_now = btc_raw[i] if btc_raw[i] > 0 else btc_start

        diff           = btc_now - btc_start
        is_significant = abs(diff) >= safe_margin
        target_side    = "UP" if diff > 0 else "DN"
        raw_ask        = up_raw[i] if target_side == "UP" else down_raw[i]

        # A SELL is in flight: once its latency elapses, close into the (by-now
        # moved) bid at this snapshot. Until then, do nothing else.
        if exit_pending and position:
            if t_ms < exit_pending["ready_ms"]:
                continue
            ask_exit = up_raw[i] if position["side"] == "UP" else down_raw[i]
            # SELL the whole position by walking the bid book (highest bids
            # first). Falls back to the top bid, then the ask, if no OB data.
            ob_snap  = (ob_lut or {}).get(s.get("time"), {})
            bids_key = "bids_up" if position["side"] == "UP" else "bids_dn"
            sold, avg_bid, _avail = ob_sell_fill(ob_snap.get(bids_key, []),
                                                 position["size"])
            if avg_bid is None or sold == 0:
                bid_px, _bid_sz = ob_top_bid(ob_lut, s.get("time"), position["side"])
                held_price = bid_px if bid_px is not None else ask_exit
            else:
                held_price = avg_bid
            return _close_position(held_price, exit_pending["reason"])

        if pending:
            # Time-window expiry only applies to the recognised phase buckets
            # (2m/1m/30s). Strategies that use `phase` as a plain entry counter
            # have no window — keep the order alive until it fills or the session
            # ends. (Without this, a deferred taker order would be expired before
            # its 280ms latency elapsed, so such strategies never enter.)
            if pending["phase"] in (120, 60, 30):
                still_valid = (
                    (pending["phase"] == 120 and 60  < rem <= 120) or
                    (pending["phase"] == 60  and 30  < rem <= 60 ) or
                    (pending["phase"] == 30  and 0   < rem <= 30 )
                )
            else:
                still_valid = rem > 0
            if not still_valid or pending["side"] != target_side:
                if phase_log.get(pending["phase"]) != "filled":
                    phase_log[pending["phase"]] = "expired"
                pending = None

        if pending and t_ms >= pending.get("ready_ms", 0):
            # Order has reached the book (latency elapsed, or no latency set).
            ask_pending = up_raw[i] if pending["side"] == "UP" else down_raw[i]
            ob_snap     = (ob_lut or {}).get(s.get("time"), {})
            asks_key    = "asks_up" if pending["side"] == "UP" else "asks_dn"
            lim         = pending["lim_price"]
            shares      = pending["shares"]
            kind        = pending.get("kind")

            fill = actual_size = None
            ob_filled = ob_avg = ob_avail = None
            do_fill = False

            if kind == "taker":
                # Crossing order: take liquidity at the (post-latency) book. The
                # book may have moved during the 280ms — that's the slippage.
                ob_filled, ob_avg, ob_avail = ob_fill_sim(
                    ob_snap.get(asks_key, []), lim, shares)
                if ob_filled is None:                  # no OB data this snapshot
                    if ask_pending <= lim:
                        fill, actual_size = ask_pending, shares
                        ob_filled = ob_avg = ob_avail = None
                        do_fill = True
                    else:                              # price ran past limit → missed
                        phase_log[pending["phase"]] = "expired"; pending = None; continue
                elif ob_filled == 0:                   # nothing ≤ limit → missed
                    phase_log[pending["phase"]] = "expired"; pending = None; continue
                else:
                    fill, actual_size = ob_avg, ob_filled
                    do_fill = True

            elif kind == "maker":
                # Resting bid: fills only once the ask crosses down to our price,
                # and we get our own limit price (we provided the liquidity).
                if ask_pending <= lim:
                    asks = ob_snap.get(asks_key, [])
                    if not asks:                       # no OB data → assume full fill
                        fill, actual_size = lim, shares
                        do_fill = True
                    else:
                        avail       = ob_available_size(asks, lim)
                        actual_size = int(min(shares, avail))
                        if actual_size > 0:
                            fill = lim
                            ob_filled, ob_avg, ob_avail = actual_size, lim, avail
                            do_fill = True
                        # else: crossed but no size yet → keep resting

            else:
                # Non-realistic resting order (original book-walk behaviour).
                if ask_pending <= lim:
                    ob_filled, ob_avg, ob_avail = ob_fill_sim(
                        ob_snap.get(asks_key, []), lim, shares)
                    if ob_filled is None:
                        fill, actual_size = ask_pending, shares
                        ob_filled = ob_avg = ob_avail = None
                        do_fill = True
                    elif ob_filled == 0:
                        pending = None; continue
                    else:
                        fill, actual_size = ob_avg, ob_filled
                        do_fill = True

            if do_fill:
                if position is None:
                    position = {"side": pending["side"], "price": fill,
                                "size": actual_size, "entry_btc_diff": diff}
                else:
                    old_sz, old_pr = position["size"], position["price"]
                    new_sz = old_sz + actual_size
                    position = {"side": position["side"],
                                "price": (old_sz*old_pr + actual_size*fill) / new_sz,
                                "size": new_sz,
                                "entry_btc_diff": position.get("entry_btc_diff", diff)}
                phase_log[pending["phase"]] = "filled"
                trades.append({"time": t, "side": pending["side"], "fill": fill,
                               "size": actual_size, "phase": pending["phase"],
                               "btc_price": btc_now, "diff": diff, "waited": True,
                               "ob_avail": ob_avail, "ob_fill": ob_filled, "ob_avg": ob_avg,
                               "_snapshot_idx": i, "size_requested": pending["shares"],
                               "cumulative_size_after": position["size"],
                               "position_vwap_after":   position["price"],
                               "fee": _fee(actual_size, fill)})
                pending = None
                continue

        # Held-side bid book for this snapshot — what a SELL would fill against.
        held_bids = []
        if position:
            ob_snap_now = (ob_lut or {}).get(s.get("time"), {})
            held_bids   = ob_snap_now.get(
                "bids_up" if position["side"] == "UP" else "bids_dn", [])

        ctx = StrategyContext(
            time_remaining=rem, price_up=up_raw[i], price_down=down_raw[i],
            btc_diff=diff, avg_range=avg_range, is_significant=is_significant,
            target_side=target_side, raw_ask=raw_ask,
            position=position, pending=pending, phase_log=dict(phase_log),
            held_bids=held_bids,
        )
        strategy.on_tick(ctx)

        if ctx._exit and position:
            if realistic:
                # A SELL is a taker order: it reaches the book after 280ms and
                # fills against the (by-then moved) bid. Defer to that snapshot.
                exit_pending = {"ready_ms": t_ms + PLACE_LATENCY_MS + TAKER_LATENCY_MS,
                                "reason": ctx._exit_reason}
                continue
            # Non-realistic: close instantly at the ask.
            held_price = up_raw[i] if position["side"] == "UP" else down_raw[i]
            return _close_position(held_price, ctx._exit_reason)

        if ctx._cancel and pending:
            if phase_log.get(pending["phase"]) != "filled":
                phase_log[pending["phase"]] = "expired"
            pending = None

        if pending: continue

        if ctx._buy:
            buy_side, buy_lim, buy_shares, buy_phase = ctx._buy
            ask_b = up_raw[i] if buy_side == "UP" else down_raw[i]

            if realistic:
                # Classify against the current book: crossing it = taker (+250ms),
                # resting below it = maker. Every order also eats a 30ms placement
                # delay. The order then lives as `pending` and fills once its
                # ready_ms is reached (see the pending-resolution block above).
                kind    = "taker" if ask_b <= buy_lim else "maker"
                latency = PLACE_LATENCY_MS + (TAKER_LATENCY_MS if kind == "taker" else 0)
                phase_log[buy_phase] = "pending"
                pending = {"phase": buy_phase, "lim_price": buy_lim,
                           "side": buy_side, "shares": buy_shares,
                           "kind": kind, "ready_ms": t_ms + latency}
                continue

            if ask_b <= buy_lim:
                ob_snap  = (ob_lut or {}).get(s.get("time"), {})
                asks_key = "asks_up" if buy_side == "UP" else "asks_dn"
                ob_filled, ob_avg, ob_avail = ob_fill_sim(
                    ob_snap.get(asks_key, []), buy_lim, buy_shares)

                if ob_filled is None:
                    fill        = ask_b
                    actual_size = buy_shares
                    ob_filled = ob_avg = ob_avail = None
                elif ob_filled == 0:
                    phase_log[buy_phase] = "pending"
                    pending = {"phase": buy_phase, "lim_price": buy_lim,
                               "side": buy_side, "shares": buy_shares}
                    continue
                else:
                    fill        = ob_avg
                    actual_size = ob_filled

                if position is None:
                    position = {"side": buy_side, "price": fill,
                                "size": actual_size, "entry_btc_diff": diff}
                else:
                    old_sz, old_pr = position["size"], position["price"]
                    new_sz = old_sz + actual_size
                    position = {"side": position["side"],
                                "price": (old_sz*old_pr + actual_size*fill) / new_sz,
                                "size": new_sz,
                                "entry_btc_diff": position.get("entry_btc_diff", diff)}
                phase_log[buy_phase] = "filled"
                trades.append({"time": t, "side": buy_side, "fill": fill,
                               "size": actual_size, "phase": buy_phase,
                               "btc_price": btc_now, "diff": diff, "waited": False,
                               "ob_avail": ob_avail, "ob_fill": ob_filled, "ob_avg": ob_avg,
                               "_snapshot_idx": i, "size_requested": buy_shares,
                               "cumulative_size_after": position["size"],
                               "position_vwap_after":   position["price"],
                               "fee": _fee(actual_size, fill)})
            else:
                phase_log[buy_phase] = "pending"
                pending = {"phase": buy_phase, "lim_price": buy_lim,
                           "side": buy_side, "shares": buy_shares}

    if pending and phase_log.get(pending["phase"]) == "pending":
        phase_log[pending["phase"]] = "expired"

    raw_winner = (market.get("winner") or "").strip().lower()
    if position and raw_winner in ("up", "down"):
        won        = (position["side"] == "UP") == (raw_winner == "up")
        entry_fees = sum(float(tr.get("fee") or 0.0) for tr in trades)
        pnl        = ((1.0 if won else 0.0) - position["price"]) * position["size"] - entry_fees
        result     = "WIN" if won else "LOSS"
    elif not trades:
        won, pnl, result = None, 0.0, "NO_TRADE"
    else:
        won, pnl, result = None, 0.0, "UNSETTLED"

    final_sz = position["size"] if position else 0
    final_vw = position["price"] if position else None
    for _tr in trades:
        _tr.setdefault("final_position_size", final_sz)
        _tr.setdefault("final_position_vwap", final_vw)

    _attach_trade_features(trades, snapshots, btc_lut, btc_start, btc_end,
                           start_time, ob_lut, winner)

    return {"trades": trades, "position": position, "pnl": pnl,
            "result": result, "won": won, "market": market,
            "avg_range": avg_range, "safe_margin": safe_margin,
            "phase_log": phase_log, "snapshots": snapshots}


# ── Subprocess worker ─────────────────────────────────────────────────────────

def _process_market(market: dict, strategy_path: str) -> dict:
    """Module-level worker — picklable for ProcessPoolExecutor."""
    mid        = market["market_id"]
    start_t    = parse_ts(market.get("start_time"))
    end_t      = parse_ts(market.get("end_time"))
    start_ms   = ts_ms(start_t)
    end_ms_val = ts_ms(end_t)

    avg_range = fetch_avg_range(start_ms) if start_ms else 100.0
    snapshots = load_snapshots(mid)
    btc_lut   = load_btc_lut(start_ms, end_ms_val) if start_ms else {}
    ob_lut    = load_orderbook_lut(mid)

    strategy_mod = _import_strategy(strategy_path)
    strategy     = strategy_mod.Strategy()

    # Realistic-fill mode is toggled via env var so it propagates to spawned
    # subprocess workers (os.environ is inherited by the pool).
    realistic = os.environ.get("PR_REALISTIC") == "1"
    result = simulate(market, snapshots, avg_range, btc_lut, strategy, ob_lut,
                      realistic=realistic)
    result.pop("snapshots", None)
    return result

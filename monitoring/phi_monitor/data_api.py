"""Data API v2 chart adapter. No fallback to retired CLOB routes or coarser data."""
import math
import urllib.parse

from . import net

VERSION = "data-api-v2/1"
BASE = "https://data-api.polymarket.com/v2"
WINDOW = 14 * 86400


def price_history(token_id, start=None, end=None, fidelity=60, *, get_json=None, max_pages=300):
    """Return complete chart observations as {t, p, resolution_seconds}.

    fidelity retains the callers' unit (minutes). Resolution-zero terminal points
    are excluded: they can be live ticks or settlement clamped to a past end.
    A chart observation is not an executable quote or proof of local availability.
    """
    if not isinstance(token_id, (str, int)) or not str(token_id).isascii() or not str(token_id).isdigit():
        raise ValueError("token_id must be a decimal id")
    if type(fidelity) is not int or fidelity < 1 or type(max_pages) is not int or max_pages < 1:
        raise ValueError("fidelity and max_pages must be positive integers")
    for bound in (start, end):
        if bound is not None and (type(bound) is not int or bound <= 0):
            raise ValueError("price bounds must be positive epoch seconds")
    if end is not None and (start is None or end <= start):
        raise ValueError("end requires start < end")
    get_json = get_json or net.get_json
    windows = ([{"interval": "max"}] if start is None else [{"start": start}] if end is None else
               [{"start": a, "end": min(end, a + WINDOW)} for a in range(start, end, WINDOW)])
    points, calls = {}, 0
    for window in windows:
        cursor, visited = None, set()
        while True:
            if calls >= max_pages:
                raise net.SourceError("price history page limit; incomplete chart refused")
            query = {"token_id": str(token_id), "bucket_seconds": fidelity * 60, **window}
            if cursor is not None:
                query["cursor"] = cursor
            data, following = net.cursor_page(get_json(f"{BASE}/prices-history?{urllib.parse.urlencode(query)}"), "prices-history")
            calls += 1
            for row in data:
                t, p, resolution = row.get("timestamp"), row.get("price"), row.get("resolution_seconds")
                if (type(t) is not int or t <= 0 or type(p) not in (int, float) or not math.isfinite(p)
                        or not 0 <= p <= 1 or type(resolution) is not int or resolution < 0):
                    raise net.SourceError("invalid v2 price observation")
                if resolution == 0:
                    # shortcut: zero conflates ticks and settlement, upgrade when point kind/availability is explicit.
                    continue
                if resolution > fidelity * 60:
                    raise net.SourceError("price resolution is coarser than requested")
                if (start is not None and t < start) or (end is not None and t > end):
                    raise net.SourceError("price observation outside requested window")
                point = {"t": t, "p": p, "resolution_seconds": resolution}
                if t in points and points[t] != point:
                    raise net.SourceError("conflicting price observations at one timestamp")
                points[t] = point
            if following is None:
                break
            if following in visited:
                raise net.SourceError("repeated prices-history cursor")
            visited.add(following)
            cursor = following
    return [points[t] for t in sorted(points)]

"""HTTP GET/POST JSON with retries, exponential backoff, polite rate limit, gzip. Read-only public endpoints only."""
import json, time, gzip, random, threading, urllib.request, urllib.error, urllib.parse
from .config import CFG
_LAST = {'t': 0.0}; _L = threading.Lock()
STATS = {'calls': 0, 'errors': 0, 'retries': 0}
ALLOWED_HOSTS = {'gamma-api.polymarket.com', 'data-api.polymarket.com', 'clob.polymarket.com', 'polygon-bor-rpc.publicnode.com', 'polygon.gateway.tenderly.co',
                 'news.google.com', 'export.arxiv.org', 'api.github.com', 'raw.githubusercontent.com', 'hn.algolia.com', 'docs.polymarket.com'}
class HttpError(Exception):
    def __init__(self, code, msg): super().__init__(f'HTTP {code}: {msg}'); self.code = code
_COOLDOWN = {}


def _wait(host, check):
    while True:
        check()
        with _L:
            now = time.monotonic()
            gap = max(CFG['http']['min_interval_s'] - (now - _LAST['t']), _COOLDOWN.get(host, 0) - now)
            if gap <= 0:
                _LAST['t'] = now
                return
        time.sleep(min(gap, 0.25))


def _cooldown(host, header):
    if not header:
        return
    try:
        try:
            delay = int(header)
        except ValueError:
            from email.utils import parsedate_to_datetime
            delay = parsedate_to_datetime(header).timestamp() - time.time()
    except (ValueError, TypeError, OverflowError):
        return
    with _L:
        _COOLDOWN[host] = max(_COOLDOWN.get(host, 0), time.monotonic() + min(300, max(0, delay)))


def request(url, params=None, data=None, accept='application/json', raw=False):
    if params:
        url = url + ('&' if '?' in url else '?') + urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
    host = urllib.parse.urlparse(url).hostname
    if host not in ALLOWED_HOSTS: raise HttpError(0, f'host not allowed: {host}')
    body = json.dumps(data).encode() if data is not None else None
    from . import batch
    last = None
    for attempt in range(CFG['http']['max_retries'] + 1):
        _wait(host, batch.check)
        remaining = batch.http_attempt()
        timeout = CFG['http']['timeout_s'] if remaining is None else min(remaining, CFG['http']['timeout_s'])
        STATS['calls'] += 1
        req = urllib.request.Request(url, data=body, headers={'User-Agent': CFG['http']['user_agent'], 'Accept': accept,
                                     'Accept-Encoding': 'gzip', **({'Content-Type': 'application/json'} if body else {})})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                if remaining is None:
                    b = r.read()
                    if r.headers.get('Content-Encoding') == 'gzip':
                        b = gzip.decompress(b)
                else:
                    import io
                    ceiling = 8 * 2 ** 20
                    b = r.read(ceiling + 1)
                    if len(b) > ceiling:
                        raise HttpError(0, 'batch response exceeds 8 MiB')
                    if r.headers.get('Content-Encoding') == 'gzip':
                        with gzip.GzipFile(fileobj=io.BytesIO(b)) as decoded:
                            b = decoded.read(ceiling + 1)
                        if len(b) > ceiling:
                            raise HttpError(0, 'batch decompressed response exceeds 8 MiB')
                    batch.check()
                return b if raw else json.loads(b)
        except batch.LimitReached:
            raise
        except urllib.error.HTTPError as e:
            last = HttpError(e.code, e.read(300))
            if e.code == 429:
                _cooldown(host, e.headers.get('Retry-After'))
            if e.code not in (429, 500, 502, 503, 504): STATS['errors'] += 1; raise last
        except Exception as e:
            last = HttpError(-1, f'{type(e).__name__}: {e}')
        if attempt < CFG['http']['max_retries']:
            STATS['retries'] += 1
            delay = min(60, (2 ** attempt) + random.random())
            time.sleep(delay if remaining is None else min(delay, remaining))
    STATS['errors'] += 1
    raise last
def get(url, params=None, **kw): return request(url, params=params, **kw)
def rpc(method, params):
    from . import batch
    errs = []
    for ep in CFG['apis']['polygon_rpc']:
        try:
            r = request(ep, data={'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params})
            if 'error' in r: errs.append(str(r['error'])[:200]); continue
            return r['result']
        except batch.LimitReached: raise
        except Exception as e: errs.append(str(e)[:200])
    raise HttpError(-2, 'rpc failed: ' + ' | '.join(errs))

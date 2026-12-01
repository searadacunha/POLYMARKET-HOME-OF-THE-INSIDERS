"""HTTP GET/POST JSON with retries, exponential backoff, polite rate limit, gzip. Read-only public endpoints only."""
import json, time, gzip, random, threading, urllib.request, urllib.error, urllib.parse
from .config import CFG
_LAST = {'t': 0.0}; _L = threading.Lock()
STATS = {'calls': 0, 'errors': 0, 'retries': 0}
ALLOWED_HOSTS = {'gamma-api.polymarket.com', 'data-api.polymarket.com', 'clob.polymarket.com', 'polygon-bor-rpc.publicnode.com', 'polygon.gateway.tenderly.co',
                 'news.google.com', 'export.arxiv.org', 'api.github.com', 'raw.githubusercontent.com', 'hn.algolia.com', 'docs.polymarket.com'}
class HttpError(Exception):
    def __init__(self, code, msg): super().__init__(f'HTTP {code}: {msg}'); self.code = code
def _wait():
    with _L:
        gap = CFG['http']['min_interval_s'] - (time.time() - _LAST['t'])
        if gap > 0: time.sleep(gap)
        _LAST['t'] = time.time()
def request(url, params=None, data=None, accept='application/json', raw=False):
    if params:
        url = url + ('&' if '?' in url else '?') + urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
    host = urllib.parse.urlparse(url).hostname
    if host not in ALLOWED_HOSTS: raise HttpError(0, f'host not allowed: {host}')
    body = json.dumps(data).encode() if data is not None else None
    last = None
    for attempt in range(CFG['http']['max_retries'] + 1):
        _wait(); STATS['calls'] += 1
        req = urllib.request.Request(url, data=body, headers={'User-Agent': CFG['http']['user_agent'], 'Accept': accept,
                                     'Accept-Encoding': 'gzip', **({'Content-Type': 'application/json'} if body else {})})
        try:
            with urllib.request.urlopen(req, timeout=CFG['http']['timeout_s']) as r:
                b = r.read()
                if r.headers.get('Content-Encoding') == 'gzip': b = gzip.decompress(b)
                return b if raw else json.loads(b)
        except urllib.error.HTTPError as e:
            last = HttpError(e.code, e.read()[:300])
            if e.code not in (429, 500, 502, 503, 504): STATS['errors'] += 1; raise last
        except Exception as e:
            last = HttpError(-1, f'{type(e).__name__}: {e}')
        STATS['retries'] += 1
        time.sleep(min(60, (2 ** attempt) + random.random()))
    STATS['errors'] += 1
    raise last
def get(url, params=None, **kw): return request(url, params=params, **kw)
def rpc(method, params):
    errs = []
    for ep in CFG['apis']['polygon_rpc']:
        try:
            r = request(ep, data={'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params})
            if 'error' in r: errs.append(str(r['error'])[:200]); continue
            return r['result']
        except Exception as e: errs.append(str(e)[:200])
    raise HttpError(-2, 'rpc failed: ' + ' | '.join(errs))

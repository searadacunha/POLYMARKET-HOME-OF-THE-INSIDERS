"""Append-only, hash-chained prediction journal (paper trading). Each line commits to the previous line's hash."""
import json, hashlib
from .config import JOURNAL
F = JOURNAL / 'predictions.jsonl'
def _last_hash():
    if not F.exists() or F.stat().st_size == 0: return '0' * 64
    with open(F, 'rb') as fh:
        fh.seek(max(0, F.stat().st_size - 8192)); tail = fh.read().decode().strip().splitlines()
    return json.loads(tail[-1])['hash']
def append(record):
    prev = _last_hash()
    body = json.dumps(record, sort_keys=True, separators=(',', ':'), ensure_ascii=False)
    h = hashlib.sha256((prev + body).encode()).hexdigest()
    with open(F, 'a') as fh: fh.write(json.dumps({'prev': prev, 'hash': h, 'record': record}, sort_keys=True, ensure_ascii=False) + '\n')
    return h
def verify(path=None):
    p = path or F
    if not p.exists(): return {'ok': True, 'lines': 0}
    prev = '0' * 64; n = 0
    with open(p) as fh:
        for line in fh:
            o = json.loads(line); n += 1
            body = json.dumps(o['record'], sort_keys=True, separators=(',', ':'), ensure_ascii=False)
            if o['prev'] != prev or hashlib.sha256((prev + body).encode()).hexdigest() != o['hash']:
                return {'ok': False, 'lines': n, 'broken_at': n}
            prev = o['hash']
    return {'ok': True, 'lines': n, 'head': prev}

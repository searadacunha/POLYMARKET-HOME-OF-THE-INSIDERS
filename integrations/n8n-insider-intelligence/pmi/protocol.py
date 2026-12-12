"""Gmail protocol polymarket-n8n/1: subject/body parsing, provenance, strict schema, chain, de-duplication, outbox."""
import json, re, hashlib, math, secrets, email.utils
import jsonschema
from .config import CFG, ROOT
from . import db
PROTOCOL = CFG['protocol']
PREFIX = CFG['subject_prefix']
TYPES = ['BOOTSTRAP', 'MISSION', 'RESULTS', 'ALERT', 'VALIDATION', 'ERROR', 'DAILY_REPORT', 'WEEKLY_REPORT', 'STORAGE_REPORT']
BEGIN, END = '-----BEGIN POLYMARKET_N8N_JSON-----', '-----END POLYMARKET_N8N_JSON-----'
MISSION_ID = {'type': 'string', 'pattern': '^PM-[0-9]{8}-[A-Z0-9]{3,16}$'}
VERDICTS = ['NO_EDGE_VALIDATED', 'INSUFFICIENT_EVIDENCE', 'DATA_LEAKAGE_DETECTED', 'NON_REPRODUCIBLE', 'FALSE_POSITIVE_PATTERN',
            'PROMISING_UNVALIDATED', 'OUT_OF_SAMPLE_VALIDATED', 'PROSPECTIVELY_VALIDATED']
CASE_VERDICTS = ['VERIFIED', 'PARTIALLY_VERIFIED', 'REFUTED', 'INSUFFICIENT_DATA', 'NON_PREDICTIVE', 'POTENTIALLY_PREDICTIVE']
FORBIDDEN_PATTERNS = [r'\bimport\s', r'eval\s*\(', r'exec\s*\(', r'subprocess', r'\$\(', r'`', r'#!/', r'\brm\s+-', r'\bcurl\s',
    r'\bwget\s', r'/Volumes', r'PHI-Data', r'os\.system', r'__\w+__', r'private[_ ]?key', r'BEGIN [A-Z ]*PRIVATE KEY', r'\bsudo\b',
    r'\bbash\b', r'\bsh -c', r'powershell', r'<script', r'sendTransaction', r'eth_sendRawTransaction', r'\bpython3?\s+-c']
def mission_schema():
    from .ops import OPS
    step_id = {'type': 'string', 'pattern': '^S[0-9]{1,3}$'}
    step = {'type': 'object', 'additionalProperties': False, 'required': ['step_id', 'operation', 'params'],
            'properties': {'step_id': step_id, 'operation': {'type': 'string'}, 'params': {'type': 'object'},
                           'purpose': {'type': 'string', 'maxLength': 500},
                           'hypothesis_id': {'type': ['string', 'null'], 'pattern': '^H-[A-Z0-9-]{1,30}$'},
                           'depends_on': {'type': 'array', 'maxItems': 32, 'uniqueItems': True, 'items': step_id},
                           'max_requests': {'type': 'integer', 'minimum': 1, 'maximum': 512}},
            'oneOf': [{'properties': {'operation': {'const': name}, 'params': op['params']}} for name, op in OPS.items()]}
    budget_maxima = {'max_concurrency': (1, 8), 'max_requests': (0, 2048), 'max_wall_s': (1, 3300), 'max_step_cpu_s': (1, 120)}
    batch = {'type': 'object', 'additionalProperties': False, 'required': list(budget_maxima),
             'properties': {key: {'type': 'integer', 'minimum': lower, 'maximum': upper}
                            for key, (lower, upper) in budget_maxima.items()}}
    scalar = {'type': ['string', 'number', 'integer', 'boolean', 'null']}
    return {'$schema': 'https://json-schema.org/draft/2020-12/schema', '$id': 'polymarket-n8n/1/mission', 'title': 'POLYMARKET-N8N MISSION',
        'type': 'object', 'additionalProperties': False,
        'required': ['protocol', 'type', 'mission_id', 'cycle_id', 'status', 'created_utc', 'objective', 'dataset', 'method',
                     'parameters', 'success_criteria', 'steps', 'github_ref', 'results', 'previous_mission_id'],
        'if': {'required': ['batch']},
        'else': {'properties': {'steps': {'maxItems': 20, 'items': {'not': {'anyOf': [
            {'required': ['depends_on']}, {'required': ['max_requests']}]}}}}},
        'properties': {
            'protocol': {'const': PROTOCOL}, 'type': {'const': 'MISSION'}, 'mission_id': MISSION_ID,
            'cycle_id': {'type': 'integer', 'minimum': 1, 'maximum': 10000}, 'status': {'enum': ['NEW', 'CANCEL']},
            'previous_mission_id': {'anyOf': [MISSION_ID, {'type': 'null'}]},
            'in_reply_to': {'anyOf': [{'type': 'null'}, {'type': 'object', 'additionalProperties': False,
                'required': ['mission_id', 'cycle_id', 'result_id'], 'properties': {'mission_id': MISSION_ID,
                'cycle_id': {'type': 'integer', 'minimum': 1}, 'result_id': {'type': 'string', 'pattern': '^R-[0-9a-f]{24}$'}}}]},
            'created_utc': {'type': 'string', 'pattern': '^20[0-9]{2}-[01][0-9]-[0-3][0-9]T[0-2][0-9]:[0-5][0-9](:[0-5][0-9])?Z$'},
            'objective': {'type': 'string', 'minLength': 5, 'maxLength': 2000},
            'dataset': {'type': 'object', 'additionalProperties': False, 'required': ['id', 'description'],
                        'properties': {'id': {'type': 'string', 'maxLength': 120}, 'description': {'type': 'string', 'maxLength': 1000}}},
            'method': {'type': 'string', 'maxLength': 2000},
            'parameters': {'type': 'object', 'maxProperties': 30, 'additionalProperties': {'anyOf': [scalar, {'type': 'array', 'maxItems': 50, 'items': scalar}]}},
            'success_criteria': {'type': 'array', 'minItems': 1, 'maxItems': 10, 'items': {'type': 'string', 'maxLength': 500}},
            'steps': {'type': 'array', 'maxItems': 60, 'items': step},
            'batch': batch,
            'hypotheses': {'type': 'array', 'maxItems': 20, 'items': {'type': 'object', 'additionalProperties': False,
                'required': ['id', 'action', 'statement'], 'properties': {'id': {'type': 'string', 'pattern': '^H-[A-Z0-9-]{1,30}$'},
                'action': {'enum': ['OPEN', 'UPDATE', 'CLOSE']}, 'statement': {'type': 'string', 'maxLength': 1500},
                'control_group': {'type': 'string', 'maxLength': 800}, 'invalidation_criteria': {'type': 'string', 'maxLength': 800},
                'verdict': {'enum': VERDICTS + CASE_VERDICTS + [None]}, 'note': {'type': 'string', 'maxLength': 1500}}}},
            'github_ref': {'type': ['string', 'null'], 'maxLength': 300},
            'results': {'type': 'null'},
            'auth': {'type': 'object', 'additionalProperties': False, 'properties': {'hmac_sha256': {'type': 'string', 'pattern': '^[0-9a-f]{64}$'}}},
        }}
def canonical(o): return json.dumps(o, sort_keys=True, separators=(',', ':'), ensure_ascii=False)
def sha256(s): return hashlib.sha256(s.encode() if isinstance(s, str) else s).hexdigest()
def subject(type_, **kv):
    parts = [PREFIX, type_] + [f'{k}={v}' for k, v in kv.items() if v is not None]
    return ' '.join(parts)
def parse_subject(s):
    s = (s or '').strip()
    s = re.sub(r'^((re|fwd|fw|tr)\s*:\s*)+', '', s, flags=re.I)
    if not s.startswith(PREFIX): return None
    rest = s[len(PREFIX):].strip().split()
    if not rest or rest[0] not in TYPES: return None
    kv = dict(p.split('=', 1) for p in rest[1:] if '=' in p)
    return {'type': rest[0], **kv}
def body_block(obj, preface=''):
    return (preface.strip() + '\n\n' if preface else '') + BEGIN + '\n' + json.dumps(obj, ensure_ascii=False, indent=1) + '\n' + END + '\n'
def extract_block(text):
    if not text: return None, 'NO_BODY'
    i = text.find(BEGIN); j = text.find(END)
    if i < 0 or j < 0 or j < i: return None, 'NO_JSON_BLOCK'
    if text.count(BEGIN) != 1: return None, 'MULTIPLE_JSON_BLOCKS'
    raw = text[i + len(BEGIN):j].strip()
    if len(raw.encode()) > 64000: return None, 'BLOCK_TOO_LARGE'
    def unique_pairs(pairs):
        obj = {}
        for key, value in pairs:
            if key in obj:
                raise ValueError(f'duplicate JSON key: {key}')
            obj[key] = value
        return obj

    def finite(token):
        value = float(token)
        if not math.isfinite(value):
            raise ValueError('non-finite JSON number')
        return value

    try: return json.loads(raw, object_pairs_hook=unique_pairs, parse_float=finite, parse_constant=finite), None
    except Exception as e: return None, f'JSON_INVALID: {e}'
def forbidden(raw):
    for p in FORBIDDEN_PATTERNS:
        if re.search(p, raw, flags=re.I): return p
    return None
def _hdr(item, name):
    h = item.get('headers') or {}
    if isinstance(h, dict):
        for k, v in h.items():
            if k.lower() == name.lower(): return v if isinstance(v, str) else str(v)
    for k in (name, name.lower()):
        v = item.get(k)
        if isinstance(v, dict) and 'value' in v: return v.get('text') or v.get('value')
        if isinstance(v, str): return v
    return None
def _addr(v):
    if isinstance(v, dict):
        vals = v.get('value')
        if isinstance(vals, list) and vals: return (vals[0].get('address') or '').lower()
        v = v.get('text')
    return (email.utils.parseaddr(v or '')[1] or '').lower()
def provenance(item):
    """n8n Gmail Trigger item (simple=false). Requires From=owner, Reply-To absent/owner, no failed auth results, SENT label from API."""
    sender = _addr(item.get('from') or _hdr(item, 'from'))
    allowed = [a.lower() for a in CFG['allowed_senders']]
    if sender not in allowed: return False, 'SENDER_NOT_ALLOWED', sender
    rt = item.get('replyTo') or _hdr(item, 'reply-to')
    if rt and _addr(rt) not in allowed: return False, 'REPLY_TO_MISMATCH', sender
    ar = (_hdr(item, 'authentication-results') or '').lower()
    if re.search(r'(dkim|spf|dmarc)=(fail|softfail|permerror)', ar): return False, 'AUTH_RESULTS_FAIL', sender
    labels = item.get('labelIds') or []
    if 'SENT' not in labels: return False, 'PROVENANCE_INSUFFICIENT', sender
    return True, 'OK', sender
def text_of(item):
    t = item.get('text') or item.get('textPlain') or item.get('snippet') or ''
    if not t and item.get('html'): t = re.sub(r'<[^>]+>', '\n', item['html'])
    return t
def new_result_id(): return 'R-' + secrets.token_hex(12)
def outbox_put(type_, subj, obj=None, preface='', dedupe_key=None, to=None, text=None):
    body = text if text is not None else body_block(obj, preface)
    if len(body.encode()) > CFG['gmail']['body_max_bytes']:
        if type_ == 'RESULTS':
            raise ValueError('RESULTS email must contain a complete JSON block')
        body = body.encode()[:CFG['gmail']['body_max_bytes'] - 200].decode('utf-8', 'ignore') + '\n[TRONQUÉ]\n'
    from .secrets_guard import scrub
    body = scrub(body); subj = scrub(subj)
    with db.LOCK:
        if dedupe_key and db.q("SELECT 1 FROM outbox WHERE dedupe_key=?", [dedupe_key]):
            return None
        mid = 'O-' + secrets.token_hex(8)
        db.q("INSERT INTO outbox VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", [mid, type_, subj, body, to or CFG['result_recipient'],
             'PENDING', db.now_utc(), None, None, 0, None, dedupe_key])
    return mid


def lease_outbox(limit, now=None):
    """Count every lease attempt in the Lisbon calendar day before handing it to n8n."""
    from datetime import datetime, timezone
    from zoneinfo import ZoneInfo
    now = db.now_ts() if now is None else now
    local = datetime.fromtimestamp(now, ZoneInfo('Europe/Lisbon'))
    start_utc = local.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
    key = 'gmail.leases.' + local.date().isoformat()
    with db.transaction():
        used = db.get_cp(key)
        if used is None:
            # Account for messages sent/leased today before an upgrade.
            used = db.q("SELECT count(*) FROM outbox WHERE sent_utc>=?", [db.ts_utc(start_utc.timestamp())])[0][0]
        used = int(used)
        cap = min(40, CFG['gmail']['max_outbox_per_day'])
        limit = min(max(0, cap - used), max(0, limit))
        db.q("UPDATE outbox SET status='PENDING' WHERE status='LEASED' AND sent_utc<?", [db.ts_utc(now - 900)])
        msgs = db.qd("""SELECT msg_id, type, subject, body, to_addr AS "to" FROM outbox
                        WHERE status IN ('PENDING','HOLD_DAILY_CAP') ORDER BY created_utc, msg_id LIMIT ?""", [limit])
        for message in msgs:
            db.q("UPDATE outbox SET status='LEASED', sent_utc=? WHERE msg_id=?", [db.ts_utc(now), message['msg_id']])
        db.set_cp(key, used + len(msgs))
        return msgs

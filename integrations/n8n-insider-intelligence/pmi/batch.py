"""Bounded deterministic mission batches. Worker threads prepare, the runner commits."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import json
import math
import os
import resource
import sys
import threading
import time

from . import analysis, db, protocol
from .config import CFG, DB_PATH, PAUSE_FLAG
from .ops import OPS

LOCAL = threading.local()
MIB = 2 ** 20


class LimitReached(RuntimeError):
    pass


def validate(mission):
    steps = mission['steps']
    graph = {step['step_id']: step.get('depends_on', []) for step in steps}
    if len(graph) != len(steps):
        raise ValueError('duplicate step_id')
    if 'batch' not in mission:
        if any('depends_on' in step or 'max_requests' in step for step in steps):
            raise ValueError('depends_on and max_requests require batch')
        return
    total = 0
    for step in steps:
        name = step['operation']
        if not OPS[name].get('batch'):
            raise ValueError(f'{name} is unavailable in batch mode')
        requests = step.get('max_requests', 0)
        if bool(requests) != OPS[name].get('network', False):
            raise ValueError(f'{name} requires a positive max_requests for network operations only')
        if name == 'trades.fetch' and step['params'].get('max_pages', 5) > 5:
            raise ValueError('trades.fetch batch max_pages cannot exceed 5')
        if name == 'stats.binomial' and step['params']['wins'] > step['params']['n']:
            raise ValueError('stats.binomial wins cannot exceed n')
        if name == 'controls.cohort' and step['params']['from_ts'] >= step['params']['before_ts']:
            raise ValueError('controls.cohort from_ts must precede before_ts')
        total += requests
    if total > mission['batch']['max_requests']:
        raise ValueError('sum of step request quotas exceeds mission quota')
    pending = dict(graph)
    done = set()
    while pending:
        ready = {sid for sid, deps in pending.items() if done.issuperset(deps)}
        if not ready:
            raise ValueError('dependencies contain a cycle, self-reference or unknown step')
        done.update(ready)
        pending = {sid: deps for sid, deps in pending.items() if sid not in ready}


def host_capacity():
    cpu = getattr(os, 'process_cpu_count', os.cpu_count)() or 1
    if hasattr(os, 'sched_getaffinity'):
        cpu = min(cpu, len(os.sched_getaffinity(0)))
    try:
        # Keep capacity available to the n8n bridge and the scheduled jobs.
        cpu = max(1, min(cpu, math.ceil(cpu - os.getloadavg()[0])))
    except OSError:
        pass
    return cpu


def peak_rss_bytes():
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return rss if sys.platform == 'darwin' else rss * 1024


def workers(maximum):
    settings = CFG.get('batch', {})
    memory = settings.get('process_peak_mb', 768) * MIB - peak_rss_bytes()
    memory_slots = max(1, memory // (settings.get('worker_reserve_mb', 96) * MIB))
    return max(1, min(maximum, settings.get('max_workers', 4), host_capacity(), memory_slots))


def check():
    limit = getattr(LOCAL, 'limit', None)
    if limit is not None:
        limit.check()


def http_attempt():
    limit = getattr(LOCAL, 'limit', None)
    if limit is not None:
        return limit.http_attempt()
    return None


class StepLimit:
    def __init__(self, budget, step, deadline, key):
        self.budget = budget
        self.quota = step.get('max_requests', 0)
        self.deadline = deadline
        self.key = key
        self.cpu_start = time.thread_time()
        self.failure = None

    def stop(self, reason):
        self.failure = reason
        raise LimitReached(reason)

    def check(self):
        if self.failure:
            raise LimitReached(self.failure)
        if time.monotonic() >= self.deadline:
            self.stop('mission wall-clock budget exhausted')
        if time.thread_time() - self.cpu_start >= self.budget['max_step_cpu_s']:
            self.stop('step CPU budget exhausted')
        if peak_rss_bytes() >= CFG.get('batch', {}).get('process_peak_mb', 768) * MIB:
            self.stop('runtime peak memory ceiling reached')

    def http_attempt(self):
        self.check()
        # Persist the charge before sending. Errors, retries and rebooted attempts all count.
        with db.LOCK:
            used = int(db.get_cp(self.key, 0))
            if used >= self.quota:
                self.stop('step HTTP budget exhausted')
            db.set_cp(self.key, used + 1)
        self.check()
        return max(0.001, self.deadline - time.monotonic())


@contextmanager
def limits(settings, step, deadline, key):
    limit = StepLimit(settings, step, deadline, key)
    LOCAL.limit = limit
    try:
        yield limit
    finally:
        del LOCAL.limit


def space_available():
    db_bytes = sum(analysis._size(p) for p in (DB_PATH, DB_PATH.with_suffix('.duckdb.wal')))
    cap = min(CFG['storage']['permanent_max_mb'], CFG.get('batch', {}).get('max_db_mb', 450))
    storage = analysis.storage_sizes()
    return (analysis.disk_free_gib() >= CFG['min_free_gib_heavy'] and db_bytes < cap * MIB
            and not storage['over_permanent_limit'] and not storage['over_tmp_limit'])


def missing_data(result, include_scope=True):
    if not isinstance(result, dict):
        return []
    missing = list(result.get('data_missing') or [])
    for key in ('errors', 'not_covered') if include_scope else ('errors',):
        missing.extend(str(value) for value in (result.get(key) or []))
    if result.get('history_truncated'):
        missing.append('history_truncated')
    if result.get('complete_window') is False:
        missing.append('incomplete_funding_window')
    if result.get('gap_possible'):
        missing.append('trade_page_limit_reached')
    if result.get('stored') is False:
        missing.append('market_not_found')
    if result.get('status') == 'INSUFFICIENT_EVIDENCE':
        missing.append(result.get('reason') or 'insufficient_evidence')
    for wallet in result.get('wallets', []):
        if 'error' in wallet:
            missing.append(f"{wallet['wallet']}: {wallet['error']}")
        elif wallet.get('history_truncated'):
            missing.append(f"{wallet['wallet']}: history_truncated")
    return missing


def _prepare(step, settings, deadline, key):
    started = time.monotonic()
    cpu_start = time.thread_time()
    op = OPS[step['operation']]
    result, commit = None, None
    with limits(settings, step, deadline, key) as limit:
        try:
            limit.check()
            if 'prepare' in op:
                commit = op['prepare'](step['params'])
            elif not op.get('network'):
                with db.reader():
                    result = op['fn'](step['params'])
            else:
                result = op['fn'](step['params'])
            limit.check()
        except LimitReached as exc:
            return 'SKIPPED_BUDGET', {'error': str(exc)}, None, started, 0
        except Exception as exc:
            if limit.failure:
                return 'SKIPPED_BUDGET', {'error': limit.failure}, None, started, 0
            return 'ERROR', {'error': f'{type(exc).__name__}: {str(exc)[:500]}'}, None, started, 0
    return 'OK', result, commit, started, time.thread_time() - cpu_start


def run(mid, cycle, mission, completed, save):
    settings = mission['batch']
    prefix = f'batch.{mid}.{cycle}'
    start = db.get_cp(prefix + '.start')
    if start is None:
        start = time.time()
        db.set_cp(prefix + '.start', start)
    remaining = min(settings['max_wall_s'], max(0, float(start) + settings['max_wall_s'] - time.time()))
    deadline = time.monotonic() + remaining
    steps = mission['steps']
    pending = [step for step in steps if step['step_id'] not in completed]

    def record(step, status, result, elapsed):
        key = f"{prefix}.{step['step_id']}.http"
        missing = missing_data(result)
        if status == 'OK' and missing_data(result, include_scope=False):
            status = 'PARTIAL_DATA'
        completed[step['step_id']] = save(step, status, result, elapsed, missing, int(db.get_cp(key, 0)))

    with ThreadPoolExecutor(max_workers=workers(settings['max_concurrency']), thread_name_prefix='pmi-batch') as pool:
        while pending:
            if PAUSE_FLAG.exists():
                return None
            ready = [step for step in pending if all(dep in completed for dep in step.get('depends_on', []))]
            if not ready:
                raise RuntimeError('invalid stored dependency graph')
            wave = []
            for step in ready[:workers(settings['max_concurrency'])]:
                dependencies = [dep for dep in step.get('depends_on', []) if completed[dep]['status'] != 'OK']
                if dependencies:
                    record(step, 'SKIPPED_DEPENDENCY', {'blocked_by': dependencies}, 0)
                elif time.monotonic() >= deadline:
                    record(step, 'SKIPPED_BUDGET', {'error': 'mission wall-clock budget exhausted'}, 0)
                elif not space_available():
                    record(step, 'SKIPPED_DISK_LOW', {'error': 'runtime disk or database threshold reached'}, 0)
                else:
                    key = f"{prefix}.{step['step_id']}.http"
                    wave.append((step, pool.submit(_prepare, step, settings, deadline, key)))
                pending.remove(step)

            # Await the whole wave before any publication. Commit in mission order.
            outcomes = [(step, future.result()) for step, future in wave]
            for step, (status, result, commit, started, used_cpu) in outcomes:
                if commit is not None:
                    try:
                        if time.monotonic() >= deadline:
                            record(step, 'SKIPPED_BUDGET', {'error': 'mission wall-clock budget exhausted'}, time.monotonic() - started)
                            continue
                        if not space_available():
                            record(step, 'SKIPPED_DISK_LOW', {'error': 'runtime disk or database threshold reached'}, time.monotonic() - started)
                            continue
                        key = f"{prefix}.{step['step_id']}.http"
                        with limits(settings, step, deadline, key) as limit, db.transaction():
                            limit.cpu_start -= used_cpu
                            limit.check()
                            result = commit()
                            limit.check()
                            record(step, status, result, time.monotonic() - started)
                    except LimitReached as exc:
                        record(step, 'SKIPPED_BUDGET', {'error': str(exc)}, time.monotonic() - started)
                    except Exception as exc:
                        record(step, 'ERROR', {'error': f'{type(exc).__name__}: {str(exc)[:500]}'}, time.monotonic() - started)
                else:
                    record(step, status, result, time.monotonic() - started)
    return [completed[step['step_id']] for step in steps]

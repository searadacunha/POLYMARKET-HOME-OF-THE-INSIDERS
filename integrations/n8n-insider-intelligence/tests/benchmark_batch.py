"""Compare the original and new runner on identical offline API responses."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import statistics
import subprocess
import sys
import time
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch

CURRENT = Path(__file__).resolve().parents[1]
SIZES = (5, 10, 20, 40, 60)
WORKERS = (1, 2, 4, 8)


class Response(io.BytesIO):
    headers = {}


def run(runtime, count, mode):
    sys.path[:0] = [str(runtime), str(runtime / 'tests')]
    os.environ['PMI_CONFIG'] = str(runtime / 'config' / 'runtime.json')
    os.environ['PMI_DISK_PATH'] = str(CURRENT)
    from test_pmi import mission, item
    from pmi import db, net, runner
    from pmi.config import CFG

    def fake_open(request, timeout):
        url = urlsplit(request.full_url)
        query = parse_qs(url.query)
        time.sleep(0.42)
        if url.path == '/v2/activity':
            value = {'data': [{'timestamp': 1780000000, 'outcome': 'Yes', 'type': 'TRADE', 'side': 'BUY',
                               'size': 2000, 'usdc_size': 1000}], 'pagination': {}}
        else:
            value = [{'conditionId': query['condition_ids'][0], 'question': 'Election winner?',
                      'outcomes': ['Yes', 'No'], 'outcomePrices': [0.6, 0.4]}]
        return Response(json.dumps(value).encode())

    steps = []
    for i in range(count):
        cid = f'0x{i + 1:064x}'
        if i % 5 == 4:
            name, params, quota = 'stats.binomial', {'wins': 5 + i, 'n': 300, 'p0': 0.03}, None
        elif i % 2:
            name, params, quota = 'position.reconstruct', {'wallet': f'0x{i + 1:040x}', 'condition_id': cid}, 2
        else:
            name, params, quota = 'market.fetch', {'condition_id': cid}, 1
        st = {'step_id': f'S{i + 1}', 'operation': name, 'params': params}
        if mode and quota:
            st['max_requests'] = quota
        steps.append(st)
    budget = {'batch': {'max_concurrency': mode, 'max_requests': 100, 'max_wall_s': 90, 'max_step_cpu_s': 10}} if mode else {}
    if mode:
        from pmi import batch
        CFG.setdefault('batch', {})['max_workers'] = max(WORKERS)
        capacity = batch.workers(mode)
    else:
        capacity = 1
    with patch('urllib.request.urlopen', side_effect=fake_open):
        started = time.monotonic()
        cpu_started = time.process_time()
        accepted = runner.ingest(item(mission(steps=steps, **budget)))
        assert accepted['accepted'], accepted
        executed = runner.process_next()
        elapsed = time.monotonic() - started
        cpu_elapsed = time.process_time() - cpu_started

    result = json.loads(db.q('SELECT result FROM missions')[0][0])
    science = [(row['step_id'], row['operation'], row['status'], row['result']) for row in result['steps']]
    serialized = json.dumps(science, sort_keys=True, separators=(',', ':')).encode()
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    output = {'seconds': elapsed, 'cpu_seconds': cpu_elapsed, 'peak_mib': rss / (2 ** (20 if sys.platform == 'darwin' else 10)),
              'status': executed['status'], 'errors': sum(row[2] != 'OK' for row in science),
              'steps': len(science),
              'api_errors': net.STATS['errors'], 'http_attempts': net.STATS['calls'], 'workers': capacity,
              'science_sha256': hashlib.sha256(serialized).hexdigest()}
    print(json.dumps(output))


def compare(baseline, repeats):
    summary = {}
    for count in SIZES:
        rows = {}
        modes = [(f'batch_{n}', CURRENT, n) for n in WORKERS]
        if count <= 20:
            modes.insert(0, ('before', baseline, 0))
        for label, root, mode in modes:
            runs = [json.loads(subprocess.check_output([sys.executable, __file__, '--run', str(root), str(count), str(mode)],
                                                      text=True)) for _ in range(repeats)]
            assert len({r['science_sha256'] for r in runs}) == 1, runs
            assert all(r['steps'] == count and r['status'] == 'COMPLETED' for r in runs), runs
            assert len({r['http_attempts'] for r in runs}) == 1, runs
            rows[label] = {'seconds': round(statistics.median(r['seconds'] for r in runs), 3),
                           'cpu_seconds': round(statistics.median(r['cpu_seconds'] for r in runs), 3),
                           'peak_mib': round(max(r['peak_mib'] for r in runs), 2),
                           'errors': sum(r['errors'] for r in runs), 'api_errors': sum(r['api_errors'] for r in runs),
                           'http_attempts': runs[0]['http_attempts'], 'workers_observed': [r['workers'] for r in runs],
                           'science_sha256': runs[0]['science_sha256'], 'runs_s': [round(r['seconds'], 3) for r in runs]}
        assert len({v['science_sha256'] for v in rows.values()}) == 1, rows
        assert all(r['errors'] == r['api_errors'] == 0 for r in rows.values()), rows
        summary[count] = rows
        print(json.dumps({count: rows}), flush=True)

    scores = {}
    for n in WORKERS:
        selected = [rows[f'batch_{n}'] for rows in summary.values()]
        if any(min(row['workers_observed']) < n for row in selected):
            continue
        scores[n] = statistics.geometric_mean(rows[f'batch_{n}']['seconds'] / rows['batch_1']['seconds']
                                                for rows in summary.values())
    # Choose the lowest concurrency within 5% of the fastest stable candidate.
    winner = min(n for n, score in scores.items() if score <= min(scores.values()) * 1.05)
    print(json.dumps({'recommended_workers': winner, 'relative_runtime': scores,
                      'platform': sys.platform, 'repeats': repeats, 'live_network_requests': 0}), flush=True)
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', nargs=3)
    parser.add_argument('--baseline-runtime', type=Path)
    parser.add_argument('--repeats', type=int, default=3)
    args = parser.parse_args()
    if args.run:
        root, count, mode = args.run
        run(Path(root), int(count), int(mode))
    else:
        if args.baseline_runtime is None:
            parser.error('--baseline-runtime is required')
        compare(args.baseline_runtime.resolve(), args.repeats)

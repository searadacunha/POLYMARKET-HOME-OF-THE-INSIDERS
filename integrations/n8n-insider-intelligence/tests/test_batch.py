"""Integration tests for the real mission runner with offline public API fixtures."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from test_pmi import mission, item
from pmi import analysis, batch, collect, db, net, protocol, runner
from pmi.config import CFG, EXPORTS


CID = '0x' + '1' * 64
WALLET = '0x' + 'a' * 40


def step(sid, name='stats.binomial', params=None, requests=None, depends=None):
    value = {'step_id': f'S{sid}', 'operation': name,
             'params': params if params is not None else {'wins': 3, 'n': 8, 'p0': 0.5}}
    if requests is not None:
        value['max_requests'] = requests
    if depends is not None:
        value['depends_on'] = depends
    return value


class BatchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        db.close()
        self.addCleanup(db.close)
        db_path = Path(self.temp.name) / 'pmi.duckdb'
        for target in ('pmi.db.DB_PATH', 'pmi.batch.DB_PATH'):
            patcher = patch(target, db_path)
            patcher.start()
            self.addCleanup(patcher.stop)
        disk = patch.object(analysis, 'disk_free_gib', return_value=32)
        disk.start()
        self.addCleanup(disk.stop)
        limits = patch.object(batch, 'host_capacity', return_value=4)
        limits.start()
        self.addCleanup(limits.stop)

    def plan(self, steps, **budget):
        settings = {'max_concurrency': 4, 'max_requests': 100, 'max_wall_s': 60, 'max_step_cpu_s': 10}
        settings.update(budget)
        return mission('PM-20261201-BATCHTEST', steps=steps, batch=settings)

    def accept(self, plan):
        response = runner.ingest(item(plan))
        self.assertTrue(response['accepted'], response)

    def result(self):
        outcome = runner.process_next()
        self.assertFalse(outcome['idle'], outcome)
        body, = db.q("SELECT body FROM outbox WHERE type='RESULTS'")[0]
        result, error = protocol.extract_block(body)
        self.assertIsNone(error)
        return result

    def test_graph_cycle_unknown_duplicate_and_budget(self):
        invalid = [
            [step(1, depends=['S2']), step(2, depends=['S1'])],
            [step(1, depends=['S99'])],
            [step(1), step(1)],
            [step(1, 'market.fetch', {'condition_id': CID})],
            [step(1, 'market.fetch', {'condition_id': CID}, 101)],
            [step(1, 'monitor.run', {})],
        ]
        for n, steps in enumerate(invalid):
            with self.subTest(n=n):
                self.assertEqual(runner.ingest(item(self.plan(steps), f'bad{n}'))['code'], 'SCHEMA_INVALID')
        self.assertFalse(db.q('SELECT * FROM missions'))

    def test_parallel_fetch_dependencies_and_ordered_writes(self):
        condition_2 = '0x' + '2' * 64
        gate = threading.Barrier(2)
        def market(cid, closed=None):
            gate.wait(timeout=3)
            return {'conditionId': cid, 'question': 'Election result?', 'volume24hr': 100}
        rows = [step(3, 'market.list', {'limit': 2}, depends=['S1', 'S2']),
                step(1, 'market.fetch', {'condition_id': CID}, 1),
                step(2, 'market.fetch', {'condition_id': condition_2}, 1)]
        with patch.object(collect, 'market_by_condition', side_effect=market):
            self.accept(self.plan(rows))
            result = self.result()
        self.assertEqual(result['status'], 'COMPLETED')
        self.assertEqual([s['step_id'] for s in result['steps']], ['S3', 'S1', 'S2'])
        self.assertEqual([r['condition_id'] for r in result['steps'][0]['result']], [CID, condition_2])
        self.assertEqual(db.q('SELECT count(*) FROM market_snapshots')[0][0], 2)
        self.assertEqual(db.q('SELECT type FROM outbox'), [('RESULTS',)])
        full = EXPORTS / 'missions' / Path(result['full_result_file']['path']).name
        self.addCleanup(full.unlink, missing_ok=True)
        self.assertEqual(hashlib.sha256(full.read_bytes()).hexdigest(), result['full_result_file']['sha256'])

    def test_write_conflict_rolls_back_partial_commit(self):
        def prepare(p):
            def commit():
                collect.upsert_market({'conditionId': CID, 'question': 'Election result?'})
                db.q("INSERT INTO checkpoints VALUES ('conflict', 'first', 'test')")
                db.q("INSERT INTO checkpoints VALUES ('conflict', 'second', 'test')")
            return commit
        self.accept(self.plan([step(1, 'market.fetch', {'condition_id': CID}, 1), step(2, depends=['S1']), step(3)]))
        with patch.dict(runner.OPS['market.fetch'], {'prepare': prepare}):
            output = self.result()
        self.assertEqual([s['status'] for s in output['steps']], ['ERROR', 'SKIPPED_DEPENDENCY', 'OK'])
        self.assertEqual(db.q('SELECT count(*) FROM markets'), [(0,)])
        self.assertEqual(db.q('SELECT count(*) FROM market_snapshots'), [(0,)])
        self.assertIsNone(db.get_cp('conflict'))

    def test_trades_same_watermark_conflict(self):
        trades = {'data': [{'timestamp': db.now_ts(), 'size': 1, 'price': 0.5}]}
        rows = [step(1, 'trades.fetch', {'condition_ids': [CID]}, 1),
                step(2, 'trades.fetch', {'condition_ids': [CID]}, 1)]
        with patch.object(net, 'get', return_value=trades):
            self.accept(self.plan(rows))
            result = self.result()
        self.assertEqual([s['status'] for s in result['steps']], ['OK', 'ERROR'])
        self.assertIn('watermark changed', result['steps'][1]['result']['error'])
        self.assertEqual(db.q('SELECT count(*) FROM trades'), [(1,)])

    def test_api_429_retry_respects_budget_and_blocks_dependant(self):
        def offline(request, timeout):
            raise HTTPError(request.full_url, 429, 'rate limit', {}, io.BytesIO(b'try again'))
        rows = [step(1, 'market.fetch', {'condition_id': CID}, 2), step(2, depends=['S1']), step(3)]
        self.accept(self.plan(rows))
        with patch('urllib.request.urlopen', side_effect=offline) as request, patch.object(net.time, 'sleep'):
            result = self.result()
        self.assertEqual(request.call_count, 2)
        self.assertEqual(result['batch']['http_attempts'], 2)
        self.assertEqual([s['status'] for s in result['steps']], ['SKIPPED_BUDGET', 'SKIPPED_DEPENDENCY', 'OK'])

    def test_pause_resume_reuses_durable_checkpoint_and_attempts(self):
        pause_path = Path(self.temp.name) / 'PAUSED'
        rows = [step(1, 'market.fetch', {'condition_id': CID}, 2),
                step(2, 'market.list', {'limit': 1}, depends=['S1'])]
        self.accept(self.plan(rows))
        def prepare(p):
            batch.http_attempt()
            commit = original(p)
            def persist():
                pause_path.touch()
                return commit()
            return persist
        original = runner.OPS['market.fetch']['prepare']
        with patch('pmi.batch.PAUSE_FLAG', pause_path), patch.object(collect, 'market_by_condition', return_value={'conditionId': CID}):
            with patch.dict(runner.OPS['market.fetch'], {'prepare': prepare}):
                self.assertTrue(runner.process_next()['paused'])
            self.assertEqual(db.q('SELECT count(*) FROM mission_steps'), [(1,)])
            self.assertFalse(db.q('SELECT * FROM outbox'))
            db.close()
            pause_path.unlink()
            result = self.result()
        self.assertTrue(result['steps'][0]['resumed'])
        self.assertEqual(result['batch']['http_attempts'], 1)
        self.assertEqual(db.q('SELECT count(*) FROM market_snapshots'), [(1,)])

    def test_crash_before_commit_leaves_http_charged(self):
        self.accept(self.plan([step(1, 'market.fetch', {'condition_id': CID}, 1)]))
        def crash(p):
            batch.http_attempt()
            raise KeyboardInterrupt
        with patch.dict(runner.OPS['market.fetch'], {'prepare': crash}), self.assertRaises(KeyboardInterrupt):
            runner.process_next()
        db.close()
        with patch('urllib.request.urlopen') as request:
            result = self.result()
        request.assert_not_called()
        self.assertEqual(result['steps'][0]['status'], 'SKIPPED_BUDGET')
        self.assertEqual(result['batch']['http_attempts'], 1)

    def test_outbox_cap_concurrent_including_errors_and_retries(self):
        for i in range(45):
            protocol.outbox_put('ERROR', str(i), {'i': i})
        now = int(time.time())
        with ThreadPoolExecutor(max_workers=8) as pool:
            batches = list(pool.map(lambda _: protocol.lease_outbox(10, now), range(8)))
        ids = {message['msg_id'] for group in batches for message in group}
        self.assertEqual(sum(map(len, batches)), 40)
        self.assertEqual(len(ids), 40)
        self.assertFalse(protocol.lease_outbox(10, now + 901))
        self.assertEqual(len(protocol.lease_outbox(10, now + 86400)), 10)

    def test_cohort_is_seeded_and_excludes_future_and_excluded(self):
        ts = 1780000000
        collect.upsert_market({'conditionId': CID, 'question': 'Election winner?'})
        excluded = '0x' + 'd' * 64
        collect.upsert_market({'conditionId': excluded, 'question': 'Bitcoin Up or Down - 3PM ET'})
        for i, (cid, t) in enumerate([(CID, ts), (CID, ts + 1), (CID, ts + 10), (excluded, ts)]):
            db.q("""INSERT INTO entries(entry_id, condition_id, wallet, side, event_ts)
                    VALUES (?, ?, ?, 'BUY', ?)""", [str(i), cid, WALLET, t])
        params = {'from_ts': ts, 'before_ts': ts + 10, 'limit': 2, 'seed': 17}
        self.accept(self.plan([step(1, 'controls.cohort', params), step(2, 'controls.cohort', params)]))
        result = self.result()
        self.assertEqual(result['steps'][0]['result'], result['steps'][1]['result'])
        self.assertEqual({row['entry_id'] for row in result['steps'][0]['result']['entries']}, {'0', '1'})

    def test_large_batch_email_preserves_all_step_references(self):
        rows = [step(i, 'market.list', {'limit': 200}) for i in range(1, 61)]
        data = [{'question': 'é' * 40, 'liquidity': 1.0}] * 200
        self.accept(self.plan(rows))
        with patch.dict(runner.OPS['market.list'], {'fn': lambda params: data}):
            output = self.result()
        self.assertTrue(output['result_truncated'])
        self.assertEqual(len(output['steps']), 60)
        self.assertEqual(output['steps'][0]['result_sha256'], protocol.sha256(protocol.canonical(data)))
        full = EXPORTS / 'missions' / Path(output['full_result_file']['path']).name
        self.addCleanup(full.unlink, missing_ok=True)
        self.assertEqual(hashlib.sha256(full.read_bytes()).hexdigest(), output['full_result_file']['sha256'])

    def test_parallel_research_duplicate_keeps_one_publication(self):
        gate = threading.Barrier(2)
        def feed(url, params, **kwargs):
            gate.wait(timeout=3)
            return b'<rss><channel><item><title>Election market</title><link>https://example.org/a</link></item></channel></rss>'
        rows = [step(i, 'research.collect', {'queries': [f'Politics {i}'], 'langs': ['en'], 'sources': ['news']}, 1)
                for i in (1, 2)]
        with patch.object(net, 'get', side_effect=feed):
            self.accept(self.plan(rows))
            output = self.result()
        self.assertEqual(output['status'], 'COMPLETED')
        self.assertEqual([sum(s['result']['new_by_source'].values()) for s in output['steps']], [1, 0])
        self.assertEqual(db.q('SELECT count(*) FROM publications'), [(1,)])

    def test_github_example_validates_and_runs(self):
        import json
        source = Path(__file__).resolve().parents[1] / 'protocol/examples/mission_parallel.json'
        obj = json.loads(source.read_text())
        self.accept(obj)
        result = self.result()
        self.assertEqual(result['status'], 'COMPLETED')
        self.assertEqual(len(result['steps']), 3)

    def test_binomial_large_n_known_symmetry(self):
        self.assertAlmostEqual(analysis.binom_sf(5000000, 9999999, 0.5), 0.5, places=12)
        self.assertEqual(analysis.binom_sf(2, 4000, 0), 0)
        self.assertEqual(analysis.binom_sf(2, 4000, 1), 1)


if __name__ == '__main__':
    unittest.main()

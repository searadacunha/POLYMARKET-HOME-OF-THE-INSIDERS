"""Review of commit 922e8f0 (phi_engine), lens: crash consistency and exactly-once. Offline, standard library only.
Written on 15 November 2026 by a reviewer who had not seen the fixes; the fixes it proposed are in the repository.

    python3 -I -B tests/test_review_crash.py -v                 the code of the monitoring folder above this one
    PHI_MONITORING=/path/to/monitoring python3 -I -B test_review_crash.py -v

test_defect_<n>_*   failed on 922e8f0 and passes with the fix of the repository (a regression test).
test_guard_*        a claim of the commit that was attacked and held: passes on 922e8f0.

The simulated chain, node and catalogue are those of the repository's own tests/test_engine_faults.py (class Sim), taken
from the monitoring folder under test; nothing here reads the network or writes outside a temporary folder."""
import contextlib, errno, gc, hashlib, io, json, os, random, subprocess, sys, unittest
from pathlib import Path
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
MON = os.path.abspath(os.environ.get("PHI_MONITORING") or os.path.dirname(HERE))
os.environ["PHI_MONITORING"] = MON
sys.path.insert(0, os.path.join(MON, "tests")); sys.path.insert(0, MON)
import test_engine_faults as lib                                        # noqa: E402  (Sim, Case, Crash, bomb: helpers only)
from phi_monitor import net                                             # noqa: E402
from phi_engine import enrich, feed, store                              # noqa: E402
from phi_engine import __main__ as cli                                  # noqa: E402

A, B, P, SEED, CROWD, COND = lib.A, lib.B, lib.P, lib.SEED, lib.CROWD, lib.COND
Crash = lib.Crash
sha = lambda b: hashlib.sha256(b).hexdigest()


class Dying:
    """A connection whose process dies at its k-th step. A step is one statement (execute, executemany), the moment just
    before a commit and the moment just after it: every place where a crash can fall between two writes of the store."""
    box = {"n": 0, "k": 0}

    def __init__(self, con):
        self._c = con

    def _tick(self):
        b = Dying.box; b["n"] += 1
        return b["n"] == b["k"]

    def execute(self, *a):
        if self._tick():
            raise Crash(f"the process died before statement {Dying.box['n']}: {a[0][:60]}")
        return self._c.execute(*a)

    def executemany(self, *a):
        if self._tick():
            raise Crash(f"the process died before statement {Dying.box['n']}: {a[0][:60]}")
        return self._c.executemany(*a)

    def __enter__(self):
        return self._c.__enter__()

    def __exit__(self, typ, exc, tb):
        if typ is None:
            if self._tick():
                self._c.rollback(); raise Crash("the process died just before a commit")
            self._c.commit()
            if self._tick():
                raise Crash("the process died just after a commit")
            return False
        return self._c.__exit__(typ, exc, tb)

    def __getattr__(self, name):
        return getattr(self._c, name)


@contextlib.contextmanager
def dying_at(k):
    """store.connect hands out connections that die at step k (0: never, the steps are only counted)."""
    real = store.connect; Dying.box = {"n": 0, "k": k}
    with mock.patch.object(store, "connect", lambda path: Dying(real(path))):
        yield Dying.box


class Disk:
    """<db>.alerts.jsonl on a disk that takes `room` more bytes: a write stores what fits, then fails (OSError 28) or the
    process dies (Crash). Reads are untouched. Installed as the `open` that phi_engine.store sees."""
    def __init__(self, room, die=False):
        self.room, self.die, self.failed = room, die, 0

    def open(self, path, mode="r", *a, **kw):
        if not (str(path).endswith(".alerts.jsonl") and "a" in mode):
            return open(path, mode, *a, **kw)
        disk = self; raw = open(path, mode, buffering=0)

        class F:
            def write(self, data):
                n = min(len(data), max(0, disk.room)); raw.write(data[:n]); disk.room -= n
                if n < len(data):
                    disk.failed += 1
                    raise Crash("the process died in the middle of a write") if disk.die else OSError(errno.ENOSPC, "No space left on device")
                return n

            def flush(self):
                pass

            def fileno(self):
                return raw.fileno()

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                raw.close(); return False
        return F()


def file_audit(test, con, db, alerts_only=True):
    """Every alert of the store is in the file exactly once, each readable line commits to the line before it, the file
    ends with a newline. Written without the engine's verifier. Returns (ids in file order, unreadable lines)."""
    bodies = dict(con.execute("select id, body from alerts").fetchall())
    path = db + ".alerts.jsonl"; data = Path(path).read_bytes() if os.path.exists(path) else b""
    test.assertTrue(not data or data.endswith(b"\n"), "the alert file does not end with a complete line")
    # R2-004: a whole line commits to the preceding whole line AND every torn
    # line since it, including separators. Compute independently of store.py.
    ids, torn, run = [], 0, []
    for i, line in enumerate(data.split(b"\n")[:-1]):
        try:
            j = json.loads(line)
        except ValueError:
            torn += 1; run.append(line); continue
        test.assertIsInstance(j, dict)
        test.assertIn("id", j)
        test.assertIn("previous_line_sha256", j)
        prev = sha(b"\n".join(run)) if run else "0" * 64
        test.assertEqual(j["previous_line_sha256"], prev, f"line {i} does not commit to the line before it")
        run = [line]; ids.append(j["id"])
        if j["id"] in bodies:
            test.assertEqual({k: v for k, v in j.items() if k != "previous_line_sha256"}, json.loads(bodies[j["id"]]))
    test.assertEqual(sorted(i for i in ids if i in bodies), sorted(bodies), "every alert of the store in the file exactly once")
    return ids, torn


class Case(lib.Case):
    def two_wallets(self, name="e.sqlite"):
        """Two freshly funded wallets enter one after the other (A at block 1200, B at block 1210); both are due."""
        sim = self.wire(lib.Sim(1000)); sim.catalogue(); con = self.start(sim, name); db = self.path(name)
        sim.fresh_bet(A, 1200, ((0, 2000.0, 0.05),)); sim.fresh_bet(B, 1210, ((0, 2500.0, 0.05),))
        sim.fill(1212, SEED, 1500.0, side=1); sim.head = 1215
        return sim, con, db, [sim.ts(1215) + 5]

    def a_pass(self, con, db, t):
        """One pass as `run` does it: an exception that is not a crash ends the pass and the engine goes on."""
        try:
            return self.one_pass(con, db, lambda: t[0])
        except Exception as e:                                  # noqa: BLE001  (what __main__.run catches)
            return e

    def status(self, db):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = cli.main(["status", "--db", db])
        gc.collect()
        return rc, out.getvalue()


# =====================================================================================================================
# Defects
# =====================================================================================================================
class Defects(Case):
    def test_defect_1_an_alert_file_that_cannot_be_written_stops_every_evaluation(self):
        """enrich.work reconciles the alert file outside its per-entry guard (enrich.py:287-288 and 317-318). While the
        file cannot be written (OSError: full disk, permissions) the first statement of every pass raises: no entry is
        evaluated at all, although the alerts themselves are rows of the store. Invariant: an entry that is due is
        evaluated whatever the state of the alert file, and the file is complete once it can be written again."""
        sim, con, db, t = self.two_wallets()
        with mock.patch.object(store, "append_alert_file", mock.Mock(side_effect=OSError(errno.ENOSPC, "No space left on device"))):
            for _ in range(6):
                self.a_pass(con, db, t); t[0] += 10
            states = dict(con.execute("select wallet, state from entries").fetchall())
            raised = {r[0] for r in con.execute("select distinct wallet from alerts")}
        self.assertEqual(states.get(A), "watching")
        self.assertEqual(states.get(B), "watching", f"wallet B was never evaluated while the alert file could not be written: {states}")
        self.assertEqual(raised, {A, B})
        self.a_pass(con, db, t)                                 # the disk has room again
        file_audit(self, con, db)

    def test_defect_1_an_alert_raised_while_the_file_cannot_be_written_is_never_shown(self):
        """Same cause, through the command. The pass in which the append fails ends before `run` prints its alerts
        (__main__.py:109-110 is skipped by the exception); the rows are committed, so no later pass returns them as new.
        Invariant: every alert of the store was printed by some pass."""
        world = lib.Pipeline.world; self.H0, self.E, self.H1 = lib.Pipeline.H0, lib.Pipeline.E, lib.Pipeline.H1
        self.now = int(__import__("time").time())
        sim, db = world(self, "w"); real = store.append_alert_file; state = {"n": 0}

        def once(db_path, body):
            state["n"] += 1
            if state["n"] == 1:
                raise OSError(errno.ENOSPC, "No space left on device")
            return real(db_path, body)
        shown = ""
        with mock.patch.object(store, "append_alert_file", once):
            for _ in range(4):
                shown += self.run_once(db, clean=False)
        con = self.open(os.path.join("w", "e.sqlite"))
        ids = [r[0] for r in con.execute("select id from alerts")]
        self.assertTrue(ids)
        self.assertEqual([i for i in ids if f"id {i}" not in shown], [], "alerts of the store that no pass ever printed")

    def test_defect_2_an_alert_row_that_cannot_be_read_stops_the_engine_at_every_start(self):
        """store.reconcile_alert_file does json.loads(body) on every missing alert (store.py:117) without a guard, and
        __main__.recover runs it at every start under `except net.SourceError` only (__main__.py:86-91). One alert row
        whose body is not JSON (a damaged page, a hand edit) and the engine cannot start any more; `status` dies the same
        way. Invariant: the engine starts, the row is accounted for in the file once, the other alerts are written."""
        sim = self.wire(lib.Sim(1000)); sim.catalogue(); sim.fill(997, SEED, 1500.0, side=1)
        con = self.open(); db = self.path(); good = lib.alert(0)
        with con:
            con.execute("insert into alerts values(?,?,?,?,?,?,?,?)", (good["id"], good["class"], 1, 1000.0, "0x01", COND, 0, json.dumps(good, sort_keys=True)))
            con.execute("insert into alerts values(?,?,?,?,?,?,?,?)", ("deadbeefdeadbeef", "C1_FRESH_FUNDED_BET", 2, 1001.0, "0x02", COND, 0, '{"id": "deadbeefdeadbeef", "cla'))
        con.close()
        for _ in range(2):
            self.run_once(db)                                   # raises ValueError on 922e8f0
        rc, out = self.status(db)
        with open(db + ".alerts.jsonl", "rb") as f:
            lines = [json.loads(l) for l in f.read().split(b"\n")[:-1]]
        self.assertEqual(sorted(l["id"] for l in lines), sorted(["deadbeefdeadbeef", good["id"]]), "each row once, the unreadable one too")
        self.assertEqual(store.verify_alert_file(db), (2, None))

    def test_defect_3_a_programming_error_in_the_evaluation_is_shown_as_waiting(self):
        """The catch-all of enrich.work (enrich.py:305-313) counts an unexpected exception as "not_ready", and `run`
        prints that count as "waiting" (__main__.py:105-106). An exception that every entry raises (a bug, a changed
        answer of the data API) therefore leaves a terminal that looks healthy, and `status` still ends with 0; only
        `journal --kind entry_error` shows it. Invariant: the line of a pass in which an evaluation raised an unexpected
        exception says so."""
        world = lib.Pipeline.world; self.H0, self.E, self.H1 = lib.Pipeline.H0, lib.Pipeline.E, lib.Pipeline.H1
        self.now = int(__import__("time").time())
        sim, db = world(self, "w")
        with mock.patch.object(enrich, "history", mock.Mock(side_effect=KeyError("timestamp"))):
            out = self.run_once(db, clean=False)
        con = self.open(os.path.join("w", "e.sqlite"))
        self.assertGreater(con.execute("select count(*) from journal where kind='entry_error'").fetchone()[0], 0)
        self.assertIn("error", out.lower(), "every evaluation raised KeyError and the pass printed: " + out.strip().splitlines()[-1])

    def test_defect_4_a_catalogue_outage_of_two_hours_discards_the_purchases_that_wait(self):
        """feed.open_entries now turns a failed catalogue request into the status "unknown" (feed.py:256-261), and a fill
        that waits on an unknown token is given up after GIVE_UP_UNKNOWN_S (feed.py:269-271): the journal then says
        token_never_resolved although the catalogue never answered about it. Before the change the pass failed and the
        fill waited. Invariant: a purchase that waited through an outage of the catalogue becomes an entry when the
        catalogue answers again."""
        sim = self.wire(lib.Sim(1000)); sim.catalogue(); con = self.start(sim); db = self.path(); t = [sim.ts(1000)]
        sim.fresh_bet(A, 1200, ((0, 2000.0, 0.05),)); sim.fill(1202, SEED, 1500.0, side=1); sim.head = 1205; t[0] = sim.ts(1205) + 5
        markets = sim.get["/markets?"]; sim.get["/markets?"] = lambda url: (503, {"error": "simulated outage of the catalogue"})
        for _ in range(14):                                     # 2 h 40 min of outage, a pass every 700 s
            self.a_pass(con, db, t); t[0] += 700
        sim.get["/markets?"] = markets                          # the catalogue answers again
        for _ in range(4):
            self.a_pass(con, db, t); t[0] += 700
        gone = [json.loads(r[0]) for r in con.execute("select body from journal where kind='token_never_resolved'")]
        self.assertEqual(gone, [], "a purchase was given up as 'never resolved' while the catalogue was down")
        self.assertEqual([r[0] for r in con.execute("select wallet from entries")], [A])

    def test_defect_5_a_catalogue_answer_of_an_unexpected_shape_holds_back_every_entry(self):
        """feed.open_entries guards feed.resolve against net.SourceError only (feed.py:254-256). An answer of the catalogue
        that is JSON of another shape for ONE token (here an object instead of a list) raises KeyError: the pass ends,
        the cursor does not move, and every later pass fails on the same fill before enrich.work is reached. Not
        introduced by the commit, but the commit claims the per-token isolation. Invariant: as for an HTTP 400."""
        sim = self.wire(lib.Sim(1000)); sim.catalogue(); con = self.start(sim); db = self.path(); t = [sim.ts(1000)]
        markets = sim.get["/markets?"]
        sim.get["/markets?"] = lambda url: {"error": "unexpected"} if "=777" in url else markets(url)
        sim.fill(1190, P, 2000.0, 0.4, token="777")
        sim.fresh_bet(A, 1200, ((0, 2000.0, 0.05),)); sim.fill(1202, SEED, 1500.0, side=1); sim.head = 1205; t[0] = sim.ts(1205) + 5
        errors = []
        for _ in range(4):
            r = self.a_pass(con, db, t); t[0] += 10
            errors += [repr(r)] if isinstance(r, Exception) else []
        self.assertIn(A, [r[0] for r in con.execute("select wallet from entries")], f"the entry of wallet A was never opened; every pass ended on {errors[-1:]}")
        self.assertIn("C1_FRESH_FUNDED_BET", {r[0] for r in con.execute("select cls from alerts where wallet=?", (A,))})

    def test_defect_6_verify_accepts_a_whole_line_that_carries_no_hash(self):
        """store.verify_alert_file treats KeyError and TypeError like a torn line (store.py:136-137): a complete JSON object
        without previous_line_sha256 "carries nothing to check". The last line of the file can therefore be replaced by
        another body with the same id: the chain is reported intact, reconcile finds nothing missing, `status` ends with
        0. A torn line is never valid JSON, so only a line that cannot be parsed needs the tolerance. Invariant: a
        line that parses and does not carry the hash of the line before it breaks the chain."""
        con = self.open(); db = self.path()
        for i in range(3):
            body = lib.alert(i)
            with con:
                con.execute("insert into alerts values(?,?,?,?,?,?,?,?)", (body["id"], body["class"], body["t_alert"], 1000.0 + i, body["wallets"]["wallet"], COND, 0,
                                                                         json.dumps(body, sort_keys=True)))
        store.reconcile_alert_file(con, db)
        self.assertEqual(store.verify_alert_file(db), (3, None))
        with open(db + ".alerts.jsonl", "rb") as f:
            lines = f.read().split(b"\n")
        lines[2] = json.dumps({"id": lib.alert(2)["id"], "class": "REWRITTEN_BY_HAND"}).encode()
        with open(db + ".alerts.jsonl", "wb") as f:
            f.write(b"\n".join(lines))
        con.close(); rc, out = self.status(db)
        self.assertEqual((store.verify_alert_file(db)[1], rc), (2, 1), "a rewritten last line passes for an intact chain: " + out.strip().splitlines()[-1])

    def test_defect_7_a_log_with_a_value_the_store_cannot_bind_stops_the_feed(self):
        """REJECT (feed.py:26) covers what the decoder raises, not what SQLite raises when the row is written inside the
        transaction of the chunk: a quantity of 2**64 (OverflowError in feed._keep, feed.py:101) or a transactionHash that
        is not a string in a refused log (binding error in store.quarantine, store.py:78). The chunk rolls back and every
        pass fails at the same block for as long as the node serves that log. Low: only a malfunctioning node serves it.
        Invariant: the feed passes the log (quarantine) and reaches the finalized block."""
        for shape in ("log index of 2**64", "transaction hash that is a list"):
            with self.subTest(shape=shape):
                sim = self.wire(lib.Sim(1000)); con = self.start(sim, shape.replace(" ", "") + ".sqlite")
                sim.fill(1005, CROWD[0], 2000.0)
                if shape.startswith("log index"):
                    sim.fill(1006, CROWD[1], 3000.0)["logIndex"] = hex(2 ** 64); sim.fills.pop()
                else:
                    sim.reject(1006, CROWD[1], 50.0, "short")["transactionHash"] = ["0xabc"]
                sim.fill(1020, CROWD[0], 1200.0); sim.head = 1023; errors = []
                for _ in range(3):
                    try:
                        feed.watch(con)
                    except Exception as e:                      # noqa: BLE001  (what __main__.run catches)
                        errors.append(type(e).__name__)
                self.assertEqual(store.checkpoint(con, "chain")["block"], 1020, f"the feed is held at block 1005 by {errors}")
                self.assertEqual(con.execute("select count(*) from quarantine").fetchone()[0], 1)

    def test_defect_9_an_alert_committed_before_its_evaluation_raises_is_never_returned(self):
        """enrich.evaluate commits each alert as it goes (enrich.py:270-276) and returns the list at the end; when it
        raises after the first commit (here the report of the second class; in production a locked or full database at
        the write of the view, enrich.py:277-279), enrich.work loses the list (enrich.py:304-313). The next evaluation
        finds the row already there and does not call it new: `run` never prints that alert. Invariant: every alert
        committed by a pass is in what enrich.work returns at some pass."""
        sim, con, db, t = self.two_wallets(); real = enrich.report.build; calls = {"n": 0}

        def build(*a, **kw):
            calls["n"] += 1
            if calls["n"] == 2:
                raise RuntimeError("simulated: the evaluation fails after its first alert was committed")
            return real(*a, **kw)
        returned = []
        with mock.patch.object(enrich.report, "build", build):
            for _ in range(4):
                r = self.a_pass(con, db, t); t[0] += 100
                self.assertNotIsInstance(r, Exception, r)
                returned += [b["id"] for b in r[0]]
        ids = [r[0] for r in con.execute("select id from alerts order by rowid")]
        self.assertGreaterEqual(len(ids), 3)
        self.assertEqual(sorted(returned), sorted(ids), "alerts of the store that enrich.work never returned (never printed)")
        file_audit(self, con, db)

    def test_defect_8_a_clock_that_steps_back_hides_a_later_purchase(self):
        """enrich.work decides that a watched wallet bought again by comparing two readings of the wall clock: fills.seen
        (feed._keep) and views.fetched (enrich.py:298). When the clock steps back between the evaluation and the next
        purchase (a time correction), the purchase is stored with seen < fetched: nothing ever reads the entry again and
        the heavy class is lost. Invariant: a purchase stored after an evaluation triggers the next one."""
        sim, con, db, t = self.entered()
        t[0] -= 120                                             # the clock is corrected two minutes back
        sim.buy(A, 1230, 5000.0, 0.10); sim.buy(A, 1240, 4000.0, 0.25); sim.fill(1242, SEED, 1500.0, side=1); sim.head = 1245
        self.a_pass(con, db, t)                                 # the two purchases are stored
        self.assertEqual(con.execute("select count(*) from fills where wallet=? and block>1200", (A,)).fetchone()[0], 2)
        for _ in range(12):
            t[0] += 700; self.a_pass(con, db, t)
        self.assertIn("C7_HEAVY_NEWCOMER", {r[0] for r in con.execute("select cls from alerts")})


# =====================================================================================================================
# Guards: claims of the commit that were attacked and held
# =====================================================================================================================
class GuardCrashAtEveryStep(Case):
    """Claims 1 to 4. The process dies before every statement, before every commit and after every commit of a pass."""
    H0, E, H1 = lib.Pipeline.H0, lib.Pipeline.E, lib.Pipeline.H1
    world, state, reference, restarted = lib.Pipeline.world, lib.Pipeline.state, lib.Pipeline.reference, lib.Pipeline.restarted

    def setUp(self):
        super().setUp(); self.now = int(__import__("time").time())

    def steps(self, name="count"):
        sim, db = self.world(name)
        with dying_at(0) as box:
            self.run_once(db)
        return box["n"]

    def test_guard_a_crash_at_every_step_of_a_full_pass(self):
        """watch, open_entries, work, evaluate, reconcile_alert_file: for every step k of the pass that reads 400 blocks,
        opens the entries, raises the alerts and writes the file, the process dies at step k and the engine is started
        again three times. Invariant: store and alert file end as those of an engine that never crashed."""
        ref, _ = self.reference(); n = self.steps()
        self.assertGreater(n, 200)
        for k in range(1, n + 1):
            with self.subTest(dies_at_step=k, of=n):
                sim, db = self.world(f"k{k}")
                with dying_at(k):
                    self.assertTrue(self.killed(db))
                self.restarted(ref, db)

    def test_guard_a_second_crash_during_the_restart(self):
        """The same, the restart dying too: 400 pairs (step of the pass, step of the restart) drawn with a fixed seed."""
        ref, _ = self.reference(); n = self.steps(); rnd = random.Random(5)
        for i in range(400):
            k, j = rnd.randint(1, n), rnd.randint(1, 60)
            with self.subTest(pass_dies_at=k, restart_dies_at=j):
                sim, db = self.world(f"p{i}")
                with dying_at(k):
                    self.assertTrue(self.killed(db))
                with dying_at(j):
                    self.killed(db)
                self.restarted(ref, db)

    def test_guard_a_crash_at_every_step_of_the_replay_at_start(self):
        """Claim 2 through the command. Eight refused logs are in the quarantine; the decoder is corrected; the engine is
        started and dies at every step of that start, then is started again twice. Invariant: each log that now decodes
        is counted once (coverage, row), marked once, journaled once; the journal chain holds."""
        world = lib.D1Quarantine.world
        sim, con = world(self, "count.sqlite", watched=False); con.close(); db = self.path("count.sqlite")
        self.run_once(db)
        with lib.corrected(), dying_at(0) as box:
            self.run_once(db)
        n = box["n"]; self.assertGreater(n, 20)
        for k in range(1, n + 1):
            with self.subTest(dies_at_step=k, of=n):
                name = f"q{k}.sqlite"; sim, con = world(self, name, watched=False); con.close(); db = self.path(name)
                self.run_once(db)
                with lib.corrected():
                    with dying_at(k):
                        self.killed(db)
                    self.run_once(db); self.run_once(db)
                    sim.decoder_fixed = True
                    con = self.open(name)
                    self.assertEqual(self.check(con, sim, quarantine=True), 1020)
                    done = {r[0] for r in con.execute("select id from quarantine where replayed is not null")}
                    self.assertEqual(done, {lib.qid(l) for l, t in sim.bad if t})
                    said = [json.loads(r[0])["id"] for r in con.execute("select body from journal where kind='quarantine_replayed'")]
                    self.assertEqual(sorted(said), sorted(done), "one journal entry per replayed log")
                    self.assertIsNone(store.verify_journal(con)[1]); con.close()


class GuardAlertFile(Case):
    """Claim 3: every alert of the store in the file exactly once, whatever the write that fails."""
    def world(self, name, n=6, in_file=(0, 1, 2)):
        con = self.open(name); db = self.path(name)
        for i in range(n):
            body = lib.alert(i)
            with con:
                con.execute("insert into alerts values(?,?,?,?,?,?,?,?)", (body["id"], body["class"], body["t_alert"], 1000.0 + i, body["wallets"]["wallet"], COND, 0,
                                                                         json.dumps(body, sort_keys=True)))
            if i in in_file:
                store.append_alert_file(db, body)
        return con, db

    def test_guard_the_process_dies_after_every_byte_of_the_reconciliation(self):
        """Three lines to append. The process dies after b bytes of them reached the file, for every b (a torn line, a
        whole line without its newline, a newline alone), then restarts; then it dies again after c more bytes."""
        con, db = self.world("size.sqlite"); before = os.path.getsize(db + ".alerts.jsonl")
        store.reconcile_alert_file(con, db); total = os.path.getsize(db + ".alerts.jsonl") - before; con.close()
        self.assertGreater(total, 600)
        for b in range(0, total + 1):
            with self.subTest(bytes_written=b):
                name = f"b{b}.sqlite"; con, db = self.world(name)
                with mock.patch.object(store, "open", Disk(b, die=True).open, create=True):
                    try:
                        store.reconcile_alert_file(con, db)
                    except Crash:
                        pass
                con.close(); con = self.open(name)
                with mock.patch.object(store, "open", Disk((b * 7) % 311, die=True).open, create=True):
                    try:
                        store.reconcile_alert_file(con, db)
                    except Crash:
                        pass
                con.close(); con = self.open(name)
                store.reconcile_alert_file(con, db)
                ids, torn = file_audit(self, con, db)
                self.assertEqual(len(ids), 6); self.assertLessEqual(torn, 2)
                self.assertEqual(store.verify_alert_file(db), (6 + torn, None))
                self.assertEqual(store.reconcile_alert_file(con, db), {"appended": 0, "torn": False, "orphans": 0})
                self.assertEqual(self.status(db)[0], 0); con.close()

    def test_guard_a_full_disk_at_every_byte_then_room_again(self):
        """The same with OSError 28 instead of a death, the engine going on: five passes each find `room` bytes free
        (enrich.work, which reconciles because the count of alerts differs from the checkpoint), then the disk has room."""
        for room in list(range(0, 40)) + list(range(40, 700, 13)):
            with self.subTest(bytes_free_at_each_pass=room):
                name = f"f{room}.sqlite"; con, db = self.world(name)
                for _ in range(5):
                    with mock.patch.object(store, "open", Disk(room).open, create=True):
                        try:
                            enrich.work(con, db, now=lambda: 5000.0)
                        except OSError:
                            pass
                    self.assertEqual(self.status(db)[0], 0 if not store.reconcile_alert_file(con, db, write=False)["appended"] else 1)
                enrich.work(con, db, now=lambda: 6000.0)
                ids, torn = file_audit(self, con, db)
                self.assertEqual(len(ids), 6)
                self.assertEqual(store.verify_alert_file(db)[1], None)
                self.assertEqual(self.status(db)[0], 0); con.close()

    def test_guard_the_checkpoint_alert_file_going_stale(self):
        """The count that enrich.work compares is wrong in every way a count can be: alerts deleted from the store, the
        checkpoint deleted, the checkpoint of another store. Invariant: the next pass leaves every alert in the file once,
        never deletes a line, and status ends with 0."""
        con, db = self.world("stale.sqlite", in_file=range(6)); store.reconcile_alert_file(con, db)
        with open(db + ".alerts.jsonl", "rb") as f:
            whole = f.read()
        with con:
            con.execute("delete from alerts where id=?", (lib.alert(1)["id"],))
        enrich.work(con, db, now=lambda: 5000.0)
        self.assertEqual(store.checkpoint(con, "alert_file"), {"alerts": 5})
        self.assertEqual(store.reconcile_alert_file(con, db, write=False), {"appended": 0, "torn": False, "orphans": 1})
        for value in (None, {"alerts": 99}, {"alerts": 0}):
            with con:
                con.execute("delete from checkpoints where key='alert_file'") if value is None else store.checkpoint(con, "alert_file", value)
            enrich.work(con, db, now=lambda: 5000.0)
            self.assertEqual(store.checkpoint(con, "alert_file"), {"alerts": 5})
        with open(db + ".alerts.jsonl", "rb") as f:
            self.assertEqual(f.read(), whole, "a line was added or removed")
        self.assertEqual(self.status(db)[0], 0)

    def test_guard_limit_a_file_emptied_by_hand_is_seen_by_status_and_repaired_at_the_next_start_only(self):
        """Limit, as claimed (the pass compares counts, not the file). The file is emptied while the store keeps its six
        alerts: status ends with 1; a pass repairs nothing (the counts agree); the next start repairs it."""
        con, db = self.world("hand.sqlite", in_file=range(6)); store.reconcile_alert_file(con, db)
        open(db + ".alerts.jsonl", "w").close()
        enrich.work(con, db, now=lambda: 5000.0)
        self.assertEqual(self.status(db)[0], 1)
        self.assertEqual(store.reconcile_alert_file(con, db, write=False)["appended"], 6)
        cli.recover(con, db)
        self.assertEqual(self.status(db)[0], 0); file_audit(self, con, db)


class GuardQuarantine(Case):
    """Claim 2: the identity of a quarantined log."""
    def test_guard_the_same_log_with_its_keys_in_another_order_is_one_row(self):
        con = self.open(); log = {"address": lib.CTF, "topics": ["0x01"], "data": "0x", "blockNumber": "0x3e8", "logIndex": "0x1", "transactionHash": "0xaa"}
        bad = lambda raw: {"tx": raw.get("transactionHash"), "log_index": raw.get("logIndex"), "block": 1000, "why": "ValueError: x", "raw": raw}
        with con:
            a = store.quarantine(con, bad(log), 1.0); b = store.quarantine(con, bad(dict(reversed(list(log.items())))), 2.0)
        self.assertEqual(a, b); self.assertEqual(con.execute("select count(*), min(seen) from quarantine").fetchone()[:], (1, 1.0))

    def test_guard_a_node_that_changes_the_letter_case_between_two_readings_of_a_block(self):
        """The first reading of the blocks is lost with its transaction (the process dies at the checkpoint); the second
        reading is served by a node that writes the hashes in upper case. Two ids would exist for one log if anything of
        the first reading had been kept. Invariant: one quarantine row per refused log, and after the decoder is
        corrected each log is counted once."""
        sim, con = lib.D1Quarantine.world(self, "case.sqlite", watched=False)
        with mock.patch.object(store, "checkpoint", lib.bomb(store.checkpoint, 3)):
            try:
                feed.watch(con)
            except Crash:
                pass
        con.close(); con = self.open("case.sqlite")
        for logs in sim.blocks.values():
            for l in logs:
                l["transactionHash"] = "0x" + l["transactionHash"][2:].upper()
        for f in sim.fills + [t for _, t in sim.bad if t]:
            f["tx"] = "0x" + f["tx"][2:].upper()
        self.passes(con, sim, 3, quarantine=True)
        self.assertEqual(con.execute("select count(*) from quarantine").fetchone()[0], 8)
        with lib.corrected():
            self.assertEqual(feed.replay_quarantine(con)["replayed"], 5); sim.decoder_fixed = True
            self.check(con, sim, quarantine=True)
            self.assertEqual(feed.replay_quarantine(con)["replayed"], 0); self.check(con, sim, quarantine=True)

    def test_guard_a_log_replayed_after_its_wallet_has_an_entry(self):
        """A purchase of wallet A is refused by the decoder while A enters with a later purchase and is watched. The
        decoder is corrected and the log replayed. Invariant: the fill is a row and counted once, the entry of A is the
        same row (not a second entry, not moved), and the watched entry is read again (the replayed fill is `seen` now)."""
        sim = self.wire(lib.Sim(1000)); sim.catalogue(); con = self.start(sim); db = self.path(); t = [sim.ts(1000)]
        sim.reject(1190, A, 6000.0, "side2", price=0.05)
        sim.fresh_bet(A, 1200, ((0, 2000.0, 0.05), (2, 3000.0, 0.05))); sim.fill(1203, SEED, 1500.0, side=1); sim.head = 1206; t[0] = sim.ts(1206) + 5
        self.one_pass(con, db, lambda: t[0])
        entry = tuple(con.execute("select t, tx, state from entries where wallet=?", (A,)).fetchone())
        self.assertEqual(entry[2], "watching")
        fetched = con.execute("select fetched from views where wallet=?", (A,)).fetchone()[0]
        with lib.corrected():
            t[0] += 30
            self.assertEqual(feed.replay_quarantine(con, now=lambda: t[0])["replayed"], 1); sim.decoder_fixed = True
            self.check(con, sim, quarantine=True)
            sim.history[A].insert(1, sim.row(A, "TRADE", sim.ts(1190), 6000.0, 0.05))
            t[0] += 700; self.one_pass(con, db, lambda: t[0])
            self.assertEqual(feed.replay_quarantine(con, now=lambda: t[0])["replayed"], 0)
        self.assertEqual([tuple(r) for r in con.execute("select t, tx, state from entries where wallet=?", (A,))], [entry])
        self.assertGreater(con.execute("select fetched from views where wallet=?", (A,)).fetchone()[0], fetched, "the watched entry was not read again")
        file_audit(self, con, db)


class GuardTwoProcesses(Case):
    """Claims 2 and 3 with real second processes on one database."""
    def child(self, *args):
        code = "import sys; sys.path.insert(0, sys.argv[1]); from phi_engine.__main__ import main; sys.exit(main(sys.argv[2:]))"
        r = subprocess.run([sys.executable, "-I", "-B", "-c", code, MON, *args], capture_output=True, text=True, timeout=60)
        return r.returncode, r.stdout + r.stderr

    def test_guard_run_and_replay_refuse_each_other_and_status_reads_beside_a_writer(self):
        sim, con = lib.D1Quarantine.world(self, "two.sqlite", watched=False); db = self.path("two.sqlite")
        self.passes(con, sim, 3, quarantine=True); store.reconcile_alert_file(con, db)
        before = lib.snapshot(con), con.execute("select count(*) from journal").fetchone()[0]
        lock = cli.locked(db); self.assertIsNotNone(lock)       # this process is the engine
        con.execute("begin immediate"); con.execute("insert into coverage values(1, 'uncommitted', 1, 1, 1.0)")   # in the middle of a chunk
        rc, out = self.child("quarantine", "--db", db, "--replay")
        self.assertEqual(rc, 2, out); self.assertIn("an engine is running", out)
        rc, out = self.child("run", "--db", db, "--once")
        self.assertEqual(rc, 2, out); self.assertIn("another engine", out)
        rc, out = self.child("status", "--db", db)
        self.assertEqual(rc, 0, out); self.assertIn("journal: ", out); self.assertNotIn("uncommitted", out)
        rc, out = self.child("quarantine", "--db", db)          # without --replay: a reading
        self.assertEqual(rc, 0, out); self.assertEqual(out.count("not decoded yet"), 8)
        con.rollback()
        self.assertEqual((lib.snapshot(con), con.execute("select count(*) from journal").fetchone()[0]), before, "a second process wrote in the store")
        lock.close()
        rc, out = self.child("quarantine", "--db", db, "--replay")
        self.assertEqual(rc, 0, out); self.assertIn('"replayed": 0', out)


class GuardWatchWindow(Case):
    """Claim 4: the watch of an entry ends on the chain read, not on the clock; a failing entry is bounded."""
    def test_guard_an_entry_is_not_closed_while_the_feed_has_not_read_its_24_hours(self):
        """The chain checkpoint stops (no node answers): the clock runs 30 days. Invariant: the entry stays under watch,
        nothing is journaled at each look, and it closes once the feed has read past its window."""
        sim, con, db, t = self.entered()
        journal = con.execute("select count(*) from journal").fetchone()[0]
        for _ in range(60):
            t[0] += 43200; enrich.work(con, db, now=lambda: t[0])
        self.assertEqual(con.execute("select state from entries where wallet=?", (A,)).fetchone()[0], "watching")
        self.assertEqual(con.execute("select count(*) from journal").fetchone()[0], journal)
        with con:
            store.checkpoint(con, "chain", dict(store.checkpoint(con, "chain"), block_ts=sim.ts(1200) + 86401))
        t[0] += 700; _, counts = enrich.work(con, db, now=lambda: t[0])
        self.assertEqual((con.execute("select state from entries where wallet=?", (A,)).fetchone()[0], counts["closed"]), ("done", 1))

    def test_guard_a_clock_set_in_the_past_closes_nothing_and_loses_nothing(self):
        sim, con, db, t = self.entered()
        with con:
            store.checkpoint(con, "chain", dict(store.checkpoint(con, "chain"), block_ts=sim.ts(1200) + 86401))
        late = sim.ts(1200) + 90000; t[0] -= 10 * 86400       # `late`: 25 hours after the entry
        for _ in range(5):
            t[0] += 700; enrich.work(con, db, now=lambda: t[0])
        self.assertEqual(con.execute("select state from entries where wallet=?", (A,)).fetchone()[0], "watching")
        enrich.work(con, db, now=lambda: late)
        self.assertEqual(con.execute("select state from entries where wallet=?", (A,)).fetchone()[0], "done")

    def test_guard_an_entry_that_always_raises_is_given_up_after_eight_tries_and_nine_journal_entries_at_most(self):
        """Measure of what the catch-all costs: tries, journal entries, time, and what status says (see defect 3)."""
        sim, con, db, t = self.two_wallets(); sim.poisoned.add(A)          # the history of A always raises KeyError
        journal = con.execute("select count(*) from journal").fetchone()[0]
        for _ in range(40):
            self.one_pass(con, db, lambda: t[0]); t[0] += 300
        e = con.execute("select state, tries, note from entries where wallet=?", (A,)).fetchone()[:]
        kinds = dict(con.execute("select kind, count(*) from journal where seq>? and kind like 'entry%' group by kind", (journal,)).fetchall())
        self.assertEqual((e[0], e[1]), ("unavailable", 8)); self.assertIn("KeyError", e[2])
        self.assertEqual(kinds, {"entry_error": 7, "entry_unavailable": 1})
        self.assertEqual(con.execute("select state from entries where wallet=?", (B,)).fetchone()[0], "watching")
        con.close(); self.assertEqual(self.status(db)[0], 0)


if __name__ == "__main__":
    unittest.main()

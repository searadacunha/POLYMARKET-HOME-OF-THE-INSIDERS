"""The registry created by phi_registry.connect(): every index its portable migrations declare exists on the declared
columns, and the lookups of the code are answered through an index (EXPLAIN QUERY PLAN), except the full scans listed in
SCANS, asserted as they are, with the proposed fix shown to remove the scan when an index can.

Each SQL text is checked to appear verbatim in phi_registry.py. Not listed on purpose: build, digest, export and the
GROUP BY counts of brief and task_stats, which read whole tables by design. Run from integrations/phi_registry:
    python3 -B tests/test_indexes.py
"""
import re
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import phi_registry as reg  # noqa: E402

DECLARED = re.compile(r"CREATE INDEX IF NOT EXISTS (\w+) ON (\w+) \(([^)]*)\)")
CODE = (HERE.parent / "phi_registry.py").read_text(encoding="utf-8")

LOOKUPS = [
    ["SELECT id, title, state, objective, conclusions, limits FROM investigations WHERE id = ?"],
    ["SELECT finding_id AS finding, level, substr(claim, 1, 160) AS claim FROM findings WHERE investigation_id = ? ", "ORDER BY finding_id"],
    ["SELECT kind, text FROM open_items WHERE investigation_id = ? ORDER BY kind, seq"],
    ["SELECT scope, files, first_ref FROM wallet_mentions WHERE address = ? ORDER BY files DESC, scope"],
    ["SELECT f.investigation_id AS investigation, f.finding_id AS finding, f.level, substr(f.claim, 1, 160) AS claim ",
     "FROM finding_addresses x JOIN findings f USING (investigation_id, finding_id) WHERE x.address = ? ",
     "ORDER BY f.investigation_id, f.finding_id"],
    ["SELECT investigation_id AS investigation, finding_id AS finding, substr(claim, 1, 140) AS claim FROM findings ",
     "WHERE level = 'REFUTED' ORDER BY investigation_id, finding_id"],
    ["SELECT id, claimed_by FROM agent_tasks WHERE status = 'running' AND lease_until < ? ", "AND attempts >= max_attempts"],
    ["SELECT id, status, claimed_by FROM agent_tasks WHERE status = 'queued' OR (status = 'running' AND lease_until < ?) ",
     "ORDER BY priority, created_at, id LIMIT 1"],
    ["SELECT 1 FROM agent_tasks WHERE id = ? AND status = 'running' AND claimed_by = ? AND attempts = ?"],
    ["UPDATE agent_tasks SET lease_until = ?, updated_at = ? WHERE id = ?"],
    ["UPDATE agent_tasks SET status = 'done', result_ref = ?, lease_until = NULL, updated_at = ? WHERE id = ?"],
]
# (pieces, scanned table, proposed fix or None when no b-tree index can serve the condition)
SCANS = [
    # brief(): kind is the second column of the primary key (investigation_id, kind, seq).
    (["SELECT investigation_id AS investigation, substr(text, 1, 140) AS text FROM open_items WHERE kind = 'missing' ",
      "ORDER BY investigation_id, seq"], "open_items", "CREATE INDEX open_items_kind ON open_items (kind, investigation_id, seq)"),
    # check() on an address: LIKE '%:<address>' has a leading wildcard.
    (["SELECT id, status, claimed_by FROM agent_tasks WHERE dedup_key LIKE ?"], "agent_tasks", None),
]


def plan(con, sql):
    """The detail lines of EXPLAIN QUERY PLAN for `sql`, every parameter bound to null."""
    return [row[3] for row in con.execute("EXPLAIN QUERY PLAN " + sql, [None] * sql.count("?"))]


class Indexes(unittest.TestCase):
    def setUp(self):
        self.con = reg.connect(":memory:")
        self.addCleanup(self.con.close)

    def test_every_declared_index_exists_on_its_columns(self):
        declared = [d for sql in sorted(reg.MIGRATIONS.glob("*.sql")) if not sql.name.endswith(".pg.sql")
                    for d in DECLARED.findall(sql.read_text())]
        self.assertEqual([name for name, _, _ in declared],
                         ["findings_level", "finding_addresses_address", "wallet_mentions_scope", "agent_tasks_queue", "task_events_task"])
        for name, table, columns in declared:
            with self.subTest(index=name):
                self.assertIn(name, [r[1] for r in self.con.execute(f"PRAGMA index_list({table})")])
                self.assertEqual([r[2] for r in self.con.execute(f"PRAGMA index_info({name})")], [c.strip() for c in columns.split(",")])

    def test_the_plan_reader_tells_a_scan_from_a_search(self):
        # Negative and positive control: claim has no index, address leads finding_addresses_address.
        self.assertEqual(plan(self.con, "SELECT * FROM findings WHERE claim = ?"), ["SCAN findings"])
        self.assertEqual(plan(self.con, "SELECT * FROM finding_addresses WHERE address = ?"),
                         ["SEARCH finding_addresses USING INDEX finding_addresses_address (address=?)"])

    def test_the_lookups_of_the_code_use_an_index(self):
        for pieces in LOOKUPS:
            sql = "".join(pieces)
            with self.subTest(sql=sql):
                self.assertTrue(all(p in CODE for p in pieces), "the query is no longer written this way in phi_registry.py")
                lines = plan(self.con, sql)
                self.assertFalse([line for line in lines if line.startswith("SCAN ")], lines)
                self.assertTrue(any(" USING " in line for line in lines), lines)

    def test_the_reported_full_scans_and_their_fix(self):
        for pieces, table, fix in SCANS:
            sql = "".join(pieces)
            with self.subTest(sql=sql):
                self.assertTrue(all(p in CODE for p in pieces), "the query is no longer written this way in phi_registry.py")
                self.assertTrue(any(line.startswith(f"SCAN {table}") for line in plan(self.con, sql)), plan(self.con, sql))
                if fix:
                    self.con.execute(fix)
                    self.assertFalse(any(line.startswith(f"SCAN {table}") for line in plan(self.con, sql)), plan(self.con, sql))


if __name__ == "__main__":
    unittest.main()

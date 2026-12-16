import concurrent.futures
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from workflow import Refused, operate


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.database = Path(directory.name) / "test.db"

    def call(self, command, ticket="T1", category=None):
        return operate(self.database, command, ticket, category)

    def count_effects(self):
        with sqlite3.connect(self.database) as db:
            return db.execute("SELECT count(*) FROM routed").fetchone()[0]

    def test_no_approval_no_effect(self):
        self.call("submit", category="billing")
        with self.assertRaisesRegex(Refused, "pending"):
            self.call("run")
        self.assertEqual(self.count_effects(), 0)

    def test_rejected_is_terminal(self):
        self.call("submit", category="technical")
        self.call("reject")
        for command in ("approve", "run"):
            with self.assertRaisesRegex(Refused, "rejected"):
                self.call(command)
        self.assertEqual(self.count_effects(), 0)

    def test_idempotent_submit_and_conflicting_payload(self):
        self.call("submit", category="technical")
        self.assertTrue(self.call("submit", category="technical")["duplicate"])
        with self.assertRaisesRegex(Refused, "different request"):
            self.call("submit", category="billing")
        self.assertEqual(self.call("status")["destination"], "support")

    def test_parallel_retries_record_one_effect(self):
        self.call("submit", category="technical")
        self.call("approve")
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
            results = list(pool.map(lambda _: self.call("run"), range(10)))
        self.assertEqual(sum(not result.get("duplicate") for result in results), 1)
        self.assertEqual(self.count_effects(), 1)

    def test_write_failure_rolls_back_effect_and_state(self):
        self.call("submit", category="billing")
        self.call("approve")
        with sqlite3.connect(self.database) as db:
            db.execute("""CREATE TRIGGER injected_failure BEFORE UPDATE ON tickets
                          WHEN NEW.state = 'completed'
                          BEGIN SELECT RAISE(ABORT, 'synthetic failure'); END""")
        with self.assertRaisesRegex(sqlite3.IntegrityError, "synthetic failure"):
            self.call("run")
        self.assertEqual(self.count_effects(), 0)
        self.assertEqual(self.call("status")["state"], "approved")

    def test_recovers_after_a_rolled_back_write(self):
        self.call("submit", category="billing")
        self.call("approve")
        with sqlite3.connect(self.database) as db:
            db.execute("""CREATE TRIGGER injected_failure BEFORE UPDATE ON tickets
                          WHEN NEW.state = 'completed'
                          BEGIN SELECT RAISE(ABORT, 'synthetic failure'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            self.call("run")
        self.assertEqual(self.count_effects(), 0)
        with sqlite3.connect(self.database) as db:
            db.execute("DROP TRIGGER injected_failure")
        self.assertEqual(self.call("run")["state"], "completed")
        self.assertTrue(self.call("run")["duplicate"])
        self.assertEqual(self.count_effects(), 1)

    def test_cli_persists_across_processes(self):
        terminal = Path(__file__).with_name("workflow.py")
        def cli(*args, code=0):
            p = subprocess.run([sys.executable, str(terminal), "--db", str(self.database), *args],
                               capture_output=True, text=True, check=False)
            self.assertEqual(p.returncode, code, p.stderr)
            return json.loads(p.stdout)
        cli("submit", "T1", "billing")
        cli("run", "T1", code=2)
        cli("approve", "T1")
        cli("run", "T1")
        self.assertTrue(cli("run", "T1")["duplicate"])
        self.assertEqual(cli("status", "T1")["routed"], "accounts")
        self.assertEqual(self.count_effects(), 1)


if __name__ == "__main__":
    unittest.main()

import sqlite3
import tempfile
import unittest
from pathlib import Path
from load_cases import HERE, load_cases


class CaseTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.sample = HERE / "data/delivery.csv"

    def test_late_version_is_kept_without_reopening_case(self):
        self.assertEqual(load_cases(self.db, self.sample), {"inserted": 4, "replayed": 1})
        current = self.db.execute("SELECT version, workflow_status FROM current_cases WHERE case_id='DEMO-01'")
        self.assertEqual(current.fetchone(), (3, "closed"))
        history = self.db.execute("SELECT version FROM case_history WHERE case_id='DEMO-01' ORDER BY version")
        self.assertEqual(history.fetchall(), [(1,), (2,), (3,)])

    def test_replay_keeps_first_receipt(self):
        load_cases(self.db, self.sample)
        self.assertEqual(load_cases(self.db, self.sample), {"inserted": 0, "replayed": 5})
        first = self.db.execute("SELECT first_received_utc FROM case_history WHERE case_id='DEMO-01' AND version=3")
        self.assertEqual(first.fetchone()[0], "2025-01-11T09:00:00Z")

    def test_earlier_receipt_on_replay_updates_only_the_matching_version(self):
        load_cases(self.db, self.sample)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "earlier.csv"
            path.write_text("case_id,version,workflow_status,received_utc\n"
                            "DEMO-01,3,closed,2025-01-11T08:30:00Z\n", encoding="utf-8")
            self.assertEqual(load_cases(self.db, path), {"inserted": 0, "replayed": 1})

        receipts = self.db.execute("""
            SELECT version, first_received_utc FROM case_history
            WHERE case_id = 'DEMO-01' ORDER BY version
        """)
        self.assertEqual(receipts.fetchall(), [
            (1, "2025-01-10T08:00:00Z"),
            (2, "2025-01-12T10:00:00Z"),
            (3, "2025-01-11T08:30:00Z"),
        ])

    def test_conflict_rolls_back_whole_delivery(self):
        load_cases(self.db, self.sample)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "conflict.csv"
            path.write_text("case_id,version,workflow_status,received_utc\n"
                            "DEMO-03,1,open,2025-01-13T08:00:00Z\n"
                            "DEMO-01,3,in_review,2025-01-13T08:01:00Z\n")
            with self.assertRaisesRegex(ValueError, "Conflicting payload"):
                load_cases(self.db, path)
        self.assertEqual(self.db.execute("SELECT count(*) FROM case_history").fetchone()[0], 4)

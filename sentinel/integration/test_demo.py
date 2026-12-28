"""Real SQLite writes, including a second change during the single retry."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from sentinel.guard import ConflictError, Guard
from sentinel.telemetry import Telemetry
if __package__:
    from .demo import record_case, recheck_once
else:
    from demo import record_case, recheck_once


class RetryTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.guard = Guard(Path(folder.name) / "warehouse.sqlite")

    def test_sold_out_and_restored(self):
        for case, expected in (("S-009", ("defer", "ineligible")),
                               ("S-011", ("recommend", "verified"))):
            first = record_case(self.guard, Telemetry(), case)
            self.assertEqual((first["action"], first["reason"]), ("defer", "stale_revision"))
            retry = recheck_once(self.guard, first)
            self.assertEqual((retry["action"], retry["reason"]), expected)
            self.assertEqual(recheck_once(self.guard, first), retry)
        self.assertEqual(self.guard.audit(), dict(ok=True, receipts=4, events=9, errors=[]))

    def test_change_during_recheck_is_terminal(self):
        first = record_case(self.guard, Telemetry(), "S-011")

        class SecondWriter(Guard):
            def read(self, case):
                facts = super().read(case)
                Guard(self.path).change(case, 4, 2, False)
                return facts

        retry = recheck_once(SecondWriter(self.guard.path), first)
        self.assertEqual((retry["action"], retry["reason"]), ("defer", "stale_revision"))
        self.assertEqual((retry["verified_revision"], retry["commit_revision"]), (3, 4))
        self.assertEqual(recheck_once(self.guard, retry), retry)
        with self.assertRaises(ConflictError):
            recheck_once(self.guard, first)  # Retry key already bound to revision 3.
        self.assertEqual(self.guard.audit(), dict(ok=True, receipts=2, events=6, errors=[]))

    def test_never_upgrades_a_veto_or_invalid_proof(self):
        self.guard.seed("x", "booking", 5, 1, True)
        for i, (proposal, proof) in enumerate([
            ("defer", 4), ("review", 5), ("recommend", None), ("recommend", 6)
        ]):
            receipt = self.guard.record(str(i), "x", proposal, proof)
            self.assertEqual(recheck_once(self.guard, receipt), receipt)
            self.assertNotEqual(receipt["action"], "recommend")
        self.assertEqual(self.guard.audit()["receipts"], 4)

    def test_local_span_sample_matches_sqlite(self):
        sample = Path(__file__).with_name("replay.jsonl")
        rows = [json.loads(line) for line in sample.read_text(encoding="utf-8").splitlines()]
        roots = [row for row in rows if row["span.op"] == "frankenstate.run"]
        self.assertEqual([root["frankenstate.case_id"] for root in roots], ["S-009", "S-011"])
        self.assertEqual(len(rows), 8)
        for root in roots:
            receipt = record_case(self.guard, Telemetry(), root["frankenstate.case_id"])
            for key, field in (("final", "action"), ("guard_reason", "reason"),
                               ("verified_revision", "verified_revision"),
                               ("commit_revision", "commit_revision")):
                self.assertEqual(root["frankenstate." + key], receipt[field])
            children = [row for row in rows if row["parent_span"] == root["id"]]
            self.assertCountEqual([row["span.op"] for row in children],
                                  ["db.transaction", "frankenstate.verify", "frankenstate.audit"])
            self.assertTrue(all(row["trace"] == root["trace"] for row in children))


if __name__ == "__main__":
    unittest.main()

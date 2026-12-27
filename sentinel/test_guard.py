"""Run from the repo root with python3 -B -m unittest sentinel.test_guard -v."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest

if __package__:
    from .guard import ConflictError, Guard
else:
    from guard import ConflictError, Guard


class GuardTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "example.sqlite"
        self.g = Guard(self.path)
        self.g.seed("w", "warehouse", 1004, 5, True)

    def sql(self, query):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(query)

    def clean(self, receipts, events):
        self.assertEqual(self.g.audit(), dict(ok=True, receipts=receipts, events=events, errors=[]))

    def test_safe_proposals_and_no_inventory_effect(self):
        original = self.g.read("w")
        for action, reason in (("recommend", "verified"), ("defer", "proposal_defer"),
                                ("review", "proposal_review")):
            receipt = self.g.record(action, "w", action, original["revision"])
            self.assertEqual((receipt["action"], receipt["reason"]), (action, reason))
            self.assertEqual(self.g.read("w"), original)
        self.clean(3, 4)

    def test_missing_future_and_previous_proof(self):
        for proof, reason in ((None, "missing_proof"), (1005, "stale_revision"),
                              (1003, "stale_revision")):
            receipt = self.g.record(str(proof), "w", "recommend", proof)
            self.assertEqual((receipt["action"], receipt["reason"]), ("defer", reason))
        self.clean(3, 4)

    def test_stock_depleted_between_verification_and_record(self):
        verified = self.g.read("w")
        Guard(self.path).change("w", 1005, 0, True)
        old = self.g.record("old", "w", "recommend", verified["revision"])
        self.assertEqual((old["action"], old["reason"], old["commit_revision"], old["stock"]),
                         ("defer", "stale_revision", 1005, 0))
        fresh = self.g.record("fresh", "w", "recommend", 1005)
        self.assertEqual((fresh["action"], fresh["reason"]), ("defer", "ineligible"))
        self.clean(2, 4)

    def test_membership_revoked_then_restored_aba(self):
        self.g.seed("b", "booking", 0, 1, True)
        before = self.g.read("b")
        self.g.change("b", 1, 1, False)
        revoked = self.g.record("revoked", "b", "recommend", 1)
        self.assertEqual((revoked["action"], revoked["reason"]), ("defer", "ineligible"))
        self.g.change("b", 2, 1, True)
        restored = self.g.record("restored", "b", "recommend", before["revision"])
        self.assertEqual((restored["stock"], restored["approved"]), (before["stock"], before["approved"]))
        self.assertEqual((restored["action"], restored["reason"]), ("defer", "stale_revision"))
        current = self.g.record("fresh", "b", "recommend", 2)
        self.assertEqual((current["action"], current["domain"]), ("recommend", "booking"))
        self.clean(3, 7)

    def test_replay_after_reopen_and_revocation(self):
        original = self.g.record("same", "w", "recommend", 1004)
        self.g.change("w", 1010, 5, False)
        reopened = Guard(self.path)
        self.assertEqual(reopened.record("same", "w", "recommend", 1004), original)
        self.assertEqual(reopened.record("new", "w", "recommend", 1004)["action"], "defer")
        self.clean(2, 4)

    def test_conflicting_payloads_do_not_write(self):
        self.g.record("same", "w", "recommend", 1004)
        for payload in (("other", "recommend", 1004), ("w", "defer", 1004),
                        ("w", "recommend", None), ("w", "recommend", 1003)):
            with self.assertRaises(ConflictError):
                self.g.record("same", *payload)
        self.clean(1, 2)

    def test_bad_inputs_never_get_receipts(self):
        for proof in (True, "1004", 1004.0, -1, 2**63):
            with self.assertRaises(ValueError):
                self.g.record("bad", "w", "recommend", proof)
        with self.assertRaises(ValueError):
            self.g.record("bad", "w", "ship", 1004)
        with self.assertRaises(KeyError):
            self.g.record("bad", "absent", "recommend", 1004)
        with self.assertRaises(ConflictError):
            self.g.seed("w", "booking", 1005, 1, True)
        for revision in (1004, 1003):
            with self.assertRaises(ConflictError):
                self.g.change("w", revision, 0, False)
        for facts in ((1005, -1, True), (1005, 1, "false"), (1005, True, False)):
            with self.assertRaises(ValueError):
                self.g.change("w", *facts)
        self.clean(0, 1)

    def test_failed_receipt_insert_rolls_back_ledger(self):
        self.sql("""CREATE TRIGGER fail_insert BEFORE INSERT ON receipts
                    BEGIN SELECT RAISE(ABORT, 'interrupted'); END""")
        with self.assertRaisesRegex(sqlite3.IntegrityError, "interrupted"):
            self.g.record("retry", "w", "recommend", 1004)
        self.clean(0, 1)
        self.sql("DROP TRIGGER fail_insert")
        self.assertEqual(self.g.record("retry", "w", "recommend", 1004)["seq"], 2)
        self.clean(1, 2)

    def test_concurrent_identical_and_conflicting_requests(self):
        barrier = Barrier(8)

        def worker(proposal):
            barrier.wait(timeout=10)
            try:
                return self.g.record("race", "w", proposal, 1004)
            except ConflictError:
                return None

        proposals = ["recommend", "defer"] * 4
        with ThreadPoolExecutor(max_workers=len(proposals)) as pool:
            results = list(pool.map(worker, proposals))
        winner = next(r for r in results if r)
        for proposal, actual in zip(proposals, results):
            self.assertEqual(actual, winner if proposal == winner["proposal"] else None)
        self.clean(1, 2)

    def test_concurrent_revoke_is_serialized_with_receipts(self):
        barrier = Barrier(9)

        def worker(index):
            barrier.wait(timeout=10)
            if index == 4:
                self.g.change("w", 1005, 5, False)
                return None
            return self.g.record(str(index), "w", "recommend", 1004)

        with ThreadPoolExecutor(max_workers=9) as pool:
            results = list(pool.map(worker, range(9)))
        receipts = [r for r in results if r]
        self.assertEqual(len(receipts), 8)
        # One sequence position between seed (1) and the final event (10) is the revoke.
        missing = set(range(2, 11)) - {r["seq"] for r in receipts}
        self.assertEqual(len(missing), 1)
        revoke = missing.pop()
        for r in receipts:
            expected = (1004, True, "recommend") if r["seq"] < revoke else (1005, False, "defer")
            self.assertEqual((r["commit_revision"], r["approved"], r["action"]), expected)
        self.clean(8, 10)

    def test_checker_detects_rewritten_and_missing_receipts(self):
        self.g.record("fail", "w", "recommend", None)
        self.g.record("ok", "w", "recommend", 1004)
        self.sql("UPDATE receipts SET action='recommend', reason='verified', verified_revision=1004 WHERE seq=2")
        self.sql("DELETE FROM receipts WHERE seq=3")
        report = self.g.audit()
        self.assertFalse(report["ok"])
        self.assertEqual(report["errors"], [
            "event 2: receipt mismatch in verified_revision",
            "event 2: receipt mismatch in action",
            "event 2: receipt mismatch in reason",
            "event 3: missing receipt or state",
        ])

    def test_checker_replays_history_in_order(self):
        self.g.record("pass", "w", "recommend", 1004)
        self.g.change("w", 1005, 0, False)
        self.clean(1, 3)
        self.sql("UPDATE ledger SET approved=0 WHERE seq=1")
        self.assertIn("event 2: receipt mismatch in action", self.g.audit()["errors"])

    def test_database_isolation(self):
        other = Guard(self.path.with_name("another.sqlite"))
        other.seed("w", "booking", 1004, 0, True)
        self.assertEqual(other.record("other", "w", "recommend", 1004)["action"], "defer")
        self.assertEqual(self.g.read("w")["stock"], 5)
        self.clean(0, 1)


if __name__ == "__main__":
    unittest.main()

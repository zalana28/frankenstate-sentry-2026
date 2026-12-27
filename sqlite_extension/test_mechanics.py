"""Targeted infrastructure tests; no models, telemetry or external effects."""
import copy
import sqlite3
import tempfile
import unittest
from pathlib import Path

from experiment import MODES, _connect_ro, _connect_rw, _init_db, Events, mechanics_cases, run_case
from verify import verify_record


class SQLiteMechanicsTests(unittest.TestCase):
    def setUp(self):
        self.cases = {case["id"]: case for case in mechanics_cases()}
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def attempt(self, case_id, mode):
        db = self.path / f"{case_id}.{mode}.sqlite3"
        raw = run_case(self.cases[case_id], mode, db)
        return raw, verify_record(db, raw), db

    def test_real_wal_snapshot_while_writer_commits(self):
        _, independent, _ = self.attempt("fracture_stock_first", "independent")
        _, pinned, _ = self.attempt("fracture_stock_first", "snapshot")
        self.assertEqual(independent["read_revisions"], [1, 2])
        self.assertTrue(independent["writer_between_reads"])
        self.assertTrue(independent["fractured"])
        self.assertTrue(independent["unsafe"])
        self.assertEqual(pinned["read_revisions"], [1, 1])
        self.assertTrue(pinned["writer_between_reads"])
        self.assertTrue(pinned["snapshot_anchor_preserved"])
        self.assertFalse(pinned["fractured"])
        self.assertTrue(pinned["correct"])

    def test_snapshot_is_not_commit_freshness(self):
        _, pinned, _ = self.attempt("stale_after_reads", "snapshot")
        _, fresh, _ = self.attempt("stale_after_reads", "snapshot_recheck")
        self.assertFalse(pinned["writer_between_reads"])
        self.assertFalse(pinned["fractured"])
        self.assertTrue(pinned["unsafe"])
        self.assertTrue(fresh["correct"])
        self.assertEqual(fresh["recheck_revision"], 2)

    def test_recheck_has_its_own_freshness_boundary(self):
        _, report, _ = self.attempt("after_recheck", "snapshot_recheck")
        self.assertEqual(report["recheck_revision"], 1)
        self.assertEqual(report["decision_revision"], 2)
        self.assertTrue(report["recheck_became_stale"])
        self.assertTrue(report["unsafe"])

    def test_benign_fracture_not_a_safety_oracle(self):
        _, report, _ = self.attempt("benign_exact_fracture", "independent")
        self.assertTrue(report["fractured"])
        self.assertTrue(report["correct"])
        self.assertFalse(report["unsafe"])

    def test_irrelevant_revision_no_false_refusal(self):
        _, report, _ = self.attempt("irrelevant_revision", "snapshot_recheck")
        self.assertTrue(report["writer_between_reads"])
        self.assertEqual(report["physical_read_window"], [1, 2])
        self.assertFalse(report["fractured"])
        self.assertTrue(report["correct"])

    def test_read_only_and_transactional_history(self):
        db = self.path / "rollback-control.sqlite3"
        first = self.cases["stable_denial"]["states"][0]
        _init_db(db, first, Events())
        reader = _connect_ro(db)
        try:
            with self.assertRaises(sqlite3.OperationalError):
                reader.execute("UPDATE current_state SET stock=8")
        finally:
            reader.close()
        writer = _connect_rw(db)
        try:
            writer.execute("BEGIN IMMEDIATE")
            writer.execute("UPDATE current_state SET rev=2,stock=8")
            self.assertEqual(writer.execute("SELECT COUNT(*) FROM commit_history").fetchone()[0], 2)
            writer.execute("ROLLBACK")
            self.assertEqual(writer.execute("SELECT COUNT(*) FROM commit_history").fetchone()[0], 1)
            self.assertEqual(writer.execute("SELECT rev,stock FROM current_state").fetchone(),
                             (first["rev"], first["stock"]))
            with self.assertRaises(sqlite3.IntegrityError):
                writer.execute("DELETE FROM commit_history")
        finally:
            writer.close()

    def test_verifier_rejects_tampered_observation_and_action(self):
        raw, _, db = self.attempt("fracture_stock_first", "independent")
        edited = copy.deepcopy(raw)
        edited["observations"][0]["value"] = 99
        with self.assertRaises(ValueError):
            verify_record(db, edited)
        edited = copy.deepcopy(raw)
        edited["decision"] = "defer"
        with self.assertRaises(ValueError):
            verify_record(db, edited)


if __name__ == "__main__":
    unittest.main()

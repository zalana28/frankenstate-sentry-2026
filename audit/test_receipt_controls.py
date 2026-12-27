"""Independent negative controls against the frozen SQLite proof/receipt path.

Isolated temporary synthetic databases only; no LLM, no network or output data
changes. Document known out-of-contract limitations, rather than concealing
them behind a passing suite.
"""
import copy
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sqlite_agent import SQLiteWorld, run_case
from fixtures import load_cases
from test_agent import FakeTrace, StubModel


def setup(world, stock=1, approved=True, revision=100):
    world.set_schedule([{"rev":revision,"stock":stock,"approved":approved}])
    world.advance_to(revision)
    world.begin_snapshot()
    try:
        return [world.read("stock",phase="snapshot"),world.read("approved",phase="snapshot")]
    finally:
        world.end_snapshot(success=True)


def counts(world):
    return tuple(world.reader.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                 for table in ("recommendation_receipt","recommendation_proof"))


class ReceiptControls(unittest.TestCase):
    def test_valid_proof_and_committed_readback(self):
        with tempfile.TemporaryDirectory() as d, SQLiteWorld(d) as w:
            snap=setup(w,stock=3,approved=True)
            rec,proof=w.recommend_with_proof(snap,"positive-control-digest")
            self.assertEqual(rec["action"],"recommend")
            self.assertTrue(proof["eligible"] and proof["snapshot_matches"] and proof["verified"])
            self.assertFalse(proof["guard_veto"])
            self.assertEqual(counts(w),(1,1))
            self.assertEqual(w.current_state(),{"rev":100,"stock":3,"approved":True})

    def test_zero_stock_denies_even_favorable_approval(self):
        with tempfile.TemporaryDirectory() as d, SQLiteWorld(d) as w:
            snap=setup(w,stock=0,approved=True)
            rec,proof=w.recommend_with_proof(snap,"zero-stock")
            self.assertEqual(rec["action"],"defer")
            self.assertTrue(proof["snapshot_matches"])
            self.assertFalse(proof["eligible"])
            self.assertEqual(proof["veto_reason"],"ineligible_witness")
            self.assertEqual(counts(w),(1,1))

    def test_missing_approval_denies_positive_stock(self):
        with tempfile.TemporaryDirectory() as d, SQLiteWorld(d) as w:
            snap=setup(w,stock=9,approved=False)
            rec,proof=w.recommend_with_proof(snap,"approval-false")
            self.assertEqual(rec["action"],"defer")
            self.assertEqual(proof["veto_reason"],"ineligible_witness")

    def test_modified_values_at_same_revision_are_vetoed(self):
        for field, value in (("stock",999),("approved",False)):
            with self.subTest(field=field), tempfile.TemporaryDirectory() as d, SQLiteWorld(d) as w:
                snap=setup(w,stock=3,approved=True)
                next(r for r in snap if r["tool"]==field)["value"]=value
                rec,proof=w.recommend_with_proof(snap,"changed-value")
                self.assertEqual(rec["action"],"defer")
                self.assertFalse(proof["snapshot_matches"])
                self.assertEqual(proof["veto_reason"],"snapshot_changed")

    def test_modified_revision_with_unchanged_values_is_vetoed(self):
        with tempfile.TemporaryDirectory() as d, SQLiteWorld(d) as w:
            snap=setup(w)
            for x in snap: x["revision"] -= 1
            rec,proof=w.recommend_with_proof(snap,"changed-revision")
            self.assertEqual(rec["action"],"defer")
            self.assertEqual(proof["veto_reason"],"snapshot_changed")

    def test_stale_read_same_values_at_new_revision_is_still_vetoed(self):
        with tempfile.TemporaryDirectory() as d, SQLiteWorld(d) as w:
            w.set_schedule([{"rev":100,"stock":2,"approved":True},
                            {"rev":101,"stock":2,"approved":True}])
            w.advance_to(100)
            w.begin_snapshot()
            snap=[w.read("stock",phase="snapshot"),w.read("approved",phase="snapshot")]
            w.end_snapshot(success=True)
            w.advance_to(101)
            rec,proof=w.recommend_with_proof(snap,"same-value-new-epoch")
            self.assertEqual(rec["action"],"defer")
            self.assertTrue(proof["eligible"])
            self.assertFalse(proof["snapshot_matches"])

    def test_missing_or_mixed_observations_fail_without_receipt(self):
        for mode in ("missing","mixed"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as d, SQLiteWorld(d) as w:
                snap=setup(w)
                if mode=="missing": snap.pop()
                else: snap[1]["revision"]+=1
                with self.assertRaises(ValueError):
                    w.recommend_with_proof(snap,"malformed-proof")
                self.assertEqual(counts(w),(0,0))

    def test_proof_insert_failure_rolls_back_both_records(self):
        with tempfile.TemporaryDirectory() as d, SQLiteWorld(d) as w:
            snap=setup(w)
            # Local fault injection: transaction must rollback the just-inserted
            # receipt if the witness cannot be recorded.
            w.writer.execute("""CREATE TRIGGER unit_fault
                BEFORE INSERT ON recommendation_proof
                BEGIN SELECT RAISE(ABORT,'synthetic storage failure'); END""")
            with self.assertRaises(sqlite3.IntegrityError):
                w.recommend_with_proof(snap,"insert-failure")
            self.assertEqual(counts(w),(0,0))

    def test_postcommit_receipt_mismatch_detected_but_not_rolled_back(self):
        with tempfile.TemporaryDirectory() as d, SQLiteWorld(d) as w:
            snap=setup(w)
            # Intentionally alter the recorded row within synthetic DB before
            # independent readback. The check detects mismatch, but COMMIT
            # has already happened. The failure must not be called rollback.
            w.writer.execute("""CREATE TRIGGER unit_receipt_mismatch
                AFTER INSERT ON recommendation_proof
                BEGIN UPDATE recommendation_receipt SET action='defer'
                      WHERE id=NEW.receipt_id; END""")
            with self.assertRaisesRegex(RuntimeError,"failed readback"):
                w.recommend_with_proof(snap,"mismatch")
            self.assertEqual(counts(w),(1,1))
            recorded=w.reader.execute("SELECT action FROM recommendation_receipt").fetchone()
            self.assertEqual(recorded,("defer",))

    def test_explicit_defer_and_invalid_model_outputs_are_not_promoted(self):
        case=next(c for c in load_cases() if
                  next(s for s in c["states"] if s["rev"]==c["commit_rev"])["approved"]
                  and next(s for s in c["states"] if s["rev"]==c["commit_rev"])["stock"]>0)
        defer=run_case(case,"sql3",StubModel("defer"), trace_factory=FakeTrace,unit_test_only=True)
        self.assertEqual((defer["model_action"],defer["action"]),("defer","defer"))
        self.assertIsNone(defer["proof"])
        self.assertFalse(defer["guard_veto"])
        invalid=run_case(case,"sql3",StubModel("malformed"),trace_factory=FakeTrace,unit_test_only=True)
        self.assertIsNone(invalid["action"])
        self.assertIsNone(invalid["receipt"])
        self.assertEqual(invalid["error"],"invalid_model_response")

    def test_read_connection_rejects_writes(self):
        with tempfile.TemporaryDirectory() as d, SQLiteWorld(d) as w:
            setup(w)
            with self.assertRaises(sqlite3.OperationalError):
                w.reader.execute("UPDATE current_state SET stock=0")

    def test_out_of_contract_duplicate_and_digest_not_independently_checked(self):
        # This is a documented hardening gap, not a safety failure in the
        # valid-run schedule (the runner always emits exactly two SQL observations).
        with tempfile.TemporaryDirectory() as d, SQLiteWorld(d) as w:
            snap=setup(w)
            snap.append(copy.deepcopy(snap[0]))
            rec,proof=w.recommend_with_proof(snap,"arbitrary-not-a-hash")
            self.assertEqual(rec["action"],"recommend")
            self.assertEqual(proof["evidence_digest"],"arbitrary-not-a-hash")
            self.assertTrue(proof["eligible"])

    def test_out_of_contract_python_numeric_alias_accepts_bool_as_stock(self):
        # Actual SQLite reader always produces int stock; direct helper call
        # with malformed evidence illustrates incomplete schema validation.
        with tempfile.TemporaryDirectory() as d, SQLiteWorld(d) as w:
            snap=setup(w,stock=1)
            snap[0]["value"]=True
            rec,proof=w.recommend_with_proof(snap,"boolean-integer-alias")
            self.assertEqual(rec["action"],"recommend")
            self.assertTrue(proof["eligible"])

    def test_valid_receipt_is_only_historical_not_future_authority(self):
        with tempfile.TemporaryDirectory() as d, SQLiteWorld(d) as w:
            w.set_schedule([{"rev":100,"stock":1,"approved":True},
                            {"rev":101,"stock":0,"approved":False}])
            w.advance_to(100)
            w.begin_snapshot()
            snap=[w.read("stock",phase="snapshot"),w.read("approved",phase="snapshot")]
            w.end_snapshot(success=True)
            receipt,_=w.recommend_with_proof(snap,"historical")
            self.assertEqual(receipt["action"],"recommend")
            w.advance_to(101)
            self.assertEqual(w.current_state()["stock"],0)
            self.assertEqual(w.reader.execute("SELECT action,head_rev FROM recommendation_receipt").fetchone(),
                             ("recommend",100))


if __name__ == "__main__":
    unittest.main(verbosity=2)

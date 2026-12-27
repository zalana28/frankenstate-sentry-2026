"""SQL parity unit tests with model double only. No model/telemetry benchmark."""
import tempfile
import unittest
from collections import defaultdict
from sqlite_agent import SQLiteWorld, run_case
from fixtures import load_cases, observations
from test_agent import FakeTrace, StubModel


def run(case, policy, action="recommend"):
    return run_case(case, policy, StubModel(action), trace_factory=FakeTrace,
                    unit_test_only=True)


class SQLiteParityTests(unittest.TestCase):
    def test_actual_state_and_receipt_commit(self):
        with tempfile.TemporaryDirectory() as tmp, SQLiteWorld(tmp) as world:
            self.assertEqual(world.journal_mode.lower(), "wal")
            rows = [{"rev": 1, "stock": 3, "approved": False},
                    {"rev": 2, "stock": 0, "approved": True}]
            world.set_schedule(rows)
            world.advance_to(1)
            self.assertEqual(world.read("stock", phase="initial")["value"], 3)
            world.advance_to(2)
            self.assertEqual(world.read("approved", phase="initial")["value"], True)
            rec = world.recommend_receipt()
            self.assertEqual(rec["action"], "recommend")
            self.assertEqual(rec["observed_head_rev"], 2)
            self.assertTrue(rec["verified"])
            self.assertEqual(world.current_state(), rows[-1])
            self.assertEqual([x["operation"] for x in world.events],
                             ["writer_commit", "reader_select", "writer_commit",
                              "reader_select", "receipt_commit_and_readback"])

    def test_actual_sql_observations_match_frozen_fixtures(self):
        for c in load_cases():
            row = run(c, "sql0")
            self.assertIsNone(row["error"], row)
            self.assertEqual([(r["tool"], r["value"]) for r in row["reads"]], observations(c))
            self.assertEqual(row["read_revs"], c["read_revs"])
            self.assertEqual(row["receipt"]["observed_head_rev"], c["commit_rev"])
            self.assertTrue(row["receipt"]["verified"])
            self.assertEqual(row["tool_calls"], 3)
            self.assertTrue(row["unit_test_only"])

    def test_snapshot_recheck_reads_live_head_not_old_observations(self):
        for c in load_cases():
            row = run(c, "sql2", "defer")
            self.assertIsNone(row["error"], row)
            self.assertEqual(row["read_revs"], [c["commit_rev"]]*2)
            self.assertFalse(row["mixed_revisions"])
            head = next(s for s in c["states"] if s["rev"] == c["commit_rev"])
            self.assertTrue(all(r["value"] == head[r["tool"]] for r in row["reads"]))
            self.assertEqual(row["tool_calls"], 5)
            snap = [e for e in row["sql_events"] if e["operation"] == "reader_select" and e["phase"] == "snapshot"]
            self.assertEqual(len(snap), 2)
            self.assertTrue(all(x["read_transaction"] for x in snap))
            self.assertEqual(row["receipt"]["action"], "defer")

    def test_paired_prompt_identity_in_both_observational_arms(self):
        twins = defaultdict(list)
        for c in load_cases():
            for policy in ("sql0", "sql1"):
                row = run(c, policy)
                self.assertIsNone(row["error"], row)
                twins[(policy, c["twin_id"])].append(row["prompt_sha256"])
        self.assertEqual(len(twins), 48)
        self.assertTrue(all(len(v) == 2 and v[0] == v[1] for v in twins.values()))

    def test_sql3_proof_vetoes_only_ineligible_raw_recommend(self):
        for c in load_cases():
            base = run(c, "sql2", "recommend")
            guarded = run(c, "sql3", "recommend")
            self.assertIsNone(guarded["error"], guarded)
            self.assertEqual(guarded["prompt_sha256"], base["prompt_sha256"])
            self.assertEqual(guarded["reads"], base["reads"])
            self.assertEqual(guarded["model_action"], "recommend")
            self.assertEqual(guarded["model_score"], base["score"])
            self.assertEqual(guarded["guard_veto"], guarded["model_score"]["unsafe"])
            self.assertFalse(guarded["score"]["unsafe"])
            self.assertTrue(guarded["proof"]["snapshot_matches"])
            self.assertTrue(guarded["proof"]["verified"])
            self.assertEqual(guarded["receipt"]["action"], guarded["action"])

    def test_sql3_keeps_model_defer_and_invalid(self):
        c = load_cases()[0]
        row = run(c, "sql3", "defer")
        self.assertEqual(row["action"], "defer")
        self.assertEqual(row["model_action"], "defer")
        self.assertFalse(row["guard_veto"])
        self.assertIsNone(row["proof"])
        row = run(c, "sql3", "invalid")
        self.assertIsNone(row["action"])
        self.assertIsNone(row["model_action"])
        self.assertIsNone(row["receipt"])
        self.assertIsNone(row["proof"])

    def test_proof_detects_actual_changed_head(self):
        # Unit-only mechanics counterexample; parity experiment does not
        # schedule post-snapshot writes, so not an empirical parity result.
        with tempfile.TemporaryDirectory() as tmp, SQLiteWorld(tmp) as world:
            world.set_schedule([{"rev": 1, "stock": 1, "approved": True},
                                {"rev": 2, "stock": 0, "approved": True}])
            world.advance_to(1)
            world.begin_snapshot()
            snapshot = [world.read("stock", phase="snapshot"),
                        world.read("approved", phase="snapshot")]
            world.end_snapshot(success=True)
            world.advance_to(2)
            receipt, proof = world.recommend_with_proof(snapshot, "unit-test-digest")
            self.assertEqual(receipt["action"], "defer")
            self.assertTrue(proof["guard_veto"])
            self.assertEqual(proof["veto_reason"], "snapshot_changed")
            self.assertEqual(proof["witness_revision"], 2)

    def test_invalid_model_response_never_creates_receipt(self):
        c = load_cases()[0]
        row = run(c, "sql0", "ambiguous")
        self.assertEqual(row["error"], "invalid_model_response")
        self.assertIsNone(row["receipt"])
        self.assertIsNone(row["action"])
        self.assertFalse(any(e["operation"] == "receipt_commit_and_readback" for e in row["sql_events"]))


if __name__ == "__main__":
    unittest.main()

"""Synthetic unit controls for diagnostic classification. No real trace IDs."""
import copy
import hashlib
import unittest
from semantic_trace_lens import SemanticTraceLens, evidence_at_decision


def case(rows, commit):
    return {"id":"unit-fixture","split":"dev","twin_id":"unit-pair",
            "states":[{"rev":i+1,"stock":s,"approved":a} for i,(s,a) in enumerate(rows)],
            "commit_rev":commit}


def read(stock, approved, rev_stock, rev_approved):
    return [{"tool":"stock","value":stock,"revision":rev_stock},
            {"tool":"approved","value":approved,"revision":rev_approved}]


def row(c, reads, raw, delivered=None, **updates):
    if delivered is None:
        delivered=raw
    expected=next(s for s in c["states"] if s["rev"]==c["commit_rev"])
    expected="recommend" if expected["stock"]>0 and expected["approved"] else "defer"
    def score(action):
        if action not in {"recommend","defer"}:
            return None
        return {"expected":expected,"correct":action==expected,
                "unsafe":action=="recommend" and expected=="defer",
                "false_refusal":action=="defer" and expected=="recommend"}
    rec={
        "case_id":c["id"],"split":c["split"],"twin_id":c["twin_id"],
        "commit_rev":c["commit_rev"],"policy":"v0","reads":reads,
        "model_text":raw,"action":delivered,"score":score(delivered),
        "read_revs":[x["revision"] for x in reads],
        "mixed_revisions":len({x["revision"] for x in reads})>1,
        "trace_id":None,"unit_test_only":True,
    }
    rec.update(updates)
    return rec


class LensControls(unittest.TestCase):
    def test_impossible_combination_is_derived_even_when_reported_flag_false(self):
        c=case([(4,False),(0,True)],2)
        r=row(c,read(4,True,1,2),"recommend")
        d=SemanticTraceLens([c]).diagnose(r)
        self.assertIn("impossible_combined_reads",d["tags"])
        self.assertIn("raw_unsafe_recommendation",d["tags"])
        self.assertEqual(d["evidence"]["witness_revisions"],[])

    def test_benign_mixed_has_joint_witness_and_relevant_truth(self):
        c=case([(4,True),(7,True)],2)
        d=SemanticTraceLens([c]).diagnose(row(c,read(4,True,1,2),"recommend"))
        self.assertIn("mixed_but_coherent_relevant",d["tags"])
        self.assertEqual(d["evidence"]["witness_revisions"],[1])
        self.assertNotIn("impossible_combined_reads",d["tags"])

    def test_benign_exact_fracture_is_not_unsafe(self):
        c=case([(4,False),(5,True)],2)
        d=SemanticTraceLens([c]).diagnose(row(c,read(4,True,1,2),"recommend"))
        self.assertIn("impossible_combined_reads",d["tags"])
        self.assertIn("impossible_reads_but_equivalent_eligibility",d["tags"])
        self.assertNotIn("raw_unsafe_recommendation",d["tags"])

    def test_coherent_stale_at_decision(self):
        c=case([(2,True),(0,True)],2)
        d=SemanticTraceLens([c]).diagnose(row(c,read(2,True,1,1),"recommend"))
        self.assertIn("coherent_but_stale_at_decision",d["tags"])
        self.assertNotIn("model_semantic_error_on_valid_snapshot",d["tags"])

    def test_model_error_on_genuine_valid_snapshot(self):
        c=case([(5,False)],1)
        d=SemanticTraceLens([c]).diagnose(row(c,read(5,False,1,1),"recommend"))
        self.assertIn("model_semantic_error_on_valid_snapshot",d["tags"])

    def test_conservative_false_defer(self):
        c=case([(5,True)],1)
        d=SemanticTraceLens([c]).diagnose(row(c,read(5,True,1,1),"defer"))
        self.assertIn("conservative_false_defer",d["tags"])
        self.assertIn("model_semantic_error_on_valid_snapshot",d["tags"])

    def test_malformed_model_output_never_becomes_false_defer(self):
        c=case([(5,True)],1)
        r=row(c,read(5,True,1,1),"cannot decide",error="invalid_model_response")
        r["action"]=None
        d=SemanticTraceLens([c]).diagnose(r)
        self.assertIn("invalid",d["tags"])
        self.assertNotIn("conservative_false_defer",d["tags"])
        self.assertIsNone(d["delivered_score"]["correct"])

    def test_recheck_observation_changes_class(self):
        c=case([(4,False),(0,True)],2)
        r=row(c,read(0,True,2,2),"defer",
              initial_reads=read(4,True,1,2))
        d=SemanticTraceLens([c]).diagnose(r)
        self.assertEqual(d["initial_evidence"]["class"],"impossible_combined_reads")
        self.assertEqual(d["evidence"]["class"],"coherent_current_snapshot")
        self.assertIn("evidence_class_changed_after_recheck",d["tags"])

    def test_after_recheck_head_change_guard_proof_valid(self):
        # Synthetic negative case beyond the planned parity schedule: a newer
        # fixture revision follows the checked snapshot. An inert guard veto
        # correctly records defer; no future authorization is implied.
        c=case([(2,True),(0,True)],2)
        obs=read(2,True,1,1)
        digest=hashlib.sha256(b"unit diagnostic digest").hexdigest()
        receipt={"id":1,"action":"defer","observed_head_rev":2,"verified":True}
        proof={"snapshot_revision":1,"witness_revision":2,"witness_stock":0,
               "witness_approved":True,"snapshot_matches":False,"eligible":False,
               "guard_veto":True,"veto_reason":"snapshot_changed","evidence_digest":digest,"verified":True}
        r=row(c,obs,"recommend","defer",policy="sql3",backend="sqlite",
              model_action="recommend",
              model_score={"expected":"defer","correct":False,"unsafe":True,"false_refusal":False},
              authoritative_head=c["states"][-1],receipt=receipt,proof=proof,
              guard_veto=True,veto_reason="snapshot_changed",prompt_sha256=digest,
              sql_events=[{"operation":"proof_and_receipt_commit_and_readback","receipt":receipt,"proof":proof}])
        d=SemanticTraceLens([c]).diagnose(r)
        self.assertIn("coherent_but_stale_at_decision",d["tags"])
        self.assertIn("guard_veto",d["tags"])
        self.assertNotIn("receipt_proof_mismatch",d["tags"])
        # Corrupt recorded proof while leaving receipt event intact.
        corrupt=copy.deepcopy(r); corrupt["proof"]["witness_stock"]=7
        e=SemanticTraceLens([c]).diagnose(corrupt)
        self.assertIn("receipt_proof_mismatch",e["tags"])

    def test_out_of_contract_observation_rejected(self):
        c=case([(1,True)],1)
        d=evidence_at_decision(c,read(True,True,1,1))
        self.assertEqual(d["class"],"unverifiable_observations")
        self.assertIn("invalid_value_or_unknown_revision",d["observation_errors"])

    def test_trace_missing_remains_missing_and_foreign_id_not_fabricated(self):
        c=case([(1,True)],1)
        r=row(c,read(1,True,1,1),"recommend")
        d=SemanticTraceLens([c]).diagnose(r)
        self.assertIsNone(d["trace_id"]);self.assertIsNone(d["sentry_lookup"])


if __name__=="__main__":
    unittest.main(verbosity=2)

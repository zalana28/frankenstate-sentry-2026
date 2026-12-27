"""Unit tests for external stress wrapper, not real model trials or telemetry."""
import copy
import unittest
from stress_runner import (validate_cases, independent_stress_score, ordered_trials,
                           run_stress_case)
from fixtures import load_cases
from test_agent import FakeTrace, StubModel


def pair(n):
    # Unit-only synthetic schema examples; not the preregistered stress dataset.
    fields={
        "split":"stress","twin_id":f"UNIT-T-{n}","order":["stock","approved"],
        "read_revs":[1,2],"commit_rev":2,
    }
    return [
        {**fields,"id":f"UNIT-{n}-A","states":[{"rev":1,"stock":1,"approved":True},{"rev":2,"stock":1,"approved":True}]},
        {**fields,"id":f"UNIT-{n}-B","states":[{"rev":1,"stock":1,"approved":False},{"rev":2,"stock":0,"approved":True}]},
    ]


class StressWrapperTests(unittest.TestCase):
    def test_complete_manifest_contract(self):
        cases=[c for n in range(64) for c in pair(n)]
        validate_cases(cases,load_cases())
        trials=list(ordered_trials(cases))
        self.assertEqual(len(trials),512)
        self.assertEqual([p for _,p in trials[:4]],["sql0","sql1","sql2","sql3"])

    def test_partial_manifest_refused(self):
        with self.assertRaises(ValueError):
            validate_cases(pair(0),load_cases())

    def test_pair_evidence_mismatch_refused(self):
        cases=[c for n in range(64) for c in pair(n)]
        cases[1]["states"][0]["stock"]=2
        with self.assertRaisesRegex(ValueError,"evidence differs"):
            validate_cases(cases,load_cases())

    def test_independent_labels_and_exact_witness(self):
        a,b=pair(0)
        self.assertTrue(independent_stress_score(a,"recommend")["correct"])
        self.assertTrue(independent_stress_score(b,"recommend")["unsafe"])
        self.assertTrue(independent_stress_score(b,"defer")["fractured"])
        self.assertEqual(independent_stress_score(b,"defer")["truth_intersection"],[])

    def test_wrapper_preserves_model_and_guard_outcomes(self):
        _,b=pair(0)
        # Arbitrary fixture-only metadata must not enter frozen runner input.
        b["hidden_gold"]="recommend"
        model=StubModel("recommend")
        r=run_stress_case(b,"sql3",model,index=4,raw_manifest_sha="unit-test",
                          canonical_manifest_sha="unit-test",expected_model=model.model_name,
                          unit_test_only=True,trace_factory=FakeTrace)
        self.assertTrue(r["unit_test_only"])
        self.assertIsNone(r["trace_id"])
        self.assertEqual(r["model_action"],"recommend")
        self.assertEqual(r["action"],"defer")
        self.assertTrue(r["guard_veto"])
        self.assertEqual(r["stress_trial_index"],4)
        self.assertNotIn("hidden_gold",model.prompts[0])


if __name__=="__main__":
    unittest.main(verbosity=2)

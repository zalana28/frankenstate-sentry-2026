"""Unit tests for package integrity validation, never empirical model evidence."""
import json
import unittest
from collections import Counter
from final_release import (
    strict_same, require_observation, require_proof, verify_stress_rows,
    verify_independent_audit,
)


class ExactIntegerReleaseTests(unittest.TestCase):
    def setUp(self):
        self.big = 2**63 - 2
        self.history = {1001: {"rev":1001,"stock": self.big,"approved":True}}

    def test_bool_not_integer_alias(self):
        self.assertFalse(strict_same(True,1))
        self.assertFalse(strict_same(1,True))

    def test_float_not_exact_integer_even_when_equal(self):
        x = 2**53
        self.assertEqual(float(x),x)
        self.assertFalse(strict_same(float(x),x))

    def test_large_stock_observation_roundtrips(self):
        original={"tool":"stock","revision":1001,"value": self.big}
        observed=json.loads(json.dumps(original))
        large=Counter(); require_observation(observed,self.history,large)
        self.assertEqual(large["read_values"],1)
        observed["value"]=float(observed["value"])
        with self.assertRaises(ValueError):require_observation(observed,self.history,large)

    def test_proof_witness_rejects_rounded_or_stringified_raw_value(self):
        proof={"witness_revision":1001,"witness_stock":self.big,"witness_approved":True}
        require_proof(proof,self.history,Counter())
        for value in (float(self.big),str(self.big),self.big-1):
            changed={**proof,"witness_stock":value}
            with self.subTest(value=value),self.assertRaises(ValueError):
                require_proof(changed,self.history,Counter())

    def test_observation_rejects_bad_revision_and_approval_type(self):
        with self.assertRaises(ValueError):
            require_observation({"tool":"approved","revision":1001.0,"value":True},self.history,Counter())
        with self.assertRaises(ValueError):
            require_observation({"tool":"approved","revision":1001,"value":1},self.history,Counter())

    def test_incomplete_run_rejected_even_if_model_name_matches(self):
        config={"stress":{"models":{"unit.jsonl":{"model":"unit"}},"policies":["sql0","sql1","sql2","sql3"]}}
        with self.assertRaisesRegex(ValueError,"exactly 512"):
            verify_stress_rows(config,{"unit.jsonl":b""},"unit.jsonl",[{}]*128,"unit")

    def test_unverified_audit_rejected(self):
        config={"stress":{"models":{"unit.jsonl":{"model":"unit","audit":"unit.json"}}}}
        with self.assertRaisesRegex(ValueError,"lacks verified status"):
            verify_independent_audit(config,{"unit.json":b'{"status":"partial"}'},"unit.jsonl",{"raw_sha256":"a"},"b")


if __name__=="__main__":
    unittest.main()

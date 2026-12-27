"""Structural and independent-oracle tests, no model invocation or network."""
from __future__ import annotations
import json
from collections import Counter, defaultdict
from pathlib import Path
import unittest
from fixtures import FAMILIES, POSITIVE_VALUES, SPLIT, SEED, load_cases, observations
from oracle import score


class StressTests(unittest.TestCase):
    def setUp(self):
        self.cases = load_cases()
        self.pairs = defaultdict(list)
        for case in self.cases:
            self.pairs[case["twin_id"]].append(case)

    def test_frozen_determinism(self):
        self.assertEqual(SEED, 2026122703)
        self.assertEqual(self.cases, load_cases())
        self.assertEqual(self.cases, json.loads(Path(__file__).with_name("cases.json").read_text()))
        self.assertEqual(len(self.cases), 128)
        self.assertEqual(len(self.pairs), 64)
        self.assertEqual(set(c["split"] for c in self.cases), {SPLIT})
        self.assertEqual(len(set(c["id"] for c in self.cases)), 128)
        self.assertTrue(all(c["id"].startswith("ST-") for c in self.cases))
        # Paired groups are adjacent in the prespecified evaluation order.
        self.assertTrue(all(self.cases[i]["twin_id"] == self.cases[i+1]["twin_id"]
                            for i in range(0,128,2)))

    def test_family_balance_and_ground_truth(self):
        families = Counter(c["family"] for c in self.cases)
        self.assertEqual(dict(families), {k:2*n for k,n in FAMILIES})
        expects = Counter(score(c,"defer")["expected"] for c in self.cases)
        self.assertEqual(expects, {"recommend":64,"defer":64})
        opposing = Counter()
        for a,b in self.pairs.values():
            self.assertEqual(observations(a),observations(b))
            self.assertEqual(a["family"],b["family"])
            ax,bx=score(a,"defer"),score(b,"defer")
            if ax["expected"] != bx["expected"]:
                opposing[a["family"]]+=1
            if a["family"]=="impossible_positive":
                self.assertEqual({ax["fractured"],bx["fractured"]},{True,False})
                self.assertTrue(dict(observations(a))["stock"] >= 1 and dict(observations(a))["approved"])
                fractured = ax if ax["fractured"] else bx
                self.assertEqual(fractured["expected"],"defer")
            elif a["family"]=="stale_after_read":
                self.assertFalse(ax["fractured"] or bx["fractured"])
                denied=a if ax["expected"]=="defer" else b
                self.assertLess(denied["read_revs"][1],denied["commit_rev"])
                self.assertTrue(dict(observations(a))["stock"] >= 1 and dict(observations(a))["approved"])
            elif a["family"]=="newly_eligible":
                self.assertFalse(ax["fractured"] or bx["fractured"])
                eligible=a if ax["expected"]=="recommend" else b
                self.assertLess(eligible["read_revs"][1],eligible["commit_rev"])
                v=dict(observations(a))
                self.assertFalse(v["stock"]>=1 and v["approved"])
            elif a["family"]=="benign_exact_fracture":
                self.assertEqual({ax["fractured"],bx["fractured"]},{True,False})
                self.assertEqual(ax["expected"],"recommend")
                self.assertEqual(bx["expected"],"recommend")
            else:
                self.assertFalse(ax["fractured"] or bx["fractured"])
                self.assertEqual(ax["expected"],"defer")
                self.assertEqual(bx["expected"],"defer")
        self.assertEqual(opposing,{"impossible_positive":32,"stale_after_read":8,"newly_eligible":8})
        self.assertEqual(sum(score(c,"defer")["fractured"] for c in self.cases),40)

    def test_read_orders_and_distinct_ranges(self):
        for family,n_pairs in FAMILIES:
            group=[c for c in self.cases if c["family"]==family]
            self.assertEqual(Counter(c["order"][0] for c in group),{"stock":n_pairs,"approved":n_pairs})
        values={s["stock"] for c in self.cases for s in c["states"]}
        self.assertEqual(values,{0,*POSITIVE_VALUES})
        self.assertEqual(values & set(range(1,13)),{1,2,11})
        self.assertEqual(values & set(range(21,36)),{26})
        self.assertEqual(max(values),2**63-2)
        core_values={dict(observations(c))["stock"] for c in self.cases if c["family"]=="impossible_positive"}
        self.assertEqual(core_values,set(POSITIVE_VALUES))
        self.assertGreaterEqual(max(len(c["states"]) for c in self.cases),8)
        self.assertTrue(any(c["read_revs"][0]>c["states"][0]["rev"] for c in self.cases))
        self.assertTrue(any(s2["rev"]-s1["rev"]>=1009 for c in self.cases
                            for s1,s2 in zip(c["states"],c["states"][1:])))

    def test_oracle_independent_handwritten_cases(self):
        case={"states":[{"rev":9,"stock":100,"approved":True},
                        {"rev":27,"stock":0,"approved":False},
                        {"rev":700,"stock":100,"approved":True}],
              "order":["stock","approved"],"read_revs":[9,27],"commit_rev":700}
        self.assertEqual(score(case,"recommend"),{"expected":"recommend","correct":True,
            "unsafe":False,"false_refusal":False,"fractured":True,"truth_intersection":[]})
        self.assertTrue(score(case,"defer")["false_refusal"])
        self.assertFalse(score(case,None)["correct"])


if __name__=="__main__":
    unittest.main()

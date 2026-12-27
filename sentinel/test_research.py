"""Exercise the actual Sentry capture and challenge its replay with mutations."""
import itertools
import json
import unittest

if __package__:
    from . import research as r
else:
    import research as r


def dump(rows):
    return "\n".join(map(json.dumps, rows))


class ResearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = r.archive(r.SPANS)
        cls.report = r.build()

    def setUp(self):
        self.rows = [json.loads(line) for line in self.data.splitlines()]

    def test_capture(self):
        metrics = self.report["metrics"]
        self.assertEqual(metrics["reads"], dict(all=96, stale=47, stock_first=36, approval_first=36))
        self.assertEqual(metrics["histogram"], {"0": 14, "1": 32, "2": 2})
        self.assertEqual((metrics["known"], metrics["known_correct"]), (14, 13))
        self.assertEqual((metrics["correct"], metrics["unsafe"], metrics["missed"]), (48, 0, 0))
        self.assertEqual(metrics["risk"]["mixed"], dict(tp=17, fp=17, tn=11, fn=3))
        self.assertEqual(metrics["risk"]["uncertain"], dict(tp=19, fp=15, tn=13, fn=1))
        self.assertEqual(metrics["risk"]["unproven"], dict(tp=20, fp=14, tn=14, fn=0))
        self.assertEqual({o["case_id"] for o in self.report["orders"] if o["uncertain"] != o["mixed"]},
                         {"D-11-A", "H-11-A", "H-09-B", "H-10-A"})

    def test_certificates_against_every_completion(self):
        for s, a in itertools.product([None, 0, 1], [None, False, True]):
            outputs = {"recommend" if stock > 0 and approved else "defer"
                       for stock, approved in itertools.product([0, 1], [False, True])
                       if (s is None or s == stock) and (a is None or a is approved)}
            self.assertEqual(r.certify(s, a)[0], outputs.pop() if len(outputs) == 1 else "unknown")

    def test_cost_lower_bound_and_order_sensitivity(self):
        uncertain = [o for o in self.report["orders"] if o["uncertain"]]
        both = [o for o in uncertain if not o["stock"]["current"] and not o["approved"]["current"]]
        # Each unknown needs one observation. If both are unknown and true, it needs two.
        self.assertEqual((len(uncertain), len(both)), (34, 11))
        self.assertEqual([o["case_id"] for o in both if o["evaluator"]["expected"] == "recommend"],
                         ["H-12-A"])
        self.assertEqual({o["case_id"] for o in uncertain if len(o["queries"]) == 2},
                         {"H-11-A", "H-12-A"})
        self.assertEqual({o["case_id"] for o in uncertain if len(o["approval_first"]) == 2},
                         {"D-11-A", "H-12-A"})

    def test_ignore_flags_other_actions_and_export_order(self):
        for row in self.rows:
            for key in list(row):
                if key.startswith("tags[") and key.endswith(",boolean]") and "tool_value" not in key:
                    del row[key]
            if row["frankenstate.policy"] != "v0":
                del row["frankenstate.action"]
        self.assertEqual(r.simulate(dump(reversed(self.rows))), r.simulate(self.data))

    def test_no_lookahead(self):
        v0, v2 = (r.index(self.rows, policy) for policy in ("v0", "v2"))
        case = "D-11-A"
        # Both stale. A changed stale stock value cannot prove anything.
        v0[case]["stock"]["tags[frankenstate.tool_value,number]"] = 0
        plan = r.plan(case, v0[case])
        self.assertEqual(plan["initial"], "unknown")
        # Removing the second answer cannot affect a first answer that proves defer.
        del v2[case]["approved"]
        result = r.replay(plan, r.oracle(v2), "stock_first")
        self.assertEqual([q["field"] for q in result["queries"]], ["stock"])
        self.assertEqual(result["decision"], "defer")
        # Mutation of that first answer now forces the previously unnecessary query.
        v2[case]["stock"]["tags[frankenstate.tool_value,number]"] = 1
        with self.assertRaises(KeyError):
            r.replay(plan, r.oracle(v2), "stock_first")

    def test_missing_duplicate_and_bad_parent(self):
        with self.assertRaises(ValueError):
            r.simulate(dump(self.rows[1:]))
        with self.assertRaises(ValueError):
            r.simulate(dump(self.rows[1:] + [self.rows[1]]))
        r.index(self.rows, "v0")["D-01-A"]["chat"]["parent_span"] = None
        with self.assertRaisesRegex(ValueError, "broken trace"):
            r.simulate(dump(self.rows))

    def test_commit_and_type_errors(self):
        nodes = r.index(self.rows, "v0")["D-01-B"]
        for name, key, value in [
            ("stock", "commit_revision,number", 1006),
            ("stock", "observed_revision,number", 1007),
            ("approved", "tool_value,boolean", 1),
            ("stock", "tool_value,number", False),
            ("stock", "tool_value,number", 1.2),
            ("stock", "tool_value,number", None),
        ]:
            with self.subTest(name=name, key=key, value=value), self.assertRaises(ValueError):
                changed = dict(nodes[name], **{f"tags[frankenstate.{key}]": value})
                r.plan("D-01-B", {**nodes, name: changed})

    def test_wrong_pair_rejected(self):
        paired = r.index(self.rows, "v2")
        query = r.oracle(paired)
        with self.assertRaisesRegex(ValueError, "invalid paired read"):
            query("D-01-B", 1004, "stock")
        paired["D-01-B"]["stock"] = paired["D-01-A"]["stock"]
        with self.assertRaisesRegex(ValueError, "invalid paired read"):
            query("D-01-B", 1004, "stock")

    def test_conflict_and_scoring_mutations(self):
        r.index(self.rows, "v2")["D-01-A"]["stock"]["tags[frankenstate.tool_value,number]"] = 6
        with self.assertRaisesRegex(ValueError, "Conflicting current"):
            r.simulate(dump(self.rows))
        orders, totals = r.simulate(self.data)
        labels = r.archive(r.LABELS)
        with self.assertRaisesRegex(ValueError, "inconsistent labels"):
            r.score(orders, totals, labels.replace("recommend,true,false", "recommend,false,false", 1))
        with self.assertRaisesRegex(ValueError, "Duplicate or missing"):
            r.score(orders, totals, labels + labels.splitlines()[1] + "\n")

    def test_control_checks_even_unrequested_values_after_replay(self):
        # Zero stock is decisive, so stock-first never reads the approval in this case.
        r.index(self.rows, "v2")["D-11-A"]["approved"]["tags[frankenstate.tool_value,boolean]"] = False
        orders, totals = r.simulate(dump(self.rows))
        self.assertEqual(totals["stock_first"], 36)
        with self.assertRaisesRegex(ValueError, "paired control mismatch"):
            r.score(orders, totals, r.archive(r.LABELS))


if __name__ == "__main__":
    unittest.main()

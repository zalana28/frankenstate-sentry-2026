"""Regression cases grounded in the Sentry exports and the paired ledger."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

if __package__:
    from .verify_pilot import build, data, diagnose, verify, recheck, Guard, read
else:
    from verify_pilot import build, data, diagnose, verify, recheck, Guard, read


class PilotTests(unittest.TestCase):
    def setUp(self):
        self.args=data()
        self.plan,self.rows,self.local,self.spans,self.logs=self.args

    def test_paired(self):
        result=build()
        self.assertEqual(result,read("data/diagnosis.json"))
        stats=result["stats"]
        self.assertEqual([(stats[k]["unsafe"],stats[k]["kept"],stats[k]["correct"])
                          for k in ["raw","veto","final","retry"]],[(12,6,10),(4,6,18),(0,4,20),(0,6,22)])
        self.assertEqual((stats["reads"],stats["warnings"],stats["complete"]),(14,14,20))
        self.assertEqual([c for c,d in result["cases"].items() if d["retry"]=="recommend" and
                          d["outcome"]=="revision changed"],["S-011","S-023"])

    def test_no_local_data_needed_for_gap_detection(self):
        out=diagnose(self.spans,self.logs)
        self.assertEqual(sorted(c for c,s in out.items() if s["absent"]),["S-014","S-020","S-021","S-022"])
        self.assertEqual(sum(len(s["absent"]) for s in out.values()),8)
        self.assertEqual(sum(s["outcome"]=="revision changed" for s in out.values()),6)

    def test_missing_transaction(self):
        tx=next(s for s in self.spans if s["span.op"]=="db.transaction")
        self.spans.remove(tx)
        with self.assertRaisesRegex(ValueError,"db.transaction"):
            diagnose(self.spans,self.logs)

    def test_missing_and_duplicated_log(self):
        with self.assertRaises(ValueError):
            diagnose(self.spans,self.logs[1:])
        with self.assertRaises(ValueError):
            diagnose(self.spans,self.logs+[self.logs[0]])

    def test_mislinked_parent(self):
        self.spans[0]["parent_span"]="0"*16
        with self.assertRaises(ValueError):
            diagnose(self.spans,self.logs)

    def test_false_success(self):
        log=next(s for s in self.logs if s["severity"]=="warn")
        log["severity"]="info"
        with self.assertRaises(ValueError):
            diagnose(self.spans,self.logs)

    def test_changed_revision(self):
        self.logs[0]["frankenstate.verified_revision"]+=1
        with self.assertRaises(ValueError):
            verify(*self.args)

    def test_no_forged_token_counts(self):
        next(s for s in self.spans if s["span.op"]=="gen_ai.chat")["gen_ai.usage.input_tokens"]+=1
        with self.assertRaises(ValueError):
            verify(*self.args)

    def test_receipt_corruption(self):
        self.rows[0]["receipt"]["stock"]=2
        with self.assertRaisesRegex(ValueError,"receipt mismatch"):
            verify(*self.args)

    def test_missing_schedule(self):
        self.plan.pop()
        with self.assertRaisesRegex(ValueError,"incomplete"):
            verify(*self.args)

    def test_retry_cannot_outrun_another_change(self):
        with TemporaryDirectory() as tmp:
            g=Guard(Path(tmp)/"db.sqlite")
            g.seed("x","booking",1,4,True)
            g.change("x",2,4,True)
            receipt=g.record("x","x","recommend",1)
            def late(cid):
                state=Guard.read(g,cid)
                g.change(cid,3,0,True)
                return state
            with patch.object(g,"read",side_effect=late):
                retried=recheck(g,"x",receipt)
            self.assertEqual((retried["reason"],retried["action"]),("stale_revision","defer"))
            self.assertEqual(g.audit(),dict(ok=True,receipts=2,events=5,errors=[]))


if __name__=="__main__":
    unittest.main()

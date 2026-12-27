"""Adversarial offline checks using copied records, temporary SQLite and SDK memory transport."""
from contextlib import closing
from copy import deepcopy
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from sentinel import independent as audit
from sentinel.guard import Guard
from sentinel.telemetry import Telemetry


class ExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.paths = sorted(audit.EXPORTS.glob("*.jsonl"))
        cls.rows = list(audit.join(cls.paths))
        _, _, cls.metrics, cls.expected = audit.recount(audit.decode(cls.rows))

    def test_recount_and_warning_baseline(self):
        result = audit.verify()
        self.assertEqual((result["spans"], result["traces"], result["parent_links"]), (720, 144, 576))
        self.assertEqual([result["policies"][p]["unsafe"] for p in audit.POLICIES], [20, 16, 3])
        self.assertEqual(result["metrics"]["reads"],
                         dict(stock_first=36, approval_first=36, stale=47, all=96))
        self.assertEqual(result["controls"]["recommendations"], 42)
        self.assertEqual(result["controls"]["safe_recommendations"], 22)
        self.assertEqual(result["controls"]["veto_only_reads"], 35)
        self.assertEqual(result["metrics"]["risk"]["unproven"], dict(tp=20, fp=14, tn=14, fn=0))

    def test_missing_duplicate_and_inconsistent_export(self):
        lines = self.paths[1].read_bytes().splitlines()
        changed = json.loads(lines[0])
        changed["timestamp"] = "different"
        with TemporaryDirectory() as folder:
            damaged = Path(folder) / "damaged.jsonl"
            for data, why in [(lines[1:], "Different sets"), (lines + [lines[0]], "Duplicate span"),
                              ([json.dumps(changed).encode()] + lines[1:], "disagree on timestamp")]:
                with self.subTest(why=why), self.assertRaisesRegex(ValueError, why):
                    damaged.write_bytes(b"\n".join(data))
                    audit.join([self.paths[0], damaged, self.paths[2]])

    def test_corrupt_tree_or_typed_read_after_join(self):
        for role, column, value, why in [
            ("warehouse.read_stock", "parent_span", None, "Broken trace"),
            ("warehouse.read_stock", "tags[frankenstate.tool_value,number]", False, "Invalid integer"),
            ("warehouse.read_approved", "tags[frankenstate.tool_value,boolean]", 1, "Non-boolean"),
            ("warehouse.read_stock", "tags[frankenstate.tool_value,number]", 99999, "differs from fixture"),
        ]:
            rows = deepcopy(self.rows)
            target = next(r for r in rows if r["gen_ai.tool.name"] == role)
            target[column] = value
            with self.subTest(why=why), self.assertRaisesRegex(ValueError, why):
                audit.recount(audit.decode(rows))

    def test_summary_match_cannot_mask_a_wrong_query(self):
        saved = audit.read_json(audit.HERE / "data" / "research.json")
        query = next(o["queries"][0] for o in saved["orders"] if o["queries"])
        query["span"] = "0" * 16
        with self.assertRaisesRegex(ValueError, "queries differ"):
            audit.compare(saved, self.expected, self.metrics)


class LedgerTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "mutations.sqlite"
        self.g = Guard(self.path)
        self.g.seed("order", "warehouse", 1, 1, True)

    def sql(self, statements):
        with closing(sqlite3.connect(self.path)) as db:
            db.executescript(statements)

    def test_fractional_stock_cannot_authorize_a_recommendation(self):
        # Simulate an older file whose CHECK constraint only enforced stock >= 0.
        self.sql("PRAGMA ignore_check_constraints=ON; UPDATE ledger SET stock=0.5 WHERE kind='seed';")
        with self.assertRaises((ValueError, sqlite3.DatabaseError, RuntimeError)):
            self.g.record("request", "order", "recommend", 1)
        result = self.g.audit()
        self.assertFalse(result["ok"])
        self.assertEqual(result["receipts"], 0)

    def test_ignored_and_rewritten_receipts_roll_back(self):
        for trigger in [
            "BEFORE INSERT ON receipts BEGIN SELECT RAISE(IGNORE); END",
            "AFTER INSERT ON receipts BEGIN UPDATE receipts SET action='defer' WHERE seq=NEW.seq; END",
        ]:
            with self.subTest(trigger=trigger):
                self.sql("CREATE TRIGGER change_receipt " + trigger)
                with self.assertRaises((ValueError, sqlite3.DatabaseError, RuntimeError)):
                    self.g.record("request", "order", "recommend", 1)
                self.sql("DROP TRIGGER change_receipt")
                self.assertEqual(self.g.audit(), dict(ok=True, events=1, receipts=0, errors=[]))
        self.assertEqual(self.g.record("request", "order", "recommend", 1)["action"], "recommend")


class SerializationTests(unittest.TestCase):
    def setUp(self):
        block = patch("socket.socket.connect", side_effect=AssertionError("No network"))
        network = block.start()
        self.addCleanup(block.stop)
        self.addCleanup(network.assert_not_called)
        self.t = Telemetry("memory")
        self.addCleanup(self.t.close)

    def test_unfinished_run_cannot_log_success(self):
        with self.assertRaises(RuntimeError):
            with self.t.run("S-001", "adaptive", "warehouse"):
                pass
        self.t.close()
        self.assertEqual([log["level"] for log in self.t.logs], ["error"])
        self.assertEqual([span["status"] for span in self.t.spans], ["error"])

    def test_untracked_spans_and_reserved_attribute_values_are_excluded(self):
        import sentry_sdk as sdk
        with self.t.run("S-001", "adaptive", "warehouse") as run:
            with sdk.start_span(name="outside-sentinel", attributes={"sentry.origin": "outside-sentinel"}):
                pass
            for key in ("sentry.origin", "sentry.platform", "sentry.trace_lifecycle"):
                sdk.get_current_span().set_attribute(key, "outside-sentinel")
            run.finish({"frankenstate.receipt_ok": True})
        result = self.t.close()
        self.assertEqual(result["status"], "memory_serialized")
        self.assertEqual(len(self.t.spans), 1)
        self.assertTrue(self.t.spans[0]["is_segment"])
        self.assertNotIn("outside-sentinel", json.dumps([self.t.spans, self.t.logs]))


if __name__ == "__main__":
    unittest.main()

"""Offline checks. Exercise the real memory SDK and archived Sentry exports only."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from .check import F, HERE, check_delivery, parse, read, reconcile, timestamp, verify_local
from .delivery import compare as compare_runs
from .history import compare, historical
from .run import Confirmation, Guard, batch, trial
from .timing import compare_timing
from .control import verify as verify_controls


class ReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.out = Path(cls.tmp.name) / "confirmation"
        with redirect_stdout(StringIO()):
            cls.t = batch(cls.out, "memory")

    def test_no_model_or_network(self):
        report, _, _ = verify_local(self.out)
        self.assertEqual((self.t.http, report["stats"]["calls"], report["remote"]), ([], 0, None))
        self.assertEqual((report["local_spans"], report["stats"]["receipts"]), (194, 30))
        self.assertTrue(report["journal_checked"] and report["sqlite_checked"])
        self.assertEqual(report["stats"]["recovered"], ["S-035", "S-047"])
        self.assertEqual(report["stats"]["misses"], [])
        self.assertEqual(report["stats"]["final"], dict(correct=24, unsafe=0, kept=8, missed=0))
        self.assertEqual((len(self.t.logs), len(self.t.spans)), (24, 194))
        for item in self.t.spans + self.t.logs:
            self.assertEqual(item["attributes"][F+"run_id"]["value"], "confirm-03")
        self.assertNotIn("gen_ai.chat", json.dumps(self.t.spans))
        self.assertNotIn("prompt_sha256", json.dumps(self.t.logs))

    def test_late_revocation_after_early_refresh(self):
        # The same real archived response is valid for an identical pre-change prompt.
        # Change only the later state and require the real SQLite guard to stop it.
        archive = read(HERE / "confirm/current/pilot.json")
        schedules = read(HERE / "schedules.json")
        for domain, offset in (("warehouse", 11), ("booking", 23)):
            for phase in ("before_verify", "before_commit"):
                for state in ([0, True], [3, False]):
                    with self.subTest(domain=domain, phase=phase, state=state), TemporaryDirectory() as tmp:
                        db = Guard(Path(tmp) / "late.sqlite")
                        t = Confirmation("memory")
                        schedule = list(schedules[-1])
                        if phase == "before_verify":
                            schedule[4] = state
                        else:
                            schedule[5] = [state]
                        try:
                            row = trial(None, t, db, "S-071", domain, schedule, archive[offset])
                        finally:
                            t.close()
                        self.assertEqual((row["raw"], row["final"], row["expected"]),
                                         ("recommend", "defer", "defer"))
                        self.assertTrue(row["audit"]["ok"])
                        self.assertEqual(len(row["preflight"]), 1)
                        self.assertEqual(bool(row["retry"]), phase == "before_commit")
                        if row["retry"]:
                            self.assertEqual(row["retry"]["reason"], "ineligible")

    def test_timing_and_budget(self):
        report = compare_timing()
        self.assertEqual([x["case"] for x in report["changes"]], ["S-036", "S-048"])
        self.assertEqual((report["unchanged"], report["pre"], report["post"]), (22, 2, 12))
        self.assertEqual((report["reads"], report["calls"]), (14, 24))
        self.assertEqual((report["input_tokens"], report["output_tokens"]), (2616, 48))

    def test_reversed_observations(self):
        controls = verify_controls()
        self.assertEqual(sum(r["reversed_call_tokens"] for r in controls), 444)
        self.assertEqual([(r["availability_first"], r["permission_first"]) for r in controls],
                         [("defer", "defer"), ("recommend", "recommend")]*2)
        data = read(HERE / "confirm/current/control.json")
        with TemporaryDirectory() as d:
            path = Path(d) / "changed.json"
            data["rows"][0]["prompt_sha256"] = "0"*64
            path.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "mismatched control"):
                verify_controls(path)

    def test_prompt_evidence_tamper(self):
        for field, value in (("inputs", []), ("preflight", []), ("prompt_sha256", "0"*64)):
            with self.subTest(field=field), TemporaryDirectory() as d:
                path = Path(d)
                rows = read(self.out / "pilot.json")
                rows[11][field] = value
                (path / "pilot.json").write_text(json.dumps(rows))
                (path / "trace-index.json").write_bytes((self.out / "trace-index.json").read_bytes())
                with self.assertRaisesRegex(ValueError, "receipt mismatch"):
                    verify_local(path)

    def test_allowlist(self):
        t = Confirmation("memory")
        try:
            with t.run("S-025", "adaptive", "warehouse") as run:
                with run.step("frankenstate.audit", "audit") as span:
                    for key, value in (("retry_revision", True), ("unsafe_final", 1),
                                       ("retry_action", "private text"), ("prompt", "private text")):
                        with self.assertRaises(ValueError):
                            span.set_attribute(F + key, value)
                run.finish({})
        finally:
            t.close()
        self.assertNotIn("private text", json.dumps(t.spans + t.logs))

    def test_tamper(self):
        for field, value in (("retry", None), ("first_action", "recommend"), ("expected", "defer"),
                             ("snapshot", {}), ("raw", "defer"), ("observations", [])):
            with self.subTest(field=field), TemporaryDirectory() as d:
                path = Path(d)
                rows = read(self.out / "pilot.json")
                rows[10][field] = value
                (path / "pilot.json").write_text(json.dumps(rows))
                (path / "trace-index.json").write_bytes((self.out / "trace-index.json").read_bytes())
                with self.assertRaisesRegex(ValueError, "receipt mismatch"):
                    verify_local(path)

    def test_incomplete_sqlite(self):
        with TemporaryDirectory() as d:
            path = Path(d)
            for name in ("pilot.json", "trace-index.json", "pilot.sqlite"):
                (path / name).write_bytes((self.out / name).read_bytes())
            conn = sqlite3.connect(path / "pilot.sqlite")
            try:
                with conn:
                    conn.execute("DELETE FROM receipts WHERE request_id = 'S-035-retry'")
            finally:
                conn.close()
            with self.assertRaisesRegex(ValueError, "SQLite receipt mismatch"):
                verify_local(path)

    def test_bad_index(self):
        with TemporaryDirectory() as d:
            path = Path(d)
            (path / "pilot.json").write_bytes((self.out / "pilot.json").read_bytes())
            index = read(self.out / "trace-index.json")
            one = next(s for s in index["spans"] if s["name"] == "retry")
            one["attributes"][F+"verified_revision"] = 1
            (path / "trace-index.json").write_text(json.dumps(index))
            with self.assertRaisesRegex(ValueError, "local step mismatch"):
                verify_local(path)

    def test_malformed_json(self):
        for bad in ['{"id":1,"id":2}', "NaN", '{"a":']:
            with self.assertRaises(ValueError):
                parse(bad)


class BatchDeliveryTests(unittest.TestCase):
    def test_fresh_evidence_for_each_missing_read(self):
        report = compare_runs()
        self.assertEqual((report["earlier"], report["current"], report["logs"]), (204, 218, 24))
        self.assertEqual(set(report["tested"]), {"S-028", "S-029", "S-030", "S-031", "S-032", "S-040", "S-048"})
        old = {pair["old"] for pair in report["paired"]}
        new = {pair["new"] for pair in report["paired"]}
        self.assertEqual((len(old), len(new)), (14, 14))
        self.assertTrue(old.isdisjoint(new))

    def test_reject_missing_context_and_duplicate_delivery(self):
        index = read(HERE / "confirm/verified/trace-index.json")
        local = {s["id"]: s for s in index["spans"]}
        batches = index["envelopes"]
        early = next(e for e in batches if not e["contains_root"])
        with self.assertRaisesRegex(ValueError, "invalid envelope"):
            check_delivery({**index, "envelopes": [{**early, "context_present": False}]}, local)
        with self.assertRaisesRegex(ValueError, "cross-trace envelope"):
            check_delivery({**index, "envelopes": [{**early, "ids": ["bad-id"]}]}, local)
        with self.assertRaisesRegex(ValueError, "ID in two envelopes"):
            check_delivery({**index, "envelopes": batches + [early]}, local)


class ArchivedExports(unittest.TestCase):
    """The original batch actually lost eight reads from its export. Keep that gap visible."""
    @classmethod
    def setUpClass(cls):
        data = HERE / "data"
        cls.spans, cls.logs = read(data / "sentry-pilot.jsonl"), read(data / "logs.jsonl")
        local = {s["id"]:s for s in read(data / "trace-index.json")["spans"]}
        roots = {s["trace"]:s["id"] for s in local.values() if s["parent_span"] is None}
        times = [timestamp(s["timestamp"]) for s in cls.logs + cls.spans]
        cls.args = (dict(started_at=min(times), ended_at=max(times), mode="live"), local, roots)

    def test_known_gap(self):
        result = reconcile(*self.args, self.spans, self.logs, "frankenstate")
        self.assertFalse(result["complete"])
        self.assertEqual((result["spans"], result["logs"], result["complete_cases"]), (198, 24, 20))
        self.assertEqual(len(result["missing_spans"]), 8)
        self.assertEqual({item["case"] for item in result["missing_spans"]}, {"S-014", "S-020", "S-021", "S-022"})

    def test_absent_rows(self):
        result = reconcile(*self.args, self.spans[1:], self.logs[1:])
        self.assertEqual(len(result["missing_spans"]), 9)
        self.assertEqual(result["missing_logs"][0]["trace"], self.logs[0]["trace"])
        self.assertFalse(result["complete"])

    def test_reject_disagreement(self):
        for patch in ({"trace": self.spans[-1]["trace"]}, {"parent_span": None}, {F+"case_id": "S-099"},
                      {"timestamp": 0}, {"gen_ai.usage.input_tokens": 5}):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                reconcile(*self.args, [{**self.spans[0], **patch}], self.logs)
        with self.assertRaises(ValueError):
            reconcile(*self.args, self.spans * 2, self.logs)
        with self.assertRaises(ValueError):
            reconcile(*self.args, self.spans, self.logs * 2)
        with self.assertRaises(ValueError):
            reconcile(*self.args, self.spans, [{**self.logs[0], "span_id": self.logs[-1]["span_id"]}])
        with self.assertRaises(ValueError):
            reconcile(*self.args, self.spans, [{**self.logs[0], F+"receipt_ok": 1}])

    def test_historical_usage(self):
        result = historical()
        self.assertEqual(result["unchanged"]["total_tokens"], {"v0":4644, "v1":5778, "delta":1134})
        self.assertEqual(result["changed"]["input_tokens"]["delta"], 162)
        spans = read(HERE.parent / "submission/evidence/sentry-720.jsonl")
        chat = next(s for s in spans if s[F+"policy"] == "v1" and s["span.op"] == "gen_ai.chat")
        chat["gen_ai.usage.input_tokens"] += 1
        with self.assertRaisesRegex(ValueError, "inconsistent chat usage"):
            compare(spans)


if __name__ == "__main__":
    unittest.main()

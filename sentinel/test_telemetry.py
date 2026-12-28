"""Offline integration tests. SDK envelopes are real. Model usage here is a test fixture."""
import json
import unittest
from unittest.mock import patch

from sentinel.telemetry import Telemetry


def attributes(item):
    return {key: field["value"] for key, field in item["attributes"].items()}


class DestinationTests(unittest.TestCase):
    def test_off_needs_neither_sdk_nor_destination(self):
        with patch.dict("sys.modules", {"sentry_sdk": None}):
            t = Telemetry()
            with t.run("S-099", "adaptive", "booking") as run:
                self.assertIsNone(run.trace_id)
                with run.step("frankenstate.verify", "verify"):
                    pass
                run.finish({})
            self.assertEqual(t.close(), {"mode": "off", "status": "disabled",
                                         "traces": 0, "logs": 0, "spans": 0, "trace_ids": []})

    def test_live_requires_explicit_configuration(self):
        with patch("sentinel.telemetry.os.environ", {}):
            with self.assertRaisesRegex(RuntimeError, "SENTRY_DSN"):
                Telemetry("live")
        with self.assertRaises(ValueError):
            Telemetry("automatic")


class SDKTests(unittest.TestCase):
    def setUp(self):
        connection = patch("socket.socket.connect", side_effect=AssertionError("network forbidden"))
        self.connect = connection.start()
        self.addCleanup(connection.stop)
        self.addCleanup(self.connect.assert_not_called)
        self.t = Telemetry("memory")
        self.addCleanup(self.t.close)

    def test_early_read_envelope_keeps_dynamic_sampling_context(self):
        with self.t.run("S-090", "adaptive", "warehouse", source="live") as run:
            for tool in ("warehouse.read_stock", "warehouse.read_approved"):
                with run.step("gen_ai.execute_tool", tool):
                    pass
            self.assertTrue(self.t.wait_for_early_reads(run.trace_id))
            self.assertTrue(self.t.envelopes[0]["context_present"])
            self.assertFalse(self.t.envelopes[0]["contains_root"])
            run.finish({"frankenstate.proposal": "defer"})
        self.t.close()
        self.assertEqual([len(e["ids"]) for e in self.t.envelopes], [2, 1])
        self.assertTrue(all(e["context_present"] and e["trace"] == run.trace_id for e in self.t.envelopes))
        self.assertEqual({sid for e in self.t.envelopes for sid in e["ids"]},
                         {s["id"] for s in self.t.index})
        self.assertNotIn("public_key", json.dumps(self.t.envelopes))

    def test_replay_isolated_roots_steps_and_logs(self):
        import sentry_sdk as sdk
        host = sdk.get_current_scope()
        with sdk.new_scope() as other:
            other.set_user({"email": "forbidden@example.invalid"})
            other.set_attribute("frankenstate.prompt", "forbidden")
            for i in (1, 2):
                with self.t.run(f"S-00{i}", "adaptive", "warehouse") as run:
                    with run.step("gen_ai.execute_tool", "warehouse.read_stock",
                                  {"frankenstate.read_field": "stock"}) as tool:
                        tool.set_attribute("frankenstate.tool_value", 0)
                    with run.step("db.transaction", "commit"):
                        pass
                    with run.step("frankenstate.audit", "check_receipt"):
                        pass
                    run.finish({"frankenstate.changed": i == 1, "frankenstate.receipt_ok": True,
                                "frankenstate.guard_reason": "stale_revision" if i == 1 else "verified"})
                self.assertIs(other, sdk.get_current_scope())
        self.assertIs(host, sdk.get_current_scope())
        receipt = self.t.close()
        self.assertEqual(receipt, self.t.close())
        self.assertEqual(receipt["status"], "memory_serialized")
        self.assertEqual((receipt["traces"], receipt["spans"], receipt["logs"]), (2, 8, 2))
        self.assertEqual(len(set(receipt["trace_ids"])), 2)
        for i, trace in enumerate(receipt["trace_ids"]):
            self.assertRegex(trace, r"^[0-9a-f]{32}$")
            rows = [s for s in self.t.spans if s["trace_id"] == trace]
            root, = [s for s in rows if s["is_segment"]]
            self.assertEqual(attributes(root)["sentry.op"], "frankenstate.run")
            self.assertEqual(attributes(root)["frankenstate.source"], "replay")
            self.assertNotIn("parent_span_id", root)
            self.assertEqual(len(rows), 4)
            for row in rows:
                if row is not root:
                    self.assertEqual(row["parent_span_id"], root["span_id"])
            log, = [log for log in self.t.logs if log["trace_id"] == trace]
            self.assertEqual(log["span_id"], root["span_id"])
            self.assertEqual(log["level"], ("warn", "info")[i])
            self.assertEqual(attributes(log)["frankenstate.changed"], i == 0)
        payload = json.dumps([self.t.spans, self.t.logs, receipt])
        for forbidden in ("forbidden", "thread.id", "thread.name", "process.command_args",
                          "server.address", "gen_ai.chat", "gen_ai.usage", "gen_ai.request",
                          "example.invalid"):
            self.assertNotIn(forbidden, payload)

    def test_model_contract_only_on_actual_call_path(self):
        # Exercise the live-source schema in memory. No model or server is contacted.
        with self.t.run("S-003", "adaptive", "booking", source="live") as run:
            with run.step("gen_ai.chat", "qwen2.5-1.5b-instruct") as span:
                span.set_attribute("gen_ai.usage.input_tokens", 10)
                span.set_attribute("gen_ai.usage.output_tokens", 2)
                span.set_attribute("gen_ai.usage.total_tokens", 12)
            run.finish({"frankenstate.proposal": "defer"})
        self.t.close()
        root, = [s for s in self.t.spans if s["is_segment"]]
        child, = [s for s in self.t.spans if not s["is_segment"]]
        self.assertEqual(attributes(root)["sentry.op"], "gen_ai.invoke_agent")
        self.assertNotIn("gen_ai.usage.total_tokens", attributes(root))
        self.assertEqual(attributes(child)["gen_ai.usage.total_tokens"], 12)
        self.assertEqual(attributes(child)["gen_ai.request.model"], "qwen2.5-1.5b-instruct")
        self.assertEqual(attributes(child)["frankenstate.source"], "live")

    def test_rejects_payloads_and_synthetic_model_calls(self):
        with self.t.run("S-001", "adaptive", "warehouse") as run:
            with self.assertRaises(ValueError):
                with run.step("gen_ai.chat", "qwen2.5-1.5b-instruct"):
                    self.fail("replay fabricated a call")
            with run.step("frankenstate.verify", "check") as span:
                for key, value in (("frankenstate.prompt", "forbidden"),
                                   ("frankenstate.risk", "forbidden"),
                                   ("frankenstate.request_id", "forbidden@example.invalid"),
                                   ("frankenstate.scenario", "a" * 49),
                                   ("frankenstate.reads", -1),
                                   ("frankenstate.receipt_ok", 1),
                                   ("gen_ai.usage.total_tokens", 1),
                                   ("gen_ai.input.messages", ["forbidden"])):
                    with self.assertRaises(ValueError):
                        span.set_attribute(key, value)
            run.finish({})
        self.t.close()
        self.assertNotIn("forbidden", json.dumps([self.t.spans, self.t.logs]))

    def test_excludes_unrelated_active_scope_data(self):
        from sentry_sdk import get_current_scope, logger

        with self.t.run("S-002", "adaptive", "booking") as run:
            scope = get_current_scope()
            scope.set_user({"email": "forbidden@example.invalid"})
            scope.set_attribute("frankenstate.prompt", "forbidden")
            scope.set_attribute("frankenstate.run_id", "forbidden")
            logger.info("forbidden")
            with run.step("db.transaction", "record") as span:
                span.set_attribute("frankenstate.commit_revision", 9)
            run.finish({"frankenstate.receipt_ok": False})
        receipt = self.t.close()
        self.assertEqual(receipt["logs"], 1)
        self.assertEqual(self.t.logs[0]["level"], "warn")
        self.assertNotIn("forbidden", json.dumps([self.t.spans, self.t.logs]))
        for row in self.t.spans + self.t.logs:
            self.assertEqual(attributes(row)["sentry.environment"], "sentinel-lab")

    def test_failure_status_without_message_or_stack(self):
        with self.assertRaisesRegex(RuntimeError, "forbidden"):
            with self.t.run("S-001", "adaptive", "warehouse") as run:
                with run.step("frankenstate.audit", "audit"):
                    raise RuntimeError("forbidden")
        self.t.close()
        self.assertEqual([s["status"] for s in self.t.spans], ["error", "error"])
        self.assertEqual(self.t.logs[0]["level"], "error")
        self.assertNotIn("forbidden", json.dumps([self.t.spans, self.t.logs]))


if __name__ == "__main__":
    unittest.main()

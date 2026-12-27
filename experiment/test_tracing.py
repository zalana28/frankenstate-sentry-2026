"""Offline unit tests using an explicitly fake SDK; no model or Sentry calls."""
import os
import unittest
from contextlib import contextmanager
from unittest.mock import patch

import tracing


class FakeSpan:
    def __init__(self, name, attributes, parent, trace_id, span_id):
        self.name = name
        self.attributes = dict(attributes)
        self.trace_id = trace_id
        self.span_id = span_id
        self.parent_span_id = parent.span_id if parent else None
        self.status = "ok"

    def set_attribute(self, key, value):
        self.attributes[key] = value


class FakeScope:
    def set_attribute(self, key, value):
        pass


class FakeSentrySDK:
    """Simulated SDK nesting model, ONLY for adapter wiring assertions."""
    def __init__(self, fail_flush=False):
        self.open = []
        self.finished = []
        self.configs = []
        self.flush_count = 0
        self.trace_number = 0
        self.fail_flush = fail_flush

    def init(self, **config):
        self.configs.append(config)

    @contextmanager
    def new_scope(self):
        yield FakeScope()

    def new_trace(self):
        assert not self.open
        self.trace_number += 1

    @contextmanager
    def start_span(self, *, name, attributes):
        parent = self.open[-1] if self.open else None
        span = FakeSpan(name, attributes, parent,
                        f"{self.trace_number:032x}", f"{len(self.finished)+len(self.open)+1:016x}")
        self.open.append(span)
        try:
            yield span
        finally:
            assert self.open.pop() is span
            self.finished.append(span)

    def flush(self, *, timeout):
        assert not self.open
        self.flush_count += 1
        if self.fail_flush:
            raise TimeoutError("fake flush failure")


class TestTraceAdapter(unittest.TestCase):
    def test_default_is_no_network_no_fake_trace_id(self):
        with patch.dict(os.environ, {"SENTRY_DSN": ""}), patch.object(tracing, "_sdk3") as init:
            with tracing.TraceSession("case1", "baseline") as trace:
                with trace.model("local:test") as model:
                    model.set_usage(input_tokens=12, output_tokens=4)
                    self.assertEqual(model.attributes["gen_ai.usage.total_tokens"], 16)
                with trace.tool("snapshot") as tool:
                    tool.set_attribute("frankenstate.revision", 4)
                trace.set_attribute("frankenstate.correct", True)
            init.assert_not_called()
            self.assertIsNone(trace.trace_id)
            self.assertFalse(trace.enabled)
            self.assertEqual(trace.export_status, "disabled_no_dsn")
            self.assertIsNone(trace.export_error)

    def test_fake_sdk_nesting_counts_and_errors(self):
        fake = FakeSentrySDK()
        # Never import or use a real SDK with the dummy DSN.
        with patch.dict(os.environ, {"SENTRY_DSN": "test-only-fake-dsn"}), patch.object(tracing, "_INITIALIZED_SDK", None), patch.object(tracing, "_INITIALIZED_DSN", None), patch.object(tracing.metadata, "version", return_value="3.1.0"), patch.object(tracing.importlib, "import_module", return_value=fake):
            with tracing.TraceSession("case-001", "fixed") as trace:
                with trace.model("local:test", provider="ollama") as model:
                    model.set_usage(input_tokens=12, output_tokens=4, response_model="local:test")
                with trace.tool("read_snapshot") as tool:
                    tool.set_attribute("frankenstate.revision", 7)
                    tool.mark_error("RevisionMismatch")
                with trace.model("local:test", provider="ollama"):
                    pass
                trace.set_attribute("frankenstate.correct", False)
            self.assertEqual(trace.export_status, "sdk_flush_unconfirmed")
            self.assertEqual(len(fake.configs), 1)
            self.assertFalse(fake.configs[0]["auto_enabling_integrations"])
            self.assertEqual(fake.configs[0]["data_collection"], {"gen_ai": {"inputs": False, "outputs": False}})
            self.assertEqual(fake.flush_count, 1)
            model, tool, model_missing_usage, root = fake.finished
            self.assertEqual([s.attributes["sentry.op"] for s in fake.finished], [
                "gen_ai.chat", "gen_ai.execute_tool", "gen_ai.chat", "gen_ai.invoke_agent"])
            self.assertEqual(root.trace_id, trace.trace_id)
            self.assertTrue(all(s.trace_id == root.trace_id for s in fake.finished))
            self.assertTrue(all(s.parent_span_id == root.span_id for s in fake.finished[:-1]))
            self.assertIsNone(root.parent_span_id)
            self.assertTrue(all(s.attributes["gen_ai.conversation.id"] == root.attributes["gen_ai.conversation.id"] for s in fake.finished))
            self.assertEqual(model.attributes["gen_ai.usage.total_tokens"], 16)
            self.assertEqual(model.attributes["gen_ai.usage.input_tokens"], 12)
            self.assertEqual(model.attributes["gen_ai.usage.output_tokens"], 4)
            self.assertNotIn("gen_ai.usage.input_tokens", model_missing_usage.attributes)
            self.assertNotIn("gen_ai.usage.total_tokens", root.attributes)
            self.assertEqual(tool.status, "error")
            self.assertEqual(tool.attributes["error.type"], "RevisionMismatch")
            self.assertFalse(root.attributes["frankenstate.correct"])

    def test_fake_flush_failure_is_not_reported_as_receipt(self):
        fake = FakeSentrySDK(fail_flush=True)
        with patch.dict(os.environ, {"SENTRY_DSN": "test-only-fake-dsn"}), patch.object(tracing, "_sdk3", return_value=fake):
            with tracing.TraceSession("case-2", "fixed") as trace:
                pass
        self.assertEqual(trace.export_status, "sdk_flush_failed")
        self.assertEqual(trace.export_error, "SentryFlushError")

    def test_nested_child_is_rejected_and_sensitive_metadata_blocked(self):
        with patch.dict(os.environ, {"SENTRY_DSN": ""}):
            with tracing.TraceSession("case-3", "fixed") as trace:
                with trace.model("local:test") as span:
                    with self.assertRaises(ValueError):
                        span.set_attribute("frankenstate.raw_prompt", "fake")
                    with self.assertRaises(ValueError):
                        span.set_attribute("frankenstate.secret", "fake")
                    with self.assertRaises(ValueError):
                        span.set_attribute("gen_ai.output.messages", "fake")
                    with self.assertRaises(ValueError):
                        span.set_usage(input_tokens=-1)
                    with self.assertRaises(RuntimeError):
                        with trace.tool("test"):
                            pass


if __name__ == "__main__":
    unittest.main()


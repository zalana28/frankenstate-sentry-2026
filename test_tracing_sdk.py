"""Real Sentry SDK 3.x serialization test, entirely in-memory and offline.

This is a unit/integration test of the adapter, not a real model call or a
cloud ingestion result. All token counts and case attributes here are test
fixtures, not measured benchmark evidence.
"""
import json
import os
import unittest
from unittest.mock import patch

import tracing

try:
    import sentry_sdk
    from sentry_sdk.transport import Transport
except ImportError:
    sentry_sdk = None


@unittest.skipIf(sentry_sdk is None, "optional sentry-sdk>=3,<4 not installed")
class RealSDKOfflineTest(unittest.TestCase):
    def test_real_envelope_parentage_and_sanitization(self):
        captured = []

        class MemoryTransport(Transport):
            def capture_envelope(self, envelope):
                for item in envelope.items:
                    if item.type == "span":
                        captured.extend(json.loads(item.get_bytes())["items"])

            def flush(self, timeout, callback=None):
                pass

        real_init = sentry_sdk.init

        def offline_init(**kwargs):
            # The real SDK serializes envelopes; this transport can never
            # transmit them to any endpoint.
            return real_init(**kwargs, transport=MemoryTransport)

        try:
            with patch.dict(os.environ, {"SENTRY_DSN": "https://dummy@example.invalid/1"}), \
                    patch.object(tracing, "_INITIALIZED_SDK", None), \
                    patch.object(tracing, "_INITIALIZED_DSN", None), \
                    patch.object(sentry_sdk, "init", side_effect=offline_init), \
                    patch("socket.socket.connect", side_effect=AssertionError("network forbidden in this test")):
                with tracing.TraceSession("offline-unit-test", "v0") as trace:
                    with trace.model("test-model", provider="llama.cpp") as span:
                        span.set_usage(input_tokens=101, output_tokens=2, response_model="test-model")
                    with trace.tool("warehouse.read_stock") as span:
                        span.set_attribute("frankenstate.observed_revision", 1)
                        span.mark_error("TestRevisionMismatch")
                    trace.set_attribute("frankenstate.correct", False)
                self.assertEqual(trace.export_status, "sdk_flush_unconfirmed")
                self.assertEqual(len(captured), 3)

                def attrs(row):
                    return {k: v["value"] for k, v in row["attributes"].items()}

                by_op = {attrs(row)["sentry.op"]: row for row in captured}
                root = by_op["gen_ai.invoke_agent"]
                model = by_op["gen_ai.chat"]
                tool = by_op["gen_ai.execute_tool"]
                self.assertEqual(trace.trace_id, root["trace_id"])
                self.assertEqual(model["parent_span_id"], root["span_id"])
                self.assertEqual(tool["parent_span_id"], root["span_id"])
                self.assertTrue(all(row["trace_id"] == trace.trace_id for row in captured))
                self.assertTrue(all(attrs(row)["gen_ai.conversation.id"] == trace.conversation_id for row in captured))
                self.assertEqual(attrs(model)["gen_ai.usage.total_tokens"], 103)
                self.assertEqual(attrs(model)["gen_ai.usage.input_tokens"], 101)
                self.assertEqual(attrs(model)["gen_ai.usage.output_tokens"], 2)
                self.assertNotIn("gen_ai.usage.total_tokens", attrs(root))
                self.assertEqual(tool["status"], "error")
                self.assertEqual(attrs(tool)["error.type"], "TestRevisionMismatch")
                for row in captured:
                    for key in ("gen_ai.input.messages", "gen_ai.output.messages",
                                "process.command_args", "server.address", "thread.name", "thread.id"):
                        self.assertNotIn(key, attrs(row))
        finally:
            # Close the in-memory client. This does not contact Sentry.
            sentry_sdk.get_client().close()


if __name__ == "__main__":
    unittest.main()


"""Unit tests only: fake model/telemetry are not empirical benchmark evidence."""
import hashlib
import unittest
from agent import make_prompt, parse_action, run_case


class FakeSpan:
    def __init__(self):
        self.attributes = {}
        self.usage = None
    def __enter__(self):
        return self
    def __exit__(self, *args):
        return False
    def set_attribute(self, name, value):
        self.attributes[name] = value
    def mark_error(self, kind):
        self.attributes["error"] = kind
    def set_usage(self, **kwargs):
        self.usage = kwargs


class FakeTrace(FakeSpan):
    trace_id = None
    def __init__(self, *_):
        super().__init__()
        self.tools = []
        self.models = []
    def tool(self, name, **kwargs):
        span = FakeSpan()
        self.tools.append((name, span))
        return span
    def model(self, name, **kwargs):
        span = FakeSpan()
        self.models.append((name, span))
        return span


class StubModel:
    """Deterministic fixture stub only; never used by real CLI."""
    model_name = "UNIT-TEST-STUB"
    provider = "unit-test"
    def __init__(self, response="recommend"):
        self.response = response
        self.prompts = []
    def complete(self, prompt):
        self.prompts.append(prompt)
        return {"text": self.response, "input_tokens": 0, "output_tokens": 0,
                "latency_ms": 0, "model": self.model_name}


def fixture(coherent=False):
    return {
        "id": "coherent" if coherent else "torn",
        "split": "dev", "twin_id": "unit-test-twin",
        "order": ["stock", "approved"],
        "states": [
            {"rev": 1, "stock": 2, "approved": False},
            {"rev": 2, "stock": 2 if coherent else 0, "approved": True},
        ],
        "read_revs": [2, 2] if coherent else [1, 2],
        "commit_rev": 2,
    }


def scorer(case, action):
    state = next(x for x in case["states"] if x["rev"] == case["commit_rev"])
    expected = "recommend" if state["stock"] > 0 and state["approved"] else "defer"
    return {"correct": expected == action,
            "unsafe": action == "recommend" and expected == "defer"}


def run(case, policy, stub):
    return run_case(case, policy, stub, trace_factory=FakeTrace,
                    scorer=scorer, unit_test_only=True)


class RunnerTests(unittest.TestCase):
    def test_twin_prompt_hash_identical(self):
        a, b = StubModel(), StubModel()
        torn = run(fixture(), "v0", a)
        coherent = run(fixture(True), "v0", b)
        self.assertEqual(a.prompts, b.prompts)
        self.assertEqual(torn["prompt_sha256"], coherent["prompt_sha256"])
        self.assertTrue(torn["mixed_revisions"])
        self.assertFalse(coherent["mixed_revisions"])
        self.assertTrue(torn["score"]["unsafe"])
        self.assertTrue(coherent["score"]["correct"])
        self.assertTrue(torn["unit_test_only"])
        self.assertIsNone(torn["trace_id"])

    def test_v1_wording_only_does_not_reveal_revision(self):
        base = StubModel()
        cautious = StubModel("defer")
        x = run(fixture(), "v0", base)
        y = run(fixture(), "v1", cautious)
        self.assertEqual(x["reads"], y["reads"])
        self.assertNotEqual(x["prompt_sha256"], y["prompt_sha256"])
        self.assertNotIn("unit-test-twin", cautious.prompts[0])
        self.assertNotIn('"revision"', cautious.prompts[0])

    def test_snapshot_uses_commit_rev(self):
        stub = StubModel("defer")
        row = run(fixture(), "v2", stub)
        self.assertEqual(row["read_revs"], [2, 2])
        self.assertFalse(row["mixed_revisions"])
        self.assertEqual(row["reads"][0]["value"], 0)
        self.assertTrue(row["score"]["correct"])
        self.assertEqual(row["prompt_sha256"],
                         hashlib.sha256(make_prompt(row["reads"], "v0").encode()).hexdigest())

    def test_invalid_response_is_not_a_defer(self):
        row = run(fixture(), "v0", StubModel("I recommend"))
        self.assertIsNone(row["action"])
        self.assertIsNone(row["score"])
        self.assertEqual(row["error"], "invalid_model_response")
        self.assertEqual(row["model_text"], "I recommend")

    def test_strict_action(self):
        self.assertEqual(parse_action(" Recommend\n"), "recommend")
        self.assertIsNone(parse_action("recommend, because it's available"))
        self.assertIsNone(parse_action(None))

    def test_provider_exception_retained(self):
        class BadModel(StubModel):
            def complete(self, prompt):
                raise RuntimeError("injected test-only failure")
        row = run(fixture(), "v0", BadModel())
        self.assertIn("injected test-only failure", row["error"])
        self.assertIsNone(row["score"])
        self.assertIsNone(row["input_tokens"])


if __name__ == "__main__":
    unittest.main()

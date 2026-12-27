import json
import unittest

from cases import FAMILIES, load_cases
from loop import MAX_ATTEMPTS, POLICIES, Warehouse, run_case


class Rule:
    """Test double that applies the written rule to the prompt."""
    model_name = "test-double"

    def __init__(self, always=None):
        self.always, self.prompts = always, []

    def complete(self, prompt):
        self.prompts.append(prompt)
        facts = {}
        for line in prompt.splitlines():
            if line.startswith("{"):
                row = json.loads(line)
                facts[row["tool"]] = row["value"]
        text = self.always or ("recommend" if facts["stock"] > 0 and facts["approved"] else "defer")
        return {"text": text, "input_tokens": 1, "output_tokens": 1, "latency_ms": 0.0,
                "model": self.model_name}


def wrong(policy, model=None):
    rows = [run_case(c, policy, model or Rule()) for c in load_cases()]
    return {r["family"] for r in rows if r["unsafe"]}, {r["family"] for r in rows if r["missed"]}


class LoopTest(unittest.TestCase):
    def test_cases_are_balanced_and_splits_do_not_share_quantities(self):
        test, dev = load_cases("test"), load_cases("dev")
        self.assertEqual((len(test), len(dev)), (64, 16))
        self.assertEqual(sum(c["eligible"] for c in test), 32)
        self.assertEqual({c["family"] for c in test}, set(FAMILIES))
        amounts = [{c["start"][0] for c in s} - {0} for s in (test, dev)]
        self.assertFalse(amounts[0] & amounts[1])

    def test_a_perfect_reader_still_fails_without_the_loop(self):
        self.assertEqual(wrong("live0"), ({"never_joint", "closes_during_model"},
                                          {"opens_between_reads", "opens_during_model"}))
        self.assertEqual(wrong("live1"), ({"closes_during_model"}, {"opens_between_reads", "opens_during_model"}))
        self.assertEqual(wrong("live2")[0], set())
        self.assertTrue(wrong("live2")[1])
        self.assertEqual(wrong("live3"), (set(), set()))
        self.assertEqual(wrong("live4"), (set(), set()))

    def test_no_model_answer_can_make_a_checked_policy_unsafe(self):
        for policy in POLICIES[2:]:
            self.assertEqual(wrong(policy, Rule("recommend"))[0], set())

    def test_the_loop_cannot_hide_a_model_that_always_defers(self):
        self.assertEqual(sum(run_case(c, "live3", Rule("defer"))["missed"] for c in load_cases()), 32)

    def test_prompt_never_contains_revision_or_case_id(self):
        for case in load_cases():
            model = Rule()
            run_case(case, "live4", model)
            for prompt in model.prompts:
                self.assertNotIn(case["id"], prompt)
                self.assertNotIn(str(case["rev"]), prompt)
                self.assertLess(prompt.index('"stock"'), prompt.index('"approved"'))

    def test_revision_change_with_the_same_facts_does_not_retry(self):
        case = next(c for c in load_cases() if c["family"] == "harmless_no" and c["write"] == c["start"])
        row = run_case(case, "live3", Rule())
        self.assertEqual(len(row["attempts"]), 1)
        self.assertNotEqual(row["attempts"][0]["current_revision"], case["rev"])

    def test_constant_changes_stop_with_a_defer(self):
        case = next(c for c in load_cases() if c["family"] == "stable_yes")
        world = Warehouse(case)
        stale = {"stock": -1, "approved": True}
        _, recorded, reason = world.commit("recommend", stale, check=True, retry=True, final=False)
        self.assertEqual((recorded, reason), (None, "facts_changed"))
        self.assertEqual(world.db.execute("SELECT count(*) FROM receipt").fetchone()[0], 0)
        self.assertEqual(world.commit("recommend", stale, check=True, retry=True, final=True)[1], "defer")
        self.assertEqual(MAX_ATTEMPTS, 3)


if __name__ == "__main__":
    unittest.main()

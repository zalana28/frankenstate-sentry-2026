# Live loop protocol

Written after the 16-order development run and before any test-split model call.

**Question.** The original v2 repair was given the decision revision. Can the agent get the same benefit when nobody tells it which revision is final?

**Cases.** `cases.py` builds 64 synthetic test orders. There are eight event families with eight orders each, half of them eligible at the end. Quantities do not overlap with the development orders. I wrote the families, so this is a controlled test and says nothing about how often these races happen in a real warehouse. All scheduled writes land by the end of the first model call.

**Policies.** `live0` to `live4`, described at the top of `loop.py`. All 64 orders run once under each policy, in that order, with the same pinned Qwen model at temperature 0.

**Predictions**

1. `live0` makes at least 16 unsafe recommendations.
2. `live1` still makes at least 8 unsafe recommendations. Reading both facts together does not keep them current.
3. `live2` makes no unsafe recommendations but misses at least 16 eligible orders.
4. `live3` makes no unsafe recommendations and scores at least 62/64.
5. `live4` scores at least as many as `live3`.
6. `live3` uses between 1.5 and 2 times the model calls of `live2`.

**Rules.** Report every run, including invalid answers. Do not change cases, prompts, code or predictions after the test run starts. A miss is reported as a miss. Any later run sent to Sentry is a repeat of the same frozen cases, and differences between the two runs are reported.

**Known limits.** `live2` to `live4` cannot be unsafe by construction, because the commit check applies the rule in code. Their useful measurements are eligible orders kept, extra calls and time. The test does not cover a warehouse that changes during every retry. A unit test checks that the third conflict ends in `defer`.

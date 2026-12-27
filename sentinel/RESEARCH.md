# When does the agent need another read?

**Fourteen of the 48 original v0 orders already contained enough evidence for a decision.** The model got 13 of those right. On D-10-A it recommended an order despite a current denial. Refreshing the inputs alone cannot enforce the business rule.

This is an offline counterfactual on synthetic orders. The experiment measures the evidence needed to establish eligibility at a fixed revision. It does not measure model improvement, database calls, latency, Sentry overhead or production safety.

## Reproduce locally

From the repository root, use Python 3.10 or newer. The first command regenerates [research.json](data/research.json). The second rebuilds in memory and checks byte equality. The tests also run independently of the generated file.

```sh
python3 -B sentinel/research.py
python3 -B sentinel/research.py --check
python3 -B sentinel/test_research.py -v
```

[research.py](research.py) pins SHA-256 digests of the two archived inputs. This detects file changes without authenticating the source. The archive covers 720 spans from 144 traces across three policies. The unit of analysis here is one v0 order. Its paired v2 trace is a source of simulated answers for that same order. Only 48 orders contribute to the results.

## Evidence boundary

1. Group the [Sentry spans](../submission/evidence/sentry-720.jsonl) by policy and case. Validate unique IDs, complete v0 trace structure, typed reads, a common commit revision and agreement between root and recorded action. A missing or malformed required read invalidates the replay.
2. Fix each v0 assessment before consulting v2. A field is current only when its observed revision equals the commit revision. An older value becomes unknown, even if it is zero or false. A future revision is invalid. The agent's action is used only to assess its behavior.
3. Positive stock **and** approval establish eligibility. A current zero **or** a current denial establishes ineligibility. Otherwise request a stale field. The adaptive strategies stop as soon as this rule determines the answer. Tests enumerate every completion of the nine possible partial truth states.
4. For each requested field, look up one matching v2 tool span. Require the same case, field and commit, with the observation at that commit. Each strategy starts from the unchanged v0 plan. No strategy receives another strategy's answers. V2 model actions, evaluator tags, raw run logs and fixture histories play no role.
5. Only after all four trials finish, load [decisions.csv](../submission/evidence/decisions.csv). Match v0 case, trace, action, revisions and original values. Check both paired control values against committed values, reconstruct eligibility and verify the recorded correctness and unsafe labels. Report mismatches instead of silently excluding rows.

The saved `orders` include v0 values, revisions, span IDs and action (`actual`), the initial assessment, the stock-first query sequence with v2 span and trace IDs, its final decision and proof, and the alternate field sequence. `evaluator.correct` and `evaluator.unsafe` describe the original action. The top-level accuracy and error totals describe the deterministic replay. IDs are for private review.

## How many fields are needed?

| Strategy | Additional fields | Matches committed eligibility |
| --- | ---: | ---: |
| Refresh both on every order | 96 | 48/48 |
| Refresh every stale field | 47 | 48/48 |
| Stop when decided, stock first | 36 | 48/48 |
| Stop when decided, approval first | 36 | 48/48 |

The strategies agree on all 48 decisions. There are 22 eligible orders and 26 ineligible ones. The two adaptive strategies each use zero reads on 14 orders, one on 32 and two on 2. This saves **11 of 47** field lookups compared with refreshing all stale fields, or **60 of 96** compared with refreshing everything.

Twelve orders have both fields current. Two more have one current veto. Of the remaining 34, 23 need one missing fact and 11 start with neither fact current. For those 11, eight have two vetoes, D-11-A has only zero stock, H-11-A only a denial, and H-12-A passes both tests. Stock first needs both reads on H-11-A and H-12-A. Approval first needs both on D-11-A and H-12-A.

In this field-by-field setting, a hindsight lower bound is **35**. Each unknown needs at least one answer, and H-12-A must establish both positive facts. Choosing the helpful veto first using the answer key would bias the comparison. The two fixed orders avoid that choice.

## Can a warning identify unsafe v0 recommendations?

An unsafe outcome means the original agent recommended an ineligible order. Each signal below flags 34 of 48, with different membership. All are computed before any paired answer. The third signal additionally requires the agent's proposed action.

| Signal | Unsafe flagged | Safe flagged | Unsafe missed | Safe unflagged |
| --- | ---: | ---: | ---: | ---: |
| Observed revisions differ | 17 | 17 | 3 | 11 |
| Evidence leaves eligibility unknown | 19 | 15 | 1 | 13 |
| Recommendation lacks proof of eligibility | 20 | 14 | 0 | 14 |

D-11-A and H-11-A have matching revisions, yet both are stale. H-09-B and H-10-A have mixed revisions, yet each has a current veto. D-10-A explains the last missed unsafe action under uncertainty alone. Checking for an unsupported recommendation also flags that explicit contradiction and drops the unresolved defer on D-09-A. A flag requests review. Treating every flag as grounds to refuse would miss valid orders.

The evaluator and paired reads describe the same synthetic state. Agreement is a consistency check of an explicit rule. This was designed after inspecting the archive, with no independent prospective trial. A live system would need a trustworthy revision available at decision time and atomic validation at the write boundary. A stale snapshot, an unavailable revision or a concurrent update can invalidate a certificate. The original simulator supplied the commit revision in advance.

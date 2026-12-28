---
title: "Both tools told the truth. Sentry showed why my agent was wrong."
published: false
tags: devchallenge, sentrychallenge, ai, observability
---

*This is a submission for the [Sentry Agent Tracing Challenge](https://dev.to/challenges/sentry-2026-12-02).*

Five units in stock, but no approval. One revision later: approval, but zero stock. Both tool calls succeeded; my agent recommended an order that was never eligible.

Fixing that false yes revealed its mirror image: a good order was refused because a **0.41 ms** stock refresh came after a **3.52 s** model decision.

On 48 new synthetic histories, the earlier refresh improved decisions from **35/48 to 41/48**, retaining **11/24 → 17/24** eligible cases with zero unsafe final recommendations in both arms. Seven eligible cases still failed.

## What I Built

**FRANKENSTATE Sentinel** is a Python agent that recommends whether to fulfill an order or accept a booking. Local Qwen2.5-1.5B-Instruct reads two tool results. A verifier checks the facts. SQLite checks them again when it records the decision. Nothing ships and no seats are booked.

I moved the stock check ahead of the model. The score on familiar cases went from **22/24 to 24/24** with the same calls, tokens and refreshes.

Then I froze the policy. On **48 new histories**, it saved six more good orders and prompted six more unsafe proposals. The guard caught them all. A two-field rule matched every one of Qwen’s decisions.

## Demo

[Watch the investigation in 1 minute 58 seconds](https://frankenstate-judge-2026.vercel.app/Frankenstate.mp4)

[Open the public judge demo](https://frankenstate-judge-2026.vercel.app/index.html). Inspect [S-036 / S-048](https://frankenstate-judge-2026.vercel.app/index.html#timing), then compare [S-086 and S-093 in the holdout](https://frankenstate-judge-2026.vercel.app/index.html#holdout).

The silent film combines a recorded local Qwen run with shortened waits, native Sentry captures and offline replay summaries. The holdout starts at 1:41. Trace/span identifiers in the public video and screenshots are redacted; the recorded ending shows the richer private inspector. The public page offers curated examples and a lightweight local inspector with a synthetic sample, not the full raw measured archive.

## How I Traced My Agent with Sentry

With the Sentry Python SDK 3.1.0 I sampled every decision. Each `gen_ai.invoke_agent` span contains tool reads (`gen_ai.execute_tool`) and a local llama.cpp call (`gen_ai.chat`). I recorded field values, revisions, token usage and the proposed action. A decision log connects the trace to the SQLite receipt.

To investigate the missed order, I filtered Explore by `frankenstate.case_id:S-036` and compared `confirm-02` with `confirm-03`. Look for the position of **chat** in these two Sentry waterfalls.

![Redacted native Sentry waterfall. The warehouse refresh runs under the verifier after chat.](https://frankenstate-judge-2026.vercel.app/screenshots/S-036-before.png)

*Before. Stock was zero at revision 1. Approval arrived at revision 2. Qwen deferred. The verifier finally found three units. It can veto a recommendation but cannot promote a refusal.*

![Redacted native Sentry waterfall. The preflight stock read now runs just before chat.](https://frankenstate-judge-2026.vercel.app/screenshots/S-036-after.png)

*After. When an older observation blocks the order and a newer one permits it, I reread the blocking field before inference. Qwen saw approval and three units at revision 2. SQLite verified both before recording the recommendation.*

![Redacted native Sentry attributes for S-036 show observed_revision 2 and tool_value 3.](https://frankenstate-judge-2026.vercel.app/screenshots/S-036-value.png)

*This is the third tool call in the second trace. The child span tells me what the model could know at the time it answered.*

## What the Traces Showed

### The same bug cost me a booking

![Redacted native Sentry S-048 waterfall shows booking.preflight_stock before Qwen.](https://frankenstate-judge-2026.vercel.app/screenshots/S-048.png)

**S-048** used seats and membership. The same timing change recovered that booking. Across the two runs, the other 22 prompts and final actions stayed identical. [Compare both curated cases](https://frankenstate-judge-2026.vercel.app/index.html#timing).

To test whether field order mattered, I reversed the lines in both prompts. At zero, both orders produced a refusal. At three, both produced a recommendation. Four extra local controls cost 444 tokens outside the scored runs.

### A retry is a different fix

In **S-033**, Qwen correctly saw one unit and a valid approval. Then somebody took the last unit between verification and the write.

![Redacted native Sentry waterfall. The record transaction is followed by one snapshot and one retry transaction.](https://frankenstate-judge-2026.vercel.app/screenshots/S-033.png)

SQLite rejected the expired proof. A retry found zero. In S-035, permission returned before the retry and the order went through.

Retries recovered **S-035 and S-047**. Moving reads earlier recovered **S-036 and S-048**.

![Six widgets from my Sentry dashboard show 24 decisions, 12 unsafe proposals, zero unsafe final actions, six expirations, two retry recoveries and eight eligible cases kept.](https://frankenstate-judge-2026.vercel.app/screenshots/Decision-reliability.png)

*Six of the 17 widgets on my Sentry dashboard. [Explore the public aggregate summary](https://frankenstate-judge-2026.vercel.app/index.html#dashboard) without a Sentry account.*

| Regression on 24 cases | Correct | Unsafe | Eligible kept |
| --- | ---: | ---: | ---: |
| Qwen's proposal | 12 | 12 | 8/8 |
| After verification | 20 | 4 | 8/8 |
| First transaction | 22 | 0 | 6/8 |
| After the permitted retry | **24** | **0** | **8/8** |

A sound proposal can become unsafe before the write. I scored against the final scheduled state. These 12 schedules in two domains were the ones I used to design the fix.

### I froze the policy and drew 48 new histories

I committed the scoring rules and then the draw before **96 fresh Qwen calls**. Each history ran twice, with the earlier check first in half of each group. A separate program replayed the updates and checked SQLite receipts. Qwen saw two values and no answer key.

Six families covered changes from restock through retry. I excluded repeated event histories, ignoring domain, read order and positive quantity. A new revision still counts if the facts stay unchanged. This was an internal blind test of new schedules. I knew the generator, and prompts could recur.

| Same 48 histories | Correct | Eligible kept | Unsafe final | Tokens |
| --- | ---: | ---: | ---: | ---: |
| Qwen, later check | 35/48 | 11/24 | 0 | 5,362 |
| Qwen, earlier check | **41/48** | **17/24** | 0 | 5,371 |
| Rule, earlier check | 41/48 | 17/24 | 0 | 0 |

**Thirteen refusals became recommendations.** Six saved good orders. Six would have been unsafe at the final revision, taking unsafe proposals from 17 to 23. One expired twice. The system gained six correct decisions and lost none. The cost was nine more tokens, seven more field refreshes (54 → 61) and seven more retries (21 → 28).

Two restocks explain the difference.

- **S-086** saw 22 units. Permission disappeared and returned before the retry. SQLite accepted fresh proof for 62 units.
- **S-093** saw 80 units. Stock fell to zero. The retry read zero, then 35 units arrived. The proof expired again. The agent stopped.

Of seven misses, four expired twice, two qualified after a verifier veto and one qualified after Qwen refused. In 32 separate SQLite replays, moving the last update across the retry read cut eligible orders kept from 4/4 to 0/4.

**Would I pay for Qwen here?** For these two fields, no. A simple rule on the same refreshed inputs matched all 48 proposals and final decisions. I’d keep the traces, verifier and transaction. I’d use a model for interpreting an ambiguous request.

For `blind-01-a` and `blind-01-b`, Sentry Explore returned **981/981 spans** across 96 model calls, 452 tool calls and 145 transactions. I matched 885 parent links and all 96 decision logs.

I also built a separate native Sentry dashboard for the sealed holdout, restricted to the actual UTC run window. Its 11 and 17 accepted eligible cases, 24 deferred ineligible cases per arm, and 480 + 501 indexed spans match the archive. The cost is visible too: 219 → 233 tool spans, 21 → 28 stale-only retries, and 48 model calls per arm. The cohort labels come from the sealed ledger, not the model or a runtime Sentry truth tag. The dashboard aggregates are evidence of the recorded actions; the independent file reconciliation, not a count alone, establishes span identity coverage.

### How I got fooled by two truthful tools

My original [warehouse experiment](https://frankenstate-judge-2026.vercel.app/index.html#original) had a mirror image of S-036. The agent said yes to an order that never qualified. Read the **bold** cells in order.

| Order D-01-B | Stock | Approved |
| --- | ---: | --- |
| Revision 1004 | **5** | No |
| Revision 1005 | 0 | **Yes** |

The agent read diagonally. The warehouse only ever existed one row at a time.

![Redacted Sentry Explore table showing original and repaired decisions. Span IDs and evidence-digest values are hidden.](https://frankenstate-judge-2026.vercel.app/screenshots/frankenstate-D-01-roots.png)

The private measured read comparison shows stock changing from five to zero when pinned to the decision revision; approval stays true.

One byte changed in B's reconstructed 392-byte prompt. Qwen switched to defer. [Try choosing the read yourself](https://frankenstate-judge-2026.vercel.app/index.html#original).

Could a better warning alone have fixed this? Eighteen pairs of identical prompts required opposite answers. A deterministic rule using only the prompt can score one point per such pair. The other six pairs are worth two each. **18 + 6 × 2 = 30/48**. Holding the six easy pairs correct, **2¹⁸ = 262,144** answer assignments tie. Only one avoids all unsafe recommendations. It misses 18 eligible orders.

[See the ambiguity](https://frankenstate-judge-2026.vercel.app/index.html#original). Pinning both reads to a revision the simulator knew in advance took Qwen from 28/48 to 45/48. Two of the 17 fixes had matching but stale revisions. [Choose different read timing](https://frankenstate-judge-2026.vercel.app/index.html#original) to see what the spans alone cannot prove.

## Traces and Screenshots

For the original 144 calls, I matched 720 unique Sentry spans and 576 parent links. The model accounted for 99.92% of total agent time. A tiny read was enough to change the answer.

The recorded original model span contained 108 input tokens and two output tokens.

The first confirmation had 218 local spans but only 204 in Sentry. ID comparison isolated the first two reads of seven slow traces. Sentry reported 14 missing sampling contexts (`missing_dsc`).

I reproduced the early flush in memory. The worker sent its first batch with an empty trace header. I initialized sampling context inside the active agent span.

```python
with sentry_sdk.start_span(name="invoke_agent Sentinel", attributes=attrs):
    sentry_sdk.get_baggage()  # Initialize context before the first read.
    # Read availability and permission here.
```

I forced early flushing on a fresh run. [Compare aggregate delivery counts](https://frankenstate-judge-2026.vercel.app/index.html#delivery). The original IDs remain missing. In `confirm-03` I matched 218 spans, 194 parent links and 24 logs. [Simulate missing evidence](https://frankenstate-judge-2026.vercel.app/index.html#inspector) to see the checker withhold a diagnosis.

## Code

[Download the synthetic Python toolkit](https://frankenstate-judge-2026.vercel.app/Toolkit.zip). From its extracted Toolkit folder, run:

```sh
python3 -B demo.py
python3 -B -m unittest -v
```

This runs a standalone SQLite replay with fixed proposals, not a new Qwen run. The toolkit includes a generated replay and guard code; its IDs are synthetic, not from measured Sentry exports. You can load a separate synthetic example in the [lightweight local inspector](https://frankenstate-judge-2026.vercel.app/index.html#inspector).

The rule relies on every writer advancing a common revision. A real shipment would need an atomic handoff to the fulfillment system. The [guard examples](https://frankenstate-judge-2026.vercel.app/index.html#guard) show why I kept the transaction check.

The private study package includes the sealed ledger scorer, receipt checks and the full Sentry export reconciliation. Raw records are not distributed in this public judge edition. Public evidence consists of reported measured aggregates, redacted native captures, selected synthetic case summaries, and the runnable synthetic toolkit; it does not independently authenticate the private Sentry account.

## Bonus

In the original warehouse test, adding a stale-data warning cost 1,296 extra input tokens. Pairing Sentry model spans by order showed that **1,134 of those tokens went to the 42 unchanged answers**. Of the six changed answers, four improved and two got worse. [Inspect the token split](https://frankenstate-judge-2026.vercel.app/index.html#cost).

I now keep two numbers next to each other on the dashboard. How many unsafe recommendations got through? **How many good orders did we turn away?**

*Built with [Qwen2.5](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF), [llama.cpp](https://github.com/ggml-org/llama.cpp), [SQLite](https://sqlite.org/) and the [Sentry Python SDK](https://github.com/getsentry/sentry-python). I used AI assistance for implementation, analysis, editing and video production.*

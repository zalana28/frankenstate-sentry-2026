---
title: "My AI agent made the right tool call. Sentry showed me it came too late."
published: false
tags: devchallenge, sentrychallenge, ai, observability
---

*This is a submission for the [Sentry Agent Tracing Challenge](https://dev.to/challenges/sentry-2026-12-02).*

My agent found three units in stock. It still turned the order down.

Sentry showed me why. The stock refresh took **0.41 milliseconds**. It ran *after* the model spent **3.52 seconds** deciding what to do about an empty shelf.

I almost stopped at **zero unsafe recommendations**. That number hid the good orders my agent refused.

## What I Built

**FRANKENSTATE Sentinel** is a Python agent that recommends whether to fulfill an order or accept a booking. Local Qwen2.5-1.5B-Instruct reads two tool results. A verifier checks the facts. SQLite checks them again when it records the decision. Nothing ships and no seats are booked.

I moved two existing reads ahead of the model. On the same 24 synthetic cases, correct decisions went from **22/24 to 24/24**. The agent accepted **8/8** eligible cases, up from **6/8**. Both runs used 24 model calls, 2,664 tokens and 14 field refreshes.

## Demo

[Watch the investigation in 1 minute 58 seconds](Frankenstate.mp4)

[Open the case explorer](Recovery.html) and choose **Restock**. Expand **See S-036 in Sentry** and open a waterfall for the timing bars. Then switch to **Last unit**. Both cases involve a change in stock. Only one should end in a recommendation.

The explorer runs locally in your browser. It pairs recorded Sentry spans with SQLite receipts. The video includes a recorded local run, original Sentry captures and offline replays. I shortened the waits in the recorded run.

## How I Traced My Agent with Sentry

I used the Sentry Python SDK 3.1.0 and sampled every run in this experiment. Each decision starts a `gen_ai.invoke_agent` span. Under it I traced the tools with `gen_ai.execute_tool` and the local llama.cpp call with `gen_ai.chat`. I recorded input and output tokens, the proposal, each field's value and revision, and the action SQLite actually recorded. One decision log ties them together.

To investigate the missed order, I filtered Explore by `frankenstate.case_id:S-036` and compared `confirm-02` with `confirm-03`. Look for the position of **chat** in these two Sentry waterfalls.

![Sentry trace 2e8161684b07. The warehouse refresh runs under the verifier after chat.](screenshots/S-036-before.png)

*Before. The stock tool read zero at revision 1. Approval arrived at revision 2. Qwen deferred. The verifier finally refreshed stock and found three. A veto can stop a bad recommendation. It cannot promote a refusal.*

![Sentry trace 2eb2f316457a. The preflight stock read now runs just before chat.](screenshots/S-036-after.png)

*After. When the older field blocks the order and the newer one allows it, I reread the older field before building the prompt. I require the revisions to match. The model saw approval and three units at revision 2. SQLite checked both facts at that same revision and recorded the recommendation.*

![Sentry attributes for S-036, tool span 9e801e3a41180e29, show observed_revision 2 and tool_value 3.](screenshots/S-036-value.png)

*This is the third tool call in the second trace. The child span tells me what the model could know at the time it answered.*

## What the Traces Showed

### The same bug cost me a booking

![Sentry trace 2c7d8a8fb923 for S-048 shows booking.preflight_stock before Qwen.](screenshots/S-048.png)

**S-048** used seats and membership. The same timing change recovered that booking. Across the two runs, the other 22 prompts and final actions stayed identical. [Compare both cases](Recovery.html#timing).

Did the model simply prefer the last line of the prompt? I had changed the order of the fields as well as the quantity. So I reversed the lines in both versions. At zero, both orders of the fields produced a refusal. At three, both produced a recommendation. These four extra local calls used 444 tokens outside the scored runs and went to no tracing service.

### A retry is a different fix

In **S-033**, Qwen correctly saw one unit and a valid approval. Then somebody took the last unit between verification and the write.

![Sentry trace 4f79f830fa2b. The record transaction is followed by one snapshot and one retry transaction.](screenshots/S-033.png)

SQLite rejected the expired proof. A single retry read the current row and still found zero. In **S-035**, permission was revoked and restored before the retry. That order went through.

Across six retries, two eligible decisions recovered and four stayed blocked. Those two recoveries were **S-035 and S-047**. Moving reads earlier fixed **S-036 and S-048**. The two changes solve different problems.

![Six widgets from my Sentry dashboard show 24 decisions, 12 unsafe proposals, zero unsafe final actions, six expirations, two retry recoveries and eight eligible cases kept.](screenshots/Decision-reliability.png)

*Six of the 17 widgets on my Sentry dashboard. [Explore the saved results and queries](Recovery.html#dashboard) without a Sentry account.*

| Latest run on 24 cases | Correct | Unsafe | Eligible kept |
| --- | ---: | ---: | ---: |
| Qwen's proposal | 12 | 12 | 8/8 |
| After verification | 20 | 4 | 8/8 |
| First transaction | 22 | 0 | 6/8 |
| After the permitted retry | **24** | **0** | **8/8** |

I scored each stage against the final scheduled state. A proposal can be reasonable when made and unsafe by the time it is recorded. The two confirmation runs reused 12 schedules in two domains. I designed the change after seeing the misses. This is a regression result on known cases. I have yet to test unseen schedules with a fresh model run.

### Where the result breaks

I took S-033's recorded proposal and ran a separate SQLite test. I tried all four combinations of available or empty and approved or denied at two successive revisions. For each of the 16 pairs I moved the final update across the retry's snapshot read.

| Last update | Eligible kept | Unsafe |
| --- | ---: | ---: |
| Just before the snapshot | 4/4 | 0 |
| Just after the snapshot | 0/4 | 0 |

Every proof in the second group expired again. Sentinel stops after one retry. Under constant change I would send these cases to a person. These 32 local schedules used no new inference and produced no Sentry events.

### How I got fooled by two truthful tools

My original [warehouse experiment](DecisionLab.html) had a mirror image of S-036. The agent said yes to an order that never qualified. Read the **bold** cells in order.

| Order D-01-B | Stock | Approved |
| --- | ---: | --- |
| Revision 1004 | **5** | No |
| Revision 1005 | 0 | **Yes** |

The agent read diagonally. The warehouse only ever existed one row at a time.

![Sentry shows identical original prompt digests for A and B but opposite correctness labels.](screenshots/frankenstate-D-01-roots.png)

![Stock changes from five to zero when the read is pinned to the decision revision. Approval stays true.](screenshots/frankenstate-D-01-B-reads.png)

One byte changed in B's reconstructed 392-byte prompt. Qwen switched to defer. [Try choosing the read yourself](Sentinel.html).

Could a better warning alone have fixed this? Eighteen pairs of identical prompts required opposite answers. A deterministic rule using only the prompt can score one point per such pair. The other six pairs are worth two each. **18 + 6 × 2 = 30/48**. Holding the six easy pairs correct, **2¹⁸ = 262,144** answer assignments tie. Only one avoids all unsafe recommendations. It misses 18 eligible orders.

[Compare the ties](DecisionLab.html#all). Pinning both reads to a revision the simulator knew in advance took Qwen from 28/48 to 45/48. [Two of the 17 fixes](DecisionLab.html#difference) had matching but stale revisions. [Change the hidden history](DecisionLab.html#test) to see what the spans alone cannot prove.

## Traces and Screenshots

For the original 144 calls, I matched 720 unique Sentry spans and 576 parent links. The model accounted for 99.92% of total agent time. A tiny read was enough to change the answer.

![Original Sentry model span showing 108 input tokens and two output tokens.](screenshots/frankenstate-model-token-proof.jpg)

In the follow-up, I counted 218 spans locally. Sentry showed 204. Seven slow traces each lacked their first two reads. The project reported 14 rejections for missing dynamic sampling context (`missing_dsc`). Comparing IDs showed which reads were absent. The aggregate reason alone couldn't identify them.

I reproduced the early flush in memory. With my scoped SDK client, the worker sent the first batch with an empty trace header. I initialized sampling context inside the active agent span before either tool ran.

```python
with sentry_sdk.start_span(name="invoke_agent Sentinel", attributes=attrs):
    sentry_sdk.get_baggage()  # Initialize context before the first read.
    # Read availability and permission here.
```

I held those seven roots open to force the early flush on a fresh run. [All 14 replacement reads arrived](Recovery.html#delivery). The original IDs remain missing. In the latest run I matched **218/218 spans**, including **92 tool spans**, **194 parent links** and **24 decision logs**. [Remove a span](DecisionLab.html#diagnose) to see the original checker withhold a diagnosis.

## Code

[Download the Python toolkit](Toolkit.zip). From its extracted `Toolkit` folder run `python3 demo.py`. Open `replay.jsonl` in the [local trace inspector](Try.html). It should flag two stale recommendations. The terminal shows which one a retry recovers.

The rule relies on every writer advancing a common revision. A real shipment would need an atomic handoff to the fulfillment system. The [128-order SQLite experiment](DecisionLab.html#guard) and [first pilot](Pilot.html) show why I kept the transaction check.

To verify the results offline, extract the [Sentinel evidence kit](Sentinel-kit.zip) and run these commands from its root.

```sh
python3 sentinel/confirm/timing.py
python3 sentinel/confirm/evaluate.py --strict
python3 sentinel/confirm/retry_race.py --check
```

[Watch the 38-second interactive demo tour](Intro.mp4)

The [original evidence kit](Evidence-kit.zip) includes the 720 spans, prompt reconstruction and decision checker.

## Bonus

The warning cost 1,296 extra input tokens. Pairing Sentry model spans by order showed that **1,134 of those tokens went to the 42 unchanged answers**. Of the six changed answers, four improved and two got worse. [Inspect the token split](Recovery.html#cost).

I now keep two numbers next to each other on the dashboard. How many unsafe recommendations got through? **How many good orders did we turn away?**

*Built with [Qwen2.5](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF), [llama.cpp](https://github.com/ggml-org/llama.cpp), [SQLite](https://sqlite.org/) and the [Sentry Python SDK](https://github.com/getsentry/sentry-python). I used AI assistance for implementation, analysis, editing and video production.*

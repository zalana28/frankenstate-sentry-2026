---
title: "Both tools told the truth. Sentry showed why my agent was wrong."
published: false
tags: devchallenge, sentrychallenge, ai, observability
---

*This is a submission for the [Sentry Agent Tracing Challenge](https://dev.to/challenges/sentry-2026-12-02).*

Five units in stock. Approval granted. Two orders, identical results. My agent recommended both.

Only A could ship.

Here’s B’s entire history. Read the bold cells in order.

| Revision | Stock | Approved |
| --- | ---: | --- |
| r1004 | **5** | No |
| r1005 | 0 | **Yes** |

The agent read diagonally. The warehouse only ever existed one row at a time.

## What I Built

**FRANKENSTATE** is a read-only warehouse agent. Two Python tools fetch stock and approval. A local Qwen2.5-1.5B-Instruct model sees the values in arrival order. A third tool records `recommend` or `defer`. Nothing ships.

I made 24 pairs of synthetic orders with identical prompts within each pair. Qwen sees no IDs or revisions. An order qualifies if it has positive stock and approval together at decision time.

Sentry let me follow that mistake from a single stale field to **17 corrected decisions with no regressions**. Then I found a second way for a correct answer to go stale.

You get one more tool call on B. **Which fact would you check again?**

## Demo

1. [Try Sentinel](Sentinel.html). Choose **Check approval**, then **Replay** and **Check stock**. See which read settles B.
2. [Open Decision Lab](DecisionLab.html). Choose **Recommend both** and **View Sentry spans**. Close the image, select **Read at decision time**, then **Inspect full prompts**.
3. [Inspect the six retries](Recovery.html). Compare **Access restored** with **Last unit**. Open the receipts to see why the same revision check led to different decisions.
4. [Try your own Sentry export](Try.html). Start with the sample or open an Explore JSONL file. The inspector runs in your browser, keeps the data in memory and makes no network requests.

[Watch the 38-second walkthrough](Intro.mp4)

[Watch the agent calls and Sentry investigation in 1 minute 58 seconds](Frankenstate.mp4)

The demos work offline. The longer video combines recorded Mac calls with original Sentry screenshots. I shortened the waits.

## Code

To put the check after your own agent, extract the [Python toolkit](Toolkit.zip), open its `Toolkit` folder and run `python3 demo.py`. It needs Python 3.10+ and no account. Choose **Open JSONL** in the inspector and select `replay.jsonl`. You should see two stale recommendations. The demo also shows the subsequent rechecks in your terminal.

For a release check, run `node review.cjs export.jsonl 24` with your own file and expected trace count. An unsafe label fails the check. Missing labels trigger review. The browser and command line share the same parser.

The guard needs one versioned record. Every writer must advance its revision. SQLite compares the revision and records the decision in one transaction. External side effects need their own atomic handoff.

Here’s how I kept revisions on the spans and out of the original prompt.

```python
with trace.tool(f"warehouse.read_{tool}") as span:
    row = _read(case, tool, rev)
    _attr(span, "frankenstate.observed_revision", row["revision"])
    _attr(span, "frankenstate.commit_revision", case["commit_rev"])
    _attr(span, "frankenstate.tool_value", row["value"])
    result["reads"].append(row)
```

In the [original evidence kit](Evidence-kit.zip), run `python3 verify720.py` to check the span graph, `python3 reproduce.py` to reconstruct the prompts and `node check.cjs` to test the diagnosis. The [Sentinel kit](Sentinel-kit.zip) covers the replay and pilot. The full original harness stays private.

## How I Traced My Agent with Sentry

For the original 144 calls I used Sentry Python SDK 3.1.0 with manual spans, full sampling and message capture disabled. Each `gen_ai.invoke_agent` root has three `gen_ai.execute_tool` children and one `gen_ai.chat` child. I recorded token usage from llama.cpp. My evaluator added `correct` and `unsafe` after each decision.

In Trace Explorer I filtered `span.op:gen_ai.invoke_agent frankenstate.case_id:[D-01-A,D-01-B] frankenstate.policy:[v0,v2]`. I compared each action with `frankenstate.evidence_digest`, a SHA-256 digest of the prompt.

![Four Sentry roots for orders A and B under v0 and v2](screenshots/frankenstate-D-01-roots.png)

*Both original digests begin with 582c50b71b. Qwen recommended both. Only B was wrong.*

![Stock and approval spans for D-01-B before and after the repair](screenshots/frankenstate-D-01-B-reads.png)

*Approval stayed at r1005. Pinning stock to r1005 changed five units to zero.*

I reconstructed B’s 392-byte prompt from the log. Exactly **one byte** changed, at offset 346 counting from zero. Qwen deferred B and kept its recommendation for A.

## What the Traces Showed

### 262,144 ways to tie

I warned Qwen that reads could be stale. It reached the ceiling for a deterministic policy using only those prompts.

In the warning run, a deterministic policy can only assign one answer to each distinct prompt. Six pairs agree on the right answer. They’re worth up to 12 points. The other 18 pairs need opposite answers. Give both orders the same answer and you always get one right.

**12 + 18 = 30 out of 48.** Fix the six easy pairs and **2¹⁸ = 262,144** assignments tie on this set. Only one avoids every unsafe recommendation. It misses 18 of the 22 eligible orders.

![Two ways to score 30 out of 48](Same-score.png)

*The recorded warning made 16 unsafe recommendations and missed two eligible orders. [Try Zero unsafe](DecisionLab.html#all) to see why the score stays put.*

| Policy | Correct / 48 | Unsafe / 26 | Missed / 22 | Input tokens | Median model time |
| --- | ---: | ---: | ---: | ---: | ---: |
| v0 · Separate reads | 28 | 20 | 0 | 5,212 | 909 ms |
| v1 · Add warning | 30 | 16 | 2 | 6,508 | 1,147 ms |
| v2 · Pin both reads | **45** | **3** | **0** | 5,205 | 919 ms |

The warning cost 1,296 extra input tokens for two more correct decisions overall.

Pinning both reads to the decision revision with the original instructions **fixed 17 v0 mistakes with zero regressions**. The simulator knew that revision in advance. Model time at the 95th percentile rose from 1,325 ms in v0 to 1,724 ms in v2.

### The case Qwen kept getting wrong

On held-out order **H-01-A**, v2 showed approval denied and 26 units available, both at r5010. Qwen still recommended it.

Approval came first in all three remaining errors. In a separate test I reversed the tool lines for 24 new positive quantities with approval denied. Qwen recommended **22/24** with approval first and **0/24** with stock first. That sensitivity is specific to this setup.

### How many facts would I have to read again?

I built a replay from the original traces. Treat stale values as unknown. A current zero or denial settles a rejection immediately. A recommendation needs two current positives.

For each requested field I revealed just that order’s matching v2 tool result at the decision revision. I scored the rule against the answer key afterward.

| Replay strategy | Extra fields | Correct |
| --- | ---: | ---: |
| Refresh both every time | 96 | 48/48 |
| Refresh every stale field | 47 | 48/48 |
| Stop when decided, stock first | **36** | 48/48 |
| Stop when decided, approval first | **36** | 48/48 |

Fourteen orders needed no refresh, 32 needed one field and two needed both. The count excludes revision lookups and transaction checks. This replay measures neither latency nor network trips. Qwen’s best score remains 45/48.

[Compare the exceptions](DecisionLab.html#difference). D-11-A’s reads agreed on a revision. Both were stale. [Change a hidden commit](DecisionLab.html#test) to see why proving what happened between reads requires the warehouse history.

## Traces and Screenshots

![Sentry waterfall for D-01-B](screenshots/frankenstate-unsafe-baseline-waterfall.jpg)

*Five spans, 1.07 seconds, zero Issues. Across all 144 calls Qwen took 99.92% of total agent time. The stale stock read on B took 0.145 ms.*

![Original root attributes for B](screenshots/frankenstate-unsafe-attributes.jpg)

*The evaluator marked the recommendation unsafe.*

![Repaired root attributes for B](screenshots/frankenstate-D-01-B-v2.jpg)

*With both reads current, B switched to defer.*

![Qwen usage on B’s model span](screenshots/frankenstate-model-token-proof.jpg)

*Both versions used 108 input tokens and two output tokens.*

![Sentry Agents overview](screenshots/frankenstate-agents-overview.jpg)

*144 agent runs and 432 tool calls. Local inference had no hosted API fee.*

![Sentry Explore results for the original experiment](screenshots/frankenstate-sentry-spans-720.jpg)

*Three exports of the same eight minutes contained the same 720 unique spans.*

I joined the exports by trace ID and span ID. All 576 children pointed to their own agent. All 144 trace IDs matched my log. [Hide a stock span](DecisionLab.html#diagnose) and the checker withholds its diagnosis.

## Bonus

### Where did the warning tokens go?

I paired the model spans by case. **1,134 of the 1,296 extra input tokens (87.5%)** went to the 42 orders whose answers stayed the same. The remaining 162 went to six changed answers. Four improved and two got worse. [Inspect the token split](Recovery.html#cost). An unchanged action alone can’t prove those tokens were wasted.

### Three more catches in the same number of reviews

I compared two warning rules on the archive. Each flagged 34 orders. Mismatched revisions caught 17 of 20 unsafe recommendations. Recommendations lacking two current positives caught all 20. Flagging every recommendation would also catch all 20, with 22 false alarms instead of 14. Automatically refusing every flagged order would have cost 14 good shipments.

### Who gets the last word?

Plain code can enforce this rule. Running Qwen exposed how even the order of two accurate facts could change the proposal. I let Qwen propose. SQLite checks the current row and writes an inert receipt in one transaction.

[On 128 separate orders](DecisionLab.html#guard), the guard blocked all 12 unsafe Qwen recommendations and kept all 63 valid ones. One eligible order stayed deferred. SmolLM2 made zero unsafe recommendations. It deferred all 64 eligible orders.

### The proof expired between two spans

In [the first pilot](Pilot.html), I ran 12 scripted schedules twice, once for stock and approval and once for seats and membership. In **S-009** the verifier agreed with Qwen at r1. Someone took the last unit before SQLite recorded the decision at r2. The guard caught that race, but it also declined two eligible orders. An offline replay suggested a fix.

I ran **24 fresh local Qwen calls** on the same schedules, with new IDs. When a proof expired, I read both fields once more and tried the original recommendation under a new request ID. The second write had to pass the same checks. No second model call.

| Follow-up run | Unsafe | Eligible kept | Correct |
| --- | ---: | ---: | ---: |
| Qwen alone | 12 | 6/8 | 10/24 |
| After verification | 4 | 6/8 | 18/24 |
| First write | **0** | 4/8 | 20/24 |
| With one retry | **0** | **6/8** | **22/24** |

Filter Explore by `frankenstate.run_id:confirm-01 frankenstate.case_id:S-035`. In trace `b7d22eefd285469c83a3feaf75fe8499`, permission went yes → no → yes. Transaction `ab7f604ac0b9f37e` rejected the r1 proof at r3. Transaction `a10843114de2590c` accepted fresh proof at r3. In **S-033**, the unit was still gone. The retry correctly deferred.

Six retries rescued S-035 and S-047. The two misses, S-036 and S-048, started with model deferrals. My guard never turns a no into a yes. These are deliberately paired scenarios. They don’t estimate a production failure rate.

The confirmation used 2,616 input and 48 output tokens. Median local model time was 2.50 seconds. There was no hosted inference fee. I didn’t measure electricity.

### Can I trust the trace itself?

I matched Sentry span IDs and parent links against the SDK manifest, then joined each log to its trace and root span. In the new run **all 24 model spans, 30 transactions and 24 decision logs matched**. Twelve warnings marked a changed decision. A warning alone can’t tell you if a change helped.

The original archive has 720/720 spans. The first pilot has 198/206. The confirmation has **204/218**. Seven traces each lack two initial reads in the export. I don’t know why. The inspector labels those reads as local only. In the Sentinel kit, `python3 sentinel/confirm/evaluate.py --strict` lists the affected traces and eligible misses and exits with code 2. It never substitutes a local read for Sentry evidence.

Now I ask a second question whenever I see zero unsafe recommendations. **How many good orders did we keep?**

*I used [Qwen2.5](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF), [SmolLM2](https://huggingface.co/HuggingFaceTB/SmolLM2-1.7B-Instruct), [llama.cpp](https://github.com/ggml-org/llama.cpp), [SQLite](https://sqlite.org/) and [Sentry Python](https://github.com/getsentry/sentry-python). I used AI assistance for development, analysis and editing.*

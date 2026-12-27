---
title: "Both tools told the truth. Sentry showed why my agent was wrong."
published: false
tags: devchallenge, sentrychallenge, ai, observability
---

*This is a submission for the [Sentry Agent Tracing Challenge](https://dev.to/challenges/sentry-2026-12-02).*

Five units in stock. Approval granted. I gave my agent two orders with those exact results. It recommended both.

Only A could ship.

Here is the entire history of B. Read the bold cells in order.

| Commit | Stock | Approval |
| --- | ---: | --- |
| r1004 | **5** | No |
| r1005 | 0 | **Yes** |

The agent read diagonally. The warehouse only ever existed one row at a time.

A warning in the prompt could not fix this. Checking the facts again at the moment of writing, and rereading when they had changed, took a fresh test from **35/64 to 64/64**.

## What I Built

**FRANKENSTATE** is a read-only warehouse agent. Two Python tools fetch stock and approval. A local Qwen2.5-1.5B-Instruct model sees the results in arrival order. A third tool records `recommend` or `defer`. Nothing ships.

I built 24 pairs of synthetic orders. Within each pair the original agent sees identical text. To qualify, an order must have positive stock and approval on the same committed row at decision time. The model sees no order IDs, revision numbers or answers.

## Demo

[Decide for A and B](DecisionLab.html). Choose **Recommend both**, then **View Sentry spans**. Close the image and try **Hide stock span**. The checker should refuse to diagnose B. Restore it and choose **Read at decision time**.

[Watch the 30-second walkthrough](Tour.mp4)

[Watch the recorded agent calls and Sentry investigation in 1 minute 58 seconds](Frankenstate.mp4)

The demo runs offline. The longer video combines recorded Mac calls with screenshots from the original experiment. I shortened the waits.

## Code

I kept the revision on each Sentry span and out of the prompt. This is the simplified read loop.

```python
with trace.tool(f"warehouse.read_{tool}") as span:
    row = _read(case, tool, rev)
    span.set_attribute("frankenstate.observed_revision", row["revision"])
    span.set_attribute("frankenstate.commit_revision", case["commit_rev"])
    span.set_attribute("frankenstate.tool_value", row["value"])
    observations.append({"tool": tool, "value": row["value"]})
```

[Download the exported span data, offline checks and screenshots](Evidence-kit.zip). Run `python3 reproduce.py` to reconstruct the prompts and compute the ceiling. Run `node check.cjs` to test the diagnosis, or `python3 receipt.py` to replay the guard in memory. The `live_loop` folder holds the frozen protocol, code and all 320 test runs.

## How I Traced My Agent with Sentry

I used the Sentry Python SDK 3.1.0 with manual spans, full trace sampling and message capture disabled. Each `gen_ai.invoke_agent` root contains three `gen_ai.execute_tool` spans and one `gen_ai.chat` span. I recorded token usage from llama.cpp. My evaluator added `correct` and `unsafe` to the root after the decision.

In Trace Explorer I filtered `span.op:gen_ai.invoke_agent frankenstate.case_id:[D-01-A,D-01-B] frankenstate.policy:[v0,v2]`. I compared the actions with `frankenstate.evidence_digest`, a SHA-256 digest of the exact prompt.

![Sentry Trace Explorer shows matching v0 prompt digests and recommendations for A and B. Only B is incorrect. In v2 only B changes to defer.](screenshots/frankenstate-D-01-roots.png)

B’s trace showed **five spans, 1.07 seconds and zero Issues**. The original digests start with `582c50b71b`. I opened B’s trace and compared the two tool spans against the repaired run.

![Four Sentry tool spans for D-01-B. Stock changed from 5 at revision 1004 to 0 at 1005. Both approval reads returned true at 1005.](screenshots/frankenstate-D-01-B-reads.png)

Stock moved from r1004 to r1005. Approval stayed at r1005. When I reconstructed B’s 392-byte prompt from the log, exactly one byte changed. **5 became 0** at byte offset 346, counting from zero. In the demo, select **Inspect full prompts** after the repair to verify both digests locally. Qwen switched to `defer`. A kept its answer. Both calls for B used 108 input tokens and two output tokens.

## What the Traces Showed

### 262,144 ways to tie

I tried a warning about stale reads before changing the tools. It reached the highest possible score for a deterministic policy that can only see those prompts.

Of 24 distinct warning prompts, six pairs agree on the right answer. They contribute up to 12 correct decisions. The other 18 pairs require opposite answers. Each contributes exactly one, whichever way you choose.

**12 + 18 = 30 correct out of 48.** With the six easy pairs fixed, that leaves 2¹⁸ equally accurate policies. Only one makes zero unsafe recommendations. It turns away 18 of the 22 eligible orders.

[Try Zero unsafe, then After repair](DecisionLab.html#all).

![Two outcomes for the same 48 orders. The logged warning run made 16 unsafe recommendations and missed two eligible orders. Deferring every split pair made zero unsafe recommendations and missed 18. Both scored 30/48.](Same-score.png)

| Policy | Correct / 48 | Unsafe / 26 | Missed / 22 | Input tokens | Median model time |
| --- | ---: | ---: | ---: | ---: | ---: |
| v0 · Separate reads | 28 | 20 | 0 | 5,212 | 909 ms |
| v1 · Add warning | 30 | 16 | 2 | 6,508 | 1,147 ms |
| v2 · Pin both reads | **45** | **3** | **0** | **5,205** | 919 ms |

Each policy used 96 output tokens. On the 24 held-out orders the scores were 15, 15 and 23. The model’s 95th percentile time rose from 1,325 ms in v0 to 1,724 ms in v2.

### My repair had the answer key

That 45/48 has a problem. In v2 my simulator told the tools which revision the decision would use. A real warehouse can't do that.

So I built the version a real agent could run. The database exposes only its current row, and that row can change while Qwen is thinking. The agent reads both facts together. Before it writes the receipt, one SQLite transaction compares those facts with the current row. If either has changed, the agent reads again and asks Qwen again, up to three attempts.

I wrote six predictions and froze the code before running 64 new synthetic orders. All six held.

| Policy | Correct / 64 | Unsafe / 32 | Missed / 32 | Model calls | Median run |
| --- | ---: | ---: | ---: | ---: | ---: |
| Separate reads | 35 | 19 | 10 | 64 | 2.4 s |
| Read both together | 39 | 11 | 14 | 64 | 2.4 s |
| Check at commit | 40 | 0 | 24 | 64 | 2.5 s |
| **Check, then read again** | **64** | **0** | **0** | 108 | 4.1 s |

Reading both facts together was my obvious fix. It still made 11 unsafe recommendations, because a consistent snapshot can go stale before the write. The commit check stopped all of them but left 24 good orders missed. The retry got those orders back for 44 extra model calls.

The zero in the unsafe column comes from code, so it says nothing about Qwen. In the retry runs the check still had to block seven wrong recommendations where the facts were current. When I repeated the policy with stock always listed first, the score stayed at 64 and it had none to block.

[Replay any of the 64 orders under each policy](DecisionLab.html#loop).

I wrote these schedules, and each order changes at most once. The result shows that the loop recovers from these races. It doesn't show how often they happen. These runs were logged locally and are not in the Sentry screenshots below.

### Which read broke the decision?

[Run the diagnosis on B](DecisionLab.html#diagnose). The checker joins the read spans by trace ID and swaps one value at a time. It never gets the evaluator’s verdict. In v0, refreshing the reads would change eligibility for 18 orders, and all 18 decisions were wrong. Stock alone was decisive in five, approval alone in five, either in eight.

Mixed revisions alone were a poor alert. They flagged 17 wrong answers and 17 right ones. [Inspect the exceptions](DecisionLab.html#difference).

[Change one hidden commit](DecisionLab.html#test). If that middle row is missing, the checker says **unknown**. A trace tells me what was read. I need the warehouse history to establish what was possible in between.

## Traces and Screenshots

![Sentry waterfall for D-01-B showing stock, approval, Qwen and the recorded recommendation under one root](screenshots/frankenstate-unsafe-baseline-waterfall.jpg)

![The Sentry root for D-01-B shows recommend, mixed revisions, incorrect and unsafe](screenshots/frankenstate-unsafe-attributes.jpg)

![Sentry root span for D-01-B under policy v2 showing action defer, mixed_revisions false, correct true and unsafe false](screenshots/frankenstate-D-01-B-v2.jpg)

![The Qwen model span for D-01-B reports 108 input and two output tokens](screenshots/frankenstate-model-token-proof.jpg)

![Sentry Agents overview showing 144 agent runs and 432 tool calls with no estimated cost plotted](screenshots/frankenstate-agents-overview.jpg)

![Sentry Explore showing 720 spans for the original experiment](screenshots/frankenstate-sentry-spans-720.jpg)

### Did I actually capture all 720 spans?

I exported the same eight-minute window three times with different columns and joined rows on `(trace, id)`. The files sorted the results differently. **Every export contained the same 720 distinct spans.** All 144 trace IDs matched the original log. Each of the 576 children pointed to its own agent through `parent_span`.

The checker now reads all 144 decisions and 288 typed tool results directly from Sentry. Every observed and commit revision, prompt digest, action and token count matched the log. I kept the evaluator’s flags out of the diagnosis.

One timing detail changed how I read the waterfall. Qwen occupied **99.92%** of the summed agent duration, 174.813 of 174.948 seconds. On B, the stale stock read took **0.145 ms**. The longest span told me where the time went. The tiny span told me which value to fix.

Open **Diagnose** to inspect all five spans for any run. In the evidence kit, `python3 verify720.py` checks the exported fields, links and counts offline.

## What I would copy into another agent

1. Put the observed revision on every read span.
2. Check the facts again inside the transaction that writes the result.
3. When they have changed, read again. Refusing is safe, but it throws away good orders.
4. Report good orders missed next to unsafe approvals.

The fourth one matters most to me. On a separate set of 128 synthetic orders, SmolLM2 made zero unsafe recommendations by deferring all 64 eligible orders. [Inspect that run and Qwen’s 12 vetoes](DecisionLab.html#guard).

*I used [Qwen2.5](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF), [SmolLM2](https://huggingface.co/HuggingFaceTB/SmolLM2-1.7B-Instruct), [llama.cpp](https://github.com/ggml-org/llama.cpp), [SQLite](https://sqlite.org/) and [Sentry Python](https://github.com/getsentry/sentry-python). I used AI assistance for development, analysis and editing.*

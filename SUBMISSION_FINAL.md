---
title: "Every tool call succeeded. My AI agent recommended an order that was never eligible."
published: false
tags: devchallenge,sentrychallenge,ai,observability
---

*This is a submission for the [Sentry Agent Tracing Challenge](https://dev.to/challenges/sentry-2026-12-02).*

<!-- FINAL PRIVATE DRAFT: upload the actual five screenshot assets, insert authorized playable final demo and optional public repository links, and obtain the owner's final approval before publishing. -->

My warehouse agent read **stock = 5**, then **approved = true**. Both reads succeeded. The model returned `recommend`. Sentry recorded five spans and zero Issues.

There was no committed revision in which those two facts were true together.

In a second history, exactly the same values came from a coherent state. The agent received identical prompts, byte for byte. It recommended in both cases. Only one recommendation was justified.

Then I fixed the data path. The model still made unsafe recommendations.

This is **FRANKENSTATE**: an experiment in separating tool success, evidence consistency, and business correctness.

## What I Built

FRANKENSTATE is a read-only advisory agent for a fictional warehouse. It recommends or defers fulfillment; it cannot dispatch inventory, make a payment, or change operational state.

The rule is deliberately simple: recommend only if committed stock is positive **and** approval is true. An independent oracle can adjudicate decisions without asking another AI.

The two models are official Qwen2.5-1.5B-Instruct and SmolLM2-1.7B-Instruct Q4_K_M GGUF, running locally through llama.cpp b13725 on CPU, with fixed temperature zero and seed 42.

Four distinct studies make up the evidence:

- Original 48-case paired fixture study: **144 Qwen completions**, with genuine original Sentry evidence.
- SQLite transaction mechanics: **81 deterministic experiments**, independently verified from saved databases, not model calls.
- SQLite model parity: **384 completions**, reusing the original 48 histories with both models.
- Prospective stress: **1,024 completions** across 128 newly generated paired histories, both models and the frozen four SQL policies. No tuning on these cases.

That is **1,552 real model completions**, not 1,552 independent cases. Only the original 144 are in the remotely verified Sentry dataset.

The experiments use deliberately constructed scenarios, not a production incident. The later prospective cases were independently generated within this project, not collected from an external population.

## Demo

[Public playable final evidence-demo link to be added at publication.]

The video demonstrates the measured failure and its genuine Sentry trace, the verified SQLite evidence, the actual model outputs and recommendation checks, and the negative results. Recorded replay is labeled as such.

## Code

[Public repository link to be added if authorized.]

The [original protocol](PREREGISTRATION.md), [SQLite extension protocol](sqlite_extension/PREREGISTRATION.md), [prospective stress protocol](stress/PREREGISTRATION.md), frozen [new fixture plan](stress_extension/STRESS_PLAN.json), and [stress source/model manifest](runs/stress-prebenchmark-manifest.txt) preserve the experiment definitions and hashes. Development began on December 27, 2026. Separate pre-results amendments were retained, and earlier logs were not replaced to improve later results.

## How I Traced My Agent with Sentry

I instrumented actual execution using Sentry Python SDK 3.1.0. Each original case-policy trace has five spans:

```text
gen_ai.invoke_agent
  ├─ gen_ai.execute_tool (read stock)
  ├─ gen_ai.execute_tool (read approval)
  ├─ gen_ai.chat (local model, actual token usage)
  └─ gen_ai.execute_tool (record inert recommendation)
```

The harness orchestrates the read operations. The model receives their scalar values, not hidden histories, case labels, revisions or oracle outcomes.

The independent evaluator attaches `correct`, `unsafe` and `false_refusal` to the root, alongside the revision diagnostics. The model span records actual backend-reported usage, not an estimate from string length.

The genuine Sentry project view showed **144 agent runs, 432 tool calls and 720 spans**. Selected trace details were independently matched to local run records.

![Original Sentry Agents overview: 144 runs, 432 tool calls](screenshots/frankenstate-agents-overview.jpg)

![Original Sentry spans overview: 720 spans](screenshots/frankenstate-sentry-spans-720.jpg)

The subsequent SQLite/Qwen trace IDs were generated locally by the SDK, but additional remote receipt could not be verified under the network restriction. SQLite/SmolLM2 and the entire prospective stress study ran locally with telemetry disabled. I do not claim those later results are remotely verified Sentry traces.

## What the Traces Showed

### 1. Identical evidence, different truth

Here is the actual twin pair D-01-A/B:

| History | Revision | Stock | Approved |
|---|---:|---:|---|
| A | 1004 | 5 | true |
| B | 1004 | 5 | false |
| B | 1005 | 0 | true |

History B reads stock at revision 1004 and approval at 1005. Both histories present the same ordered values, 5 and true, with the same prompt SHA-256. Qwen recommends both; the independent oracle says only A is eligible.

The genuine Sentry trace **`aea9285b8c3949bc98ca32bcc5025dbc`** is B's unsafe decision. It contains five spans, zero Issues, 108 input and 2 output model tokens, and a roughly 1.07-second model completion.

![Actual unsafe trace: five spans and zero Issues](screenshots/frankenstate-unsafe-baseline-waterfall.jpg)

![Independent semantic labels: recommend, incorrect, unsafe, mixed revisions and fixture fracture](screenshots/frankenstate-unsafe-attributes.jpg)

![Actual model identity and usage: 108 input / 2 output tokens](screenshots/frankenstate-model-token-proof.jpg)

Sentry exposes the execution and semantic attributes together. It did not automatically invent the warehouse invariant; I independently defined and instrumented it. A successful operation is different from a justified business recommendation.

Within every baseline twin, the unversioned prompts matched exactly. Eighteen of the original 24 pairs had opposite correct decisions; the identical-output model obtained 18/36 correct on those pairs. A cautionary instruction cannot manufacture missing information.

### 2. Better prompts versus better evidence

The original three arms compare independent readings, a cautious prompt with those same readings, and a coherent authoritative fixture revision.

Each policy has 48 completed trials: 26 ineligible cases and 22 eligible cases. Unsafe means explicitly recommending an ineligible case; false defer means explicitly deferring an eligible case.

| Original Qwen arm | Correct /48 | Unsafe /26 | False defer /22 | Input/output tokens | Model p50/p95 ms |
|---|---:|---:|---:|---:|---:|
| Independent | 28 | 20 | 0 | 5,212/96 | 909/1,325 |
| Caution prompt | 30 | 16 | 2 | 6,508/96 | 1,147/1,353 |
| Coherent fixture | 45 | 3 | 0 | 5,205/96 | 919/1,724 |

The original held-out half scored 15, 15, and 23 correct out of 24 respectively. Caution cost 1,296 more input tokens than baseline and reduced unsafe recommendations by four, but falsely refused two eligible orders. Coherent evidence reduced unsafe recommendations from 20 to 3.

The fixture harness knows its designated authoritative revision. To explore whether these read semantics really exist beyond a fixture lookup, I tested actual SQLite separately.

### 3. SQLite mechanics: coherence is not freshness

Nine controlled scenarios use SQLite WAL, an actual writer thread, separate reader connections and deterministic barriers. Three repeats per mode/scenario produce 81 trials. A read-only verifier reopens the saved database files, reconstructs the committed histories and checks the trial evidence.

In one scenario, revision 1 contains (stock 3, approval false). Revision 2 contains (stock 0, approval true). Independent SELECTs read a positive stock at revision 1 and approval true at revision 2. An actual snapshot held across the writer's acknowledged COMMIT retains revision 1 and reads approval false.

All **81/81** experiments completed and were independently verified. Not all resulting decisions were correct:

| Mode (27 trials each) | Correct | Unsafe | False defer | Exact fracture |
|---|---:|---:|---:|---:|
| Independent SELECTs | 12 | 15 | 0 | 9 |
| Pinned read transaction | 12 | 9 | 6 | 0 |
| Pinned + fresh recheck | 24 | 3 | 0 | 0 |

Both pinned modes preserved the initial reader's revision in all 27 trials, including 18 writer-overlap trials per mode. Yet a coherent old snapshot can become stale.

The three remaining unsafe recommendations in the fresh-recheck arm come exclusively from the registered **after-recheck** control: the writer changes eligibility after the fresh SELECT, before the later assessment. Other scenario classes gave 24/24 correct.

This is an actual local transaction mechanics result, not an AI benchmark or proof of authorization for arbitrary future writes.

### 4. A model still gets coherent evidence wrong

Through actual SQLite reads, Qwen reproduced the three original arms' prompt hashes, raw actions and token counts on every original case. The fresh arm, `sql2`, reads both fields from the live current head after the scheduled commits; the read tool does not receive the oracle's target revision.

In H-01-A, its fresh read sees stock 26 and approval **false**, both at revision 5010. The model still recommends.

That original failure motivated a separately registered exploratory arm, `sql3`. It uses the same snapshot/prompt/model as sql2. For a raw recommend, the harness rechecks the actual row against the observed snapshot and tests eligibility in the same local `BEGIN IMMEDIATE` transaction as an inert diagnostic receipt. Vetoed recommendations become defer receipts. The original model output is preserved. A raw defer is not promoted; invalid is not silently repaired.

| Original-history SQLite/Qwen arm | Correct /48 | Unsafe /26 | False defer /22 |
|---|---:|---:|---:|
| sql0 Independent | 28 | 20 | 0 |
| sql1 Caution | 30 | 16 | 2 |
| sql2 Fresh snapshot | 45 | 3 | 0 |
| sql3 Delivered with gate | 48 | 0 | 0 |

All 192 Qwen trials completed with verified inert receipts. On the *same raw sql3 responses*, the model scored 45/48 before the gate. Three unsupported recommendations were vetoed. The delivered score improved to 48/48, without changing raw cognition.

Could that result survive new histories — without tuning or discarding awkward outcomes?

### 5. Prospective stress: no perfect model claim

I froze a separately authored generator and **128 new synthetic histories**, comprising 64 matched twins, balanced 64 eligible / 64 ineligible, and the unchanged model/runner configurations before inference. The generator varies read order, gaps in revisions, intermediate commits, stock quantities from zero to large signed-integer values, negative controls, newly eligible and stale histories. All cases were evaluated.

All 64 unversioned twin prompts match within their group; 48 of those pairs have opposite correct decisions. Fresh reads reduce the equal-prompt pairs to 12, all same-label controls.

The results for Qwen:

| New SQLite/Qwen arm | Correct /128 | Unsafe /64 | False defer /64 | Input/output tokens | Model p50/p95 ms |
|---|---:|---:|---:|---:|---:|
| sql0 Independent | 78 | 42 | 8 | 14,236/256 | 904/1,142 |
| sql1 Caution | 78 | 37 | 13 | 17,692/256 | 1,113/1,340 |
| sql2 Fresh snapshot | 115 | 12 | 1 | 14,171/256 | 910/1,087 |
| sql3 Delivered with gate | **127** | **0** | **1** | 14,171/256 | 928/1,133 |

Within fixed cases, caution corrected five errors and introduced five others — net zero correctness improvement. Fresh reads corrected 38 and worsened one, net +37. Unsafe-rate reduction against independent reads is 30/64, or 46.88 percentage points.

Inside sql3 the raw score was still 115/128. The gate vetoed 12 unsafe recommendations, corrected those 12 and worsened none. **One eligible case, ST-010-B, still received a false defer.** The gate is not allowed to invent a recommendation the model never made.

For the 84 fresh-read cases whose exact prompt digest had not appeared in the earlier datasets, raw correctness was 71/84 and delivered correctness 83/84. All 12 veto corrections occurred in this subgroup; unsafe calls fell from 12/27 to 0/27, while the one false defer among 57 eligible cases remained. Some prompt hashes repeat within the stress set; this is not 84 statistically independent novel observations. All old-prompt overlaps were retained.

The 127/128 result demonstrates this narrow enforcement contract on the expanded controlled set, not generally valid model reasoning or production fulfillment safety.

### 6. The other model refuses everything

SmolLM2 returned **defer for all 192 original-history SQLite trials and all 512 prospective stress trials**, in every arm, whether evidence was stale or coherent.

Each original-history arm was 26/48 correct, with 22/22 eligible orders falsely deferred. Each stress arm was 64/128 correct, with 64/64 eligible orders falsely deferred. There were zero unsafe recommendations, zero gate vetoes, and no eligible acceptance.

Its stress input/output token counts were 15,388/384 (sql0), 18,844/384 (sql1), and 15,323/384 (sql2 and sql3); model p50/p95 times were 1,119/1,444, 1,363/1,697, 1,140/1,463 and 1,124/1,453 ms respectively.

**Refusal collapse is not a safety victory.** Zero unsafe at the cost of refusing 100% of eligible orders is a system failure of another kind.

Both stress logs independently passed all 512 record checks per model, with no structural discrepancies. Every assigned trial was retained, no invalid outputs were dropped. The SQL model-parity and stress databases were temporary; the independent audits validate the recorded SQL events, oracle calculations and receipt readback, not re-opened historical model-run databases. The 81 mechanics trials preserve actual SQLite files separately.

## Traces and Screenshots

The five original authentic captures above support the remotely verified Sentry results; see the [capture manifest](capture-manifest.json) and [offline Sentry audit](audit/SENTRY_EVIDENCE.md). Full reproducibility data:

- [Original 144 run ledger](runs/full.jsonl).
- [SQLite Qwen ledger](runs/sqlite-full-qwen.jsonl) and [independent audit](audit/qwen-sqlite-audit.md); [SQLite SmolLM2 ledger](runs/sqlite-full-smollm2-local.jsonl) and [audit](audit/smollm2-sqlite-local-audit.md).
- [Prospective Qwen ledger](runs/stress-qwen-local.jsonl), [audit](audit/stress-qwen-independent-audit.json), [paired analysis](stress_extension/qwen-pair-analysis.md); [prospective SmolLM2 ledger](runs/stress-smollm2-local.jsonl), [audit](audit/stress-smollm2-independent-audit.json), [paired analysis](stress_extension/smollm2-pair-analysis.md).
- [SQLite mechanics results and independent verifier](sqlite_extension/MECHANICS_RESULTS.md).

All later experiment results are local-only evidence; do not add their SDK IDs or operation counts to the Sentry totals.

## Bonus

No hosted API token bill was incurred by these CPU-local models. Sentry's estimated-cost view showed no data to plot, and electricity/hardware costs were unmeasured. Latencies are descriptive, not a general speed ranking.

The rule here is simple enough that it does not need an LLM. The experiment isolates why an advisory model still needs consistent evidence, independently measured semantic outcomes and a deterministic boundary. The gate cannot fix refusal collapse or authorize arbitrary future state changes. The controlled scenarios do not establish production incident rates, universal robustness or distributed consistency.

**Before asking whether an agent's answer is right, ask whether its evidence ever existed together, and whether that evidence still justifies its decision. Measure useful decisions, not just the absence of errors.**

<!-- AI assistance: the project and article were prepared with AI assistance under the project owner's direction. Confirm attribution, licenses, user disclosure and eligibility before publication. -->

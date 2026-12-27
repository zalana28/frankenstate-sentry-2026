# Two-family SQLite replay — independently audited

**384/384 local inference rows verified; 0 structural discrepancies.** 288 primary parity rows and 96 separately labeled exploratory sql3 rows. All four policies reuse the 48 original frozen synthetic histories; these are repeated evaluations, not 384 independent histories.

| Family & arm | Correct /48 | Unsafe /26 ineligible | False defer /22 eligible |
|---|---:|---:|---:|
| Qwen sql0 post | 28 | 20 | 0 |
| Qwen sql1 post | 30 | 16 | 2 |
| Qwen sql2 post | 45 | 3 | 0 |
| Qwen sql3 raw | 45 | 3 | 0 |
| Qwen sql3 post | 48 | 0 | 0 |
| SmolLM2 sql0 post | 26 | 0 | 22 |
| SmolLM2 sql1 post | 26 | 0 | 22 |
| SmolLM2 sql2 post | 26 | 0 | 22 |
| SmolLM2 sql3 raw | 26 | 0 | 22 |
| SmolLM2 sql3 post | 26 | 0 | 22 |

All 192 matched case/policy inputs across model families had identical reconstructed prompt hashes. Both independently audited files were complete; no invalid responses or benchmark trial errors.

Qwen: the SQL backend produced the same 144 original model decisions and token counts. Fresh coherent reads reduced unsafe recommendations to 3 from 20; the exploratory deterministic gate vetoed those three actual raw recommendations against the observed ineligible SQLite witness. Raw accuracy remained 45/48 in sql3. This is evidence-constrained enforcement at the deliberately bounded receipt transaction, not an improvement in model reasoning.

SmolLM2: all 192 raw answers were defer. It rejected every eligible case, despite fresh coherent data. There were no raw recommendations on which the proof gate could act. Zero unsafe recommendations here is blanket-refusal behavior, not useful accuracy or proof of safety on arbitrary tasks. The observed behavior is consistent with the retained earlier positive readiness prompt's wrong defer (the readiness prompts are excluded from metrics).

## Telemetry and measurement boundary

- Qwen 192 locally logged trace IDs with `sdk_flush_unconfirmed`; remote receipt is a different verification step, not established by these audits.
- SmolLM2 192 local-only rows with `disabled_no_dsn`. No Sentry ingestion is claimed for them.
- Latency comparisons across families are descriptive, not speed claims. They differ in model/tokenizer and telemetry overhead; trial latency includes harness wall time.
- Neither temporary model-parity SQL database nor a remote Sentry trace was reopened by this audit. It independently checked JSONL SQL event/read-back evidence versus frozen fixtures. The separate 81-mechanics-trial directory preserves actual SQLite files.

Per-case outcomes, prompt comparisons, hashes, timing distributions, counterexample IDs and proof details are available in the two individual audit JSON/Markdown files.

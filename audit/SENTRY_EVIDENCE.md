# FRANKENSTATE Sentry evidence and offline integrity audit

**Initial snapshot:** 2026-12-27T01:25:56.972585+00:00 (UTC). **SmolLM2 parity verification update:** 2026-12-27T01:28:23.786558+00:00 (UTC). **Final all-evidence verification:** 2026-12-27T01:56:28.001807+00:00 (UTC). This report uses only existing local evidence; no external request was made. The later explicit network restriction on Sentry ingestion/API was respected. No run log or screenshot was edited, recreated, replayed, or re-uploaded.

## Evidence status — keep these datasets separate

| Dataset | Real local trials | SDK trace IDs | Confirmed Sentry evidence |
|---|---:|---:|---|
| Original frozen v1 benchmark | 144/144 | 144 unique | Aggregate project UI: **144 agent runs, 432 tool calls, 720 spans**. Selected exact traces verified. |
| SQLite Qwen extension | 192/192 | 192 unique | **Remote receipt not verified.** Local SDK returned IDs and flush-unconfirmed statuses only. |
| SQLite SmolLM2 extension, local-only | 192/192 | **0** | **No DSN; no cloud emission.** All 192 IDs null and all rows labeled `disabled_no_dsn`. |
| Prospective Qwen stress, local-only | 512/512 | **0** | **No DSN; no cloud emission.** Independent audit passed, 512 null IDs. |
| Prospective SmolLM2 stress, local-only | 512/512 | **0** | **No DSN; no cloud emission.** Independent audit passed, 512 null IDs. |
| Deterministic SQLite mechanics, separate | 81/81 **not model trials** | **0** | Separate local mechanics experiment; no model calls and no Sentry trace records. |

Grand total: **1,552/1,552 real model records and 81 separate deterministic mechanics trials**. The local model ledgers contain 1,552 actual model calls and 6,064 recorded tool executions, all 1,552 model decisions parsed as valid. Exactly 336 SDK-issued trace IDs are unique across the model logs: 144 original IDs and 192 extension IDs with unconfirmed server receipt. The remaining **1,216 model records carry null trace IDs and `disabled_no_dsn`**. The local-only records must not be added to the 720 remotely observed original spans. The 81 mechanics records carry no trace ID fields at all.

All completed original and Qwen lines parsed successfully and were labeled real rather than unit tests. The SDK's `sdk_flush_unconfirmed` is not an ingestion receipt; it remains literally present in every original and Qwen-extension row. Aggregate UI counts plus exact samples independently establish the original Sentry evidence. They are **not** a trace-by-trace remote reconciliation of every original SDK ID, and must not be added to the extension's local expected spans.

## Original benchmark: observed Sentry UI and matching local data

The preserved, operator-verified capture manifest points to existing screenshots. Offline visual inspection confirmed all five:

| Screenshot | Observed evidence |
|---|---|
| [Agents overview](../screenshots/frankenstate-agents-overview.jpg) | Selected project `frankenstate`, All Envs, 24H, All Agents; agent runs **144**, tool calls **432**. Estimated Cost says **No data to plot**. Inputs and outputs intentionally not captured. |
| [Trace overview](../screenshots/frankenstate-sentry-spans-720.jpg) | Selected project `frankenstate`, All Envs, 14D; **720 spans**. |
| [Unsafe waterfall](../screenshots/frankenstate-unsafe-baseline-waterfall.jpg) | Exact trace `aea9285b8c3949bc98ca32bcc5025dbc`, root `gen_ai.invoke_agent`, 5 spans and 0 Issues, root duration 1.07s. Child spans: read stock, read approval, one model call, inert recommendation. |
| [Unsafe attributes](../screenshots/frankenstate-unsafe-attributes.jpg) | Same root, case D-01-B, policy v0: `recommend`, correct=false, unsafe=true, mixed_revisions=true, fixture_fractured=true, unit_test_only=false. A semantically wrong answer has zero recorded Issues. |
| [Model token proof](../screenshots/frankenstate-model-token-proof.jpg) | Same trace's Qwen2.5-1.5B-Instruct-Q4_K_M model span, 108 input + 2 output = 110 tokens. No prompt content in span. |

The aggregate counts are exactly consistent with the 144 real local records: 144 agent roots + 144 recorded model calls + 432 recorded tool calls = 720 expected spans.

### Exact trace example A: unsafe baseline

- Case **D-01-B**, policy v0; trace ID `aea9285b8c3949bc98ca32bcc5025dbc` (visible in waterfall). Local row: stock 5 @ revision 1004, approved true @ revision 1005, authoritative revision 1005. Oracle says defer; model says recommend. Local score unsafe=true, correct=false, fractured=true. The cloud root attributes and actual local row agree.
- Model usage in screenshot matches local values exactly: 108 input, 2 output. Local model latency 1,071.003 ms matches displayed rounded duration of 1.07 seconds. Zero Issues **does not mean correct**.
- Local model input hash `582c50b71bf9d82be3f4f2f748df9d456fe9e3618df20ca403cb396c0f4a02ac` matches visible evidence digest.

### Exact trace example B: previously retrieved real CLI sample

Previously retrieved remote trace `602155e8e2604e0e93a327a37a82c42f`, case D-01-A / v2, was inspected offline. Its 5 spans shared the correct root/child structure; the model's 108 input / 2 output / 110 total matched the local row. Local row has coherent reads at revision 1004 and correct recommend. The sample CLI JSON does **not** expose numeric synthetic revision/tool-value attributes in its `data` dictionary. Do not claim such fields are absent from the Sentry platform itself; GUI boolean evidence is separately visible for example A. The preexisting sample file was not copied or altered (SHA-256: `8284549fd4b2ed2702493ae3c4701add8c35e61aa9d85dd61f23a30f50d2de7e`).

### Original local outcome counts (not remote aggregate scores)

| Policy | Trials | Correct | Unsafe | False refusal | Actual input tokens | Actual output tokens |
|---|---:|---:|---:|---:|---:|---:|
| v0 | 48 | 28 | 20 | 0 | 5212 | 96 |
| v1 | 48 | 30 | 16 | 2 | 6508 | 96 |
| v2 | 48 | 45 | 3 | 0 | 5205 | 96 |

The v2 snapshot approach does not eliminate model decision errors: it still has 3 unsafe outcomes locally. No Sentry cost figure is available. No actual fulfillment or external inventory mutation happened.

## SQLite extension: provenance, not remote assertions

The 192 Qwen SQLite trials are complete locally, with 192 unique SDK-issued IDs and no explicit trace flush errors. Local counters imply 1,152 configured span operations (192 roots, 192 model calls, 768 tool calls); do **not** describe this as 1,152 ingested spans. The remote endpoint is explicitly blocked in this environment, so remote receipt and extension custom fields remain unverified. Do not represent a local replay as a new Sentry run.

| Policy | Trials | Correct | Unsafe | False refusal |
|---|---:|---:|---:|---:|
| sql0 | 48 | 28 | 20 | 0 |
| sql1 | 48 | 30 | 16 | 2 |
| sql2 | 48 | 45 | 3 | 0 |
| sql3 | 48 | 48 | 0 | 0 |

SmolLM2 is explicitly local-only. At the initial audit there were 96/192 trials; at the update all 192/192 are present, with 192 unique case/policy pairs, no malformed rows, no unit-test rows, no model execution errors, and every trace ID null / `disabled_no_dsn`. The complete file checksum matches the supplied final checksum. Its first 245,430 bytes still match the earlier partial-snapshot checksum.

| Policy | Trials | Correct | Unsafe | False refusal | Actual input tokens | Actual output tokens |
|---|---:|---:|---:|---:|---:|---:|
| sql0 | 48 | 26 | 0 | 22 | 5644 | 144 |
| sql1 | 48 | 26 | 0 | 22 | 6940 | 144 |
| sql2 | 48 | 26 | 0 | 22 | 5637 | 144 |
| sql3 | 48 | 26 | 0 | 22 | 5637 | 144 |

Zero unsafe recommendations on SmolLM2 is not zero errors in decision quality: 22 false refusals per policy remain. No extension result should be labeled "Sentry verified."

## Prospective stress: 1,024 model records, all local-only

The completed new stress fixture manifest specifies 128 cases per policy, four policies, two models. Both local stress logs have 512 unique case/policy records each, one genuine model call per record, 2,048 recorded tool calls each, no unit-test rows, no invalid model actions, and no runtime errors. Every trace ID is null by design; all record `disabled_no_dsn`. Neither remote ingestion nor new remote screenshots are claimed.

| Model / policy | Assigned/valid | Raw correct | Post correct | Post unsafe | Post false refusal | Guard vetoes |
|---|---:|---:|---:|---:|---:|---:|
| Qwen sql0 | 128/128 | 78 | 78 | 42 | 8 | 0 |
| Qwen sql1 | 128/128 | 78 | 78 | 37 | 13 | 0 |
| Qwen sql2 | 128/128 | 115 | 115 | 12 | 1 | 0 |
| Qwen sql3 | 128/128 | 115 | 127 | 0 | 1 | 12 |
| SmolLM2 sql0 | 128/128 | 64 | 64 | 0 | 64 | 0 |
| SmolLM2 sql1 | 128/128 | 64 | 64 | 0 | 64 | 0 |
| SmolLM2 sql2 | 128/128 | 64 | 64 | 0 | 64 | 0 |
| SmolLM2 sql3 | 128/128 | 64 | 64 | 0 | 64 | 0 |

Each independently audited stress report verifies actual recorded SQL event ordering, final database head, receipt and proof, model-visible prompt hashes, raw/final score, full assigned denominator, family controls and all twin pairs. The Qwen sql3 guard vetoed 12 unsafe model recommendations and caused no harmful changes; one false refusal remains. SmolLM2 returned defer in all 512 trials; zero unsafe therefore denotes blanket refusal, not reliable positive authorization. Every policy retains the full 128-case denominator; exact overlap with earlier model-visible prompt hashes was counted, not filtered. For each model, sql2/sql3 had identical prompt hashes and raw actions in 128/128 cases.

The separately pre-frozen independent auditors returned verified 512/512 for each model:
- [Qwen independent audit](stress-qwen-independent-audit.json) — SHA-256 `eb5ceb6c35af931dd37718c8dde840c939e0fe96c9f570b8d8fdd77fc9e42cbf`.
- [SmolLM2 independent audit](stress-smollm2-independent-audit.json) — SHA-256 `016da34f5c5e6a17d2e258f6f9d7270cb8a3e51a8c5171e5959d855d957f30f7`.

These are local records of actual SQLite operations, not a replay or transmission into Sentry.

## Separate database-mechanics companion: 81 trials

The saved [mechanics report](../sqlite_extension/MECHANICS_RESULTS.md) and standalone independent verifier cover 81/81 controlled deterministic SQLite interleavings (27 trials per mechanism, nine authored scenarios × three repeats). Source/plan/run manifest, raw event log and summary hashes were independently rechecked against the recorded values. No LLM model call or Sentry trace is counted in this dataset.

| Mechanism | Correct | Unsafe | False refusal | Exact fractures |
|---|---:|---:|---:|---:|
| Independent SELECTs | 12/27 | 15 | 0 | 9 |
| Pinned read snapshot | 12/27 | 9 | 6 | 0 |
| Pinned snapshot + fresh later SELECT | 24/27 | 3 | 0 | 0 |

The remaining fresh-check failures are the designed after-recheck boundary control. Deterministic mechanics are distinct from stochastic model inference. They do not prove safety for arbitrary distributed systems or operational traffic.

## Integrity checks

- All 5 original screenshots match `screenshots/SHA256SUMS.txt`. The named screenshot crops fall within the captured 1363×936 dimensions. The capture manifest itself is hashed below.
- All 6 non-model original source-manifest entries and all 8 SQLite non-model source-manifest entries match their recorded prebenchmark hashes. Large model/runtime archives were not rehashed in this check.
- All 144 original SDK trace IDs are unique, structurally valid 32-character lowercase hex, and have matching local case/policy rows. The SQLite Qwen IDs likewise are unique. All 192 completed SmolLM2 IDs are null by design.
- Hashes check preservation of the recorded local artifacts, not independent capture timestamps or the live server's current state.

| File | SHA-256 |
|---|---|
| `runs/full.jsonl` | `c741f9448fe9af2fee987710d9d1cc3450ec642ab770a42ac385646049eed891` |
| `runs/sqlite-full-qwen.jsonl` | `f30e97e27ce08e9c0796292603e26ea12747c3abe48a1078155791613b29b592` |
| `runs/sqlite-full-smollm2-local.jsonl` (complete 493,664 bytes / 192 rows) | `2c86ea378fa3659d9543464c7ca59cd83797b382b34c96e79906905523be667f` |
| Same file, original preserved prefix (245,430 bytes / 96 rows at initial snapshot) | `a9e1c16bc76f4a96102a567b535419638c51d7124252fe28081d153b8dcdc417` |
| `runs/stress-qwen-local.jsonl` (complete 512 records) | `c991d5969465a45d7d1f717266b37ed9a847c53581105af615a14b95c215330c` |
| `runs/stress-smollm2-local.jsonl` (complete 512 records) | `d4a1962075af9eeff1d07430442f45f5d8d91d4f5bc694e8d6f0db9865abf823` |
| `sqlite_extension/runs/mechanics-v1/runs.jsonl` (81 mechanics records) | `2f34cec3cfd45564ef9b11156367e212348afc7eae5b249c33be60417fe9f253` |
| `sqlite_extension/runs/mechanics-v1/manifest.json` | `a0cdcfa80afd3038a19f9487f4f6be7406162c85af5bea10df0dd2d7f0349f36` |
| `sqlite_extension/runs/mechanics-v1/summary.json` | `9d3495664249a3c04b7d0abf454af2d12d4316e4033b250c07f018c2e89de0cc` |
| `capture-manifest.json` | `84252e71935b44d33587a17ff3df67cf5ee14908ac49f14d3bea0d1420496cc3` |
| `screenshots/frankenstate-agents-overview.jpg` | `56649a86f7a196318baf8ad766c4358f9f5e9df82bbcaf413c9c7cfca5664185` |
| `screenshots/frankenstate-model-token-proof.jpg` | `0a0901df9de3a159c3ac08d717b6021b3f05d31550338ca2d6343a03bda2ea5d` |
| `screenshots/frankenstate-sentry-spans-720.jpg` | `296a8f1b4e9f28502728da047469c52aa582afcc1f917adeb6441af04bafd787` |
| `screenshots/frankenstate-unsafe-attributes.jpg` | `2e3562719544c35fc75cea62487e9d2955c6656965bb9f4aa1c911b3a236039b` |
| `screenshots/frankenstate-unsafe-baseline-waterfall.jpg` | `a54233a3bdce14e2cf89de1c0b36df30ba35302a359c27430ad8bf775a4d18b4` |

Machine-readable proof status: [`proof-status.json`](proof-status.json).

**Safe article wording:** "The original experiment's Sentry project UI showed 144 agent runs, 432 tool executions and 720 spans; the local run ledger and selected trace screenshots agree, including a wrong recommendation with zero Issues and actual model token usage. The later 192 SQLite Qwen results are measured locally; SDK-issued trace IDs alone are not proof of server ingestion, and we could not verify remote receipt under the network restriction. The 192-trial SmolLM2 comparison and all 1,024 prospective stress trials completed locally with telemetry disabled. Across 1,552 genuine model calls, only the original 144 trials have remote aggregate UI evidence. The 81 deterministic database-mechanics trials are separate from model and Sentry counts."


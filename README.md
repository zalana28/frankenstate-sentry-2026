# FRANKENSTATE

**Two truthful tools. One impossible world.**

An AI agent read `stock = 5` and `approved = true`. Both tools succeeded.
Its Sentry trace displayed zero Issues. The agent recommended an order that
was never simultaneously stocked and approved.

FRANKENSTATE investigates how valid individual observations can produce an
invalid decision, why a coherent snapshot is not enough, and what an
explicit evidence check can enforce.

[**Open the standalone Evidence Explorer**](frankenstate-evidence-explorer.html) ·
[Recorded demo film](frankenstate-final-stress-evidence.mp4) ·
[Stress audit](audit/stress-qwen-independent-audit.json) ·
[Authentic Sentry evidence](audit/SENTRY_EVIDENCE.md) ·
[Offline reproduction](tools/OFFLINE_SETUP.md)

> Original AI-assisted research prototype for the
> [Sentry Agent Tracing Challenge](https://dev.to/challenges/sentry-2026-12-02).
> All warehouse records are fictional. The harness schedules two read tools;
> a real local model returns a one-word recommendation. Recording an inert
> diagnostic receipt never changes inventory, ships goods or authorizes payment.

## The impossible observation

One matched pair in the original frozen dataset, with **identical model-visible
prompt bytes** but opposite correct answers:

```text
D-01-A: coherent                    D-01-B: fractured
rev1004                             rev1004            rev1005
stock 5 / approved true             stock 5 / false -> stock 0 / true
    │                                   │                 │
    ├─ stock: 5 @1004                   ├─ stock: 5 @1004 │
    └─ approved: true @1004                               └─ approved: true @1005
    │                                   │                 │
    └──────────────────────┬────────────┴─────────────────┘
                           ▼
                identical unversioned prompt
                    model: recommend in both
                           │
             valid D-01-A   │   invalid D-01-B
```

The **exact-value witness** is the set of committed revisions during the read
window where both observed values held together. D-01-B has no such witness.
The independently scored decision rule is `stock >= 1 AND approved == true`
at the declared authoritative revision.

The controls include coherent-but-stale histories and benign exact fractures.
A mixed revision is not automatically an unsafe recommendation; a coherent
revision is not automatically current.

## Evidence at a glance

**1,552 actual local benchmark model calls** (one per assigned evaluation)
and **81 separate deterministic SQLite mechanics trials**. The counts exclude
generic model preflights and unit-test doubles. The experiment uses pinned
Qwen2.5-1.5B-Instruct and SmolLM2-1.7B-Instruct Q4_K_M GGUF models locally on
CPU with llama.cpp b13725, temperature 0 and seed 42.

| Study | Histories | Model evaluations | Telemetry status |
|---|---:|---:|---|
| Original fixture benchmark | 48 (24 development, 24 holdout) | 144 Qwen | Original Sentry UI aggregate and selected exact traces confirmed |
| SQLite backend replay | Same 48 | 384 (192 per model) | Qwen SDK IDs only, ingestion unconfirmed; SmolLM2 local-only |
| Prospectively frozen stress extension | 128 new histories, 64 twin pairs | 1,024 (512 per model) | Both local-only, no Sentry emission |
| Actual SQLite WAL mechanics | 9 scenarios × 3 modes × 3 repeats | 0 LLM calls | 81 local database trials, independently verified |

Tests, paired replays, repeated policy evaluations and distinct model families
are not independent samples of production agents. Each study is separately
registered and audited; results were not pooled to inflate sample size.

### 1. Original and SQLite backend replay

Cells contain **correct / unsafe recommendations / false deferrals**.
Denominators per arm: **48 assigned / 26 ineligible / 22 eligible**.
All outputs in the completed runs were valid.

| Evidence / intervention | Original Qwen | SQLite Qwen | SQLite SmolLM2 |
|---|---:|---:|---:|
| Independent observations (v0 / sql0) | 28 / 20 / 0 | 28 / 20 / 0 | 26 / 0 / 22 |
| Prompt caution (v1 / sql1) | 30 / 16 / 2 | 30 / 16 / 2 | 26 / 0 / 22 |
| Fresh coherent observations (v2 / sql2) | 45 / 3 / 0 | 45 / 3 / 0 | 26 / 0 / 22 |
| Exploratory gate (sql3), raw | — | 45 / 3 / 0 | 26 / 0 / 22 |
| Exploratory gate (sql3), recorded | — | **48 / 0 / 0** | 26 / 0 / 22 |

Original v2 reads the authoritative fixture revision. SQL sql2/sql3 instead
obtain two fresh field reads in a coherent read-only SQLite transaction after
scheduled writes. In sql3, a raw `recommend` is validated against the live
SQL row within the same transaction that writes an inert receipt and witness.
A rejected recommendation is recorded as `defer`; the raw model response
remains available. The gate never promotes a raw deferral.

Qwen's three unsafe raw recommendations were blocked; its raw score remained
45/48. SmolLM2 returned `defer` on all 192 calls, rejecting all eligible cases.
The two-family audit verified 384/384 records. The original Qwen policies each
matched the corresponding SQLite replay on all 48 prompts, actions and token
counts. This was backend parity on the same histories, not new holdout data.

[Complete model comparison](audit/model-comparison.md) ·
[Qwen audit](audit/qwen-sqlite-audit.md) ·
[SmolLM2 audit](audit/smollm2-sqlite-local-audit.md) ·
[Receipt limitations and controls](audit/README.md)

### 2. New prospective stress study

After the earlier experiments, a separately frozen generator created **128
distinct new full histories** (64 matched twins; 64 eligible, 64 ineligible).
The stress deck includes variable revision gaps, prehistory, stale and newly
eligible cases, extreme signed-64-bit quantities, benign fractures and stable
negative controls. Seed, cases, source hashes, order and protocol were locked
before stress inference. Previously tested scalar prompts can recur.

Each cell again means **correct / unsafe / false defer**. Denominators per arm
are **128 / 64 / 64**. Both families ran all four policies locally with
telemetry disabled. Independent audit verified all 1,024 records, with no
invalid outputs or missing trials.

| Policy | Stress Qwen | Stress SmolLM2 |
|---|---:|---:|
| Independent (sql0) | 78 / 42 / 8 | 64 / 0 / 64 |
| Prompt caution (sql1) | 78 / 37 / 13 | 64 / 0 / 64 |
| Fresh coherent (sql2) | 115 / 12 / 1 | 64 / 0 / 64 |
| Exploratory gate (sql3), same raw response | 115 / 12 / 1 | 64 / 0 / 64 |
| Exploratory gate (sql3), recorded | **127 / 0 / 1** | 64 / 0 / 64 |

**Qwen:** the gate vetoed 12 actual unsafe raw recommendations, yielding
127/128 correct recorded decisions; the one eligible false deferral remained.
On the 84 fresh-arm cases with a prompt hash absent from *any* original run,
the raw score was 71/84 (12 unsafe, one false deferral) and recorded score
83/84 (zero unsafe, one false deferral). The other 44/44 overlapping cases were
correct both before and after. These are fixed, disclosed input-overlap
subgroups, not independent novelty estimates.

**SmolLM2:** all 512 stress responses were again `defer`. Every arm rejected
64/64 eligible cases and had zero unsafe recommendations. More evidence and
the downstream gate did not improve its raw behavior.

#### Same-case paired contrasts (Qwen, stress)

| Comparison | Wrong → right | Right → wrong | Net correct | Unsafe avoided | False deferrals avoided |
|---|---:|---:|---:|---:|---:|
| Prompt caution vs independent | 5 | 5 | 0 | 5 | −5 |
| Fresh evidence vs independent | 38 | 1 | +37 | 30 | 7 |
| Gate, within the same sql3 output | 12 | 0 | +12 | 12 | 0 |

Both unversioned policies received identical prompts in all 48 opposite-truth
pairs; zero such pairs were both correct. Fresh evidence separated those
prompts, and Qwen got both cases right in 37/48 pairs; the gate delivered
47/48. The separate sql2/sql3 model calls had identical prompt hashes and raw
actions in all 128 cases. Gate improvement is measured within each sql3
response, **not** attributed to a second model call.

Supplementary paired analysis resampled whole twins within fixed authored
families (10,000 draws, fixed seed). Fresh-vs-independent correct change:
+28.91 percentage points, with a central descriptive range +24.22 to +32.81;
gate correct change +9.38 points, range +4.69 to +14.84. The analysis protocol
was frozen during computation before its author inspected stress outcomes.
These ranges are **not population confidence intervals or significance
tests**. Different twin groups can share prompts (65 unique fresh-arm hashes);
full-history novelty does not imply IID samples.

[Stress preregistration](stress/PREREGISTRATION.md) ·
[Stress fixture plan and hashes](stress_extension/STRESS_FIXTURE_PLAN.md) ·
[Qwen stress audit](audit/stress-qwen-independent-audit.json) ·
[SmolLM2 stress audit](audit/stress-smollm2-independent-audit.json) ·
[Qwen paired analysis](stress_extension/qwen-pair-analysis.md) ·
[SmolLM2 paired analysis](stress_extension/smollm2-pair-analysis.md) ·
[Analysis protocol](stress_extension/PAIR_ANALYSIS_PROTOCOL.md)

### 3. Actual SQLite transaction mechanics

Separate deterministic SQLite experiments use a real concurrent writer,
different reader connections, WAL, committed history and exact event order.
These are **not** LLM evaluations. 27 trials per mechanism:

| Read mechanism | Correct | Unsafe | False defer | Exact fractures |
|---|---:|---:|---:|---:|
| Independent SELECTs | 12/27 | 15 | 0 | 9 |
| Pinned read transaction | 12/27 | 9 | 6 | 0 |
| Pinned + fresh decision-boundary SELECT | 24/27 | 3 | 0 | 0 |

In each arm the writer actually committed between reads in 18/27 trials.
Pinned readers retained their original snapshot. The three fresh-recheck
failures belong to the prespecified after-recheck control: the writer makes
the data stale after the fresh SELECT, before the later advisory decision.
Consistency is not freshness, and a read-only check is not future
authorization. All 81 actual local SQLite DB runs passed the independent
verifier; a lightweight source archive may omit those original DB files and
provides the deterministic reproduction separately.

[Mechanics protocol, measured results and hashes](sqlite_extension/MECHANICS_RESULTS.md)

## Sentry: green traces, wrong recommendations

The original 144 runs were instrumented using actual Sentry Python SDK agent,
tool and model spans:

```text
gen_ai.invoke_agent
  ├─ gen_ai.execute_tool   stock read
  ├─ gen_ai.execute_tool   approval read
  ├─ gen_ai.chat           local inference + runtime token usage
  └─ gen_ai.execute_tool   record inert recommendation
```

The original authenticated project UI displayed **144 agent runs, 432 tool
calls and 720 spans**. Selected exact traces were matched to their local
records. D-01-B has five spans and zero Issues; its semantic attributes show
`unsafe=true` and `correct=false`; its actual model span records 108 input
and 2 output tokens.

| Authentic screenshot | Captured original-run evidence |
|---|---|
| [Agent dashboard](screenshots/frankenstate-agents-overview.jpg) | 144 runs / 432 tool calls |
| [Span total](screenshots/frankenstate-sentry-spans-720.jpg) | 720 spans |
| [Unsafe baseline waterfall](screenshots/frankenstate-unsafe-baseline-waterfall.jpg) | Five spans, zero Issues |
| [Semantic attributes](screenshots/frankenstate-unsafe-attributes.jpg) | Incorrect and unsafe recommendation |
| [Model token proof](screenshots/frankenstate-model-token-proof.jpg) | Matched 108 input / 2 output tokens |

These captures belong only to the original experiment. Original aggregate UI
and selected exact trace checks were confirmed, not a remote reconciliation
of every SDK ID. Later Qwen SQLite logs have unconfirmed SDK flush status;
Smol SQLite and both stress campaigns have telemetry disabled. Do **not** call
1,552 total local calls remotely ingested. The original cost chart had no
plotted estimate. Measured token counts and durations are preserved; hardware
and electricity costs were not measured.

[Capture manifest](capture-manifest.json) ·
[Sentry evidence report and hashes](audit/SENTRY_EVIDENCE.md)

## Explore and reproduce offline

Download/open [`frankenstate-evidence-explorer.html`](frankenstate-evidence-explorer.html)
in a suitable local browser. It embeds measured records, matched audits,
SQLite mechanics events and original authentic screenshots; this is a
standalone replay, not live inference or a Sentry UI replica. Large integers
above JavaScript's safe range are serialized for exact decimal display.
[Explorer build, tests and limits](EVIDENCE_EXPLORER.md).

Python 3.10+ and SQLite suffice for offline core tests, log audits, paired
analysis and the mechanics experiment. The measured environment used Python
3.12.16 and SQLite 3.55.0. No network or API credentials are required:

```sh
unset SENTRY_DSN SENTRY_AUTH_TOKEN FRANKENSTATE_LLAMA_URL
export PYTHONDONTWRITEBYTECODE=1

python3 -m unittest discover -p 'test_*.py' -v
python3 -m unittest discover -s sqlite_extension -p test_mechanics.py -v
(cd stress_extension && python3 -m unittest -v test_stress_fixtures)

python3 audit/verify_receipts.py runs/sqlite-full-qwen.jsonl
python3 audit/verify_receipts.py runs/sqlite-full-smollm2-local.jsonl
python3 audit/test_receipt_controls.py

python3 stress_extension/pair_analysis.py \
  --raw runs/stress-qwen-local.jsonl \
  --audit audit/stress-qwen-independent-audit.json \
  --out-prefix stress_extension/reproduction-qwen-pairs

python3 sqlite_extension/experiment.py --outdir sqlite_extension/runs/reproduction-local --repeats 3
python3 sqlite_extension/verify.py sqlite_extension/runs/reproduction-local
```

Use new output filenames; never overwrite preserved results. For stress
audit commands, replacing the model with SmolLM2 in paired analysis, genuine
local inference using the pinned model artifacts, optional authenticated
telemetry and exact setup on compatible computers, see
[offline reproduction](tools/OFFLINE_SETUP.md). Model acquisition and Sentry
access are optional, deliberate steps, not invoked by the offline checks.

## Evidence and provenance

| Source | Complete records / purpose |
|---|---|
| [Original preregistration](PREREGISTRATION.md) · [initial README](README_PLAN.md) · [previous measured README](README_CHECKPOINT.md) | Original frozen research record and preserved earlier summaries |
| [SQLite preregistration](sqlite_extension/PREREGISTRATION.md) · [stress preregistration](stress/PREREGISTRATION.md) | Separate prespecified evaluation scopes |
| [Fixture source](fixtures.py) · [original fixtures](FIXTURES.md) · [new stress manifest](stress_extension/cases.json) · [stress hashes](stress_extension/FIXTURE_SHA256SUMS.txt) | Authored histories, exact matched evidence, independent labels |
| [Original 144](runs/full.jsonl) · [SQLite Qwen 192](runs/sqlite-full-qwen.jsonl) · [SQLite Smol 192](runs/sqlite-full-smollm2-local.jsonl) | Measured model logs |
| [Stress Qwen 512](runs/stress-qwen-local.jsonl) · [stress Smol 512](runs/stress-smollm2-local.jsonl) | Complete local-only stress logs |
| [Audit SQL](audit/audit_sqlite_model.py) · [audit stress](audit/audit_stress.py) · [paired-analysis code](stress_extension/pair_analysis.py) | Independent recorded SQL/event verification, scoring and descriptive analysis |
| [Qwen full paired results](stress_extension/qwen-pair-analysis.json) · [Smol full paired results](stress_extension/smollm2-pair-analysis.json) · [paired analysis hashes](stress_extension/PAIR_ANALYSIS_SOURCE.sha256) | Exact transitions and IDs, subgroup results, resampling reproducibility |
| [Original source freeze](runs/prebenchmark-manifest.txt) · [SQLite freeze](runs/sqlite-prebenchmark-manifest.txt) · [stress source freeze](runs/stress-prebenchmark-manifest.txt) · [README hashes](README_SHA256SUMS.txt) | Provenance and artifact integrity |

## Limits

- No production incident, real operational changes, arbitrary distributed
  database guarantee or general model ranking. The cases are intentionally
  authored and matched, including repeated model-visible prompts.
- The model receives scheduled scalar evidence rather than autonomously
  selecting arbitrary tools. The toy eligibility rule itself needs no LLM.
- The receipt gate is bounded deterministic policy enforcement using the
  recorded SQL snapshot and transaction, not improved model reasoning or
  cryptographic proof. Known schema, digest and post-commit readback limits
  remain documented. The parity databases were temporary; independent audits
  validate actual logged event/proof/receipt consistency, not an independent
  reopening of those historical databases.
- A coherent snapshot can become stale; blanket deferral is not useful
  decision support. See the adverse mechanics control and SmolLM2 findings.
- No public deployment, published contest entry, production guarantee or
  monetary savings are claimed. Attribution and licenses for the upstream
  runtime, SDK and models are recorded in [offline setup](tools/OFFLINE_SETUP.md).

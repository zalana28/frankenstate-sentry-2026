# Semantic Trace Lens

A reusable offline diagnostic utility for FRANKENSTATE-style experiments. It
classifies the *actual model-visible observations*, not merely green or red
tool statuses, and separates model errors from mismatched observations and
receipt/guard evidence. It does not call a model or connect to Sentry.

## Use

From the project directory:

```sh
python audit/semantic_trace_lens.py runs/full.jsonl runs/sqlite-full-qwen.jsonl runs/sqlite-full-smollm2-local.jsonl
```

To save deterministic new files or focus on a failure family:

```sh
python audit/semantic_trace_lens.py runs/sqlite-full-qwen.jsonl \
  --category model_semantic_error_on_valid_snapshot \
  --records audit/model-semantic-only.jsonl \
  --summary audit/model-semantic-summary.json
```

For a different authored experiment, provide its exact matching frozen fixture
manifest with `--fixtures cases.json`. The manifest is a JSON array (or
`{"cases":[...]}`), using fixture `id`, `states`, `commit_rev`, `split` and
`twin_id`. Each state has integer `rev`, nonnegative integer `stock` and
boolean `approved`. JSONL records follow the frozen runner schemas. The CLI
limits files to 32 MiB each, 10,000 total run rows and 10,000 fixture histories
of at most 10,000 states each. It rejects unknown fixtures, duplicates and
unit-test-only records; output flags never overwrite existing files.

## Classes and tags

- **impossible_combined_reads:** no simultaneous exact-value witness exists
  among revisions in the observed read interval. This does not automatically
  imply a wrong recommendation.
- **mixed_but_coherent_relevant:** fields came from different revisions but a
  joint exact-value witness exists and eligibility agrees with the independent
  decision-time state.
- **coherent_but_stale_at_decision:** the observations have a witness but their
  eligibility is no longer valid at the decision-time revision.
- **coherent_current_snapshot:** both reads agree with the decision-time row.
- **coherent_older_equivalent:** an older coherent view retains the same
  eligibility.
- **model_semantic_error_on_valid_snapshot:** the raw model decision is wrong
  although the actual evidence corresponds to the decision-time state.
- **conservative_false_defer:** the model explicitly deferred an eligible
  case; this is an outcome label, not evidence of its private reasoning.
- **invalid:** missing/malformed action or recorded execution error; not an
  explicit defer.
- **guard_veto:** a raw SQL3 recommendation became a recorded defer.
- **receipt_proof_mismatch:** the recorded SQLite receipt, proof metadata or
  terminal event is inconsistent with the independent fixture oracle,
  observation and action. No mismatch does not establish authenticity.

Other tags identify unverified observations, reported metadata disagreements,
raw vs delivered unsafe recommendations, changes after fresh recheck and
impossible evidence that nevertheless has equivalent decision eligibility.
Tags overlap. The independent score uses the authoritative fixture revision
and actual raw text/action, not the runner's stored score or fixture-fracture
flag.

## Recorded evaluation

`semantic-summary.json` / `semantic-diagnostics.jsonl` are the initial 336
completed original plus Qwen SQL records. The separate
`semantic-summary-all.json` / `semantic-diagnostics-all.jsonl` extend that
analysis to all 528 completed original/Qwen/Smol records. Their trace lookup
identifiers are present only when the source run actually recorded one;
all 192 local-only Smol records retain null IDs.

Every Qwen baseline arm has 18 impossible observations, 16 mixed-but-relevant
observations, two stale coherent observations and twelve coherent current
snapshots. After the SQLite recheck all 48 observations become current;
three remaining raw Qwen errors on current evidence are safely vetoed by
the later receipt guard. SmolLM2 instead defers every case: 22 false defers
per 48-case arm, including 22 errors on fully coherent current snapshots in
sql2/sql3. A blanket hold is not successful agent reasoning.

## Sentry lookup and limits

Paste the actual recorded trace ID into the authorized project's Traces view.
Match `frankenstate.case_id` and `frankenstate.policy`, then inspect both the
model and read-tool spans. Where indexed, SQLite instrumentation also provides
string filters `frankenstate.mixed_revisions_text:true`,
`frankenstate.model_unsafe_text:true`, and
`frankenstate.guard_veto_text:true`. Check actual read/witness revision,
proof, and raw-vs-delivered action rather than inferring success from a green
span. A recorded ID/SDK status is not evidence of remote ingestion.

The lens trusts the supplied fixture histories as the independent experiment
oracle. It checks recorded metadata consistency, not cryptographic authenticity,
external system state, historical SQLite files, real-world authorization or
future safety. The SQLite parity databases were temporary. No trace or
receipt is fabricated, and no result grants a real fulfillment permission.

`python audit/test_semantic_trace_lens.py` runs only eleven authored diagnostic
unit controls, including benign mixed evidence, exact-fracture-equivalent
truth, fresh recheck, and a synthetic post-recheck head change. They do not
count as model trials or Sentry receipts.

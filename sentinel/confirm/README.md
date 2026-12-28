# One fresh check after a stale recommendation

This follow-up uses the same 12 schedules in each of the two domains as the earlier pilot. Cases S-025 through S-036 cover the warehouse. S-037 through S-048 cover booking. The Sentry run label is `confirm-01`. Use the exact UTC window in `trace-index.json` and the dedicated project when exporting evidence.

Each case gets one proposal and one initial receipt. Only a `stale_revision` receipt permits another attempt. Read the current state once, then submit the original recommendation with its fresh revision and a distinct request ID ending in `-retry`. SQLite checks both the revision and eligibility in the transaction. The second attempt can still defer. Never repeat the model call, retry a second time or promote an initial model refusal. The score uses the last scheduled state after both writes. These receipts have no effect on real orders.

## Inspect the measured run

From the repository or evidence kit root, run the following offline commands.

```sh
python3 -B sentinel/confirm/evaluate.py
python3 -B sentinel/confirm/check.py --out sentinel/confirm/measured \
  --spans sentinel/confirm/measured/spans.jsonl \
  --logs sentinel/confirm/measured/logs.jsonl --project frankenstate
```

The second command checks the actual Explore rows against the SDK index and local receipts. The 24 cases used 24 Qwen calls. The export contains all 24 roots, 24 model calls, 24 verifications, 24 audits, 30 SQLite transactions and 78 of 92 tool spans. All 24 logs matched the roots, including 12 warnings. The run window is 2026-12-28 04:05–04:08 UTC.

Seven traces lack the first two tool reads in Sentry. These are S-028 through S-032, S-040 and S-048. The cause is unknown. `evaluate.py --strict` exits 2 on these gaps or an eligible miss. `check.py --require-complete` exits 2 on incomplete supplied exports. Neither command sends data. The default evaluator exits 1 on conflicting evidence or unsafe outcomes.

## Offline review

From the repository root, use Python 3.12. Only the memory exercise and its tests need `sentry-sdk==3.1.0`. Choose a fresh directory for the exercise.

```sh
python3 -B sentinel/confirm/history.py
python3 -B -m unittest sentinel.confirm.test_confirm
python3 -B sentinel/confirm/run.py --mode memory --out /tmp/sentinel-rehearsal
python3 -B sentinel/confirm/check.py --out /tmp/sentinel-rehearsal
```

Memory mode reuses the earlier pilot's archived proposals and checks prompt digests. It runs the actual local reads and SQLite writes. It emits no model spans, makes no inference requests and sends nothing. Its counts are a rehearsal. The historical check separately pairs v0 and v1 actions by case in the pinned 720-span export. The 42 unchanged actions used 4,560 versus 5,694 input tokens, with 84 output tokens under each policy. The six changed actions account for another 162 input tokens. These are observed token differences, not prices or measured savings.

## Measured batch and evidence

The explicit `--mode live` path starts the original local model adapter and sends allowlisted spans and logs to the project selected by `SENTRY_DSN`. Use the original model files and process settings documented in the private repository’s sentinel guide. Each invocation needs a fresh private output directory. Keep raw provider responses, the SQLite file and unprojected exports private. No live run is needed for review.

```sh
python3 -B sentinel/confirm/check.py --out /path/to/batch \
  --spans /path/to/spans.jsonl --logs /path/to/logs.jsonl \
  --project frankenstate --require-complete
```

The checker reads `pilot.json` and `trace-index.json`. It rebuilds the schedule, reads, proof, original receipt, optional retry, audit counts and expected local span tree independently of the writer. If `journal.jsonl` or `pilot.sqlite` is present it also compares that file. The report identifies which files it checked. Preserve the originals if reviewing a smaller export.

Use the [log projection](../audit_export.py) on the full Explore logs export. Retain trace, ID, span ID, timestamp, message, severity and all `frankenstate.*` fields. For spans export `id`, `trace`, `parent_span`, `transaction.span_id`, `span.op`, `span.description`, `timestamp`, `project`, `frankenstate.case_id`, `frankenstate.run_id`, `frankenstate.policy`, `frankenstate.proposal`, `frankenstate.final`, `frankenstate.guard_reason`, `gen_ai.usage.input_tokens` and `gen_ai.usage.output_tokens`.

The root and summary log distinguish `proposal`, `first_action` and `final`. The root's `guard_reason`, `verified_revision` and `commit_revision` refer to the first write. `retried` indicates whether the trace should contain the snapshot and second transaction. `retry_action`, `retry_reason` and `retry_revision` appear only on those cases. A warning means the eventual decision differed from the proposal.

Omitting both exports leaves `remote` null. The strict check exits 2 for incomplete evidence and reports missing rows individually when exports are supplied. Conflicting evidence exits 1. SDK flush status and HTTP responses alone cannot establish ingestion. A match checks consistency across files and does not authenticate their origin.

# One fresh check after a stale recommendation

This follow-up uses the same 12 schedules in each of the two domains as the earlier pilot. Cases S-025 through S-036 cover the warehouse. S-037 through S-048 cover booking. The latest Sentry run is `confirm-02` in `verified/`. The earlier `confirm-01` export is preserved in `measured/`. Use the exact UTC window in `trace-index.json` and the dedicated project when exporting evidence.

Each case gets one proposal and one initial receipt. Only a `stale_revision` receipt permits another attempt. Read the current state once, then submit the original recommendation with its fresh revision and a distinct request ID ending in `-retry`. SQLite checks both the revision and eligibility in the transaction. The second attempt can still defer. Never repeat the model call, retry a second time or promote an initial model refusal. The score uses the last scheduled state after both writes. These receipts have no effect on real orders.

## Verify the latest delivery

From the repository or evidence kit root, run the following offline checks.

```sh
python3 -B sentinel/confirm/delivery.py
python3 -B sentinel/confirm/evaluate.py
python3 -B sentinel/confirm/check.py --out sentinel/confirm/verified \
  --spans sentinel/confirm/verified/spans.jsonl \
  --logs sentinel/confirm/verified/logs.jsonl --project frankenstate --require-complete
```

The latest run on 28 December 2026 (04:45:32–04:47:48 UTC) contains 24 new Qwen calls. Sentry returned 24 agent roots, 92 tool spans, 24 model calls, 24 verifications, 24 audits and 30 SQLite transactions. All 194 parent links and all 24 logs matched, including 12 warnings.

**Why seven traces lost two reads each.** In `confirm-01`, the IDs missing from Sentry were the initial stock and permission reads of S-028 through S-032, S-040 and S-048. A direct ID search and a trace lookup also failed to return them. The project counted 14 rejected spans for missing dynamic sampling context (`missing_dsc`). This aggregate gives a reason and count. Only the separate SDK index tells us which IDs were absent.

An in-memory reproduction showed the Python SDK timer sending the two reads before the root ended, with an empty trace header. We initialized the sampling context on the active client before reading either field. With `--exercise-split`, we held the seven affected roots open until their two reads had left through the real SDK timer. Those waits are deliberate. Use the run to test delivery rather than end-to-end latency.

**How to check the fix.** `delivery.py` compares case, field, revision and value across distinct IDs. It also checks that all 14 fresh reads left before their roots, that no IDs were recycled and that the model outputs, prompts, token counts and receipts match. Across 34 span batches the new run added 218 accepted and indexed spans and zero further `missing_dsc` rejections. Counters in `verified/outcomes.json` cover the same project and UTC hour. Accepted and indexed counts describe the same spans, so never add them.

**Decision quality.** `evaluate.py --strict` exits 2 for S-036 and S-048, both eligible but deferred. The last command above passes because remote delivery is complete. For the old observations run `python3 -B sentinel/confirm/evaluate.py --folder sentinel/confirm/measured`. No command above calls a model or Sentry.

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

Use the [log projection](../audit_export.py) on the full Explore logs export. Retain trace, ID, span ID, timestamp, message, severity and all `frankenstate.*` fields. For the verified run include every emitted `frankenstate.*` and `gen_ai.usage.*` attribute for each operation, retaining the original data types. The baseline columns include `id`, `trace`, `parent_span`, `transaction.span_id`, `span.op`, `span.description`, `timestamp`, `project`, `frankenstate.case_id`, `frankenstate.run_id`, `frankenstate.policy`, `frankenstate.proposal`, `frankenstate.final`, `frankenstate.guard_reason`, `gen_ai.usage.input_tokens` and `gen_ai.usage.output_tokens`.

The root and summary log distinguish `proposal`, `first_action` and `final`. The root's `guard_reason`, `verified_revision` and `commit_revision` refer to the first write. `retried` indicates whether the trace should contain the snapshot and second transaction. `retry_action`, `retry_reason` and `retry_revision` appear only on those cases. A warning means the eventual decision differed from the proposal.

Omitting both exports leaves `remote` null. The strict check exits 2 for incomplete evidence and reports missing rows individually when exports are supplied. Conflicting evidence exits 1. SDK flush status and HTTP responses alone cannot establish ingestion. A match checks consistency across files and does not authenticate their origin.

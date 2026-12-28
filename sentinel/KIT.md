# FRANKENSTATE · Sentinel reproducibility kit

Use Python 3.12 in the extracted directory. The checks below do not contact Sentry, start a model, or need a login. All orders and bookings are fictional.

```sh
python3 -B sentinel/research.py --check
python3 -B sentinel/audit_export.py
python3 -B sentinel/verify_pilot.py
python3 -B sentinel/monitor.py
python3 -B -m unittest sentinel.test_guard sentinel.test_research sentinel.test_pilot
```

**Check the first pilot for missing spans.** Run `python3 -B sentinel/audit_export.py --require-complete`. It must exit 2 and flag S-014, S-020, S-021 and S-022. Each lacks two initial tool spans. A gap is never filled from the SDK index in that command. The trace ID on each line identifies a specific regression case. The other checks verify the recorded counts, including those gaps.

## Prospective holdout

Run `python3 sentinel/holdout/judge.py` to score the 144 SQLite histories (48 matched triplets) against the committed draw. Run `python3 sentinel/holdout/verify.py` for Explore spans, log fields, model usage, receipt joins and parent links. Run `python3 sentinel/holdout/test_evidence.py` for three deliberate failures on temporary copies.

The policy at 2c618ec and protocol at 1c72acf preceded the sealed draw a4a96f5. Inspect `sentinel/holdout/PROTOCOL.md`, `manifest.json` and `lock.json`. Local records, SDK metadata and the two independent Explore downloads are in `sentinel/holdout/data`. The SDK output alone never counts as a remote receipt. The check requires the committed files and no external service. The optional inference harness requires the original private checkout, model and executable. Running these tests does not start it.

The score changed from 35 to 41 correct out of 48. The rule on B's refreshed observations matched all 48 B proposals and outcomes. A and B have distinct Sentry IDs. D has no trace or model call.

## Known-case confirmation

Run `python3 -B sentinel/confirm/timing.py`. It checks the two changed prompts and all 22 unchanged decisions across the paired confirmation runs. The current test moved two field refreshes ahead of inference. Sentry returned all 218 spans, including 30 transactions, and all 24 logs. On the same known synthetic schedules the final score rose from 22/24 to 24/24, with no unsafe final recommendations. Run `python3 -B sentinel/confirm/evaluate.py --strict` for the current check. It must exit 0.

Run `python3 -B sentinel/confirm/control.py` to check the separate order control. It reconstructs four reversed prompts. The four extra local answers are outside the 24 scored decisions.

Run `python3 -B sentinel/confirm/delivery.py` to inspect the earlier delivery fix from 204/218 to 218/218. The historical command `python3 -B sentinel/confirm/evaluate.py --folder sentinel/confirm/verified --strict` must still exit 2 for two missed eligible cases in that run. See `sentinel/confirm/README.md` for the complete commands.

## Archive and first pilot

* `submission/evidence` holds the 720 original Sentry spans and labels. The historical replay classifies all 48 v0 orders, including deferrals, by revealing one current field at a time from another recorded policy. The 36 fields exclude revision and transaction checks. 47 refreshes would cover every stale field. 96 would read both on every order. See `sentinel/RESEARCH.md`.
* `sentinel/schedules.json` fixes 12 schedules. Each row contains the name, first field, initial pair, optional change between reads, optional change before verification, then any changes before the write. Each pair contains available units and permission. S-001 to S-012 are warehouse cases. S-013 to S-024 use the same rule for seats and membership. These are paired scenarios, not independent samples from production.
* `sentinel/data/pilot.json` records the 24 local model responses and inert SQLite receipts. `trace-index.json` contains the SDK's local index. The SDK HTTP status codes do not prove that Sentry indexed a span.
* `sentinel/data/sentry-pilot.jsonl` is the Sentry Explore export of 198 unique spans. `logs.jsonl` contains only decision attributes, severity, timestamp, message and identifiers from the 24 Sentry logs. All 24 agent roots, model calls, verification spans, database transactions, audit spans and 78 of 86 tool spans matched the manifest. The eight missing initial reads are local only. Sentry reported eight rejections for missing sampling context during this pilot window. The counter is aggregated. The Sentry-only diagnosis uses these exports without labels, proposals from local files or the SDK manifest.
* `verify_pilot.py` rebuilds the prompts, verifies token counts, labels from the schedules, guarded transactions, the graph and logs. It replays a single retry on six stale proofs in a **separate** SQLite database. This follow-up keeps 6 of 8 eligible cases instead of 4. It costs six fresh full reads and six new receipt writes. It cannot rescue a model deferral. A second change still blocks the retry. It adds no new Sentry calls or model results. This is a retrospective improvement on deliberately selected cases.
* `pilot.sha256` pins five input files for reproducibility. It is not an external timestamp or authenticity certificate.

## Using Sentry Explore on a new batch

Isolate one batch by project and absolute time window. Use `frankenstate.policy:adaptive`. Select `id`, `trace`, `parent_span`, `span.op`, `span.description`, `timestamp`, `frankenstate.case_id`, `frankenstate.proposal`, `frankenstate.final`, `frankenstate.guard_reason`, `frankenstate.risk`, `gen_ai.usage.input_tokens`, and `gen_ai.usage.output_tokens`. Export JSONL with a row limit above the batch size. The export must include `transaction.span_id`. Export Logs as JSONL with all columns in the same time window for the same pilot. Keep those files private.

```sh
python3 -B sentinel/audit_export.py --spans path/to/spans.jsonl --logs path/to/logs.jsonl --require-complete
```

Group `span.op:db.transaction frankenstate.guard_reason:stale_revision` by trace to investigate late changes. Look up the related root and verify the two revisions in its log. A warning records a changed proposal. The pre-refresh signal is a different measurement. It flags a recommendation when the initial proof is unknown or contradicts it.

The model harness and its weights are unnecessary for replay. The included subset of the original harness supplies the prompt formatter, parser and optional local llama.cpp client. The original training data, model files, account settings and live credentials are not included.

**Test the limit of a single retry** with `python3 -B sentinel/confirm/retry_race.py --check`. Both groups reuse one recorded S-033 proposal. Moving the last update past the retry snapshot reduces eligible cases kept from 4/4 to 0/4. See the plan, all 32 local rows and the caveats in `sentinel/confirm/`. No new Sentry events or model calls are required.

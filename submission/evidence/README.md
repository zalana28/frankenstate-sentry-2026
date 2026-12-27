# FRANKENSTATE · Verify the experiment

These are synthetic orders. All recommendations and receipts are inert. The scripts use standard libraries and run offline without an account, a model, a database server or a Sentry DSN. Use Python 3.10+ and Node.js 18+ from this extracted directory.

## Start with the 720 Sentry spans

Run `python3 verify720.py`. This verifies the archived Sentry data against the original experiment projection, the four read screenshots and the root table. Run `python3 test720.py` to challenge the verifier with changed parents, missing spans, wrong token counts and other corruptions.

The same UTC window from 01:06 to 01:14 on 27 December 2026 was exported three times from Sentry Explore with the query `frankenstate.policy:[v0,v1,v2]`. The three column selections contain the same spans, not three independent experiments. The first includes cases, decisions, prompt digests and model usage. The second adds typed tool fields and evaluator flags. The third adds direct parent IDs, transaction flags, duration and total tokens. Join by full trace ID and span ID. Check equality of all shared fields regardless of sort order.

`sentry-720.jsonl` is a deterministic merge, with one row per span, sorted keys and no invented IDs. `sentry-audit.json` contains hashes of the three source exports and merged data. The untouched downloads remain private. Given those originals, `python3 verify720.py A.jsonl B.jsonl C.jsonl` recomputes the join and compares all three input hashes. A receipt of the exported values does not independently authenticate Sentry or the developer.

Only trace IDs were stored in the original run log. The 720 full span IDs and direct parent links come from Sentry. The timing share is sum(chat duration) / sum(agent duration) for the 144 calls, not a sum of nested time. Export timestamps have one-second precision. The history is synthetic and external to the trace. Neither parent IDs nor the clock reveal an unseen intermediate commit.

## Three more checks

1. Run `python3 reproduce.py`. Reconstruct each exact prompt in read order, match all 144 digests and verify the two identical v0 inputs. In D-01-B only byte 346 (zero based) changes in v2. Group the v1 prompts by their full bytes, count conflicting labels and enumerate 262,144 assignments. This measures a finite sample with one deterministic binary output per input. The ceiling is descriptive and uses hindsight.
2. Run `node check.cjs` and `node witness.cjs`. Check the screenshot hashes, the four D-01-B read transcriptions, 144 retrospective diagnoses and 12 small history controls. To inspect the raw output use `node diagnose.cjs trace-inputs.json`. The diagnostic projection has no answer key. The tool values from the matched v2 run provide the current reference. A missing reference, missing span or incompatible revision stops the comparison. The separate history check needs all intervening commits. A span alone cannot establish what happened between reads.
3. Run `python3 receipt.py`. Recheck 128 Qwen receipts, 128 SmolLM2 receipts and the separate 48-order SQLite sample in fresh in-memory transactions. Test stale snapshots, changed stock, revoked approval, exact integers, rollback and missing evidence. The guard never upgrades a defer. These runs recreate the check from saved fields. The original temporary databases and live write timing are not reproduced.

## Live loop

Run `python3 summary.py test.jsonl test` inside `live_loop` to recompute the 64-order table from 320 logged runs. Run `python3 -m unittest` there to test the loop with a scripted stand-in for the model. `PROTOCOL.md` holds the predictions and limits, and `FROZEN.sha256` lists the files frozen before the test run. The hashes do not prove when the freeze happened. These runs were logged locally and are not part of the 720 Sentry spans.

## Scope and provenance

- `decisions.csv` contains the original 48 orders under three policies. `check_rows.py` checks totals directly. `audit_inputs.py` compares additional root columns if supplied. `Mac-check.csv` records the separate repeat on different hardware with a different runtime build. Do not add it to the Sentry totals.
- `trace-inputs.json` contains 144 actions and 288 typed reads from the export. It has no correctness labels or committed values. `span-trees.json` supplies the full ID, direct parent and duration in milliseconds for all 720 spans. The chat tuple also includes input and output tokens. The D-01-B screenshot checks remain separate.
- `spans/reads.json` links each read to the original crop, trace ID, span ID and image hash. Visual transcription was checked against the log. Two OCR passes read the four full trace IDs, span IDs, tool names, both revisions, approval values, and root prefixes and actions. The two single-digit stock values were read visually. The root table shows truncated IDs and prompt digests.
- `history.json` holds the independent fixture rows, scheduled revisions, log times, tokens, prompt digests and original record hashes. Commits are scoped to one order. Different orders can have the same revision number. `fixture_fractured` describes the scheduled reads even in v2. Recompute from actual tool revisions to test the repair. The display uses nearest-rank p95. Digests check consistency, not authorship.
- `receipts.json` contains the archived sql3 projections with exact decimal quantities, proof markers and readback results. `stress-decisions.csv` covers Qwen on the separate 128 histories. The 75 recommendation operations had a 0.201 ms median for proof, commit and readback together. There was no isolated measurement of guard overhead.
- `order-check.csv` contains 132 successful local observations across stock 0–32 plus one failed request that was retried. `order-new.csv` contains 96 observations across 24 new positive quantities. Tool presentation order is reversed in each pair. These are model-specific tests and separate from the 144 original calls.
- `control-plan.json` lists logic tests selected before running these controls, after the benchmark had been seen. They are synthetic controls and add no model calls.
- `SHA256SUMS` lists the bundled files. On macOS use `shasum -a 256 -c SHA256SUMS`. Hashes provide corruption checks. `agent.py` and `tracing.py` are included because the live loop imports them. The rest of the private harness, raw logs of the original experiment, account details, models and credentials are excluded.

## Optional independent Sentry export

The original files are private. To test the browser importer, choose `sentry-720.jsonl` from this folder. The importer checks the five operations and their recorded fields. Use `verify720.py` for the full direct-parent and integrity checks. No data is sent to Sentry.

Use an uncompressed JSON Lines file with one flat object per span. The 144 original traces have five operations each. The local checker accepts partial extracts and reports missing coverage. Use `node inspect.cjs path/to/export.jsonl` or the optional file selector on the Diagnose tab. The browser processes files up to 15 MB in memory. The archived example never changes.

- Include `trace` (32 lowercase hex digits), `id` (16), `span.op`, `timestamp` with a UTC offset or Z, `frankenstate.case_id` and `frankenstate.policy` on every row. Span time must be within one minute of the logged trial start. Timestamps are a consistency check.
- For `gen_ai.invoke_agent`, include `frankenstate.action` and the full `frankenstate.evidence_digest`. For `gen_ai.chat`, include `span.description` or `gen_ai.request.model` and both `gen_ai.usage.input_tokens` and `gen_ai.usage.output_tokens`.
- For `gen_ai.execute_tool`, include `gen_ai.tool.name` or `span.description`. The record tool needs `frankenstate.action`. The two reads need `frankenstate.observed_revision`, `frankenstate.commit_revision` and `frankenstate.tool_value` for a diagnosis. Stock is numeric and approval is Boolean. The exported typed `tags[field,type]` columns are accepted. When both value types occur use separate number and Boolean columns. Leave the inapplicable one empty.
- The CLI returns exit status 0 for all 144 complete matches with both typed reads, 2 for incomplete coverage, 1 for an invalid or conflicting file. Missing v2 comparisons are withheld. The parser rejects repeated roles and conflicting values. `node test-import.cjs` runs synthetic, in-memory parser tests only. It never generates a benchmark export.


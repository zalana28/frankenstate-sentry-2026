# Bring your own trace

Open **Try.html** in a browser. The inspector works offline, without a Sentry account, SDK, API key or model. The page opens a synthetic sample. **Show sample** restores it at any time.

1. The first trace shows a recommendation deferred when revision 7 changed to 8. Compare the guard's span IDs with the evidence.
2. Select the second trace. An ordinary chat span reports 104 input and 7 output tokens. A decision check needs additional fields.
3. The last trace has a parent outside the export and unknown token usage. Export a wider window before investigating a missing call.

**Load 24 decisions** opens a projection of the measured Sentry export. Compare S-035 (recovered after a retry) and S-048 (refreshed before inference). When a root has `frankenstate.preflight:true` the inspector also checks the matching tool span and revision. The included run checks the two expected tool names directly beneath each Sentinel root. It can flag absent evidence without knowing the cause. Each finding points to span IDs. This export is built in and never reads a local file automatically.

Choose **Open JSONL** to replace the sample with a Sentry Explore span export or the toolkit's local `replay.jsonl`. The toolkit replay contains two traces and eight spans. Both recommendations were deferred after the revision changed. The two later local rechecks are outside these spans. **Clear** removes the report and the file selection.

## Choose columns

Use individual spans from one project, one UTF-8 JSON object per line. Keep parent spans in the query. Files may contain up to 5,000 spans and 4 MiB. Include at least one `gen_ai.*` operation, FRANKENSTATE operation or supported decision attribute. Use `sample.jsonl` as a reference or save the embedded copy from the export guide.

| Column | Meaning |
| --- | --- |
| `trace`, `id`, `span.op` | Required. Trace ID of 32 hex digits, span ID of 16 hex digits unique within its trace, nonempty operation. |
| `parent_span` | Optional 16-digit hex parent ID or null. The inspector resolves links within the trace in either row order. |
| `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`, `gen_ai.usage.total_tokens` | Optional nonnegative integers. Total or both components are needed for a usable count. |
| `frankenstate.observed_revision`, `frankenstate.verified_revision`, `frankenstate.commit_revision` | Increasing nonnegative integers for one object. Pair a read or verification with its commit on the same span. |
| `frankenstate.proposal`, `frankenstate.final` | Optional actions. Use `recommend`, `defer` or `review`. |
| `frankenstate.first_action`, `frankenstate.retry_reason`, `frankenstate.expected` | Optional first action, retry reason and post-decision label on the same agent span. These distinguish recovery from an eligible miss. |
| `frankenstate.guard_reason` | Optional. Use `stale_revision`, `missing_proof`, `ineligible`, `verified`, `proposal_defer` or `proposal_review`. |
| `frankenstate.receipt_ok`, `frankenstate.unsafe` | Optional booleans supplied by the audit or evaluator. |

Use flat keys or typed fields such as `tags[frankenstate.observed_revision,number]` and `tags[frankenstate.unsafe,boolean]`. Omit unknown values or use null. Counts and revisions must be JSON numbers up to 9,007,199,254,740,991. Exporting arrays, log records or aggregate tables instead of individual span rows will fail validation.

## Interpreting findings

A lower read or verification revision than the commit revision indicates a stale observation. The inspector also recognizes an explicit `stale_revision` reason. A block requires an initial `recommend` and a final `defer` or `review` on the same span. Counts are per trace, so one decision on both a root and a transaction contributes once. A trace can match both categories. A stale observation does not establish an unsafe decision. A deferral may be correct.

Model counts use `gen_ai.chat`, `gen_ai.embeddings`, `gen_ai.text_completion`, `gen_ai.generate_content`, `gen_ai.generate_text` and `gen_ai.inference`. Totals are per span. A mismatch between the total and the complete input/output pair is reported separately. The inspector does not estimate spend, decide whether a tool ran without a span or reconstruct an omitted call.

## Privacy and source

Use approved data only. Omit prompts, responses, tool arguments and identifiers beyond the required trace and span IDs. The page displays IDs, counts and a fixed set of operation and decision labels. It sends no requests and stores no data in browser storage. Screenshots can reveal IDs. The local file remains on disk.

In the repository, run `python3 -B sentinel/adopt/build.py` to regenerate the standalone page with the existing Instrument Sans font and its license. Run `python3 -B sentinel/adopt/verify.py` with Playwright, Chromium and WebKit installed to exercise the real page against the repository exports. The story, Sentinel, pilot and toolkit links refer to siblings in the assembled package.

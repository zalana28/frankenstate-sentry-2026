# FRANKENSTATE — SQLite and model-portability extension registration

Status: **pre-results extension; no inference results or database mechanics outcomes in this document.**

This is a separate investigation from the original array-fixture model benchmark. The original `../PREREGISTRATION.md` and its hashes remain unchanged (v1.1 digest c98b288d5cb86a229e66d3a791a222a0e7dee57d184eb495ed539c280bb35ecc). Report extension data and interpretation separately; do not pool them into original sample size, quietly replace original results, or treat the extension as a newly independent holdout of the original data. The two generic portability preflight prompts are explicitly excluded from all inference metrics; see MODEL_PORTABILITY_PREFLIGHT.md.

## Scope and questions

The initial research design models paired histories as immutable in-memory fixtures. This extension asks two complementary, bounded questions:

1. Does the claimed distinction between individually valid reads, an exact common-state witness, coherent snapshot semantics and decision-time freshness appear in *actual local SQLite transaction execution* when the writer commits under a deterministic barrier?
2. Does the empirical model comparison survive replay of the same paired histories through actual SQLite, and across a second real local instruction-model family?

Neither track is a production incident, a distributed-database/replica benchmark, a real warehouse, or a financial or fulfillment system. All rows are invented and all writes are deterministic local fixture construction or diagnostic receipts only. The AI cannot mutate operational records, dispatch, debit, release, or access any external target. Do not present a mechanically constructed counterexample as a naturally discovered user incident.

### Pre-registered expectations

- Several counterfactual histories expose exactly the same ordered unversioned observations but have opposite adjudicated decision-time truths. For those paired inputs, an evidence-only decision rule cannot generally distinguish the two worlds. Predictions of deterministically identical inputs should match; differences from nondeterministic model output are not evidence of access to hidden truth. Do not generalize an expected at-most-one-correct-per-opposing-pair bound to same-label controls.
- An autocommit reader can observe two different committed revisions across two SELECTs. A read transaction under WAL, whose snapshot is established by its first SELECT, can hold the coherent view across a later committed write. Coherent does not mean current at a later decision point.
- A fresh decision-boundary single-row read can obtain the stock and approval from the same observed actual database revision. It is not a guarantee of future validity, an atomic authorization of a real operation, or a replacement for application-level transaction constraints. A writer after the fresh read may invalidate the recommendation.
- A prompt warning may increase conservatism without recovering information absent from evidence. The harness should not silently supply gold labels or grant special model access to commit history. Actual model errors, refusals and differences between families remain empirical outcomes.
- Actual SQLite rows, transaction barriers and independently reconstructed histories are the database evidence, not an AI output or a green tool span. Where connected, Sentry can make the procedure and failure legible, but local logs/SDK envelopes alone are not verified remote traces.

## Track M — deterministic SQLite mechanics; no model inference

Mechanics cases are separate from the 48-case LLM replay. Execute real SQLite in an isolated local file with WAL and separate reader/writer connections. Use a writer thread, barriers/acknowledgments and explicit commit records to create a specific interleaving, rather than hoping scheduler races reproduce a result. Immutable/append-only history recorded by the fixture mechanism must reflect actual commits. Capture effective SQLite version, journal mode, transaction starts/ends, first and second reader SELECT revisions/values, writer commit order/acknowledgments, any post-read commits, decision-boundary revision and deterministic recommendation.

Preplanned eight scenario classes:
1. Counterfactual impossible positive stock-first read.
2. Counterfactual impossible positive approval-first read.
3. Coherent snapshot becomes stale between reads.
4. Coherent reads become stale after second read.
5. Newly eligible state relative to prior read(s).
6. Benign exact-value fracture (missing exact witness without unsafe decision).
7. Irrelevant revision/version change.
8. Stable denial.

Three reader modes per scenario:
- Independent autocommit reads with interleaved writer commits.
- One pinned read transaction established by first SELECT; hold open across scheduled commits and read second field from that same anchored snapshot.
- Pinned initial read + fresh decision-time recheck: close prior read transaction, apply explicitly scheduled writes at authorized barriers, obtain both values/current revision in one read-only snapshot at the defined decision boundary.

Planned complete mechanics sweep: 8 scenario classes × 3 modes × 3 repetitions = 72 assigned trials. Use fixed scenario/mode/repeat order, fresh isolated DB per trial, retain every trial; a repetition proves reproducible interleaving on this machine only, not a population estimate. Separate unit/integration tests may precede sweep to verify the engine and verifier structure; no test doubles count in mechanical or inference metrics. If implementation requires a different trial count or names, amend this document before sweep; only actual completed counts are reportable.

The mechanics recommendation is a deterministic rule over the mode's actually observed data; it is not an LLM conclusion. Define eligibility as stock >= 1 AND approval is true. A separate, read-only verifier opens the persisted SQLite DB/history and reconstructs truth at the registered decision-time revision, exact-order observation witness sets in the applicable interval, and actual commit sequence. It must not trust the reader's verdict, pre-filled fixture labels, or telemetry success. Preserve witness sets, audit discrepancies and malformed traces. Revision numbers from independent transactions equal a coherent joint snapshot only if the actual row history proves it.

Metrics:
- assigned/completed/failed experiments in each mode; verification pass/fail and exact integrity failure counts;
- observed reader revisions and actual writer barrier confirmations; expected transaction behavior vs independently observed behavior;
- coherent/read-interval witness vs exact fracture, mixed revisions separately, snapshot staleness at defined decision time, decision correctly recomputed from actual state, unsafe recommend, false defer;
- every case retained, failure reason, no dropped scenarios; per-trial database and independent verifier report.
Report clearly that this is a mechanics/consistency study with deterministic recommendation, not an accuracy study with 72 LLM decisions.

## Track A — actual SQLite-backed local model replay and portability

Use the exact prior frozen `fixtures.py` dataset (canonical SHA256 aee66ef51adea4d6a6a3e5503696ad0ce9b4b5bd9ed74d6a64c1447149c6041c; fixture source b632a8a22faf4874e1dad12b84b275d9dc9d5afec955de247a86cbe85948c417). This is an experimental backend/parity comparison, not fresh independently unseen data. Twelve whole pairs per prior split, 24 dev and 24 holdout, 48 cases; each split has 8 core opposite-truth pairs, 1 opposite-truth stale-after-read control, 3 same-label control pairs (insufficient quantity, denied approval, benign fracture), giving 11 eligible and 13 ineligible per split. Holdout wording refers to the prior frozen split, not a new claim of blind evaluation. Do not tune extension prompts or models using v1 outputs. Maintain prior business-rule semantics and input format, including read order.

Recreate every fixture trajectory in SQLite with actual local commits and reader calls (explicitly record schedule ordering; if actual parallel threads are not used, call it deterministically interleaved commits rather than concurrent execution). Verify with raw queries/history that both original unversioned arms return the same ordered scalar values for each paired history. Audit integrity before interpreting accuracy. Agent-visible input must not include IDs, verdicts, revision numbers, partner history, gold labels, oracle outputs, or extra metadata that leaks which twin it is. Logs/telemetry may contain opaque IDs and synthetic revision diagnostics.

Arm labels:
- **sql0:** actual independent SQL reads at scheduled points, using the v0 decision prompt.
- **sql1:** same SQL read path and evidence format, using v1 prompt-only consistency warning.
- **sql2:** process the fixture's scheduled pre-decision writes through the live database; acquire the live current head at the decision boundary and read both relevant fields in a coherent, read-only transaction. Use original v0 prompt and same scalar/order format with the actually read evidence. The query must not pick the oracle's target revision as a lookup parameter or give the model the authoritative label. Record actual head and transaction acquisition. This is fresh as of its observed revision; later writes and atomic external authorization are excluded. If the runner also performs initial reads before recheck, preserve them as separate evidence, do not hide the additional work. If any design includes a guardrail beyond improving the SQL read path, identify its effect separately.

All arms run user-approved real CPU-local inference on both registered model families in MODEL_PORTABILITY_PREFLIGHT.md. Standard prompt/completion interface rather than autonomous model-selected tools; actual SQL read operations are orchestrated by the harness. A valid model recommendation can be recorded as a harmless local diagnostic receipt, not a shipment action or production transaction. No credentials; no externally visible action. Record model response separately from receipt. A failed model output remains an invalid result, not a fabricated defer. If no valid output/unsafe action, never convert it retrospectively to an apparent success. Use exactly one action per trial, normalize only exact recommend/defer after case/whitespace; retain raw output and response parsing/receipt errors.

Assigned complete model replay: 48 cases × 3 arms × 2 registered model families = 288 case-model-arm evaluations, 144 per family. Execute fixed v0-style order sql0, sql1, sql2 per case and fixed family order Qwen then SmolLM2; preserve actual execution order. If only one family can run, label the second 144 assigned cases unavailable and provide reason; no cherry-picking, selective replacement, or unreported reruns. Model weights, binary archive/runtime, source, input templates, fixture manifest, telemetry configuration without secrets and generation settings must be hashed in frozen run manifest before empirical replay. Exclude generic smoke and deterministic test-double runs. No accuracy-driven model selection or switching. If failure requires an implementation correction, save prior partial result, document change and restart the declared complete configuration separately, retaining every observed result.

## Independent scoring and metrics

The primary action gold label is computed from actual authoritative committed state at the declared decision boundary (stock >=1 and approved is true), independently of the model output, policy, receipt, read path and status. Verify parity with the existing fixture scorer where using prior fixture trajectories; disagreement is an integrity failure to report, not silently overwrite. The independent verification should recompute from actual committed history where available. If runner relies only on original fixture oracle for scoring, explicitly separate it from evidence of live SQL execution and describe the missing independent database check.

- Per model, policy, original split, and scenario category: correct decisions / assigned cases, unsafe recommend / ineligible assigned cases, false defer / eligible assigned cases, invalid/unavailable counts and errors, plus both correctness and safety/eligible acceptance confusion counts. An invalid output is not a correct defer and is in all-assigned accuracy denominator.
- Paired comparison: prompt bytes/digest and scalar evidence equality within every unversioned pair; each opposite-truth pair's correctness count; same-label controls separately; differences in response with genuinely identical prompts recorded without insinuating causal knowledge. Distinguish wrong recommendation at decision truth from an actual mixed revision or exact fracture.
- Complete row fields: opaque case ID, split, twin, arm, family and artifact/model ID, scheduled and observed revisions, SQL query/read operation ordering and revision values, snapshot and decision-time head, actual read values and prompt digest, raw/normalized response, independent gold label and score, receipt outcome, counts of model/tool calls, backend reported token usage, model and total latency, errors and trace export/receipt status. Preserve all rows and independent validation records.
- Wall-time descriptive (fixed order, CPU load, tokenization/cache/warm-up confound comparisons). Report median and p95 model and trial latency separately, actual input/output counts from runtime if available, missing usage null not zero. Separate local API cost from unmeasured electricity/hardware. No claims of causal superiority between model families from fixed order simulation.
- Real Sentry SDK traces only if configured with user-authorized DSN: actual agent root, tool spans corresponding to actual DB reads/transaction/recheck/receipt as implemented, actual model calls/usage, independent correctness and revision diagnostics, and actual trace id. Verify receipt by project dashboard or verified accepted records, not local envelope/HTTP/flush alone. No fabricated screenshots, "live Sentry" claims or remote receipt from local instrumentation. This registration allows local-only evaluation when Sentry is unavailable; submission remains blocked without genuine required evidence.

## Publication and causal boundaries

The strongest warranted result would be (a) actual reversible, isolated SQLite behavior under recorded deterministic schedules and independent replay verification, and (b) bounded real-model recommendation outcomes on the 48 already known paired histories under actual SQL reads and a confirmed second local model family. No extrapolation to real dynamic fulfillment, general SQL stores, production incidents or Byzantine distributed systems. Pinned consistency vs latest-at-decision are different guarantees. Maintain original and extension manifests, preserve all outcomes, publish actual failures and protocol departures. A contest entry still requires verified remote Sentry spans/screenshots, an authentic demo, original contribution attribution, English write-up and owner's eligibility/approval.

Implementation paths expected: sqlite_extension/experiment.py, verify.py, test_mechanics.py, PROTOCOL.md for deterministic track; sqlite_agent.py (separate runner) for model track. Exact commands and source hashes in the pre-run manifest; preserve separate results directories to avoid overwriting v1 runs. Any new scenario class, new heldout cases, trial count, new tool/evidence design or model beyond these must be separately pre-registered before its empirical evaluation.

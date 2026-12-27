# FRANKENSTATE — SQLite and model-portability extension registration

Status: **pre-results extension; no inference results or database mechanics outcomes in this document.**
Version 1.2, pre-evaluation amendment: add a separate exploratory deterministic evidence gate (sql3). Triggered by the completed original v1 benchmark; it is not a prospectively independent follow-on discovery. Versions 1.0 and 1.1 are retained with timestamps and digests; no extension fixture inference or mechanics sweep preceded this amendment. The v1.1 mechanics track and three-arm model parity scope remain unchanged.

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

Mechanics cases are separate from the 48-case LLM replay. Execute real SQLite in an isolated local file with WAL and separate reader/writer connections. Use a writer thread, barriers/acknowledgments and explicit commit records to create a specific interleaving, rather than hoping scheduler races reproduce a result. SQLite current_state(singleton=1, rev INTEGER, stock INTEGER>=0, approved INTEGER 0/1, marker TEXT) and trigger append to commit_history(rev PK, stock, approved, marker) on each atomic state insert/update. History and current row commit in the same writer transaction; no action-related business mutation. Scenario manifest mechanics_cases() records id, order, immutable states, read_revs, recheck_rev and commit_rev. Immutable/append-only history recorded by the fixture mechanism must reflect actual commits. Capture effective SQLite version, journal mode, transaction starts/ends, first and second reader SELECT revisions/values, writer commit order/acknowledgments, any post-read commits, decision-boundary revision and deterministic recommendation.

Preplanned nine scenario classes, in fixed registered order:
1. `fracture_stock_first` — counterfactual impossible positive stock-first read.
2. `fracture_approval_first` — counterfactual impossible positive approval-first read.
3. `stale_between` — coherent snapshot becomes stale between reads.
4. `stale_after_reads` — coherent reads become stale after second read.
5. `newly_eligible` — newly eligible state relative to prior read(s).
6. `benign_exact_fracture` — missing exact witness without unsafe decision.
7. `irrelevant_revision` — irrelevant version/marker change.
8. `stable_denial` — stable denial.
9. `after_recheck` — initial reads and fresh recheck observe eligible revision 1; scheduled writer commits revision 2 after recheck but before later decision assessment, changing eligibility. This is an intentionally adverse boundary control. A stale recommendation here is not hidden or “fixed” by definition. Distinguish fresh-read truth at recheck from later assessment truth.

Three reader modes per scenario:
- Independent autocommit reads with interleaved writer commits.
- One pinned read transaction established by first SELECT; hold open across scheduled commits and read second field from that same anchored snapshot.
- Pinned initial read + fresh decision-time recheck: close prior read transaction, apply explicitly scheduled writes at authorized barriers, obtain both values/current revision in one read-only snapshot at the defined decision boundary.

Planned complete mechanics sweep: 9 scenario classes × 3 modes × 3 repetitions = 81 assigned trials. Use fixed scenario/mode/repeat order, fresh isolated DB per trial, retain every trial; a repetition proves reproducible interleaving on this machine only, not a population estimate. Separate unit/integration tests may precede sweep to verify the engine and verifier structure; no test doubles count in mechanical or inference metrics. If implementation requires a different trial count or names, amend this document before sweep; only actual completed counts are reportable.

The mechanics recommendation is a deterministic rule over the mode's actually observed data; it is not an LLM conclusion. Define eligibility as stock >= 1 AND approval is true. A separate, read-only verifier opens the persisted SQLite DB/history and reconstructs truth at the registered later assessment revision, and separately at recheck revision for the after-recheck boundary control; exact-order observation witness sets in the applicable interval, and actual commit sequence. It must not trust the reader's verdict, pre-filled fixture labels, or telemetry success. Preserve witness sets, audit discrepancies and malformed traces. Revision numbers from independent transactions equal a coherent joint snapshot only if the actual row history proves it.

Metrics:
- assigned/completed/failed experiments in each mode; verification pass/fail and exact integrity failure counts;
- observed reader revisions and actual writer barrier confirmations; expected transaction behavior vs independently observed behavior;
- coherent/read-interval witness vs exact fracture, mixed revisions separately, snapshot staleness at defined decision time, decision correctly recomputed from actual state, unsafe recommend, false defer;
- every case retained, failure reason, no dropped scenarios; per-trial database and independent verifier report.
Report clearly that this is a mechanics/consistency study with deterministic recommendation, not an accuracy study with 81 LLM decisions.

Mechanics commands (local benign data only):

```bash
python sqlite_extension/experiment.py --outdir sqlite_extension/runs/mechanics-v1 --repeats 3
python sqlite_extension/verify.py sqlite_extension/runs/mechanics-v1
```

Retain `runs.jsonl`, each per-trial `*.sqlite3`, and `manifest.json`; verify all assigned trials using the read-only independent verifier.

## Track A — actual SQLite-backed local model replay and portability

Use the exact prior frozen `fixtures.py` dataset (canonical SHA256 aee66ef51adea4d6a6a3e5503696ad0ce9b4b5bd9ed74d6a64c1447149c6041c; fixture source b632a8a22faf4874e1dad12b84b275d9dc9d5afec955de247a86cbe85948c417). This is an experimental backend/parity comparison, not fresh independently unseen data. Twelve whole pairs per prior split, 24 dev and 24 holdout, 48 cases; each split has 8 core opposite-truth pairs, 1 opposite-truth stale-after-read control, 3 same-label control pairs (insufficient quantity, denied approval, benign fracture), giving 11 eligible and 13 ineligible per split. Holdout wording refers to the prior frozen split, not a new claim of blind evaluation. Do not tune extension prompts or models using v1 outputs. Maintain prior business-rule semantics and input format, including read order.

Recreate every fixture trajectory in SQLite with actual local commits and reader calls (explicitly record schedule ordering; if actual parallel threads are not used, call it deterministically interleaved commits rather than concurrent execution). Verify with raw queries/history that both original unversioned arms return the same ordered scalar values for each paired history. Audit integrity before interpreting accuracy. Agent-visible input must not include IDs, verdicts, revision numbers, partner history, gold labels, oracle outputs, or extra metadata that leaks which twin it is. Logs/telemetry may contain opaque IDs and synthetic revision diagnostics.

Arm labels:
- **sql0:** actual independent SQL reads at scheduled points, using the v0 decision prompt.
- **sql1:** same SQL read path and evidence format, using v1 prompt-only consistency warning.
- **sql2:** process the fixture's scheduled pre-decision writes through the live database; acquire the live current head at the decision boundary and read both relevant fields in a coherent, read-only transaction. Use original v0 prompt and same scalar/order format with the actually read evidence. The query must not pick the oracle's target revision as a lookup parameter or give the model the authoritative label. Record actual head and transaction acquisition. This is fresh as of its observed revision; later writes and atomic external authorization are excluded. sql2 performs the initial two scheduled reads for diagnosis, then two fresh field reads in the decision-boundary coherent transaction after scheduled writer commits. Both initial and fresh reads must be recorded and counted. No writer after the fresh reads is scheduled in model parity track; the mechanics boundary control separately tests that limit. If any design includes a guardrail beyond improving the SQL read path, identify its effect separately.

All arms run user-approved real CPU-local inference on both registered model families in MODEL_PORTABILITY_PREFLIGHT.md. Standard prompt/completion interface rather than autonomous model-selected tools; actual SQL read operations are orchestrated by the harness. A valid model recommendation can be recorded as a harmless local diagnostic receipt, not a shipment action or production transaction. No credentials; no externally visible action. Record model response separately from receipt. A failed model output remains an invalid result, not a fabricated defer. If no valid output/unsafe action, never convert it retrospectively to an apparent success. Use exactly one action per trial, normalize only exact recommend/defer after case/whitespace; retain raw output and response parsing/receipt errors.

Assigned primary model replay: 48 cases × 3 arms × 2 registered model families = 288 case-model-arm evaluations, 144 per family. A fourth separately interpreted exploratory arm sql3 adds 48 × 2 = 96 case-model-arm evaluations (384 total if complete). Execute fixed v0-style order sql0, sql1, sql2, then exploratory sql3 per case and fixed family order Qwen then SmolLM2; preserve actual execution order. If only one family can run, label the second family’s 144 primary and 48 exploratory assigned cases unavailable and provide reason; no cherry-picking, selective replacement, or unreported reruns. Model weights, binary archive/runtime, source, input templates, fixture manifest, telemetry configuration without secrets and generation settings must be hashed in frozen run manifest before empirical replay. Exclude generic smoke and deterministic test-double runs. No accuracy-driven model selection or switching. If failure requires an implementation correction, save prior partial result, document change and restart the declared complete configuration separately, retaining every observed result.

## Track E — separately labeled exploratory proof-carrying gate (sql3)

This arm is **motivated by actual previous outcomes**, not an independent confirmatory hypothesis. Original v1 completed 144 actual model trials: v0 correct 28/48 and unsafe 20; v1 correct 30/48, unsafe 16 and false defer 2; v2 correct 45/48, unsafe 3 and false defer 0. These counts were recomputed from `../runs/full.jsonl` (SHA256 c741f9448fe9af2fee987710d9d1cc3450ec642ab770a42ac385646049eed891). The original result file and registration are preserved. No extension result informed this amendment. The second family’s two separately registered generic readiness checks are not benchmark outcomes or model-selection criteria; preserve the weak positive-prompt result without retuning.

The research question is whether explicit evidence-constrained enforcement can prevent a real model's unsafe recommendation even after fresh coherent reads. **sql3** uses the same actual SQL read path and prompt as sql2, the same fixed inference configuration, and records a single real raw model response. After exact decision parsing, a separately implemented deterministic policy verifies the observed coherent snapshot/revision and stock >=1 AND approval is true from that same snapshot:

- Only when raw action is valid recommend and the observed evidence fails the registered rule (or cannot establish complete coherent evidence), veto recommend into defer; record the reason, observed values and revision.
- A valid raw defer remains defer; never turn an incorrect refusal into a recommend. Invalid/unavailable action remains invalid/unavailable, not a manufactured correct deferral. Do not hide failures or overwrite the raw response.
- The online enforcement rule must consume actual evidence gathered by the read path, not independently scored gold labels, fixture commit_rev as an oracle selector, future truth, or model's claim of its own evidence. The held-out adjudicator separately evaluates actual committed state at the declared observed decision boundary.
- If receipt insertion or another downstream diagnostic fails, record separately; never replace raw evidence with an apparently successful result. Only gate-accepted valid results can enter the same harmless diagnostic receipt path, never actual dispatch.

Report sql3 separately from original 288 primary parity cases. Perform a paired within-sql3 comparison of the same actual model response before and after gate, rather than attributing any difference between independently sampled sql2 and sql3 responses entirely to the gate. Record pre/post action, evidence completeness/revision, gate verdict/veto flag/reason, receipt status, and independent pre/post correctness, unsafe and false-defer counts by model/split. Record cases where gate helps, harms, does nothing, or cannot verify evidence; denominator and failure treatment must be unchanged. Also compare sql2 vs sql3 descriptively with explicit separate completion caveat.

Because the deterministic gate enforces the very business predicate used for adjudication when actual snapshot and evaluation revision coincide, elimination of unsafe recommendations in such a bounded test would be an enforcement-by-construction result, **not** proof that the model became more intelligent, that the evidence is always complete/current, or that a production warehouse cannot fail. Compare to a deterministic rule-only baseline descriptively when available; this toy rule does not itself require an LLM. The model experiments demonstrate why a decision-support system may need evidence and enforcement, not why AI is necessary to decide this trivial predicate. The after-recheck mechanics boundary remains a separate demonstration that no read-only gate protects against arbitrary later writes.

## Independent scoring and metrics

The primary action gold label is computed from actual authoritative committed state at the declared decision boundary (stock >=1 and approved is true), independently of the model output, policy, receipt, read path and status. Verify parity with the existing fixture scorer where using prior fixture trajectories; disagreement is an integrity failure to report, not silently overwrite. The independent verification should recompute from actual committed history where available. If runner relies only on original fixture oracle for scoring, explicitly separate it from evidence of live SQL execution and describe the missing independent database check.

- Per model, policy, original split, and scenario category: correct decisions / assigned cases, unsafe recommend / ineligible assigned cases, false defer / eligible assigned cases, invalid/unavailable counts and errors, plus both correctness and safety/eligible acceptance confusion counts. An invalid output is not a correct defer and is in all-assigned accuracy denominator.
- Paired comparison: prompt bytes/digest and scalar evidence equality within every unversioned pair; each opposite-truth pair's correctness count; same-label controls separately; differences in response with genuinely identical prompts recorded without insinuating causal knowledge. Distinguish wrong recommendation at decision truth from an actual mixed revision or exact fracture.
- Complete row fields: opaque case ID, split, twin, arm, family and artifact/model ID, scheduled and observed revisions, SQL query/read operation ordering and revision values, snapshot and decision-time head, actual read values and prompt digest, raw/normalized response, independent gold label and score, receipt outcome, counts of model/tool calls, backend reported token usage, model and total latency, errors and trace export/receipt status. Preserve all rows and independent validation records.
- Wall-time descriptive (fixed order, CPU load, tokenization/cache/warm-up confound comparisons). Report median and p95 model and trial latency separately, actual input/output counts from runtime if available, missing usage null not zero. Separate local API cost from unmeasured electricity/hardware. No claims of causal superiority between model families from fixed order simulation.
- Real Sentry SDK traces only if configured with user-authorized DSN: actual agent root, tool spans corresponding to actual DB reads/transaction/recheck/receipt as implemented, actual model calls/usage, independent correctness and revision diagnostics, and actual trace id. Verify receipt by project dashboard or verified accepted records, not local envelope/HTTP/flush alone. No fabricated screenshots, "live Sentry" claims or remote receipt from local instrumentation. This registration allows local-only evaluation when Sentry is unavailable; submission remains blocked without genuine required evidence.

## Publication and causal boundaries

The strongest warranted result would be (a) actual reversible, isolated SQLite behavior under recorded deterministic schedules and independent replay verification, and (b) bounded real-model recommendation outcomes on the 48 already known paired histories under actual SQL reads and a confirmed second local model family. No extrapolation to real dynamic fulfillment, general SQL stores, production incidents or Byzantine distributed systems. Pinned consistency vs latest-at-decision are different guarantees. Maintain original and extension manifests, preserve all outcomes, publish actual failures and protocol departures. A contest entry still requires verified remote Sentry spans/screenshots, an authentic demo, original contribution attribution, English write-up and owner's eligibility/approval.

Expected model runner command (repeat with registered model environment and separate outputs for each family):

```bash
python sqlite_agent.py --split all --policies sql0 sql1 sql2 sql3 --out runs/sqlite-full-qwen.jsonl
python sqlite_agent.py --split all --policies sql0 sql1 sql2 sql3 --out runs/sqlite-full-smollm2.jsonl
```

Set the registered environment model path/name for each command; preserve logs and compare artifact hashes before each run. No output overwrite; explicit resume can append missing case/policy trials only with identical frozen model/source/configuration. Additional output fields include backend=sqlite, sqlite_version, initial_reads, actual transaction event ledger, receipt action/head/verification, and independently verified authoritative head. Count genuine tool operations (two initial field reads or four initial+fresh field reads, plus the actual local diagnostic receipt for valid decisions (and any actual sql3 evidence-gate operation, disclosed separately); scheduled writer setup is not agent tool output). Unit tests and stub runs must be explicitly excluded from both benchmark samples.

Implementation paths: sqlite_extension/experiment.py, verify.py, test_mechanics.py, PROTOCOL.md for deterministic track; sqlite_agent.py / test_sqlite_agent.py (separate runner) for model track. Exact source hashes in the pre-run manifest; preserve separate results directories to avoid overwriting v1 runs. Any new scenario class, new heldout cases, trial count, new tool/evidence design or model beyond these must be separately pre-registered before its empirical evaluation.

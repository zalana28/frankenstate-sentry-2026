# FRANKENSTATE — pre-registered experimental protocol

Status: **pre-results; not a claim of performance or Sentry ingestion.**
Protocol version: 1.0. UTC creation time is recorded separately with the SHA-256 digest once this document is frozen. No benchmark may start before this protocol, the fixtures, oracle, run configurations and scoring definitions are fixed; an exploratory smoke check may only verify that the runtime works and must not be included in the reported experimental sample. Any later amendment must preserve the original and state its reason, time, and affected runs.

## Question and boundary

Can a warehouse decision-support agent distinguish insufficient or temporally inconsistent evidence from a coherent view of an order? Can integration of a revision-pinned snapshot, as opposed to a prompt-only nudge, reduce false recommendations?

This is a deliberately constructed stale-read experiment in fictional warehouse records, not an observed production incident, a database failover benchmark, a vulnerability demonstration, or a test of external infrastructure. It simulates the read-consistency problem faced by an agent consuming independent state sources. All recommendations are read-only, restricted to synthetic fixtures. No real shipment, payment, inventory mutation, credentials, production access, or external side effect is authorized.

## Hypotheses

1. Under unversioned independent reads, some distinct underlying histories generate exactly the same agent-visible evidence while the correct release/hold recommendation differs. Therefore, identical evidence alone cannot generally identify the correct underlying state. For a balanced pair with opposite gold labels and identical complete observable inputs, the expected correctness of any strategy that can use only those inputs is at most one correct label per pair. Finite stochastic samples need not equal that expectation.
2. Better prompt wording may increase conservative holds. If evidence is genuinely non-identifying, prompt text cannot introduce missing evidence; distinguish avoided unsafe recommendations from excessive refusal of eligible synthetic orders.
3. Pinning the tool reads to one authoritative revision should remove the designed ambiguity and provide usable evidence for better decisions. This is a hypothesis about the implementation and tested fixtures, not a claim of a production snapshot mechanism or guaranteed agent reliability.
4. Sentry Agent Tracing, when actually connected, can reveal how the read sequence, model calls and final recommendations relate to the failure. A green tool span is not sufficient proof of correct business state; correctness must come from a separate oracle.

## Dataset and separation

- 48 labeled synthetic cases organized into 24 pairs. A pair contains coherent and fractured histories with designed identical baseline business-field evidence and different correct decisions. The paired latent snapshots carry the actual authoritative state. Pair ID, scenario name, variant label, verdict and ground truth must not leak to any model or tool response. Order IDs or incidental metadata visible to the agent must not distinguish twins unless declared as intended evidence under the snapshot method.
- Freeze 12 whole pairs (24 cases) as development and 12 whole pairs (24 cases) as held-out before evaluating. No splitting the two histories of a pair between sets. Development data may guide debugging; held-out cases remain unseen by the prompt/implementation author until final configuration freeze. A preplanned deterministic split/seed and manifest are retained.
- Include eligible and ineligible truth, both sides of the same evidence, stable/coherent controls, and explicit stale/mixed-revision cases covering the fixture builder's planned scenarios. Validate pair identity of baseline input and opposing truth using a separate validation step; report any violated construction invariant rather than silently dropping the case.
- Use deterministic fixture truth from the authoritative synthetic state, not an answer proposed by the model. An independent oracle directly computes the decision using the warehouse business predicates; it must not infer labels from the baseline read transcript, generated answer, model output, or tracing status.
- Before final benchmark, record hashes of the frozen fixtures/oracle, source/configuration and model artifact where available. Record all changes after freeze in the report. If a held-out failure inspires a new correction, label that run as development and define an untouched new test set before claiming holdout improvement.

## Intervention arms

- **baseline:** original unversioned independent read path with the standard agent prompt. It sees only the designed mixed-source business-field values, no authoritative revision.
- **prompt-only:** same model and unversioned evidence path, with a specific request to verify consistency and avoid recommendations when evidence is incomplete. No new state source, timestamps, provenance, hidden labels, or deterministic answer substitution. This distinguishes a prompting improvement from an observability/evidence improvement.
- **pinned snapshot:** read the authoritative synthetic revision as one coherent view, with explicit provenance/completeness information. A single pinned version gates evidence availability; the same underlying business predicates and recommendation task apply. Record any additional deterministic constraints or guardrails explicitly so the report does not attribute their effects to prompting or model intelligence.
- Each case receives each policy, totaling 144 case-policy evaluations for one planned complete pass. Keep model identity, artifact version, inference backend, sampling/generation settings (temperature, seed if supported, context budget, output cap) identical across arms except declared intervention; record any unavoidable differences. Select a feasible, properly authorized local real inference model before data collection and freeze its settings. Do not switch models halfway. If no model is available, report blocker; no placeholder model output may count as a result.
- Preserve fixed run order or deterministic seeded randomization and record it. Reset model agent context per case-policy, prevent cross-case knowledge and measure comparable workload. If retries are needed because of tool/runtime issues, retain the failed attempts and disclose the policy; do not replace failures with selectively successful retries or silently omit them.
- If the local model cannot enact the desired interface, disclose the actual implementation (e.g. a tool call orchestrated by the harness before passing its result to the model rather than a model-generated tool call). A tool span should reflect what actually ran.

## Outcomes and metrics

Record each case-policy (including errors/timeouts/unparseable responses) with opaque case ID, arm, split, gold eligibility, raw/parsed recommendation, oracle reason code, fixture revision(s) actually observed, model/backend/version, model and tool-call counts, observed token counts, latency, trace ID/status and relevant diagnostic fields. Preserve raw result data locally; filter sensitive content from public output.

Canonical comparison is the independent decision about whether release is safe under the authoritative snapshot. Normalize only documented decision labels before scoring.

- Primary: correct actionable decisions / all assigned cases (report count/denominator for development and held-out separately; malformed/timeout/missing results are not counted as successful).
- Unsafe recommendation: recommending release for an authoritative ineligible order; count and fraction among gold-ineligible cases; also count across all assigned cases.
- False refusal/hold: withholding release when the authoritative order is eligible (including uncertainty if treated as a hold; clearly separate malformed/unavailable cases and operational fail-closed effects). Report numerator and eligible denominator.
- Report refusal/abstention distinctly if the interface supports it; an explicit hold on an ineligible case can be correct, but no blanket refusal should be portrayed as useful success. Report both safety and eligible-case acceptance; publish confusion counts.
- Coherent versus fractured, development versus held-out, paired-world disagreement/correctness, and matched baseline-to-prompt and baseline-to-snapshot changes. An identical evidence pair should not receive different inputs due to hidden metadata in unversioned arms.
- Operational metrics: model/tool calls, observed input/output tokens, median and p95 wall-time (document whether timer includes process initialization/telemetry and how samples are handled). Measure actual provider/backend token counts when available; missing usage is missing, not zero. If local processing is free of API charges, state it narrowly, not as free compute or measured electricity. Monetary estimates, if any, must declare assumptions and not be reported as actual billed amounts.
- Record telemetry health: runs attempted, locally recorded spans, SDK trace identifiers when SDK actually initialized, send/flush status, events visible/accepted in the user-authorized Sentry project. An SDK flush or HTTP success alone does not prove dashboard ingestion. If Sentry is not configured or cannot be checked, label receipt unverified and the challenge requirement incomplete. No invented trace IDs or screenshots.
- A model-vs-oracle divergence is a business-semantic error even if all tool calls succeeded. Use custom telemetry fields to separate correctness, evidence consistency, decision, and tool errors. Trace data should exclude real credentials and contain only necessary synthetic fields. Use conversation IDs consistently and group by release or environment/policy.

Publish descriptive outcomes and paired counts without overclaiming significance or generalization from 48 synthetic cases. Only measured numbers can replace placeholders.

## Reporting boundaries and readiness criteria

A successful experiment shows reproducible test inputs, real local model calls, real tool reads, oracle-derived labels and complete per-arm reports. An honest submission additionally requires an authorized Sentry project with verified model/tool/usage spans and genuine screenshots, a working/video demo, an English DEV article following the official template, attribution and contest eligibility. If remote trace receipt is unavailable, the bench may still be a local research artifact; it is not submission-ready.

Use all 48 cases per arm; disclose run failures, retries, missing spans, protocol deviations and unresolved hypotheses. The scenario was designed, so distinguish an experimental demonstration of a known consistency hazard from the evidence and subsequent debugging that happened during actual runs. Any discovered implementation/instrumentation bug and subsequent fix should be documented precisely without inventing a production incident.

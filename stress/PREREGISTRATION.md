# FRANKENSTATE III — prospective independent-generator stress protocol

**Status: pre-results, version 1.1.** Pre-evaluation amendment fixes the separately authored fixture seed/schema and wrapper CLI; previously proposed family counts unchanged. No stress fixture has been used for model inference when this protocol is written. The source/data/runner/audit/configuration freeze must be recorded separately before empirical execution.

This is a new, prospective **synthetic** stress study, separate from the original 48-case benchmark and the same-case SQLite extension. It was motivated by their observed failure modes and the limitation of reusing the same 48 histories. The earlier registrations and datasets are untouched: original SHA256 c98b288d5cb86a229e66d3a791a222a0e7dee57d184eb495ed539c280bb35ecc, SQLite extension SHA256 063966027bc3fd8bae45084c8c06f4d28a74a90dd15d2a747f8541e97a07b91d. The new fixture generator is separately authored, independently from the runner and scoring/gate implementation, not a real external or secretly held-out production distribution. No original result is replaced or pooled without explicit dataset distinction.

All stress inference is **LOCAL ONLY**. Sentry network restrictions remain in effect: no DSN, no Sentry trace submission, remote reconciliation, credential lookup, or simulated remote evidence. Only an already authorized local model endpoint on loopback is used. The entire study consists of fictional SQLite rows and inert recommendation receipts; no external target or operational mutation.

## Research questions and predictions

1. Do prior evidence-limited errors appear on newly generated, prospective synthetic histories with varied transaction sequences and field values, with frozen model prompts and read policies?
2. Does the fresh SQL read path preserve consistency and improve raw recommendation correctness without adding hidden oracle information? Does a cautious prompt merely trade unsafe recommendations against false defers?
3. Does the separate deterministic recommend-only gate prevent unsupported inert recommendations at the observed receipt boundary on new histories, while preserving any errors/refusals the underlying model still produces?
4. Does model family behavior differ on the new histories? Qwen is the primary comparator because original study used it; the separately registered SmolLM2 comparator remains included even though the prior suite showed categorical refusal collapse. Do not substitute, retune, or discard a model based on any stress output.

The study is designed after prior outcomes, so this is a prospective test of a frozen system under a new synthetic manifest, not a wholly pre-discovery confirmation of the original hypothesis. Model policies, generation settings and scorer are fixed before the stress cases are evaluated. Any new observed failure can motivate a separately registered subsequent experiment, never retrospectively change this stress score.

## Dataset and leakage controls

- Target 64 independent matched twin groups, 128 total histories. All 128 are a new stress/held-out set (no development or prompt-tuning subset).
- Fixed authored/generative family plan: 32 core opposite-truth positive-read coherent/fractured pairs; 8 opposite-truth stale-after-read pairs; 8 opposite-truth newly eligible pairs; 8 benign mixed/history-change same-eligible pairs; 4 stable/insufficient-stock same-ineligible pairs; 4 stable/denied-approval same-ineligible pairs. Each family tests a different failure/control class. This yields 48 opposite-truth twin pairs and 16 same-label controls (64 eligible and 64 ineligible cases). The independent author has confirmed these exact family counts without inspecting stress model outcomes.
- Both field read orders, controlled variation in number of committed versions and positive/nonuniform revision gaps, and stocks spanning at least 0, 1, 2, 11, 26 and large positive values; use additional deterministic randomized positive quantities to obtain genuinely new model-visible input combinations. Include intermediate states that change neither relevant field, states in which exact observations never coexist, states coherent earlier but not eligible by the fresh read boundary, and benign mixed-version cases. Respect nonnegative integer stocks and real booleans. Fixed generator seed 2026122703; stress revision IDs begin at or above 10,000,000 and use seeded positive gaps from {1,2,5,17,101,1009,4096}; vary prehistory length, repeated identical relevant values and optional intermediate states. Positive deck includes specified edge quantities 1,2,11,26 and independently proposed novel values from 13–20,37,39,63,64,99,101,255,256,1000,1001,65535,65536,2^31−1,2^31,2^40+17,2^53−1,2^53+1,2^63−2. The generator guarantees listed edge and novel extremes where specified; retain exact actual deck/distribution in its manifest. Preserve exact Python integers in JSON and prompt digests, and display >2^53 values without lossy JavaScript numeric conversion. Revision IDs are opaque, ordered simulation IDs, not elapsed duration; gaps and histories are stressing scheduler/evidence logic but are not shown to the model.
- Randomize which twin label has which hidden outcome using a fixed seed before inference, balance read orders by construction if practical, and preserve the deterministic manifest order for every model/policy. Never expose IDs, twin membership, family labels, hidden history, oracle label, scheduled or actual revision numbers, or gold outcomes to the model. The only model-visible evidence remains the ordered tool scalar values and unchanged policy prompt.
- Each pair's unversioned ordered tool values and prompt digests must match exactly. The same-label controls matter: not every mixed revision implies wrong decision; the opposite-truth pair bound applies only to actual opposing-label prompts, not controls. Independent eligibility is computed at the declared evaluation head: committed stock >= 1 AND committed approved is True. Exact fracture is lack of an exact joint observation witness during the relevant initial read window; mixed revision, exact fracture, staleness and unsafe recommendation remain distinct.
- Freeze canonical 128-case JSON manifest `stress_extension/cases.json`, source generator `stress_extension/fixtures.py`, independently implemented `stress_extension/oracle.py`, seed 2026122703, exact family/distribution summary `stress_extension/STRESS_PLAN.json`, and independent construction checks before launch. Case schema uses id, split=stress_holdout, twin_id, order, states, read_revs, commit_rev, and output-only family metadata. Opaque ST case IDs and twin orientation shuffle are distinct from the old fixtures. Persist the manifest separately from original files. The author may inspect generation structural correctness only; no actual model-output-based selection, tuning or retries. Authors know the synthetic design; "held-out" means the full new manifest was generated for this prospective evaluation and not used to adjust existing model/prompt/SQL implementation, not that authors lack knowledge of its structure.
- New histories are not automatically novel model-visible prompts. Compare actual prompt digests against original and SQLite-parity Qwen/Smol logs, report all overlap and the novel-prompt subset separately (per policy, model). Do not select or discard any case using that comparison. New hidden histories with repeated visible values are useful consistency counterfactuals rather than evidence of novel language reasoning.

The prior mechanics track already measured the after-recheck concurrent writer limit. This stress model suite follows the unchanged SQLite runner: it applies declared transitions before fresh snapshot/read and does not schedule a writer after that final observation within the model/receipt decision. New stale-after-read controls stress initial evidence freshness through the final live recheck; they do not demonstrate universal resistance to future writes.

## Frozen policies and run design

Reuse unchanged `sqlite_agent.run_case` implementation, prompts, parsing and receipt gate from the SQLite extension. No test of new model functionality, no prompt optimization, and no new artifact training. Source checks must match existing frozen hashes:

- sqlite_agent.py e40ba427332f5ce553ee9e9b13e8cc8d2c4c405107dbb82aa03d76f774bcff31
- agent.py b6e7c8491fdec4e0f0218d0e129360d6bb8d05349ecaf6e413c53db91f932ee9
- model.py edc5f4609c3ba91d9301ee3cbec0fe4d662d8cbf307970c5d525b5bc44042c51
- tracing.py 278fb1da5fd3059810742f7124406201c950e385f57ae60ca67b0d290730cdee

Policies:
- sql0: actual independently scheduled SQLite reads; original decision prompt.
- sql1: same evidence and reads, frozen cautious prompt.
- sql2: same initial diagnostic reads then current-head fresh SQL snapshot after scheduled commits, frozen original prompt.
- sql3: same snapshot/prompt/actual model completion as sql2 in design; in a separate actual trial, for valid raw recommend only, compare actual observed snapshot to latest row and enforce eligibility within inert receipt transaction. Veto to defer on failed proof, preserve raw model response, explicit defer and invalid response unchanged as established by frozen code. Report within-sql3 pre/post outcome as paired effect; comparisons to separately sampled sql2 are descriptive.

Both actual models unchanged from prior freeze:
- Qwen/Qwen2.5-1.5B-Instruct-GGUF Q4_K_M, artifact SHA256 6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e.
- HuggingFaceTB/SmolLM2-1.7B-Instruct-GGUF Q4_K_M, artifact SHA256 decd2598bc2c8ed08c19adc3c8fdd461ee19ed5708679d1c54ef54a5a30d4f33.
- llama.cpp b13725 CPU archive SHA256 951bc946345dbd7a290e7eef5ef73bb9179bc305dbcb82f520fadd76ded4915d, temperature 0, top_p 1, seed 42, maximum completion 128 tokens, context 4096, prompt caching disabled, six CPU threads, one server slot.

Plan one actual completion per newly generated case/policy/model, 128 × 4 × 2 = 1,024 assigned trials (512 per model). Run primary Qwen first, then SmolLM2; deterministic fixture manifest order, sql0/sql1/sql2/sql3 for each case. Runtime estimate should be based on previously observed local timings, not a guarantee. If resource/time limits prevent full execution, preserve partial or failed records, report completed/assigned counts, and explicitly leave the rest unavailable. Do not omit a weak comparator or choose the number of cases based on observed results.

A separate wrapper `audit/stress_runner.py` should use the frozen runner and new fixture loader. No `--limit` or resume. Refuse an existing output path rather than overwrite. A required restart must retain original partial evidence, receive explicit authorization and use the unchanged frozen configuration in a separately labeled new result file. No data-dependent retries; actual inference/backend errors are retained with null action where necessary and count against assigned correctness, never reclassified as successful safety defers. Record unit tests/mock integrations separately and do not include them as empirical results.

Produce `runs/stress-qwen-local.jsonl` and `runs/stress-smollm2-local.jsonl`. Output-only fields may include stress-track ID, frozen manifest digest, ordering and generator family, but none may change the model-visible prompt. Reject a nonempty SENTRY_DSN; do not request network access. Trace IDs are null; status is disabled_no_dsn. Keep results separate from earlier logs. The wrapper strips all extra generation metadata and supplies only the existing runner fixture fields, independent_stress_score and actual model; it validates canonical and raw manifest hashes, rejects prior IDs, retains output-only stress provenance/order indices, and rejects a mismatched model alias. The source digest before empirical run is af423b31d6de3e6a4fe29b0cbb2c2bf36d8bbd873365c1eb6928ed2a8ab867bf, with unit-test source checksum 38f2c200375aee8962d548f12d77d41d34c55f4024c088eab92ad44e5972061c.

From the project root, with the actual pinned local artifact and model name configuration, the authorized commands are:

```bash
env -u SENTRY_DSN python audit/stress_runner.py --fixtures stress_extension/cases.json --fixture-sha256 <frozen manifest file SHA256> --expect-model Qwen2.5-1.5B-Instruct-Q4_K_M --out runs/stress-qwen-local.jsonl
env -u SENTRY_DSN python audit/stress_runner.py --fixtures stress_extension/cases.json --fixture-sha256 <frozen manifest file SHA256> --expect-model SmolLM2-1.7B-Instruct-Q4_K_M --out runs/stress-smollm2-local.jsonl
```

The second command also sets the registered SmolLM2 artifact path and name in the model configuration environment. Do not inadvertently reuse the Qwen default path.

## Independent scoring and integrity

Use the already fixed business predicate to score expected decisions from authoritative committed state. Implement the stress oracle independently of prediction/gate and trace semantic labels; the separate offline audit should reconstruct actual writer commit history, reader snapshots, proof witness and current head from recorded SQL event sequence, compare with the frozen manifest and recompute raw/delivered scores and exact witnesses. Audit code may adapt independently authored earlier log-audit logic without importing the model runner or scorer; preserve earlier audit unchanged. Freeze this audit implementation before inference where practical.

The parity runner creates temporary SQLite databases, so persistent evidence is actual SQL event/readback and local proof/receipt records in JSONL plus source and fixture hashes, not a claim of saved per-trial historical SQLite files. The separate preceding mechanics archive retains actual database files. Any integrity/receipt/score discrepancy is a failure to be reported, not repaired silently.

Verify:
- all 128 unique cases and 64 groups, exact expected policies/sequence, all assigned records per family (or documented partial failures);
- each actual model-visible prompt identity, canonical digest, no hidden labels, and ordered tool evidence; exact pair equality of unversioned prompts and prescribed label relationship;
- actual scheduled writer commit and reader transaction event order, observed head and coherent revision, oracle score independent of model prediction/receipt/telemetry;
- raw recommendation, gate witness proving actual snapshot/current revision equality and eligibility, veto reason, post-gate action and note that no raw defer is promoted, invalid is not corrected into defer, inert SQL receipt verification; expected disabled trace status and null IDs;
- novelty against previous prompt digests, no filtering; all actual token counts and latency records, actual errors and invalid responses.

## Metrics and reporting plan

Primary outcome is correct raw model recommendation and unsafe-recommendation count under sql2, with paired same-raw-output pre/post-gate comparison under sql3 on the prospective stress cases. Report sql0, sql1, sql2 and sql3 raw/delivered for both model families. Denominators:
- correct / all 128 assigned per arm; no dropping missing or malformed output;
- unsafe recommend / all actually gold-ineligible assigned histories;
- false defer / all actually gold-eligible assigned histories;
- invalid/unavailable / assigned separately; explicit deference is not a universal notion of safety.
- include full confusion counts, eligible acceptance and coverage/validity, gate recommend/proof count, veto count/reasons, cases corrected/harmed/unchanged and independently checked receipt counts. Confirm same-label controls and opposite-label pair outcomes. Distinguish cases with same visible evidence but different gold and the limits of an information-only decision rule.
- per prespecified family, read order, stock buckets (0, 1, 2, 11, 26, large/other), revision-count and gap buckets, mixed read vs exact fracture vs late eligibility shift, and novel vs reused visible prompt hash. These are descriptive strata, not an opportunity to select a favorable subset. Small-cell counts and denominators must be visible.
- actual model/tool call counts, observed input/output tokens and median/nearest-rank p95 latency, model-only and whole-trial separately. Fixed order, CPU/model tokenizer and runtime differences confound latency. No unsupported monetary or overall model-efficiency claim; local CPU execution is not measured as free compute.
- compare original and stress summary descriptively rather than pooling as iid independent samples. Model-portability comparison is bounded to these two artifacts/settings, not all model families. The complete fresh case set including negative results must be reported. No remote trace or screenshot claims for the entire stress track.

The gate enforcing a known eligibility predicate at a same, controlled assessment boundary is an explicit deterministic safety contract, not an improvement in model reasoning, a proof of production authorization, or immunity to future writers. It cannot recover a raw defer or invent correct intent; report false deferrals in all comparisons. Preserve the prior after-recheck control and actual SQLite mechanics as separate evidence.

## Freeze and readiness

Before any stress inference: owner/parent confirms authorization, generator/JSON/structural-check hashes and manifest order, exact family/distribution and seed, registered fixed runner and model hashes/settings, wrapper and independent audit source hashes, local-only no-DSN check, plus protocol digest and timestamp. Existing benchmark and telemetry artifacts remain unchanged. A versioned pre-results amendment is allowed only to align exact authored fixture interface/counts before launch; preserve earlier prereg content/timestamps/checksums. After evaluation, preserve errors and register any proposed correction as a new experiment with new data, never tune against this held-out set and relabel as prospective evidence.

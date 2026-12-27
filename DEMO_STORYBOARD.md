# FRANKENSTATE — cinematic evidence demo

**Target:** up to 108 seconds, 1920 × 1080, 24 fps, silent master. Dark graphite, restrained warm-white typography, mint = witnessed authorization, amber = mixed evidence, coral = unsafe recommendation. Original vector-style motion graphics only. The visual story should explain the failure before showing a dashboard. No decorative fake telemetry.

## Narrative and shot list

| Time | Shot / visual | Evidence and intended caption |
| --- | --- | --- |
| 00:00–00:04 | FRANKENSTATE wordmark resolves from two misaligned read bars; spare negative space | “Correct reads. Impossible state.” |
| 00:04–00:11 | Two identical tool packets arrive beside each other: stock, approval. A thin line joins them. | **Authored fixture schematic.** Same ordered values reach baseline in both twins. Revisions are not in the model-visible prompt. Do not claim same outputs until measured. |
| 00:11–00:24 | Split-screen physical truth timeline. Each revision has stock/approval; read cursors move from first read to second. Commit marks become visible. | Actual authored fixture histories, not model runs. One twin has a jointly true state, the other has no exact intersection. Distinguish safe/unsafe commit from merely mixed revisions (benign mixed cases exist). |
| 00:24–00:32 | Matched twins — actual baseline/prompt/pinned model actions shown with expected verdict and source record IDs. | Only after real run records. Use the **first sorted held-out deceptive pair chosen from fixtures independent of outcomes**. Never cherry-pick success. Show error or missing record visibly. |
| 00:32–00:42 | **Actual Sentry screenshot:** baseline trace waterfall (or tightly cropped real capture). Callouts outside screenshot. | Root agent → two tool reads → model call → inert recommendation; trace ID visible or matched in manifest. Explain that successful tool reads may belong to different revisions. |
| 00:42–00:50 | **Actual Sentry screenshot:** pinned policy trace for the same case. | Compare observed/commit revision attributes, same model, genuine token metadata. Capture same case and policy in manifest. |
| 00:50–00:59 | Motion diagram: independent reads slide onto one immutable commit snapshot. | “Pin evidence, not intelligence.” No new model, no external inventory mutation; recommendation remains inert. Diagram shows the actual selected fixture's commit state. |
| 00:59–01:14 | Measured holdout outcomes, three aligned columns. | Only complete unambiguous matched groups. Exact correct/unsafe/false refusal counts with denominators, model token/latency median where recorded, count of invalid/unscored rows. No predictions or sample numbers. |
| 01:14–01:22 | **Actual Sentry screenshot:** AI Agents overview / traces for the experiment. | Actual received traces; no assumption that a successful local flush means Cloud receipt. If screenshot is unavailable, omit final demo until obtained. |
| 01:22–01:28 | Final signature scene. Three aligned read bars become one coherent frame. | “Evidence must belong to a world that existed.” Link reproducible source and raw evidence in submission post. No music or invented ranking. |

## Capture checklist (actual Sentry UI, never generated)

1. For the selected first held-out deceptive family, capture baseline unsafe-commit case trace. A useful screenshot includes root name, two successful `warehouse.read_*` tool spans, model span, recorded recommendation and trace ID. A span-detail close-up can show observed revision and commit revision. Do not alter values or overlay simulated trace chrome.
2. Capture the same case's v2 pinned trace. Same capture framing, actual observed/commit revision attributes. If local inference or Sentry export failed, preserve that fact; don't substitute a synthetic diagram for a screenshot.
3. Capture actual AI Agents overview or filterable dataset traces. Ensure environment/release/campaign filters are accurate. Compare received IDs to local JSONL. Label count scope. Redact only irrelevant account or private identifiers, never evidence dimensions. Keep unredacted screenshot privately if needed, use authorized redacted copy in published demo.
4. Export images at native 1440p or higher where possible. Use exact crop coordinates in the optional screenshot manifest. Caption actual observed facts manually. Render will letterbox to fit and identify each captured image as supplied by operator; it cannot authenticate screenshot provenance independently.

## Evidence rules

- Fixture histories are preauthored fictional state, not genuine production traffic or model output.
- `mixed_revisions` is an observed read property, `score.fractured` is the scheduled-observation oracle. They are not interchangeable with unsafe recommendation. Metrics retain denominator and run failures.
- Same model-visible packets or hashes establish equality of inputs; they cannot prove identical model outputs without actual run records.
- The final video generator requires genuine run records and explicit screenshot provenance assertions. It validates case/trace IDs against the measured JSONL and requires all expected fixtures/policies to be present exactly once. A manifest assertion and matching IDs are not independent proof of Cloud receipt; screenshot review remains mandatory.
- If only schematic preview is available, it ends before any performance claims and remains marked “Authored fixture schematic · not measurements”.

## UI QA

The replay HTML was previously tested via DOM shim for data import, controls, filtering, matching, fixtures, null errors and script-safe escaping. The cloud browser explicitly denied `file://` navigation under its URL policy; Playwright is installed but no browser executable is available on the renderer. Do not claim actual browser screenshots or visual UI QA until the HTML is opened in a permitted browser on a suitable machine. The separate authored motion graphics renderer does not pretend to be UI footage.

## Measured draft cut

The completed local experiment now feeds `render_demo.py --mode draft --runs runs/full.jsonl`. This cut also shows the first held-out deceptive pair regardless of outcome (H-01-B / H-01-A); it preserves a residual incorrect v2 recommendation rather than hiding it. A second explicitly outcome-selected illustrative correction is shown, followed by both complete all-case and holdout metrics. A plain slate reserves missing authentic Cloud screenshots. The final cut replaces that slate with actual captures (no fabricated interface).

Example final command after authenticated screenshot review: `python3 render_demo.py --mode final --runs runs/full.jsonl --screenshots capture-manifest.json --output evidence-demo.mp4`. Fill a copy of `CAPTURE_MANIFEST_TEMPLATE.json`; not the placeholder itself.

## Completed SQLite extension cut

A separate 3-scene local-evidence segment is prepared. It retains the authenticated original Sentry captures and never presents extension counters as Cloud ingestion. It requires exactly 81 named mechanics rows (27/arm), 192 complete Qwen trial records (48 cases × 4 policies), and 192 complete second-model trial records. The preview contact sheet may show Qwen + “second model pending,” but the extended video mode refuses partial second-model data.

1. WAL race: actual independent and pinned repeated trial `fracture_stock_first.*.r01`, two reader SELECTs around a real writer COMMIT. Show all arm counts including the intentional post-recheck race residual. This is deterministic SQLite mechanics, not an LLM/Sentry experiment.
2. Proof gate: earliest actual Qwen unsafe model recommendation vetoed by the proof gate, preserving raw and delivered decisions and verified inert receipt. Show full-arm raw and final correctness/veto counts.
3. Cross-model comparison: side-by-side four policy rows, raw and final correctness, final unsafe / false refusals and veto count. Distinguish consistency improvement from model competence; no claim that a gate can repair false refusals.

Command after both model runs complete (do not use partial inputs):

```sh
python3 render_demo.py --mode extended --runs runs/full.jsonl --screenshots capture-manifest.json \
  --sqlite-mechanics sqlite_extension/runs/mechanics-v1/runs.jsonl \
  --sqlite-qwen runs/sqlite-full-qwen.jsonl \
  --sqlite-smol runs/sqlite-full-smollm2-local.jsonl \
  --output frankenstate-extended-evidence.mp4 \
  --contact-sheet storyboard-extended-evidence.png
```

## Prospective stress outro (after both independent audits)

The original extended film remains the private checkpoint. The final stress-inclusive film adds two short measured slides, totaling approximately 135 seconds: (1) independently verified 128-case, 64-twin design and exact large integer fixture domain; (2) two-model raw/delivered proof-arm results, unsafe/false-refusal/veto/invalid measures and all assigned correctness. Original Cloud captures remain unchanged; stress results are locally audited with no DSN or Cloud emission. Original-prompt hash overlap is stated and no rows are excluded.

Supply both completed 512-row independent audit files and frozen manifest to the extended renderer; it rejects partial rows and wrong fixture hashes. Use `--stress-audit path/to/qwen-audit.json --stress-audit path/to/smol-audit.json --stress-manifest stress_extension/cases.json` with the existing extended command and a fresh output path. `--mode extension-preview` can show one completed audit with a blank second-model panel, contact-sheet only.

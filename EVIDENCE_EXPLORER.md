# Offline FRANKENSTATE Evidence Explorer

Open `frankenstate-evidence-explorer.html` directly using an ordinary browser on a suitable authorized computer. It is a standalone read-only HTML file with no CDN, external requests, analytics, or account login. The five original operator-reviewed screenshots are embedded as intact JPEG bytes. The CSP blocks network connections.

Views: **Overview** (model-vs-delivered comparison and assigned denominators); **Trial Explorer** (search by case, twin, trace, policy, semantic tag or exact stock/revision; per-trial receipts, proofs, state history, raw supplied records); **SQLite Mechanics** (81 separate deterministic actual WAL experiments, writer/reader event logs); **Sentry Evidence** (original 144/432/720 visible aggregate counts and exact sample captures); **Integrity & Limits** (hash ledger, audit scope, optional stress summary).

## Rebuild the original explorer

```sh
python3 build_evidence_explorer.py
python3 test_evidence_explorer.py
node test_evidence_explorer_dom.js
```

The default embeds all 528 original and SQLite model trial records and their local source checksums, 81 mechanics records, independently audited proof/read fields where available, and authentic screenshots. It does not invent unfinished stress results.

## Rebuild after both prospective stress audits finish

```sh
python3 build_evidence_explorer.py \\
  --stress-audit audit/stress-qwen-independent-audit.json \\
  --stress-audit audit/stress-smollm2-independent-audit.json \\
  --stress-runs runs/stress-qwen-local.jsonl \\
  --stress-runs runs/stress-smollm2-local.jsonl \\
  --stress-manifest stress_extension/cases.json
node test_evidence_explorer_dom.js frankenstate-evidence-explorer.html
```

Use the actual completed audit filenames. Each stress audit must record status `verified`, exactly 512 assigned/verified rows, unique case/policy identities, the local-only telemetry status and a matching frozen fixture hash. Optional raw stress logs are matched by SHA-256 to the audited run files, enabling actual receipt and SQL-event drilldown. If only an audit JSON is supplied, do not infer receipts missing from the audit row. An incomplete/unverified audit is rejected, not represented as an experiment. The original + SQLite + two completed stress campaigns comprise 1,552 model trial records, separate from 81 deterministic mechanics runs; do not call these aggregate Cloud receipts.

## Exact integer preservation

Python's arbitrary-precision JSON parser reads the original input exactly. The presentation serializer recursively converts **integer values beyond ±(2^53−1)** to their exact base-10 decimal strings before JSON is embedded. All safe counters and booleans preserve their type. It neither mutates nor rewrites raw experiment files. Browser search and detail rendering use these encoded strings without Number coercion, parsing, sorting by numeric history value, or arithmetic on history values. The original source file SHA-256 digests are embedded. Tests include `9007199254740993` and `9223372036854775806`, every unsafe-range stock/revision value in the frozen stress fixture manifest, and an in-memory DOM exact-value display/search check.

## Verification and scope

The builder reconciles measured rows to fixed fixture/policy identities, independent audit raw/delivered actions, source digests, original proof-status scope and screenshot checksums. The optional stress loader requires complete independent audit outputs and local-only telemetry. The assigned denominator includes invalid outputs, which are reported explicitly rather than silently treated as safe. The Sentry tab distinguishes the original captured aggregate (144 agent runs, 432 tool calls, 720 spans) from selected exact trace examples; it does not claim a per-run reconciliation or any later remote ingestion. Zero unsafe decisions can coexist with all-`defer` failure: compare raw model and delivered scores and false refusals.

Offline Python and DOM-shim tests passed; a real browser screenshot/keyboard/assistive-technology review is blocked on this machine (cloud browser rejects file URL by policy, installed Playwright browser executable missing). The UI does not pretend to be a screenshot of Sentry; images in the Cloud gallery are the genuine supplied captures. No production-safety, real fulfillment, or financial impact claim is made.

# Private FRANKENSTATE review checkpoint

This is an interim **private review artifact**, not an upload, registration, submitted entry, publication, or claim of award. The original, frozen benchmark and completed SQLite extension are included. No incomplete stress experiment has been included. The two article documents `DRAFT_SUBMISSION_TIGHT.md` and `DRAFT_SUBMISSION_V3_FULL.md` are explicitly **drafts**, retained for review and revision. Root `README.md` is current evidence guidance; the original planning README is preserved byte-for-byte in `README_PLAN.md` with its checksum in `README_SHA256SUMS.txt`.

- Original Qwen benchmark: 144 completed attempts.
- SQLite Qwen: 192 completed attempts; local SDK flush does not itself prove cloud receipt.
- SQLite SmolLM2: 192 completed attempts, **local-only** (no verified cloud trace export for these rows). The independent comparator and negative preflight outcomes are preserved as recorded.
- Real controlled SQLite mechanics companion: 81 trials, not LLM inference. Original synthetic DBs are excluded; observed records/DB digests and regeneration/verification code are included.
- Reviewed visual evidence: the five Sentry captures, their manifest/checksums, and the reviewed 114-second original evidence film `frankenstate-extended-evidence.mp4`. Sentry proof boundaries are documented in `audit/SENTRY_EVIDENCE.md`; screenshot evidence does not imply verification of every trace.

The local semantic trace lens classifies all 528 model-run records in `audit/semantic-summary-all.json` and `audit/semantic-diagnostics-all.jsonl`; this is post-hoc diagnostic analysis, not another set of model runs.

This archive excludes weights, native inference/runtime binaries, environment/dependency caches, model-server logs, local database files, credential/config files, unreviewed media and unfinished cloud attempt artifacts. See `OFFLINE_SETUP.md` for offline tests, optional model acquisition, licensing and reproduction commands. A later final release can add a separately registered, independently verified stress experiment with new explicit paths and digests.

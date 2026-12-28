# Public judge edition

Deployed at https://frankenstate-judge-2026.vercel.app/ on 28 December 2026. This is the separately sanitized, static judge edition; no raw measured telemetry, dashboard exports, credentials or private Sentry URLs are included in its 13 deployment files. The primary repository stays private. The film combines previously recorded actual Qwen inference and redacted native Sentry screenshots with offline replay; the public inspector and downloadable toolkit are synthetic samples, not a live model or full raw evidence archive.

Verification before handoff: every public asset returned HTTP 200 and matched local SHA-256, video bytes 0–1023 returned HTTP 206, anonymous Chromium and WebKit both passed case and holdout controls, synthetic evidence removal, 118-second video seeking/playback and English captions. Local browser checks also passed at widths 1366, 390 and 320. The public media was reviewed using screenshot masks and sampled/transition OCR, not exhaustive identity proof for each pixel.

DEV.md is the submission draft with verified HTTPS links. It was saved unpublished in the owner's DEV account with the required sentrychallenge tag, cover and explicit AI disclosure; publishing remains the author's decision.

Only deploy the site subdirectory, never this parent directory, the larger private repo, or any private review/evidence archive.

# Replay accessibility review

## Checked

- Actual replay logic tested on no-data, unit-only, real-schema, mixed-policy and manifest mismatch paths using a local DOM shim. Labels and status text distinguish raw model decisions, mixed observed revisions, scheduled fixture oracle, errors, missing trace IDs, and authored state history.
- Contrast calculation against elevated graphite `#1d252b`: muted 5.08:1, subtext 7.54:1, main text 13.15:1, mint 10.54:1, amber 9.69:1, coral/red 7.32:1, blue 7.71:1. These palette pairs clear WCAG AA's 4.5:1 normal-text contrast threshold. This is not a full audit of every actual composited state.
- Input controls have explicit labels. Buttons and selects are keyboard-accessible. Focus outlines are visible. A skip link bypasses the title area. Metrics and timeline cards contain textual numbers and verdicts rather than color-only signals. The horizontal timeline is now a labeled, keyboard-focusable scroll region; recorded read cards name field, revision and value. Small trace labels were enlarged.
- CSS includes a narrow-screen overflow strategy for aligned revision columns, unified card stacking and reduced-motion behavior. All text rendering uses `textContent`; embedded JSON escapes HTML script delimiters. No external CDN.

## Blocked checks

Trying to open the generated local HTML in the configured cloud browser failed because `file://` URLs are expressly blocked by its browser URL policy. The installed Playwright runtime has no Chromium/Firefox browser executable, and `/usr/bin/chromium` is a wrapper whose underlying binary is missing. No attempt was made to bypass that restriction. A real browser screenshot, mobile layout inspection, keyboard tab traversal and screen-reader verification are therefore **not** claimed. Perform those checks in an authorized browser on a suitable machine before publication.

The cinematic contact-sheet images are separately authored diagram/video frames; they are not browser screenshots or substitutes for interactive replay verification. The Sentry screenshots linked in the capture manifest are actual supplied operator-reviewed captures.

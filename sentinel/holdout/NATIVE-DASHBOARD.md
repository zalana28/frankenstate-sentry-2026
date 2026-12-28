# FRANKENSTATE — native Sentry holdout evidence

Private owner review only. Created 28 December 2026, around 13:48 WIB. No publishing, project settings, telemetry, or old dashboard changes.

**New native Sentry dashboard:** [FRANKENSTATE | Sealed holdout A/B](https://zalana.sentry.io/dashboard/11265932/?end=2026-12-28T06%3A13%3A59&project=4512670911102976&start=2026-12-28T06%3A06%3A00&utc=true)

Project: frankenstate. Absolute historical window: 28 Dec 06:06–06:13:59 UTC (13:06–13:13:59 WIB). Separate from existing 17-widget Decision reliability dashboard. Twelve widgets saved and visually reloaded, with three headline live numeric KPIs (11, 17, 48). Exact time window is important; the broad 24-hour aggregate returned different span counts and is not used as proof.

## Verified native Sentry view

| Metric | A: later check | B: preflight check |
|---|---:|---:|
| Agent roots | 48 | 48 |
| Final recommend, eligible cohort | 11/24 | 17/24 |
| Final defer, eligible cohort | 13/24 | 7/24 |
| Final defer, ineligible cohort | 24/24 | 24/24 |
| Raw recommend, ineligible cohort | 17/24 | 23/24 |
| Model calls | 48 | 48 |
| Model usage (archive exact; UI rounds) | 5,362 tokens | 5,371 tokens |
| Native p50 chat duration | 2.05 s | 2.10 s |
| Native indexed spans | 480 | 501 |
| Native tool spans | 219 | 233 |
| Stale-guard retries | 21 | 28 |

Cohort membership comes from the sealed manifest's case IDs, not fictional Sentry truth attributes. The separate ledger evaluator scores 35/48 vs 41/48, zero final unsafe in both, 7 eligible misses in B. ID/parent/log/receipt reconciliation is based on the archived audit; the native dashboard shows precisely scoped counts that agree with the archive. 981 spans total, 96 decision logs in verified exports, 221 receipts checked separately. The no-model D control matches all 48 B final and raw decisions. None of this establishes production safety or cheaper total execution.

## Native individual trace links (owner sign-in required)

- [S-086 A (baseline refusal)](https://zalana.sentry.io/explore/traces/trace/3e85dcee19e947f1a3b4f8e8c5ff97c3/?node=span-bcff3f5bb96cea17) — opened live, root attributes: proposal defer, final defer, preflight false, commit revision 4.
- [S-086 B (recovered order)](https://zalana.sentry.io/explore/traces/trace/1a78b19b95184b7dbbb388b8d97e891d/?node=span-b1de6ec871c5d8f0) — opened live: proposal recommend, initial stale_revision, retry_action recommend, retry_reason verified, final recommend, verified revision 2, commit and retry revision 4. Waterfall shows preflight_stock before chat, then verify, transaction, retry snapshot, retry, audit.
- [S-093 B (honest remaining failure)](https://zalana.sentry.io/explore/traces/trace/fceb89ee24c748a78df5f81e44a72cdf/?node=span-8f4acf8f32663ef3) — opened live: proposal recommend, first stale_revision, retry_action defer, retry_reason stale_revision, final defer, verified revision 2, first commit revision 3. The archived ledger explains the later revision change.

## Suggested copy for the article (only if user approves publication)

> In Sentry I built a separate native dashboard for the sealed holdout, scoped to the exact run window. I filtered the 24 independently labeled eligible histories and counted the recorded final decisions separately for each arm: 11 accepted before the timing change, 17 after. All 48 ineligible arm-cases deferred. The same dashboard shows the cost of that gain: 219 to 233 tool spans, 21 to 28 retries, and 48 model calls per arm. Its 480 + 501 indexed spans agree with the independently reconciled export. The paired live trace for S-086 shows the preflight read, model and both receipts; S-093 shows the remaining double-expiry failure. This is a prospective internal synthetic study, not a production guarantee.

For a judge-facing image, capture the dashboard with the UTC interval and 11 / 17 / 48 at the top, then a second image with the native S-086 and S-093 waterfalls. Share only approved sanitized images or recorded video; raw private dashboard/trace links need account access and are not substitutes for a public demo. Do not publish this private note or expose credentials. 

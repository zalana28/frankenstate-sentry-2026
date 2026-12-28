# FRANKENSTATE · Sentinel

[Download the private review ZIP](Frankenstate-Sentinel-Privat.zip?raw=1) and extract it, then open `Preview.html`. The [1:58 investigation](story/Frankenstate.mp4?raw=1), [transcript](story/Walkthrough.md) and [draft source](story/DEV.md) are in English. Relative paths in the draft resolve inside the extracted ZIP. No public site or DEV publication is configured.

### New schedules

Open **Recovery → Holdout** to compare the 48 matched histories in [blind-01](holdout/PROTOCOL.md). The [draw](holdout/lock.json) was committed before the 96 local model calls. Sentry returned 981 spans, 885 child links and 96 logs. Compare S-086 (recovered) and S-093 (expired twice), or filter the seven missed orders.

### What to inspect

Select **Inspect S-036** in the preview and expand **See S-036 in Sentry**. Open the before and after images to compare full timing bars. See **Dashboard** for the original six counters and all 17 saved widget results. Compare S-036 and S-048 under **Timing**, then follow **Diagnose** into the [local inspector](adopt/README.md). Try **Load 24 decisions** or open an Explore JSONL. Download [Toolkit.zip](integration/Toolkit.zip?raw=1) to run the guard and the optional release check in a new project.

1. Open **Sentinel**. On D-01-B choose **Check approval** and see why it cannot settle eligibility. Replay and **Check stock**. Lower the read budget to test how many of the 48 orders can be resolved. These values come from archived Sentry exports.
2. Open **Decision Lab**. Try **Recommend both**, **View Sentry spans**, then **Read at decision time** and **Inspect full prompts**. One byte changes B’s answer. The score comparison shows why a warning alone tops out at 30/48 on this particular set of identical prompt pairs.
3. Open **Pilot**. S-009 loses the last unit after verification. S-011 loses permission, then regains it. **Replay one recheck** shows what a fresh proof would recover. **Missing spans** points to S-021, a valid receipt with incomplete remote read evidence. Expand the raw log and span tree to compare the two checks.

### What actually ran

| Cohort | Evidence | Interpretation |
| --- | --- | --- |
| Archive | 144 calls, 720 exported spans, 576 direct child links | 28 → 30 → 45 correct per 48. Three unsafe recommendations remain after the read repair. |
| Historical field replay | 36 selective rereads instead of 47 stale fields or 96 full rereads | Rule-only simulation at fixed truth. This is not a measured time saving. |
| First paired pilot | 24 genuine local Qwen calls. 198 of 206 local span IDs in Sentry plus 24 matching logs. | Unsafe proposals 12 → 4 → 0. The final guard kept 4 of 8 eligible cases. |
| Hypothesis | Replayed the six stale receipts in a new SQLite file | 22/24 correct with six eligible retained in simulation. |
| Before the delivery fix | 24 further Qwen calls on the same schedules. 204/218 spans, 30/30 writes and 24/24 logs matched in Sentry. | 10 → 18 → 20 → 22 correct. Six retries recovered S-035 and S-047. S-036 and S-048 stayed deferred. |
| Delivery test | 24 fresh Qwen calls, 218/218 Sentry spans, 194/194 child links and 24/24 logs. | All 14 targeted reads arrived with fresh IDs. Same decisions, same tokens and same two misses. |
| Regression confirmation | 24 fresh Qwen calls, 218 spans, 24 logs, 30 receipts. 2 refreshes before inference, 12 during verification. | 12 → 20 → 22 → 24 correct. All eight eligible cases retained. No unsafe final action. |
| Prospective holdout | 48 distinct histories, 96 Qwen calls, 48 rule controls | Correct 35 → 41, eligible kept 11 → 17, unsafe final 0 → 0. Nine extra tokens, seven more field refreshes and seven additional retries. The rule matched B. |

The [frozen plan](PLANS.md) and [schedules](schedules.json) are in commit `d193af3`. The fixes to restrict unrelated SDK spans, check initial state writes and check replays of existing receipts were completed after the pilot began. The original batch was manually instrumented and sequential. The additional checks were exercised locally. See the [independent review](AUDIT.md) and [replay guide](KIT.md).

### Evidence boundary

Sentry Explore export 331635 had 198 distinct span IDs. The unfiltered project view for one hour showed the same count. Its additional download 331636 was limited to 100 rows and supplied no extra IDs. It is excluded from the analysis. Logs export 331637 contained 24 rows, 14 warnings and 10 informational records. `audit_export.project_logs` keeps decision fields and drops account and infrastructure fields. No DSN is bundled. S-014, S-020, S-021 and S-022 each lack two initial read spans in the 198-row export. The project reported eight `missing_dsc` rejections in that time window. The count does not identify the rejected IDs. `--require-complete` exits 2 on this archive.

The [delivery check](confirm/README.md) compares the original confirmation (Explore exports 331814 and 331839) against a new run. The 14 initial reads missing from the original seven traces remain absent. On the new run, Sentry returned both reads from every affected case. The local manifest verifies coverage. An ordinary user export alone cannot establish whether any span was lost.

The [private Sentry dashboard](https://zalana.sentry.io/dashboards/11264836/) covers the experiment window on 28 December 2026, 04:04–05:06 UTC. We checked all 17 saved widget results against Explore. **Recovery** includes an offline snapshot. `Sentry-dashboard.json` is a separate portable template for the dashboard API. Select your own project, environment and time interval before using it.

The local monitor (`monitor.py`) can follow a running journal with `--follow path/to/journal.jsonl`. It prints interventions and failed checks. Sentry logs record a warning for a changed decision. No notification or external alert rule is created.

### Verify and rebuild

Use FFmpeg for the native trace crops, Node.js 20+ for the release check, Python 3.12, `sentry-sdk==3.1.0` for the in-memory integration tests, Markdown for the preview and Playwright with Chromium and WebKit for the browser checks. Run from the repository root.

```sh
python3 -B -m unittest discover -s sentinel
python3 -B -m unittest discover -s experiment
python3 -B sentinel/independent.py
python3 -B sentinel/research.py --check
python3 -B sentinel/verify_pilot.py
python3 -B sentinel/audit_export.py
python3 -B sentinel/confirm/evaluate.py --strict
python3 -B sentinel/confirm/timing.py
python3 -B sentinel/confirm/delivery.py
python3 -B sentinel/confirm/retry_race.py --check
python3 -B sentinel/holdout/judge.py
python3 -B sentinel/holdout/verify.py
python3 -B sentinel/holdout/test_evidence.py
python3 -B sentinel/adopt/verify.py
python3 -B sentinel/package.py /path/to/fresh-review
python3 -B sentinel/stage_web.py /path/to/fresh-review
python3 -B sentinel/final/web_qa.py /path/to/fresh-review/Frankenstate-Sentinel-Web.zip /path/to/shots
python3 -B sentinel/final/qa.py /path/to/fresh-review/Frankenstate-Sentinel-Privat.zip /path/to/shots
python3 -B sentinel/check_package.py /path/to/fresh-review/Frankenstate-Sentinel-Privat.zip
python3 -B sentinel/ui/verify_ui.py /path/to/fresh-review/Frankenstate-Sentinel/Sentinel.html
python3 -B submission/src/tests/qa720.py /path/to/fresh-review/Frankenstate-Sentinel
```

Both films are included. Rebuild the main film with `python3 -B sentinel/story/cut.py` and the separate short tour with `python3 -B sentinel/film.py` after building the local pages. The main film includes a shortened excerpt of the original local model recording and native Sentry captures. Its nine chapters and 26 cues have an English transcript. Browser executables can be set via `FRANKENSTATE_CHROMIUM` and `FRANKENSTATE_WEBKIT`.

The optional web ZIP is a local staging artifact. It includes the demos, article preview, media, dashboard template and three downloadable kits with code and synthetic trace identifiers. It excludes uncropped captures, the private repo, competitor analyses and the draft source. Nothing is deployed. After permission to host the intended files, run `python3 prepare-dev.py APPROVED_HTTPS_DIRECTORY` from the extracted private review folder. It rewrites 29 local references and keeps publication off. Verify all links anonymously on the actual host before posting. Use `Cover.png` for the article cover.

A fresh inference run is optional and never needed for the checks. With the original local llama-server and Qwen2.5-1.5B-Instruct Q4_K_M file available, use `FRANKENSTATE_MODEL_THREADS=4 FRANKENSTATE_MODEL_MAX_TOKENS=12 python3 -B sentinel/pilot.py --mode memory --out /path/to/new-run`. Set `FRANKENSTATE_LLAMA_SERVER_BIN` and `FRANKENSTATE_MODEL_PATH` to their locations. The measured file's SHA-256 was `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e`. A new run can differ. The optional live setting sends synthetic telemetry to the configured Sentry project, so use a separate batch window and keep it off when reviewing.

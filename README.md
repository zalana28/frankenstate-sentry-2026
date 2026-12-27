# FRANKENSTATE · Sentinel

**Both tools told the truth. Sentry showed why my agent was wrong.**

An agent saw five units in stock and an approved order. By the time approval arrived, stock was zero. The agent combined two successful reads into a state the warehouse never had.

[**Download the latest private demo**](sentinel/Frankenstate-Sentinel-Privat.zip?raw=1) · [38-second intro](sentinel/story/Intro.mp4?raw=1) · [Inspect the pilot and its limits](sentinel/README.md) · [Check the original 720 spans](submission/Sentry-720-Privat/Hasil-verifikasi.md)

Extract the ZIP and open `Preview.html` for the article, `Sentinel.html` for the 48-order interactive replay or `Pilot.html` for the separate transaction experiment. No credentials, setup or model download are required.

**New in Sentinel.** A rule replay resolves 48 archived cases with 36 extra field reads. In a separate 24-call pilot, four recommendations that were supported at verification became unsafe before the write. SQLite blocked all four and also deferred two eligible cases. A one-retry simulation recovered the two. The pilot inspector distinguishes 198 exported spans from eight local-only reads. All 24 decisions have matching Sentry logs.

## Follow one order in Decision Lab

1. Select **Recommend both** and **View Sentry spans**. Order B had five units at revision 1004. Approval arrived at revision 1005.
2. Hide the stock span. The diagnosis is withheld when the evidence is incomplete.
3. Restore the span, then select **Read at decision time** and **Inspect full prompts**. For B, changing one byte in a 392-byte prompt flips the recommendation to defer.

![Sentry read spans for D-01-B before and after pinning the revision](submission/Frankenstate-720/screenshots/frankenstate-D-01-B-reads.png)

## Why a warning hit a ceiling

Across 48 synthetic orders, 18 pairs share identical warning prompts but need opposite decisions. A deterministic rule using only those prompts can score at most **30/48**. Fix the six agreeing pairs and **262,144** assignments tie for that score. Only one avoids every unsafe recommendation, and it misses 18 eligible orders.

| Policy | Correct | Unsafe recommendations | Eligible orders missed |
| --- | ---: | ---: | ---: |
| Separate reads | 28/48 | 20 | 0 |
| Add a warning | 30/48 | 16 | 2 |
| Pin both reads to the decision revision | **45/48** | **3** | **0** |

The simulator knows the decision revision in advance. In a separate SQLite experiment on 128 new synthetic orders, a guard blocked 12 unsafe recommendations, kept 63 valid ones and missed one eligible order. No real orders were placed.

## Reproduce the findings

The [three Sentry exports](submission/Sentry-720-Privat/exports/) describe the same **720 unique spans**. Each of the [144 original traces](submission/Sentry-720-Privat/144-trace.csv) contains one agent span and four direct children. The original [experiment log](experiment/runs/full.jsonl) stores trace IDs. Sentry supplies the full span IDs and parent links.

From the repository root with Python 3.10+ and Node.js 18+ run

```sh
python3 -B submission/src/compile720.py
cd submission/evidence
python3 -B test720.py
python3 -B reproduce.py
node check.cjs
python3 -B receipt.py
```

[Full walkthrough](submission/Frankenstate-720/Frankenstate.mp4?raw=1) · [Evidence guide](submission/evidence/README.md) · [Build and test](submission/src/README.md) · [Experiment code](experiment/)

**Private review only.** This repository includes raw trace identifiers, experiment logs and an unpublished DEV draft. Use the Sentinel bundle linked above for local review. No deployment is configured here.

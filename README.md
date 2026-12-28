# FRANKENSTATE · Sentinel

**Three units were in stock. Why did my agent say no?**

The Sentry waterfall for S-036 shows a 0.41 ms stock refresh after a 3.52-second model call. Qwen had already turned the order down. Moving that read before inference recovered the order. The same change saved a booking in S-048.

[**Download the latest private demo**](sentinel/Frankenstate-Sentinel-Privat.zip?raw=1) · [Watch the 1:58 investigation](sentinel/story/Frankenstate.mp4?raw=1) · [Draft source with media in the ZIP](sentinel/story/DEV.md) · [Read the verification notes](sentinel/README.md) · [Private comparison of 100 entries](sentinel/review/Frankenstate-Audit-100.md) · [Check the original 720 spans](submission/Sentry-720-Privat/Hasil-verifikasi.md)

Extract the ZIP and open **`Preview.html`**. Select **Inspect S-036** and expand the original Sentry screenshots. Open either waterfall for native timing bars. Choose **Last unit** to see a retry after a failed transaction. In **`Try.html`**, load your own Sentry Explore JSONL or use the built-in sample. Each page works offline.

[Get the Python toolkit](sentinel/integration/Toolkit.zip?raw=1) · [How to add a guard](sentinel/integration/README.md) · [Inspect a trace locally](sentinel/adopt/README.md)

**48 new histories, drawn after the policy freeze.** In the **Holdout** section, compare S-086 with S-093. An earlier check kept 17 of 24 valid orders, up from 11. The final score rose from 35/48 to 41/48 with zero unsafe final recommendations. Seven eligible cases still failed. A rule given the same inputs matched all 48 updated Qwen proposals and final decisions. [Review the protocol](sentinel/holdout/PROTOCOL.md) and [the sealed draw](sentinel/holdout/lock.json). [Native Sentry holdout dashboard evidence (private)](sentinel/holdout/NATIVE-DASHBOARD.md). [Public judge demo](https://frankenstate-judge-2026.vercel.app/) · [Sanitized release and verification](sentinel/public-judge/README.md).

**Known cases only · 24/24 correct.** Moving two existing refreshes before inference let Qwen see three available units instead of a stale zero. The guard retained all eight eligible cases and stopped all 12 unsafe proposals. Sentry returned **218/218 spans and 24/24 logs**. Both runs used 24 calls and 14 field refreshes. This is a regression check on the same 12 synthetic schedules in two domains.

Start with **Recovery → Timing**. Switch between S-036 and S-048 to compare the actual prompts’ observations, tool IDs and decisions. Run `python3 sentinel/confirm/timing.py` from the evidence kit for an independent comparison.

[Open the private Sentry dashboard](https://zalana.sentry.io/dashboards/11264836/) · [Verify delivery offline](sentinel/confirm/README.md)

Open **Recovery → Delivery** to compare the 14 reads missing from the earlier export with their fresh IDs. The dashboard snapshot contains 12 measurements and five tables. The earlier delivery test deliberately exercised the SDK timer. The third confirmation has no deliberate waits. These timings do not estimate production throughput.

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

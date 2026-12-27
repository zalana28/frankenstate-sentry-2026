# FRANKENSTATE
**A read-consistency experiment for an AI warehouse advisory agent**

> Research prototype for the Sentry Agent Tracing Challenge, December 2026. This project uses fictional warehouse records. The agent only makes read-only recommendations. It cannot execute any release, shipment, payment or production database operation.

## The experiment

Independent services can each return successful reads while the combined data never described one coherent moment. FRANKENSTATE constructs paired histories in which the same unversioned facts mask different authoritative warehouse states. The experiment compares a conventional reader, a prompt-only caution, and a pinned-snapshot evidence path using a real local model.

| Policy | Available evidence |
|---|---|
| baseline | Independent, unversioned reads |
| prompt-only | The same reads, plus caution in the decision prompt |
| pinned snapshot | Both reads at the same authoritative revision; provenance recorded in telemetry |

The 48 synthetic cases (24 twin pairs; 24 development and 24 held-out cases) are scored against an independent oracle. The experiment isolates evidence quality from whether individual tool calls report success. It is **not** a comparison of production database replication, arbitrarily strong snapshot guarantees, or all possible AI agents.

Read [PREREGISTRATION.md](PREREGISTRATION.md) before running empirical evaluation. A pre-registered hypothesis is not a measured result.

## Reproducing the study

The fixture generator and oracle are in [fixtures.py](fixtures.py); [FIXTURES.md](FIXTURES.md) specifies construction and labels. [agent.py](agent.py) is the runner, [tracing.py](tracing.py) instruments actual runs, and model.py provides the local inference backend.

Once the frozen local model is configured, run:

```bash
python agent.py --split all --policies v0 v1 v2 --out runs/full.jsonl
```

The output refuses overwriting existing observations; use `--resume` only to continue missing cases with the same frozen configuration. Test doubles belong strictly to unit tests, not the benchmark. Configure a real locally available, authorized model and keep its artifact ID, backend version and generation settings fixed; keep final configuration frozen before the held-out evaluation, then preserve all results and hashes.

Sentry connectivity is optional for local development but **required for contest submission**. Configure the Sentry SDK only with the user's authorized DSN supplied via the environment; keep credentials out of source, shell transcripts, screenshots and trace payloads. Synthetic identifiers and provenance only; no real warehouse/customer records. Enable tracing for actual agent runs, model calls, tool calls and usage. Inspect the Sentry Agents dashboard for accepted model/tool spans and usage attributes; SDK flush alone is not confirmation.

## Results

Pending actual model inference and independent scoring. No accuracy, safety, latency, token or monetary claims are currently made. Remote Sentry receipt is not yet verified. See the eventual run artifact with case-policy outcomes, missing/failed runs, exact configuration and counts. The public demo and DEV submission are not yet published.

## Limits

- Constructed cases, not an observed production defect; no real operational changes.
- Demonstrates a bounded information/evidence problem. More cases, runtime validation and real multi-service testing are necessary for wider claims.
- Any cost estimates are separate from measured usage and local compute expenses.
- Source attribution and actual AI-assisted contribution will be documented; no borrowed contest implementation is implied. 

## Challenge

Official contest: https://dev.to/challenges/sentry-2026-12-02
Deadline in Indonesia (WIB): 28 December 2026, 14:59. [Contest rules](https://dev.to/page/sentry-2026-12-02-contest-rules) and [general rules](https://dev.to/page/official-hackathon-rules).

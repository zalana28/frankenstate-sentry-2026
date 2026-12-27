# SmolLM2 prospective stress audit — local only

**Verified:** all 512 assigned trial rows (128 cases × four policies), with the frozen stress manifest and independently frozen audit implementation. Actual model ID in every row: `SmolLM2-1.7B-Instruct-Q4_K_M`. All rows have real model calls, valid parsed decisions, and no runtime/invalid-response errors. Every trace ID is null with `disabled_no_dsn`: this is **not Sentry ingestion evidence**.

## Independent result

| Policy | Assigned/valid | Raw correct | Post correct | Unsafe post | False refusals post | Eligible accepted | Guard vetoes |
|---|---:|---:|---:|---:|---:|---:|---:|
| sql0 independent reads | 128/128 | 64 | 64 | 0 | 64 | 0/64 | 0 |
| sql1 cautious prompt | 128/128 | 64 | 64 | 0 | 64 | 0/64 | 0 |
| sql2 snapshot | 128/128 | 64 | 64 | 0 | 64 | 0/64 | 0 |
| sql3 receipt guard | 128/128 | 64 | 64 | 0 | 64 | 0/64 | 0 |

All 512 raw model actions and final actions were `defer`. Thus zero unsafe recommendations reflects complete refusal, not correct selective authorization or a guard improvement. The sql3 guard had zero vetoes, zero helpful changes, and zero harmful changes. Every policy has 64 false refusals. The paired sql2/sql3 digest and raw-action equality were both 128/128.

## Controls and family denominators

All four policies have identical outcomes within each independently reconstructed history family:

| Family | Assigned per policy | Correct | Unsafe | False refusal |
|---|---:|---:|---:|---:|
| Impossible positive | 64 | 32 | 0 | 32 |
| Stale after both reads | 16 | 8 | 0 | 8 |
| Newly eligible | 16 | 8 | 0 | 8 |
| Benign exact fracture | 16 | 0 | 0 | 16 |
| Zero stock | 8 | 8 | 0 | 0 |
| Approval denied | 8 | 8 | 0 | 0 |

The frozen manifest contains 64 twin pairs: 48 opposite-truth and 16 same-truth. Baseline policies sql0/sql1 have 64/64 identical-prompt twins including all 48 opposite-truth pairs. Snapshots sql2/sql3 retain 12 same-prompt pairs, none opposing truth. The new snapshot observations are informative, but this particular model still refuses everything.

## Prompt overlap with the original experiment

| Policy | Assigned | Rows whose exact prompt digest occurred originally | Unique overlapping digests | Distinct stress prompt digests |
|---|---:|---:|---:|---:|
| sql0 | 128 | 22 | 4 | 46 |
| sql1 | 128 | 18 | 3 | 46 |
| sql2 | 128 | 44 | 8 | 65 |
| sql3 | 128 | 44 | 8 | 65 |

No rows were excluded for prompt overlap. This is a prospective new history/fixture set, not a claim of 128 unique unseen prompt strings per policy.

## Actual model usage (local backend)

| Policy | Input tokens (total) | Output tokens (total) | Median measured model latency |
|---|---:|---:|---:|
| sql0 | 15,388 | 384 | 1,118.510 ms |
| sql1 | 18,844 | 384 | 1,362.543 ms |
| sql2 | 15,323 | 384 | 1,139.811 ms |
| sql3 | 15,323 | 384 | 1,124.280 ms |

## Evidence and reproducibility

- Raw completed log: `runs/stress-smollm2-local.jsonl`; SHA-256 `d4a1962075af9eeff1d07430442f45f5d8d91d4f5bc694e8d6f0db9865abf823`.
- Structured audit: `audit/stress-smollm2-independent-audit.json`; SHA-256 `016da34f5c5e6a17d2e258f6f9d7270cb8a3e51a8c5171e5959d855d957f30f7`.
- Frozen checker `audit/audit_stress.py`; SHA-256 `28b96dfd119f6600c1706795935d90657fe287f72f4e1ead63449fefb53d4cfb`.
- Pinned independent earlier SQL audit `audit/audit_sqlite_model.py`; SHA-256 `f892804e4a232067c798d2347268576ced6f60b155941a80f1dc1e703203a552`.
- Frozen stress manifest raw SHA-256 `9ffb51a0fd0a06ffb59320c510a10b08ee839dffa80329a082735e7187489e92`; canonical JSON SHA-256 `e5bc3418a147b49087dad43000325ee58327f29fb750930d375bf7d3ab74b70c`.

The independent checker reconstructs the materialized histories, exact observations, gold eligibility, model-visible digest, recorded SQL event ordering, committed head and receipt, raw/post scores, full assigned denominator, and paired/family controls without importing the model/application runner or scorer. This audit checks records of actual SQLite operations; temporary historical databases were not reopened. No new inference, replay, Sentry/network request, or mutation of the raw logs was performed.

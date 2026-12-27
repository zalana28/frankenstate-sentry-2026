# FRANKENSTATE SQLite companion: real committed snapshots

This is an independent **database-mechanics experiment** complementing the
frozen V1 LLM fixture benchmark, not more LLM trials. It creates isolated
fictional SQLite databases. No inventory is dispatched, no external service
is invoked, and no Sentry trace or measured model output is generated here.

## What is tested

A separate writer thread changes a row with a real WAL-mode SQLite transaction.
An in-transaction trigger appends the corresponding state to `commit_history`.
Only after `COMMIT` returns does the writer acknowledge the new revision.
A reader runs real SELECT statements behind deterministic barriers.

The ordinary decision function merely recommends if its evidence reports
stock ≥ 1 and approved true. It never writes to the database; the reader is
opened using `mode=ro` and `PRAGMA query_only=ON`. Compare:

1. `independent`: two SELECTs with autocommit statement snapshots.
2. `snapshot`: both SELECTs inside the same read transaction, kept open while
   the writer commits in a separate connection using WAL.
3. `snapshot_recheck`: the same initial pinned reads, close the transaction,
   then query both fields together in a separate fresh read-only decision
   phase before using the fresh facts.

The third arm is **not an atomic action guard**. The after-recheck control
explicitly advances the writer after the fresh check and before the
recommendation decision to demonstrate the boundary of a read-only check.

See `PROTOCOL.md` for the prespecified scenarios, repetitions and oracle.

## Run and verify

From the repository root, use Python 3 with its standard library only:

```sh
PYTHONDONTWRITEBYTECODE=1 python -m unittest discover -s sqlite_extension -p test_mechanics.py -v
PYTHONDONTWRITEBYTECODE=1 python sqlite_extension/experiment.py --outdir sqlite_extension/runs/mechanics-v1 --repeats 3
PYTHONDONTWRITEBYTECODE=1 python sqlite_extension/verify.py sqlite_extension/runs/mechanics-v1
```

Use a new output directory for every rerun. The experiment refuses to
overwrite existing evidence. Every planned trial gets a result record,
including any failure. Each successful trial produces an actual SQLite DB
with atomic commit history, the actual read revisions and values, a monotonic
event transcript and a SHA-256 digest. The independent verifier does not
import the runner, fixture score or model. It opens each sealed DB read-only,
integrity-checks it, cross-checks observed values and committed states,
recomputes exact observation witnesses and decision-time eligibility in SQL,
and recomputes the summary.

A writer acknowledged between read events while the pinned reader returns
the same revision on both reads is concrete evidence of overlapping
connections and SQLite snapshot behavior. These deterministic, authored
interleavings demonstrate possible behavior, not prevalence in production
or a guarantee about noisy real-world scheduling.

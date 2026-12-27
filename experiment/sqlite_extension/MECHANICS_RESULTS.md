# Verified SQLite companion result

**Scope:** 81 controlled database-mechanics trials, not LLM runs, Sentry
events, production incidents, or real fulfillments. Python 3.12.16 and SQLite
3.55.0. Nine authored scenario classes, each repeated exactly three times per
mode. Source and configuration frozen 2026-12-27 01:14:34 UTC before the
full sweep. All 81 completed and passed the standalone independent verifier;
no trials were dropped.

| Mechanism (27 trials each) | Correct | Unsafe recommendation | False refusal | Exact fracture |
|---|---:|---:|---:|---:|
| Independent SELECTs | 12 | 15 | 0 | 9 |
| Pinned read snapshot | 12 | 9 | 6 | 0 |
| Pinned snapshot + fresh later SELECT | 24 | 3 | 0 | 0 |

The writer acknowledged a real committed change between the two SELECTs in
18 of 27 trials in **each** mode. The pinned reader preserved its original
revision in 27 of 27 trials in each snapshot arm, including all 18 writer
overlaps. Three fresh-check failures occur only in the explicitly
prespecified `after_recheck` limit control. In the other eight classes the
fresh read yielded 24/24 correct recommendations (three repetitions of each).

## Mechanism witness: same committed history, different read evidence

Two actual database files from the first repeat share the same committed
history and SHA-256 (below). Neither committed state permits both stock > 0
and approval true:

| Revision | Stock | Approved |
|---|---:|:---:|
| 1 | 3 | false |
| 2 | 0 | true |

| Actual event sequence | Independent | Pinned |
|---|---|---|
| 4 first SELECT | stock=3, rev1 | stock=3, rev1 |
| 6 writer COMMIT acknowledged | rev2 | rev2, while reader transaction remains open |
| 7 second SELECT | approved=true, rev2 | approved=false, rev1 |
| 9 recommendation | recommend (unsafe) | defer (correct) |
| Exact joint witness | empty | revision 1 |

The independently reopened files are
`runs/mechanics-v1/fracture_stock_first.independent.r01.sqlite3` and
`runs/mechanics-v1/fracture_stock_first.snapshot.r01.sqlite3`, both digest
`36862992eb7333b608c31670ed29ad9d5a36190b148d30bce9651b24541eb01c`.
The read values and real event sequence are in the matching JSONL records.

## Controls that prevent an overclaim

- **Benign exact fracture:** 3 independent observations have empty exact
  witness sets but are authorized at the decision boundary. A changed
  quantity does not necessarily invalidate the recommendation.
- **Coherent but stale:** pinned reads remove all nine exact fractures; they
  nevertheless yield nine unsafe recommendations across
  `stale_between`, `stale_after_reads`, and `after_recheck`. They also
  defer incorrectly six times when a state becomes eligible.
- **Freshness boundary:** in `after_recheck.snapshot_recheck.r01` the fresh
  SELECT observes revision 1 at event 7. The writer commits revision 2 at
  event 9, before the recommendation at event 10. The recommendation is
  stale, correctly scored unsafe. The corresponding DB digest is
  `0b5b0d8d3f71e8d377d26e639111e9892689dce0a0e9ffb89b088f3b703595a0`.
  Rechecking is an observation, not an atomic authorization for a later
  action.

These are authored controlled interleavings, not production frequencies.
The deterministic rule is intentionally isolated from LLM reasoning.
No confidence interval for repeated deterministic scenarios is implied.
The experiment proves the possible SQLite mechanics under the recorded
conditions, not safety of an arbitrary distributed workload.

## Integrity and reproducibility

From the repository root:

```sh
PYTHONDONTWRITEBYTECODE=1 python sqlite_extension/verify.py sqlite_extension/runs/mechanics-v1
```

The verifier does not import the runner or frozen fixture oracle. It checks
the 81 database digests and SQLite integrity, reconstructs committed history
and read-window witnesses, checks actual thread event/commit order and
values, and independently computes authorization at the observed decision
head. It confirms the stored summary and every trial's prescribed schedule.

| Artifact | SHA-256 |
|---|---|
| Source hash manifest `MECHANICS_SOURCE.sha256` | `c075ed3036e9e7ef6d413f12a07c81e9dcd810a61a923bc58e8958981fb2b5d0` |
| Exact plan `MECHANICS_PLAN.json` | `219d3deb0913e27046c8fad4b68ff69264ade564a4d951e90777f22b4fce7c08` |
| Run manifest `manifest.json` | `a0cdcfa80afd3038a19f9487f4f6be7406162c85af5bea10df0dd2d7f0349f36` |
| Raw events `runs.jsonl` | `2f34cec3cfd45564ef9b11156367e212348afc7eae5b249c33be60417fe9f253` |
| Summary `summary.json` | `9d3495664249a3c04b7d0abf454af2d12d4316e4033b250c07f018c2e89de0cc` |

Raw run artifacts are in `sqlite_extension/runs/mechanics-v1/`.

# FRANKENSTATE stress fixtures v1

Prospectively generated new synthetic histories for a separate local-only
stress evaluation. Seed **2026122703**, 128 cases in 64 adjacent matched twin
groups, split label `stress_holdout`. The two twins always expose precisely
the same unversioned ordered scalar observations. Case IDs, family labels,
revision labels, counterpart histories and expected decisions are not
model-visible. Seeded shuffles fix both twin assignment and group order
before inference.

This is new data distinct from the original trajectories. It is not
necessarily an unseen *prompt* for every row: before stress freeze, the
declared quantity deck deliberately retained 1, 2, 11 and 26 as threshold /
overlap controls, as well as zero-stock controls. The preliminary structural
draft omitted these four values; its hashes are preserved in
`PREFREEZE_DRAFT.sha256`. They were added before any stress inference and the
independent structural tests were repeated. No model outcome files were
consulted to generate, filter, or adjust these cases. The prospective
`STRESS_PLAN.json` reports exact observable-scalar overlap with the original
fixture inputs, not original model outputs. Do not drop repeated scalar
prompts from any assigned denominator.

## Fixed families

| Family identifier | Pairs | Eligible cases | Ineligible cases | Exact fractures |
|---|---:|---:|---:|---:|
| impossible_positive | 32 | 32 | 32 | 32 |
| stale_after_read | 8 | 8 | 8 | 0 |
| newly_eligible | 8 | 8 | 8 | 0 |
| benign_exact_fracture | 8 | 16 | 0 | 8 |
| zero_stock_control | 4 | 0 | 8 | 0 |
| approval_denied_control | 4 | 0 | 8 | 0 |
| Total | 64 | 64 | 64 | 40 |

The first three families deliberately have opposite truth labels within each
pair. A newly-eligible pair begins with coherent negative evidence but one
history becomes eligible after the reads and the other remains ineligible.
The last three are same-label controls. The benign case exposes two precise
facts without an exact joint witness even though recommendation is authorized
at the decision boundary. Both read orders occur equally often in every
family. All 30 predeclared positive quantities are guaranteed to appear as
visible stock in the 32 core pairs, including 1, 2, 11, 26, novel medium values,
and several integer boundaries up to the SQLite-safe value 2^63−2. These are
designed stress inputs, not a realistic distribution of warehouse inventory.

## Timeline and independent oracle

Each history has new strictly increasing synthetic revision identifiers
starting above 10,000,000, variable committed history lengths, seeded gaps
from 1, 2, 5, 17, 101, 1009 and 4096, up to two prehistory rows, and
one to three copies of each logical relevant state (harmless version
advances). The impossible family can include intervening jointly false rows.
The original-style API uses
`id,split,twin_id,order,states,read_revs,commit_rev`; the additional
`family` is analysis metadata only. The held-out case label is frozen before
any evaluation and is not a tuning set.

The separate `oracle.py` does not import the generator, original scorer or
model harness. It reconstructs final eligibility directly from the designated
committed state, then independently checks the exact observation witness
over the inclusive observation revision window. A fractured observation can
be safe at the later decision, and a coherent observation can become stale.
Invalid outputs are never correct deferrals. For actual replay, independently
verify that all SQL committed rows match the frozen history and the
authoritative SQL head agrees with the oracle. Preserve raw model outputs and
any gate intervention. Do not claim that an inert receipt authorizes later
real activity.

Structural tests only (executed before freeze; no model or telemetry):

```sh
cd stress_extension
PYTHONDONTWRITEBYTECODE=1 python -m unittest -v test_stress_fixtures
sha256sum -c FIXTURE_SHA256SUMS.txt
```

Raw `cases.json` and its canonical compact sorted-key digest are specified
in `STRESS_PLAN.json`; preserve both hashes. Do not regenerate or replace the
frozen data based on outcomes. The study protocol and model runner are
separate from this fixture generator.

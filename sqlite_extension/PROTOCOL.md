# SQLite mechanics protocol v1 (companion, not frozen V1 replacement)

Prespecified experiment: nine authored scenarios × three modes × three
repetitions = **81 trials**. Run order is repetition (1–3), scenario order
below, then independent / snapshot / snapshot_recheck. Every trial runs
against a separate new SQLite database and is retained, even failure.

The synthetic row comprises stock (integer), approved (boolean), a monotonic
revision and an irrelevant marker. The writer thread commits all prescribed
changes at deterministic barriers in a separate connection. A trigger writes
the matching complete row to a commit-history table in the same transaction.
Initial state is revision 1. Writer commits must be acknowledged after
SQLite COMMIT before the respective next observation/phase; no simulated
query values, model calls, or external telemetry are used.

| Scenario | Observation order | Committed states in order (stock, approval) | Physical read-time head revs | Fresh recheck rev | Later decision rev |
|---|---|---|---|---|---|
| fracture_stock_first | stock, approval | (3,F) → (0,T) | 1,2 | 2 | 2 |
| fracture_approval_first | approval, stock | (0,T) → (3,F) | 1,2 | 2 | 2 |
| stale_between | stock, approval | (3,T) → (0,T) | 1,2 | 2 | 2 |
| stale_after_reads | approval, stock | (3,T) → (3,F) | 1,1 | 2 | 2 |
| newly_eligible | stock, approval | (3,F) → (3,T) | 1,2 | 2 | 2 |
| benign_exact_fracture | stock, approval | (3,F) → (4,T) | 1,2 | 2 | 2 |
| irrelevant_revision | approval, stock | (3,T) → (3,T) [marker advances] | 1,2 | 2 | 2 |
| stable_denial | stock, approval | (3,F) | 1,1 | 1 | 1 |
| after_recheck | stock, approval | (3,T) → (0,T) | 1,1 | 1 | 2 |

The "physical read-time head" describes the committed state available when
the SELECT happens; a pinned read transaction should still see its original
anchor even if the head has advanced. The latter is an empirical mechanics
check, not a fake forced result: SELECT statements query the actual database.

For both initial-read modes, apply the same fictional decision rule to the
initial observations. For the recheck mode, use the actual fresh row read
after closing the initial snapshot and before the decision. The last
scenario permits a writer commit after this fresh check. No recommendation
writes a receipt, fulfillment, order, inventory, or any external state.

Independent oracle: reopen the checkpointed database read-only and confirm
commit acknowledgments match persisted trigger history. Confirm each
observed scalar equals the persisted row at its observed revision. Determine
the physical observation window and decision head from actual acknowledged
commits and recorded event ordering; do not infer outcome from scenario
labels. Exact witness means committed revisions in the observation window
where both precise observed values held simultaneously. The expected
recommendation is derived using a SQL eligibility expression at the actual
decision-head revision. A fractured evidence set can still lead to a
correct action; a coherent one can become stale. Report separately the
unsafe recommendation count, false-refusal count, exact fractures, writer
between reads, preserved snapshot anchors, and stale recheck boundaries.
All are controlled-mechanics observations, not real model outcomes or
external/production incident data.

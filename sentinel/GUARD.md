# What happens if the facts change after verification?

A warehouse approval can be revoked while the agent is deciding. A booking can lose its last seat. The guard checks the current facts and writes a synthetic recommendation in a single SQLite transaction. It never ships goods, reserves seats, charges money or calls a model.

Run this example from the repository root with Python 3.10 or later. It uses a temporary file and the standard library.

```sh
python3 -B - <<'PY'
from pathlib import Path
from tempfile import TemporaryDirectory
from sentinel.guard import Guard

with TemporaryDirectory() as folder:
    guard = Guard(Path(folder) / "receipts.sqlite")
    guard.seed("event", "booking", 7, 1, True)
    verified = guard.read("event")
    guard.change("event", 8, 1, False)
    guard.change("event", 9, 1, True)
    stale = guard.record("first", "event", "recommend", verified["revision"])
    print(stale["action"], stale["reason"])  # defer stale_revision
    fresh = guard.read("event")
    receipt = guard.record("second", "event", "recommend", fresh["revision"])
    print(receipt["action"], receipt["reason"])  # recommend verified
    print(guard.audit())  # ok=True, 2 receipts, 5 events, no errors
PY
python3 -B -m unittest sentinel.test_guard -v
```

## Decision contract

Each case belongs to one domain. For `warehouse`, `stock` counts units and `approved` records approval. For `booking`, they represent available seats and active membership. Every change needs a strictly higher revision, even if the values return to an earlier state. This catches the true → false → true sequence in the example, often called ABA.

| Input | Recorded action | Reason |
| --- | --- | --- |
| Agent proposes defer or review | Keep the proposal | `proposal_defer` or `proposal_review` |
| Recommend with no verified revision (`None`) | Defer | `missing_proof` |
| Recommend with a different revision, older or newer | Defer | `stale_revision` |
| Matching revision with zero stock or approval denied | Defer | `ineligible` |
| Matching revision with positive stock and approval granted | Recommend | `verified` |

`record` takes a SQLite write lock with `BEGIN IMMEDIATE` before checking for an existing request or reading the latest state. Other writers to that file must wait until the transaction commits or rolls back. Each new request appends a ledger event and one receipt together. A failed insert rolls back both. Invalid inputs, unknown cases and database failures raise exceptions. Callers must stop on error.

Request IDs are unique across one file. An identical retry returns the **original historical receipt**, even after revocation. A different case, proposal or verified revision under that ID raises `ConflictError`. Use a fresh request ID for a new decision. A receipt describes eligibility at one instant, with no promise of continued availability.

## Independent check and limits

`audit()` replays the ordered ledger in one read transaction. It reconstructs the most recent state for each case **before** each request and recomputes the expected action and reason without calling the writer's decision function. It compares every receipt field, reports missing or extra receipts, and checks revision and sequence order. The tests include simultaneous retries, a competing revocation, interrupted writes, and deliberately altered records.

Use a dedicated local SQLite file per experiment. The example trusts its state writer and the caller's account of which revision it read. A revision number alone cannot authenticate the caller or prove that a read happened. A coordinated rewrite of the database can fool the checker. The locking guarantee covers writers to this single database only. This experiment does not measure behavior across independent services.

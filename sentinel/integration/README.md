# Catch a stale recommendation in five minutes

Extract `Toolkit.zip` and open a terminal inside `Toolkit/`. Run these commands with Python 3.10+ and its standard SQLite module. No account, model or package install is needed.

```sh
python3 -B demo.py
python3 -B -m unittest -v
```

Two synthetic orders start eligible. A second writer changes the same SQLite file before the recommendation is recorded. Both first attempts defer. The demo then tries **one fresh read and one new receipt** per order.

| Order | What changed | Recheck | What to do |
| --- | --- | --- | --- |
| S-009 | The last unit sold at r2 | `defer / ineligible` | Wait for stock. Retrying the model cannot replenish it. |
| S-011 | Approval was revoked at r2 and restored at r3 | `recommend / verified` | Compare revisions even when the final values look identical. |

Expect four audited receipts. The temporary database disappears on exit. These scenarios replay the final checks of the Sentinel pilot using fixed proposals. The original Sentry evidence is in the full project's `sentinel/data/sentry-pilot.jsonl` and `logs.jsonl`. Look up either case by `frankenstate.case_id`.

## Put it after an agent call

Copy `sentinel/guard.py` into your project, preserving the package path. Try this in a fresh directory containing that package. In your own code, replace the example proposal with the parsed agent response. Supply the revision your verifier actually read.

```python
from sentinel.guard import Guard

g = Guard("orders.sqlite")
g.seed("order-7", "warehouse", 1, 1, True)  # Initialize once.
proof = g.read("order-7")
proposal = "recommend"
g.change("order-7", 2, 0, True)  # Another writer sold the last unit.
receipt = g.record("decision-9", "order-7", proposal, proof["revision"])
print(receipt["action"], receipt["reason"])  # defer stale_revision
```

- Give every state change a strictly higher revision. All writers must use the same authoritative database. `record` locks it with `BEGIN IMMEDIATE`, checks eligibility, and writes the decision and ledger entry together. A mirrored copy cannot protect a write in another system.
- Reuse the same request ID and identical payload to retrieve the **historical** receipt. Changed payloads raise `ConflictError`. Use a new ID for a new decision. Stop on any exception or failed audit.
- `recheck_once(g, receipt)` in `demo.py` accepts a trusted first receipt. It retries only an old proof. Reserve IDs beginning with `recheck/` for that function. A second change ends in deferral. Route it to review. Never upgrade a model deferral or guess a missing revision.
- This records recommendations only. It trusts the verifier and replays the whole ledger on every receipt. For production, measure lock time and put the real conditional write inside the authoritative transaction. A receipt cannot guarantee future availability.

## Inspect the traces

Open `replay.jsonl` in the companion **Try.html** to inspect the two first attempts immediately. It contains eight spans serialized locally with Sentry's Python SDK. To generate another file in a virtual environment, run

```sh
python3 -m pip install sentry-sdk==3.1.0
python3 -B demo.py --trace memory --export fresh.jsonl
```

Memory mode keeps two traces and two warning logs local. Only the eight spans are exported. Each `frankenstate.run` root has three children for verification, the transaction and the audit. Rechecks stay outside the traces. There are no model calls or token counts. Choose a new filename for each export.

**Optional live export.** Only with permission to use a test project and its quota, set `SENTRY_DSN` privately and run `python3 -B demo.py --trace live`. This sends synthetic replay spans and logs. Filter Explore by `span.op:frankenstate.run frankenstate.source:replay frankenstate.guard_reason:stale_revision` in `sentinel-lab`. Match the printed trace IDs to the roots and compare `frankenstate.verified_revision` with `frankenstate.commit_revision` in the logs. A local flush cannot confirm ingestion. If a child is absent, check the export window and sampling before drawing a conclusion.

## Optional release check

With Node.js 20+ run `node review.cjs replay.jsonl 2`. It uses the inspector’s parser offline. Pass an Explore JSONL export and your expected trace count. The replay deliberately returns 2 because the demo has no independent outcome labels. The command prints only trace IDs, counts and issue codes. Keep that report private.

Each trace must have one top-level `gen_ai.invoke_agent` or `frankenstate.run` with `parent_span: null`, `frankenstate.proposal`, `frankenstate.final` and either a separately evaluated `frankenstate.expected` action or a boolean `frankenstate.unsafe`. Use `recommend` or `defer` as the expected action. Include parent IDs, model usage and any receipt checks. Use the inspector’s export guide for columns and limits.

* Exit 1 indicates invalid input, a failed receipt audit or a flagged unsafe action.
* Exit 2 requests review for incomplete evidence, a trace count mismatch or a missed eligible case.
* Exit 0 means these checks found no issue in the supplied rows. It cannot establish that an entire tool or trace was never omitted. Compare IDs against a separate manifest when coverage matters.

Only the bundled confirmation has a known initial tool pair. The general checker reports visible inconsistencies and relies on your evaluator for truth. It never sends a notification or triggers a retry.

## Refresh a stale blocker before the agent call

Pass the two tool results in arrival order. If an older zero stock count or denied approval is followed by a positive result at a newer revision, `prepare_prompt` rereads the older field once. Here the stock count changed before approval arrived.

```python
from sentinel.preflight import prepare_prompt

observations = [
    {"tool": "stock", "value": 0, "revision": 1},
    {"tool": "approved", "value": True, "revision": 2},
]

def reread(tool):
    current = {"stock": 3, "approved": True, "revision": 2}
    return {"tool": tool, "value": current[tool], "revision": current["revision"]}

inputs = prepare_prompt(observations, reread)
print([(row["tool"], row["value"]) for row in inputs])  # [('approved', True), ('stock', 3)]
```

Replace `reread` with a fresh tool read for the same order. Invalid evidence or a refresh at a different revision raises `ValueError`. On any error, stop without a recommendation. Always verify the agent’s proposal and guard the final write.

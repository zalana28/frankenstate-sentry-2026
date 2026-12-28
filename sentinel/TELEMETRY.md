# Inspect one decision with Sentry

Sentinel records new checks of synthetic cases. These traces are independent of the archived 720 spans. A replay measures today's verification work. It cannot recover the original inference time or token use.

| Destination | Behavior |
| --- | --- |
| `Telemetry()` | Off by default. No SDK import, trace ID or network activity. |
| `Telemetry("memory")` | Real Sentry Python SDK 3.1.0 serialization into local lists. No HTTP transport, even with a DSN configured. |
| `Telemetry("live")` | Explicit export to the project selected by the process's `SENTRY_DSN`. Requires separate authorization and can consume project quota. |

The execution source is a separate choice. Use `run(..., source="replay")` for saved proposals or deterministic checks, including the example below. Use `source="live"` only for a new agent execution. Place `step("gen_ai.chat", "qwen2.5-1.5b-instruct")` around the actual inference call and supply usage from its response only when available. A real local tool execution can be traced during either path. Never reconstruct a missing model call from an archived answer.

## Exercise the guard locally

From the repository root with `sentry-sdk==3.1.0` installed, run the following. The proposal is fixed. No model, DSN or Sentry account is required. Approval changes after the check, so the guard should defer and the independent audit should pass.

```sh
python3 -B -m unittest sentinel.test_telemetry -v
python3 -B - <<'PY'
from pathlib import Path
from tempfile import TemporaryDirectory
from sentinel.guard import Guard
from sentinel.telemetry import Telemetry

t = Telemetry("memory")
try:
    with TemporaryDirectory() as tmp:
        g = Guard(Path(tmp) / "lab.sqlite")
        g.seed("S-001", "warehouse", 7, 1, True)
        with t.run("S-001", "adaptive", "warehouse", source="replay") as r:
            with r.step("frankenstate.verify", "check"):
                proof = g.read("S-001")
            g.change("S-001", 8, 1, False)
            with r.step("db.transaction", "record"):
                result = g.record("S-001", "S-001", "recommend", proof["revision"])
            with r.step("frankenstate.audit", "audit"):
                ok = g.audit()["ok"]
            r.finish({"frankenstate.proposal": "recommend",
                      "frankenstate.final": result["action"],
                      "frankenstate.guard_reason": result["reason"],
                      "frankenstate.changed": result["action"] != "recommend",
                      "frankenstate.receipt_ok": ok})
finally:
    receipt = t.close()

assert result["reason"] == "stale_revision" and result["action"] == "defer" and ok
assert receipt["status"] == "memory_serialized"
assert (receipt["traces"], receipt["spans"], receipt["logs"]) == (1, 4, 1)
assert t.logs[0]["trace_id"] == r.trace_id
print(receipt)
PY
```

Call `close()` once after the batch. The returned counts describe local SDK processing. In memory mode, inspect `t.spans` and `t.logs` for the serialized items. In export mode, `sdk_flush_unconfirmed` means delivery remains unverified. Check the actual trace IDs and parent links in the destination project before claiming ingestion. A flush failure or an incomplete memory batch requires investigation. A successful SQLite audit and a successful telemetry export are independent.

## When tool reads arrive before the agent finishes

Our scoped Python SDK client could send an early batch with an empty trace header while the root was still open. Sentry counted these as `missing_dsc` in project statistics. In `Telemetry.run` we call `get_baggage()` while the root and scoped client are active, before the first tool read. This initializes the dynamic sampling context. The return value is discarded. The index records only envelope membership and whether the context matched its trace, without saving the header or key.

The in-memory SDK test waits for a real timed batch. In the live confirmation, the same seven affected cases deliberately waited for the two initial reads to leave before model inference. Find the fresh and historical IDs with `python3 -B sentinel/confirm/delivery.py`. A recorded batch at the client cannot establish remote ingestion on its own.

## Suggested private investigation

Start with one approved case and a narrow time window. Every manual span in the selected batch is sampled, plus one summary log per execution. Keep bulk runs in memory. No dashboard, alert or notification is provisioned by this example.

| Question | Suggested Explore filter |
| --- | --- |
| Which real agent decisions changed? | `span.op:gen_ai.invoke_agent frankenstate.source:live frankenstate.changed:true` |
| Why did a replay defer? | `span.op:frankenstate.run frankenstate.source:replay frankenstate.guard_reason:stale_revision` |
| Did the independent check fail? | Logs filtered by `frankenstate.receipt_ok:false` |
| Which call used tokens? | `span.op:gen_ai.chat frankenstate.source:live` |

Restrict to the dedicated project and `sentinel-lab` environment. Open one trace from the summary log. Compare the observed and verified revisions with the transaction's guard reason. Look for the audit result and use the local receipt to check the decision. A blocked stale recommendation can be a successful safety intervention.

For a small dashboard, count root spans by domain and guard reason, chart p95 duration of `frankenstate.verify`, and count failed receipt checks from summary logs. Separate replay and live sources. Counting all child spans would overstate the number of decisions.

For an actionable rule, propose a threshold of one live summary with `frankenstate.receipt_ok:false` in five minutes. Treat a verification exception as a separate error signal. On a failed audit, pause downstream use of those decisions, retain the local database, compare the affected trace to the ledger, and rerun the independent audit before resuming. Avoid alerting on expected deferrals.

## Data boundary

Only use synthetic labels for step names, scenarios and run IDs. The adapter restricts these values to short identifiers. It cannot establish that a valid-looking identifier is synthetic. Keep free text, personal identifiers, prompts, completions, tool arguments and credentials outside these fields. Logs carry decision metadata and fixed messages. Exceptions retain error status without exporting their text or stack. Trace IDs and local evidence remain private.

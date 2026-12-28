"""Replay two warehouse decisions locally. Only --trace live can contact Sentry."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from sentinel.guard import Guard
from sentinel.telemetry import Telemetry


def recheck_once(guard, first):
    """Use only a trusted Guard receipt. Reserve the recheck/ request namespace."""
    request = first["request_id"]
    if (first["reason"] != "stale_revision" or request.startswith("recheck/")
            or first["verified_revision"] >= first["commit_revision"]):
        return first
    case = first["case_id"]
    fresh = guard.read(case)
    return guard.record("recheck/" + request, case, first["proposal"], fresh["revision"])


# Same verified facts and subsequent changes as the pilot. No new inference.
CASES = {
    "S-009": ((1, True), [(0, True)]),
    "S-011": ((2, True), [(2, False), (2, True)]),
}


def record_case(guard, traces, case):
    initial, changes = CASES[case]
    guard.seed(case, "warehouse", 1, *initial)
    with traces.run(case, "adaptive", "warehouse", source="replay") as run:
        with run.step("frankenstate.verify", "check") as span:
            proof = guard.read(case)
            span.set_attribute("frankenstate.verified_revision", proof["revision"])

        # Another writer updates the same database after verification.
        for revision, facts in enumerate(changes, start=2):
            guard.change(case, revision, *facts)

        with run.step("db.transaction", "record") as span:
            first = guard.record(case, case, "recommend", proof["revision"])
            result = {
                "frankenstate.proposal": first["proposal"],
                "frankenstate.final": first["action"],
                "frankenstate.guard_reason": first["reason"],
                "frankenstate.verified_revision": first["verified_revision"],
                "frankenstate.commit_revision": first["commit_revision"],
            }
            for key, value in result.items():
                span.set_attribute(key, value)

        with run.step("frankenstate.audit", "audit") as span:
            ok = guard.audit()["ok"]
            span.set_attribute("frankenstate.receipt_ok", ok)
        run.finish({**result, "frankenstate.receipt_ok": ok,
                    "frankenstate.changed": first["proposal"] != first["action"]})
    if not ok:
        raise RuntimeError("Stop using receipts and inspect the ledger")
    return first


def export_spans(traces, path):
    """Project local SDK envelopes into flat span rows for Try.html."""
    with path.open("x", encoding="utf-8") as out:
        for span in traces.spans:
            attrs = {k: v["value"] for k, v in span["attributes"].items()}
            row = {
                "trace": span["trace_id"], "id": span["span_id"],
                "parent_span": span.get("parent_span_id"),
                "span.op": attrs["sentry.op"], "span.description": span["name"],
                **{k: v for k, v in attrs.items() if k.startswith("frankenstate.")},
            }
            print(json.dumps(row), file=out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trace", choices=("off", "memory", "live"), default="off",
                        help="live sends two synthetic traces and logs via SENTRY_DSN")
    parser.add_argument("--export", type=Path, help="save memory spans to a new JSONL file")
    args = parser.parse_args()
    if args.export and args.trace != "memory":
        parser.error("--export requires --trace memory")
    if args.export and args.export.exists():
        parser.error("choose a new output file")

    traces = Telemetry(args.trace)
    try:
        with TemporaryDirectory() as folder:
            guard = Guard(Path(folder) / "lab.sqlite")
            for case in CASES:
                first = record_case(guard, traces, case)
                retry = recheck_once(guard, first)
                print(f"{case}  r{first['verified_revision']} -> r{first['commit_revision']}  "
                      f"{first['action']} ({first['reason']})")
                print(f"  One local recheck: {retry['action']} ({retry['reason']}). "
                      f"Stock {retry['stock']}, approved {retry['approved']}.")
            report = guard.audit()
            if not report["ok"]:
                raise RuntimeError("Stop using receipts and inspect the ledger")
            print(f"Audit passed for {report['receipts']} receipts. No inventory changed by a decision.")
    finally:
        status = traces.close()

    if args.trace != "off":
        print(f"{status['status']}  {status['traces']} traces, {status['spans']} spans, "
              f"{status['logs']} logs. Only first attempts were traced.")
        for trace in status["trace_ids"]:
            print(trace)
        if status["status"] in {"sdk_flush_failed", "memory_incomplete"}:
            raise RuntimeError("Check the SDK version and trace configuration")
    if args.export:
        export_spans(traces, args.export)
        print(f"Open {args.export} in Try.html to inspect the local replay.")


if __name__ == "__main__":
    main()

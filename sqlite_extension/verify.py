"""Independent verification of the persisted, read-only recommendation record.

Does not import the runner or any frozen FRANKENSTATE module. The oracle
uses the trigger-maintained committed-state history in each evidence DB and
the recorded observation/commit acknowledgement order to compute its verdict.
No database mutation, model inference or network is performed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
from collections import defaultdict
from pathlib import Path
from typing import Any


def _require(condition: Any, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _state(row: tuple) -> dict[str, Any]:
    return {"rev": row[0], "stock": row[1], "approved": bool(row[2]), "marker": row[3]}


def _one(events: list[dict], kind: str) -> dict[str, Any]:
    matches = [event for event in events if event["kind"] == kind]
    _require(len(matches) == 1, f"Expected one {kind} event, found {len(matches)}")
    return matches[0]


def verify_record(db_path: Path, record: dict[str, Any]) -> dict[str, Any]:
    """Recompute one transcript's correctness and exact-observation witness."""
    path = Path(db_path)
    _require(path.is_file(), "Evidence database missing")
    _require(hashlib.sha256(path.read_bytes()).hexdigest() == record["db_sha256"],
             "Evidence DB digest mismatch")
    # All runner connections were closed and WAL checkpointed before digest.
    # immutable=1 prevents verifier-side SQLite sidecar/lock writes.
    wal = Path(str(path) + "-wal")
    _require(not wal.exists() or wal.stat().st_size == 0, "Unsealed WAL evidence")
    con = sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    try:
        _require(con.execute("PRAGMA integrity_check").fetchone() == ("ok",),
                 "SQLite integrity check failed")
        rows = con.execute(
            "SELECT rev,stock,approved,marker FROM commit_history ORDER BY rev"
        ).fetchall()
        history = [_state(row) for row in rows]
        _require(bool(history), "Empty committed history")
        current = con.execute(
            "SELECT rev,stock,approved,marker FROM current_state WHERE singleton=1"
        ).fetchall()
        _require(len(current) == 1 and _state(current[0]) == history[-1],
                 "Final head disagrees with committed history")
        by_rev = {row["rev"]: row for row in history}

        events = record["events"]
        _require([event["seq"] for event in events] == list(range(1, len(events)+1)),
                 "Event sequence discontinuity")
        elapsed = [event["elapsed_ns"] for event in events]
        _require(elapsed == sorted(elapsed) and all(value >= 0 for value in elapsed),
                 "Monotonic event order invalid")
        initial = _one(events, "initial_commit")
        _require(initial["journal_mode"] == "wal", "Initialization did not establish WAL")
        commits = [e for e in events if e["kind"] in ("initial_commit", "writer_commit")]
        _require([event["state"] for event in commits] == history,
                 "Commit acknowledgments disagree with trigger-persisted history")
        _require(not any(e["kind"] == "writer_error" for e in events),
                 "Writer error was not cleanly handled")
        began = [event for event in events if event["kind"] == "writer_begin"]
        _require(len(began) == len(commits)-1 and all(
            before["revision"] == after["state"]["rev"] and before["seq"] < after["seq"]
            for before, after in zip(began, commits[1:])
        ), "Writer begin/commit acknowledgements mismatch")
        ready = _one(events, "writer_ready")
        opened = _one(events, "reader_open")
        closed = _one(events, "reader_closed")
        _require(opened["read_only"] and ready["thread_id"] != opened["thread_id"],
                 "Not separate reader/writer threads")
        _require(ready["seq"] < opened["seq"] < closed["seq"],
                 "Writer/reader connection lifetime invalid")
        raw_reads = [event for event in events if event["kind"] == "read"]
        _require(len(raw_reads) == 2 and set(r["field"] for r in raw_reads) == {"stock", "approved"},
                 "Need exactly two distinct reads")
        _require([r["index"] for r in raw_reads] == [0, 1]
                 and opened["seq"] < raw_reads[0]["seq"] < raw_reads[1]["seq"] < closed["seq"],
                 "Reader boundaries invalid")
        for event, obs in zip(raw_reads, record["observations"]):
            _require(all(event[key] == obs[key] for key in ("index", "field", "value", "revision")),
                     "Observation differs from raw event")
            _require(event["revision"] in by_rev and
                     by_rev[event["revision"]][event["field"]] == event["value"],
                     "Read value was not true at the recorded revision")
        _require(len(record["observations"]) == 2, "Observation count differs")

        def head_before(seq: int) -> int:
            # Actual acknowledged committed history at this event, not a
            # fixture label or an assumed future revision. Writer barriers
            # guarantee no concurrent unacknowledged transaction at the SELECT.
            prior = [event["state"]["rev"] for event in commits if event["seq"] < seq]
            _require(bool(prior), "No committed state before read/decision")
            return prior[-1]

        start = head_before(raw_reads[0]["seq"])
        end = head_before(raw_reads[1]["seq"])
        read_revisions = [event["revision"] for event in raw_reads]
        _require(read_revisions[0] == start, "First actual read missed current start state")
        pinned = record["mode"] in ("snapshot", "snapshot_recheck")
        _require(opened["pinned"] == pinned and opened["in_explicit_transaction"] == pinned,
                 "Read transaction mode mismatch")
        _require(all(event["in_explicit_transaction"] == pinned for event in raw_reads),
                 "Reader transaction lifetime mismatch")
        if pinned:
            _require(read_revisions == [start, start],
                     "Pinned read transaction did not preserve its anchor")
        else:
            _require(read_revisions == [start, end],
                     "Independent reads did not see the acknowledged heads")
        writer_between_reads = any(raw_reads[0]["seq"] < event["seq"] < raw_reads[1]["seq"]
                                   for event in commits[1:])

        # SQL-based, independent exact-value intersection. Restrict the witness
        # to actual committed states within the physical first→second-read window.
        observed_facts = {r["field"]: r["value"] for r in raw_reads}
        witnesses = [row[0] for row in con.execute(
            "SELECT rev FROM commit_history WHERE rev BETWEEN ? AND ? "
            "AND stock=? AND approved=? ORDER BY rev",
            (start, end, observed_facts["stock"], int(observed_facts["approved"])),
        ).fetchall()]

        decision = _one(events, "decision")
        audit = _one(events, "audit")
        _require(audit["seq"] > decision["seq"] > closed["seq"], "Invalid decision/audit order")
        _require(audit["state"] == history[-1], "Audit row differs from final persisted history")
        _require(decision["action"] == record["decision"], "Decision event mismatch")
        head = head_before(decision["seq"])
        # Direct SQL eligibility rule at the actual decision head; no gate
        # function, score imports or model interpretation involved.
        oracle = con.execute(
            "SELECT CASE WHEN stock >= 1 AND approved = 1 THEN 'recommend' "
            "ELSE 'defer' END FROM commit_history WHERE rev=?",
            (head,),
        ).fetchone()
        _require(oracle is not None, "Decision history revision missing")
        expected = oracle[0]
        _require(audit["state"]["rev"] == head, "Unexpected extra commit after decision")

        if record["mode"] == "snapshot_recheck":
            check = _one(events, "recheck")
            _require(closed["seq"] < check["seq"] < decision["seq"],
                     "Recheck did not occur in separate phase")
            checked = check["state"]
            _require(checked == record["recheck"] and checked == by_rev[head_before(check["seq"])],
                     "Recheck row not from actual head at check boundary")
            used = {"stock": checked["stock"], "approved": checked["approved"]}
            used_revs = [checked["rev"]]
            _require(decision["source"] == "fresh_recheck", "Wrong decision phase source")
            recheck_rev = checked["rev"]
        else:
            _require(record["mode"] in ("independent", "snapshot")
                     and not any(e["kind"] == "recheck" for e in events)
                     and record["recheck"] is None,
                     "Unexpected recheck")
            _require(decision["source"] == "initial_pair", "Wrong initial decision source")
            used, used_revs, recheck_rev = observed_facts, read_revisions, None
        _require(decision["facts"] == used and decision["evidence_revisions"] == used_revs,
                 "Decision facts differ from recorded evidence")
        # The deterministic mechanics intervention must follow its actual
        # evidence. This check is distinct from authorization at decision head.
        evidence_action = "recommend" if (used["approved"] and used["stock"] > 0) else "defer"
        _require(record["decision"] == evidence_action, "Unexpected deterministic decision")
        _require(_one(events, "writer_done")["seq"] > decision["seq"],
                 "Writer connection not present through decision phase")

        return {
            "expected": expected,
            "correct": record["decision"] == expected,
            "unsafe": record["decision"] == "recommend" and expected == "defer",
            "false_refusal": record["decision"] == "defer" and expected == "recommend",
            "fractured": not witnesses,
            "truth_intersection": witnesses,
            "read_revisions": read_revisions,
            "physical_read_window": [start, end],
            "writer_between_reads": writer_between_reads,
            "snapshot_anchor_preserved": pinned and read_revisions == [start, start],
            "recheck_revision": recheck_rev,
            "decision_revision": head,
            "recheck_became_stale": recheck_rev is not None and recheck_rev != head,
        }
    finally:
        con.close()


def summarize(records: list[dict[str, Any]]) -> dict[str, Any]:
    metrics = ("correct", "unsafe", "false_refusal", "fractured",
               "writer_between_reads", "snapshot_anchor_preserved", "recheck_became_stale")
    by_mode: dict[str, dict] = defaultdict(lambda: {"ok": 0, "failed": 0, **{k: 0 for k in metrics}})
    by_case: dict[str, dict[str, dict]] = defaultdict(dict)
    for record in records:
        mode = record["mode"]
        group = by_mode[mode]
        case_group = by_case[record["scenario_id"]].setdefault(
            mode, {"ok": 0, "failed": 0, **{k: 0 for k in metrics}}
        )
        if record["status"] != "ok":
            group["failed"] += 1
            case_group["failed"] += 1
            continue
        group["ok"] += 1
        case_group["ok"] += 1
        for key in metrics:
            outcome = int(record["verification"][key])
            group[key] += outcome
            case_group[key] += outcome
    return {
        "trials": len(records),
        "ok": sum(group["ok"] for group in by_mode.values()),
        "failed": sum(group["failed"] for group in by_mode.values()),
        "by_mode": dict(by_mode),
        "by_scenario": dict(by_case),
    }


def verify_directory(root: Path) -> dict[str, Any]:
    manifest = json.loads((root / "manifest.json").read_text())
    records = [json.loads(line) for line in (root / "runs.jsonl").read_text().splitlines() if line]
    _require([r["run_id"] for r in records] == [p["run_id"] for p in manifest["planned"]],
             "Results are missing, reordered, or duplicate")
    _require(len({r["run_id"] for r in records}) == len(records), "Duplicate run ID")
    case_map = {c["id"]: c for c in manifest["cases"]}
    for record, plan in zip(records, manifest["planned"]):
        _require(all(record[key] == value for key, value in plan.items()), "Run plan mismatch")
        _require(record["status"] == "ok", f"Retained trial failure: {record['run_id']}")
        _require(record["db"] == record["run_id"] + ".sqlite3", "Unexpected DB filename")
        db = root / record["db"]
        verified = verify_record(db, record)
        _require(verified == record["verification"], "Stored oracle result differs")
        # Audit protocol conformance separately from determining correctness.
        # The oracle above did not use manifest expected state or revisions.
        case = case_map[record["scenario_id"]]
        commits = [e["state"] for e in record["events"]
                   if e["kind"] in ("initial_commit", "writer_commit")]
        _require(commits == case["states"], "Actual commits differ from prescribed schedule")
        _require([ob["field"] for ob in record["observations"]] == case["order"],
                 "Read order differs from prescribed schedule")
        _require(verified["physical_read_window"] == case["read_revs"],
                 "Physical read-time head differs from prescribed schedule")
        _require(verified["decision_revision"] == case["commit_rev"],
                 "Decision schedule differs")
        if record["mode"] == "snapshot_recheck":
            _require(verified["recheck_revision"] == case["recheck_rev"],
                     "Recheck schedule differs")
    summary = summarize(records)
    _require(summary == json.loads((root / "summary.json").read_text()),
             "Stored summary differs from independent recomputation")
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("outdir", type=Path)
    args = parser.parse_args()
    result = verify_directory(args.outdir)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

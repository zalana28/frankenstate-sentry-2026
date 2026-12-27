"""Companion SQLite mechanics experiment, independent of frozen FRANKENSTATE v1.

All database files represent synthetic stock/approval fixtures. The decision
path is read-only and deterministic: no model, network, actual order, payment,
inventory action, or telemetry. Only a separately connected writer changes
the deliberately fictional input state at predeclared barriers.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import queue
import sqlite3
import sys
import threading
import time
from pathlib import Path
from typing import Any

PROTOCOL = "frankenstate-sqlite-mechanics-v1"
MODES = ("independent", "snapshot", "snapshot_recheck")
TIMEOUT_S = 10.0

DDL = """
CREATE TABLE current_state (
    singleton INTEGER PRIMARY KEY CHECK(singleton = 1),
    rev INTEGER NOT NULL UNIQUE CHECK(rev >= 1),
    stock INTEGER NOT NULL CHECK(stock >= 0),
    approved INTEGER NOT NULL CHECK(approved IN (0, 1)),
    marker TEXT NOT NULL
);
CREATE TABLE commit_history (
    rev INTEGER PRIMARY KEY,
    stock INTEGER NOT NULL CHECK(stock >= 0),
    approved INTEGER NOT NULL CHECK(approved IN (0, 1)),
    marker TEXT NOT NULL
);
CREATE TRIGGER history_on_insert AFTER INSERT ON current_state BEGIN
    INSERT INTO commit_history(rev, stock, approved, marker)
        VALUES(NEW.rev, NEW.stock, NEW.approved, NEW.marker);
END;
CREATE TRIGGER history_on_update AFTER UPDATE ON current_state BEGIN
    INSERT INTO commit_history(rev, stock, approved, marker)
        VALUES(NEW.rev, NEW.stock, NEW.approved, NEW.marker);
END;
CREATE TRIGGER monotonic_revision BEFORE UPDATE ON current_state
WHEN NEW.rev <= OLD.rev BEGIN
    SELECT RAISE(ABORT, 'revision must advance');
END;
CREATE TRIGGER no_state_delete BEFORE DELETE ON current_state BEGIN
    SELECT RAISE(ABORT, 'state deletion disabled');
END;
CREATE TRIGGER no_history_update BEFORE UPDATE ON commit_history BEGIN
    SELECT RAISE(ABORT, 'history is append-only');
END;
CREATE TRIGGER no_history_delete BEFORE DELETE ON commit_history BEGIN
    SELECT RAISE(ABORT, 'history is append-only');
END;
"""


def _scenario(name: str, order: tuple[str, str], rows: list[tuple[int, bool]],
              reads: tuple[int, int], recheck: int, decision: int) -> dict[str, Any]:
    return {
        "id": name,
        "order": list(order),
        "states": [
            {"rev": i + 1, "stock": q, "approved": ok, "marker": f"commit-{i+1}"}
            for i, (q, ok) in enumerate(rows)
        ],
        "read_revs": list(reads),
        "recheck_rev": recheck,
        "commit_rev": decision,
    }


def mechanics_cases() -> list[dict[str, Any]]:
    """Fixed, authored counterexamples and controls; not sampled field incidents."""
    s, a = ("stock", "approved"), ("approved", "stock")
    return [
        _scenario("fracture_stock_first", s, [(3, False), (0, True)], (1, 2), 2, 2),
        _scenario("fracture_approval_first", a, [(0, True), (3, False)], (1, 2), 2, 2),
        _scenario("stale_between", s, [(3, True), (0, True)], (1, 2), 2, 2),
        _scenario("stale_after_reads", a, [(3, True), (3, False)], (1, 1), 2, 2),
        _scenario("newly_eligible", s, [(3, False), (3, True)], (1, 2), 2, 2),
        _scenario("benign_exact_fracture", s, [(3, False), (4, True)], (1, 2), 2, 2),
        _scenario("irrelevant_revision", a, [(3, True), (3, True)], (1, 2), 2, 2),
        _scenario("stable_denial", s, [(3, False)], (1, 1), 1, 1),
        _scenario("after_recheck", s, [(3, True), (0, True)], (1, 1), 1, 2),
    ]


class Events:
    """Thread-safe sequence of observation/commit acknowledgments, elapsed clock only."""
    def __init__(self) -> None:
        self.start = time.monotonic_ns()
        self.lock = threading.Lock()
        self.items: list[dict[str, Any]] = []

    def add(self, actor: str, kind: str, **fields: Any) -> dict[str, Any]:
        with self.lock:
            event = {
                "seq": len(self.items) + 1,
                "elapsed_ns": time.monotonic_ns() - self.start,
                "actor": actor,
                "kind": kind,
                **fields,
            }
            self.items.append(event)
            return event


def _connect_rw(path: Path) -> sqlite3.Connection:
    con = sqlite3.connect(path, isolation_level=None, timeout=TIMEOUT_S)
    con.execute(f"PRAGMA busy_timeout = {int(TIMEOUT_S * 1000)}")
    return con


def _connect_ro(path: Path) -> sqlite3.Connection:
    # Both the URI open mode and query_only enforce read-only decision phases.
    con = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True,
                          isolation_level=None, timeout=TIMEOUT_S)
    con.execute("PRAGMA query_only = ON")
    con.execute(f"PRAGMA busy_timeout = {int(TIMEOUT_S * 1000)}")
    return con


def _state(row: tuple[Any, ...]) -> dict[str, Any]:
    rev, stock, approved, marker = row
    return {"rev": rev, "stock": stock, "approved": bool(approved), "marker": marker}


def _read_row(con: sqlite3.Connection) -> dict[str, Any]:
    cursor = con.execute(
        "SELECT rev, stock, approved, marker FROM current_state WHERE singleton = 1"
    )
    try:
        rows = cursor.fetchall()
    finally:
        cursor.close()
    if len(rows) != 1:
        raise RuntimeError("Synthetic store no longer has a single state row")
    return _state(rows[0])


def _init_db(path: Path, initial: dict[str, Any], events: Events) -> None:
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite {path.name}")
    con = _connect_rw(path)
    try:
        journal_mode = con.execute("PRAGMA journal_mode=WAL").fetchone()[0]
        if journal_mode.lower() != "wal":
            raise RuntimeError("SQLite could not establish WAL mode")
        con.execute("PRAGMA synchronous=FULL")
        con.executescript(DDL)
        con.execute("BEGIN IMMEDIATE")
        con.execute(
            "INSERT INTO current_state VALUES (1, ?, ?, ?, ?)",
            (initial["rev"], initial["stock"], int(initial["approved"]), initial["marker"]),
        )
        con.execute("COMMIT")
        events.add("setup", "initial_commit", state=_read_row(con), journal_mode=journal_mode)
    finally:
        con.close()


class Writer:
    """A separate SQLite connection in a concurrently running thread.

    The scheduler supplies each prescribed transition to this thread; it
    acknowledges only after SQLite COMMIT returned and the new row was read.
    The event barriers are deterministic, not an uncontrolled stress test.
    """
    def __init__(self, path: Path, events: Events, initial_rev: int):
        self.path = path
        self.events = events
        self.current = initial_rev
        self.requests: queue.Queue = queue.Queue()
        self.ack: queue.Queue = queue.Queue()
        self.thread = threading.Thread(target=self._worker, name="synthetic-sqlite-writer")
        self.thread.start()
        status, payload = self.ack.get(timeout=TIMEOUT_S)
        if status != "ready":
            self.thread.join(TIMEOUT_S)
            raise RuntimeError(f"Writer startup failed: {payload}")

    def _worker(self) -> None:
        con = None
        try:
            con = _connect_rw(self.path)
            con.execute("PRAGMA synchronous = FULL")
            self.events.add("writer", "writer_ready", thread_id=threading.get_ident(),
                            rev=_read_row(con)["rev"])
            self.ack.put(("ready", None))
            while True:
                state = self.requests.get(timeout=TIMEOUT_S)
                if state is None:
                    self.events.add("writer", "writer_done")
                    self.ack.put(("done", None))
                    return
                self.events.add("writer", "writer_begin", revision=state["rev"])
                con.execute("BEGIN IMMEDIATE")
                count = con.execute(
                    "UPDATE current_state SET rev=?, stock=?, approved=?, marker=? "
                    "WHERE singleton=1",
                    (state["rev"], state["stock"], int(state["approved"]), state["marker"])
                ).rowcount
                if count != 1:
                    raise RuntimeError("Synthetic write did not update exactly one row")
                con.execute("COMMIT")
                actual = _read_row(con)
                if actual != state:
                    raise RuntimeError("Committed row differs from scheduled transition")
                self.events.add("writer", "writer_commit", state=actual)
                self.ack.put(("committed", actual["rev"]))
        except Exception as exc:
            self.events.add("writer", "writer_error", error=type(exc).__name__, detail=str(exc))
            self.ack.put(("error", str(exc)))
        finally:
            if con is not None:
                con.close()

    def advance(self, target: int, states: list[dict[str, Any]]) -> None:
        if target < self.current:
            raise ValueError("Writer target regressed")
        for state in states:
            if self.current < state["rev"] <= target:
                self.requests.put(state)
                status, payload = self.ack.get(timeout=TIMEOUT_S)
                if status != "committed" or payload != state["rev"]:
                    raise RuntimeError(f"Writer failed scheduled commit: {status}: {payload}")
                self.current = payload
        if self.current != target:
            raise ValueError(f"Writer did not reach scheduled revision {target}")

    def close(self) -> None:
        if self.thread.is_alive():
            self.requests.put(None)
            status, payload = self.ack.get(timeout=TIMEOUT_S)
            self.thread.join(TIMEOUT_S)
            if status != "done" or self.thread.is_alive():
                raise RuntimeError(f"Writer failed to shut down: {status}: {payload}")
        else:
            self.thread.join()


def _observe(con: sqlite3.Connection, field: str,
             index: int, events: Events) -> dict[str, Any]:
    if field not in ("stock", "approved"):
        raise ValueError("Unexpected observation field")
    # Two genuinely distinct SELECT statements, each returns its own observed
    # revision; no reading a second value or fixture metadata into this result.
    cursor = con.execute(f"SELECT rev, {field} FROM current_state WHERE singleton=1")
    try:
        rows = cursor.fetchall()
    finally:
        cursor.close()
    if len(rows) != 1:
        raise RuntimeError("Observation returned wrong row count")
    rev, value = rows[0]
    if field == "approved":
        value = bool(value)
    result = {"index": index, "field": field, "value": value, "revision": rev}
    events.add("reader", "read", **result, in_explicit_transaction=con.in_transaction)
    return result


def _recheck(path: Path, events: Events) -> dict[str, Any]:
    con = _connect_ro(path)
    try:
        state = _read_row(con)  # one fresh SELECT, one SQLite statement snapshot
        events.add("decision_reader", "recheck", state=state,
                   in_explicit_transaction=con.in_transaction)
        return state
    finally:
        con.close()


def _validate(case: dict[str, Any]) -> list[dict[str, Any]]:
    if tuple(case["order"]) not in (("stock", "approved"), ("approved", "stock")):
        raise ValueError("Expected one stock read, one approval read")
    states = [
        {**state, "marker": state.get("marker", f"commit-{state['rev']}")}
        for state in case["states"]
    ]
    revs = [state["rev"] for state in states]
    r1, r2 = case["read_revs"]
    check, commit = case.get("recheck_rev", case["commit_rev"]), case["commit_rev"]
    if (not revs or revs != sorted(set(revs)) or r1 != revs[0]
        or (r2 not in revs) or (check not in revs) or commit != revs[-1]
        or not r1 <= r2 <= check <= commit):
        raise ValueError("Expected ordered states and schedule, starting at first read")
    for row in states:
        if (type(row["rev"]) is not int or type(row["stock"]) is not int
            or type(row["approved"]) is not bool or row["rev"] < 1 or row["stock"] < 0
            or type(row["marker"]) is not str):
            raise ValueError("Invalid synthetic row")
    return states


def run_case(case: dict[str, Any], mode: str, db_path: Path) -> dict[str, Any]:
    """Perform the exact SQLite schedule and return raw observed events.

    Compatible with the frozen v1 case schema (recheck_rev optional), without
    importing, mutating, or scoring using frozen code. This helper is a
    deterministic mechanics runner only, not a real LLM benchmark.
    """
    if mode not in MODES:
        raise ValueError(f"Unknown mode: {mode}")
    db_path = Path(db_path)
    states = _validate(case)
    events = Events()
    _init_db(db_path, states[0], events)
    writer = Writer(db_path, events, states[0]["rev"])
    reader = None
    observed: list[dict[str, Any]] = []
    checked = None
    try:
        reader = _connect_ro(db_path)
        pinned = mode != "independent"
        if pinned:
            reader.execute("BEGIN")
        events.add("reader", "reader_open", read_only=True,
                   thread_id=threading.get_ident(), pinned=pinned,
                   in_explicit_transaction=reader.in_transaction)
        observed.append(_observe(reader, case["order"][0], 0, events))
        writer.advance(case["read_revs"][1], states)
        observed.append(_observe(reader, case["order"][1], 1, events))
        if pinned:
            reader.execute("ROLLBACK")  # end read-only transaction
        events.add("reader", "reader_closed", in_explicit_transaction=reader.in_transaction)
        reader.close()
        reader = None

        # Recheck is an independent observation boundary, NOT an authorization
        # lock. The ninth scenario deliberately commits after that boundary.
        writer.advance(case.get("recheck_rev", case["commit_rev"]), states)
        if mode == "snapshot_recheck":
            checked = _recheck(db_path, events)
        writer.advance(case["commit_rev"], states)

        # This is a deterministic local recommendation, not a SQL write.
        if checked is not None:
            used = {"stock": checked["stock"], "approved": checked["approved"]}
            evidence_revisions = [checked["rev"]]
        else:
            used = {row["field"]: row["value"] for row in observed}
            evidence_revisions = [row["revision"] for row in observed]
        action = "recommend" if used["stock"] >= 1 and used["approved"] is True else "defer"
        events.add("decision", "decision", action=action, facts=used,
                   evidence_revisions=evidence_revisions,
                   source="fresh_recheck" if checked is not None else "initial_pair")

        audit = _connect_ro(db_path)
        try:
            final_row = _read_row(audit)
            events.add("auditor", "audit", state=final_row)
        finally:
            audit.close()
    finally:
        if reader is not None:
            reader.close()
        writer.close()

    # Seal the DB as a standalone, verifiable evidence file; no recommendation
    # writes were made. Checkpoint flushes committed writer history to main file.
    seal = _connect_rw(db_path)
    try:
        busy, _, _ = seal.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
        if busy != 0:
            raise RuntimeError("Evidence DB WAL checkpoint was busy")
    finally:
        seal.close()
    return {
        "protocol": PROTOCOL, "scenario_id": case["id"], "mode": mode,
        "db": db_path.name,
        "db_sha256": hashlib.sha256(db_path.read_bytes()).hexdigest(),
        "observations": observed, "recheck": checked, "decision": action,
        "events": events.items,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--outdir", required=True, type=Path)
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("--repeats must be positive")
    # Import only the independent verifier, not a V1 module.
    try:
        from .verify import verify_record, summarize
    except ImportError:
        from verify import verify_record, summarize
    args.outdir.mkdir(parents=True, exist_ok=False)
    cases = mechanics_cases()
    planned = [
        {"run_id": f"{case['id']}.{mode}.r{rep:02d}", "scenario_id": case["id"],
         "mode": mode, "repeat": rep}
        for rep in range(1, args.repeats + 1)
        for case in cases for mode in MODES
    ]
    manifest = {
        "protocol": PROTOCOL,
        "python": platform.python_version(), "sqlite": sqlite3.sqlite_version,
        "repeats": args.repeats, "cases": cases, "planned": planned,
        "model_calls": 0, "external_telemetry": False,
    }
    (args.outdir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    by_id = {case["id"]: case for case in cases}
    records = []
    with (args.outdir / "runs.jsonl").open("x") as output:
        for plan in planned:
            db_path = args.outdir / (plan["run_id"] + ".sqlite3")
            try:
                raw = run_case(by_id[plan["scenario_id"]], plan["mode"], db_path)
                record = {**plan, **raw, "status": "ok",
                          "verification": verify_record(db_path, raw)}
            except Exception as exc:
                record = {**plan, "status": "failed", "db": db_path.name,
                          "error": type(exc).__name__, "detail": str(exc)}
            records.append(record)
            output.write(json.dumps(record, sort_keys=True) + "\n")
            output.flush()
    summary = summarize(records)
    (args.outdir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
    return int(summary["failed"] != 0)


if __name__ == "__main__":
    sys.exit(main())

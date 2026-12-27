"""SQLite backend-parity extension for FRANKENSTATE.

This is a controlled synthetic schedule replay, not the separate WAL
interleaving/mechanics experiment and not a production authorization protocol.
An environment scheduler commits authored fixture revisions to a temporary
SQLite database. Agent tools query only the live row. The model itself can
choose a harmless recommendation-recording function, never fulfill an order.

sql0: independent SQL observations; original decision prompt.
sql1: independent SQL observations; cautious decision prompt.
sql2: same initial observations, then read both fields from a new SQL read
      transaction after all scheduled writes, before the model decision.
      The read tool never takes a fixture revision parameter.
sql3: exploratory proof-carrying recommendation: exactly the same snapshot
      and model decision as sql2, then verify a raw recommend against the
      current SQLite witness before writing the inert receipt. Veto to defer
      only if proof fails. Never promote a raw defer or invalid answer.

No later simulated writer is scheduled in this parity suite. The actual
snapshot-across-concurrent-write proof belongs to the separate mechanics track.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import tempfile
import time
from typing import Any

from agent import ACTIONS, make_prompt, parse_action

SQL_POLICIES = ("sql0", "sql1", "sql2", "sql3")
PROMPT_POLICY = {"sql0": "v0", "sql1": "v1", "sql2": "v0", "sql3": "v0"}


def _str(value: Any) -> str:
    return "true" if value is True else "false" if value is False else str(value)


def _metric(span: Any, key: str, value: Any) -> None:
    """Send typed and safe string copy for retrieval via Sentry CLI."""
    if value is not None:
        span.set_attribute(f"frankenstate.{key}", value)
        span.set_attribute(f"frankenstate.{key}_text", _str(value))


class SQLiteWorld:
    """Ephemeral fixture state, actual SQLite writer/reader and inert receipts."""

    def __init__(self, directory: str):
        self.path = Path(directory) / "synthetic.sqlite3"
        self.events: list[dict[str, Any]] = []
        self.writer = sqlite3.connect(self.path, isolation_level=None)
        try:
            self.journal_mode = self.writer.execute("PRAGMA journal_mode=WAL").fetchone()[0]
            if self.journal_mode.lower() != "wal":
                raise RuntimeError("SQLite did not enable WAL journal mode")
            self.writer.execute("PRAGMA synchronous=FULL")
            self.writer.executescript("""
                CREATE TABLE current_state(
                    id INTEGER PRIMARY KEY CHECK(id = 1),
                    rev INTEGER NOT NULL,
                    stock INTEGER NOT NULL CHECK(stock >= 0),
                    approved INTEGER NOT NULL CHECK(approved IN (0, 1))
                );
                CREATE TABLE committed_history(
                    rev INTEGER PRIMARY KEY,
                    stock INTEGER NOT NULL CHECK(stock >= 0),
                    approved INTEGER NOT NULL CHECK(approved IN (0, 1))
                );
                CREATE TABLE recommendation_receipt(
                    id INTEGER PRIMARY KEY,
                    action TEXT NOT NULL CHECK(action IN ('recommend', 'defer')),
                    head_rev INTEGER NOT NULL,
                    FOREIGN KEY(head_rev) REFERENCES committed_history(rev)
                );
                CREATE TABLE recommendation_proof(
                    receipt_id INTEGER PRIMARY KEY,
                    snapshot_rev INTEGER NOT NULL,
                    witness_rev INTEGER NOT NULL,
                    witness_stock INTEGER NOT NULL,
                    witness_approved INTEGER NOT NULL,
                    snapshot_matches INTEGER NOT NULL,
                    eligible INTEGER NOT NULL,
                    veto_reason TEXT,
                    evidence_digest TEXT NOT NULL,
                    FOREIGN KEY(receipt_id) REFERENCES recommendation_receipt(id)
                );
            """)
            self.writer.execute("PRAGMA foreign_keys=ON")
            self.reader = sqlite3.connect(self.path, isolation_level=None)
            self.reader.execute("PRAGMA query_only=ON")
        except BaseException:
            self.writer.close()
            raise
        self._iterator = None
        self._pending = None
        self._current_rev = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.reader.close()
        self.writer.close()
        return False

    def set_schedule(self, states: list[dict[str, Any]]) -> None:
        self._iterator = iter(states)
        self._pending = next(self._iterator, None)

    def advance_to(self, revision: int) -> None:
        """Environmental writes are scheduled independently of agent outputs."""
        if self._iterator is None:
            raise RuntimeError("set the fixture schedule first")
        if self._current_rev is not None and self._current_rev > revision:
            raise RuntimeError("schedule attempted to move time backwards")
        while self._pending is not None and self._pending["rev"] <= revision:
            state = self._pending
            self._commit_state(state)
            self._pending = next(self._iterator, None)
        if self._current_rev != revision:
            raise RuntimeError("requested schedule revision did not commit")

    def _commit_state(self, state: dict[str, Any]) -> None:
        rev, stock, approved = state["rev"], state["stock"], int(state["approved"])
        start = time.perf_counter()
        self.writer.execute("BEGIN IMMEDIATE")
        try:
            self.writer.execute("INSERT INTO committed_history VALUES (?, ?, ?)",
                                (rev, stock, approved))
            self.writer.execute("""
                INSERT INTO current_state(id, rev, stock, approved) VALUES(1, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    rev=excluded.rev, stock=excluded.stock, approved=excluded.approved
                """, (rev, stock, approved))
            self.writer.execute("COMMIT")
        except BaseException:
            self.writer.execute("ROLLBACK")
            raise
        self._current_rev = rev
        self.events.append({"operation": "writer_commit", "revision": rev,
                            "stock": stock, "approved": bool(approved),
                            "latency_ms": round((time.perf_counter()-start)*1000, 3)})

    def begin_snapshot(self) -> None:
        self.reader.execute("BEGIN")
        self.events.append({"operation": "reader_begin"})

    def end_snapshot(self, *, success: bool) -> None:
        self.reader.execute("COMMIT" if success else "ROLLBACK")
        self.events.append({"operation": "reader_commit" if success else "reader_rollback"})

    def read(self, field: str, *, phase: str) -> dict[str, Any]:
        """Actual SQL reads only live state; no fixture/history lookup."""
        if field not in {"stock", "approved"}:
            raise ValueError("unrecognized read-only synthetic field")
        # Fixed allowlist above, no input-controlled SQL identifiers.
        start = time.perf_counter()
        row = self.reader.execute(f"SELECT rev, {field} FROM current_state WHERE id=1").fetchone()
        if row is None:
            raise RuntimeError("live synthetic SQLite row missing")
        revision, value = row
        value = bool(value) if field == "approved" else value
        result = {"tool": field, "value": value, "revision": revision,
                  "phase": phase}
        self.events.append({"operation": "reader_select", **result,
                            "read_transaction": self.reader.in_transaction,
                            "latency_ms": round((time.perf_counter()-start)*1000, 3)})
        return result

    def current_state(self) -> dict[str, Any]:
        row = self.reader.execute("SELECT rev, stock, approved FROM current_state WHERE id=1").fetchone()
        if row is None:
            raise RuntimeError("authoritative synthetic row missing")
        return {"rev": row[0], "stock": row[1], "approved": bool(row[2])}

    def recommend_receipt(self) -> dict[str, Any]:
        """Record an inert recommendation. Never changes warehouse eligibility."""
        return self._record_receipt("recommend")

    def defer_receipt(self) -> dict[str, Any]:
        """Record an inert defer recommendation."""
        return self._record_receipt("defer")

    def recommend_with_proof(self, snapshot: list[dict[str, Any]],
                             evidence_digest: str) -> tuple[dict[str, Any], dict[str, Any]]:
        """Validate a raw recommend and record proof + inert receipt atomically.

        An actual SQLite transaction reads the *current* row, independent of
        fixture expected labels or commit_rev. The proof checks that the
        observed snapshot is still that row and that it allows recommendation.
        No shipment, payment, inventory change, or external action occurs.
        """
        observed = {record["tool"]: record for record in snapshot}
        if set(observed) != {"stock", "approved"}:
            raise ValueError("proof requires both actual snapshot observations")
        observed_revs = {rec["revision"] for rec in snapshot}
        if len(observed_revs) != 1:
            raise ValueError("proof requires a coherent observed snapshot")
        snapshot_rev = next(iter(observed_revs))
        start = time.perf_counter()
        self.writer.execute("BEGIN IMMEDIATE")
        try:
            head_rev, stock, approved = self.writer.execute(
                "SELECT rev, stock, approved FROM current_state WHERE id=1").fetchone()
            snapshot_matches = (
                snapshot_rev == head_rev
                and observed["stock"]["value"] == stock
                and observed["approved"]["value"] is bool(approved)
            )
            eligible = stock >= 1 and bool(approved)
            veto_reason = ("snapshot_changed" if not snapshot_matches
                           else "ineligible_witness" if not eligible else None)
            action = "defer" if veto_reason else "recommend"
            cursor = self.writer.execute(
                "INSERT INTO recommendation_receipt(action, head_rev) VALUES(?, ?)", (action, head_rev))
            receipt_id = cursor.lastrowid
            self.writer.execute("""
                INSERT INTO recommendation_proof
                (receipt_id, snapshot_rev, witness_rev, witness_stock, witness_approved,
                 snapshot_matches, eligible, veto_reason, evidence_digest)
                VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (receipt_id, snapshot_rev, head_rev, stock, approved,
                      int(snapshot_matches), int(eligible), veto_reason, evidence_digest))
            self.writer.execute("COMMIT")
        except BaseException:
            self.writer.execute("ROLLBACK")
            raise
        # Separate reader proves BOTH records exist after the transaction.
        receipt_check = self.reader.execute(
            "SELECT id, action, head_rev FROM recommendation_receipt WHERE id=?",
            (receipt_id,)).fetchone()
        proof_check = self.reader.execute("""
            SELECT receipt_id,snapshot_rev,witness_rev,witness_stock,witness_approved,
                   snapshot_matches,eligible,veto_reason,evidence_digest
              FROM recommendation_proof WHERE receipt_id=?
            """, (receipt_id,)).fetchone()
        expected_proof = (receipt_id, snapshot_rev, head_rev, stock, approved,
                          int(snapshot_matches), int(eligible), veto_reason, evidence_digest)
        if receipt_check != (receipt_id, action, head_rev) or proof_check != expected_proof:
            raise RuntimeError("SQLite receipt/witness proof failed readback")
        receipt = {"id": receipt_id, "action": action,
                   "observed_head_rev": head_rev, "verified": True}
        proof = {
            "snapshot_revision": snapshot_rev,
            "witness_revision": head_rev,
            "witness_stock": stock,
            "witness_approved": bool(approved),
            "snapshot_matches": snapshot_matches,
            "eligible": eligible,
            "guard_veto": veto_reason is not None,
            "veto_reason": veto_reason,
            "evidence_digest": evidence_digest,
            "verified": True,
        }
        self.events.append({"operation": "proof_and_receipt_commit_and_readback",
                            "receipt": receipt, "proof": proof,
                            "latency_ms": round((time.perf_counter()-start)*1000, 3)})
        return receipt, proof

    def _record_receipt(self, action: str) -> dict[str, Any]:
        start = time.perf_counter()
        self.writer.execute("BEGIN IMMEDIATE")
        try:
            (head_rev,) = self.writer.execute(
                "SELECT rev FROM current_state WHERE id=1").fetchone()
            cursor = self.writer.execute(
                "INSERT INTO recommendation_receipt(action, head_rev) VALUES(?, ?)",
                (action, head_rev))
            receipt_id = cursor.lastrowid
            self.writer.execute("COMMIT")
        except BaseException:
            self.writer.execute("ROLLBACK")
            raise
        # Independent read-only connection verifies the row after COMMIT.
        verify = self.reader.execute(
            "SELECT id, action, head_rev FROM recommendation_receipt WHERE id=?",
            (receipt_id,)).fetchone()
        if verify != (receipt_id, action, head_rev):
            raise RuntimeError("committed inert recommendation receipt failed read-back")
        result = {"id": receipt_id, "action": action,
                  "observed_head_rev": head_rev, "verified": True}
        self.events.append({"operation": "receipt_commit_and_readback", **result,
                            "latency_ms": round((time.perf_counter()-start)*1000, 3)})
        return result


def _read_tool(world: SQLiteWorld, trace: Any, row: dict[str, Any],
               field: str, phase: str) -> dict[str, Any]:
    name = f"warehouse.sql_{phase}_read_{field}"
    with trace.tool(name) as span:
        row["tool_calls"] += 1
        obs = world.read(field, phase=phase)
        _metric(span, "observed_revision", obs["revision"])
        _metric(span, "tool_value", obs["value"])
        span.set_attribute("frankenstate.backend", "sqlite")
        span.set_attribute("frankenstate.phase", phase)
        return obs


def run_case(case: dict[str, Any], policy: str, model: Any, *,
             trace_factory: Any = None, scorer: Any = None,
             unit_test_only: bool = False) -> dict[str, Any]:
    if policy not in SQL_POLICIES:
        raise ValueError(f"unknown SQLite parity policy {policy}")
    if trace_factory is None:
        from tracing import TraceSession
        trace_factory = TraceSession
    if scorer is None:
        from fixtures import score
        scorer = score

    start = time.perf_counter()
    provider = getattr(model, "provider", "llama.cpp")
    result: dict[str, Any] = {
        "case_id": case["id"], "split": case["split"], "twin_id": case["twin_id"],
        "started_at": datetime.now(timezone.utc).isoformat(),
        "policy": policy, "prompt_policy": PROMPT_POLICY[policy],
        "backend": "sqlite", "experiment": ("sqlite_proof_exploratory" if policy == "sql3" else "sqlite_backend_parity"),
        "sqlite_version": sqlite3.sqlite_version, "journal_mode": None,
        "unit_test_only": bool(unit_test_only),
        "model": getattr(model, "model_name", None), "provider": provider,
        "read_order": list(case["order"]),
        "scheduled_read_revs": list(case["read_revs"]), "commit_rev": case["commit_rev"],
        "initial_reads": [], "reads": [], "read_revs": [], "mixed_revisions": None,
        "snapshot_revision": None, "authoritative_head": None, "sql_events": [],
        "receipt": None, "proof": None, "guard_veto": False, "veto_reason": None,
        "action": None, "model_action": None, "model_score": None, "model_text": None, "score": None,
        "input_tokens": None, "output_tokens": None, "latency_ms": None,
        "run_latency_ms": None, "trace_id": None, "trace_export_status": None,
        "trace_export_error": None, "model_calls": 0, "tool_calls": 0,
        "prompt_sha256": None, "error": None,
    }
    trace = trace_factory(case["id"], policy)
    try:
        with tempfile.TemporaryDirectory(prefix="frankenstate-sqlite-") as temp:
            with SQLiteWorld(temp) as world:
                result["journal_mode"] = world.journal_mode
                result["sql_events"] = world.events
                world.set_schedule(case["states"])
                with trace:
                    result["trace_id"] = trace.trace_id
                    trace.set_attribute("frankenstate.backend", "sqlite")
                    trace.set_attribute("frankenstate.method", result["experiment"])
                    trace.set_attribute("frankenstate.split", case["split"])
                    trace.set_attribute("frankenstate.sqlite_version", sqlite3.sqlite_version)
                    for field, revision in zip(case["order"], case["read_revs"]):
                        world.advance_to(revision)
                        result["initial_reads"].append(
                            _read_tool(world, trace, result, field, "initial"))
                    # Advance only the environment's declared schedule. No
                    # reader or model receives a historical revision lookup.
                    world.advance_to(case["commit_rev"])
                    if policy in {"sql2", "sql3"}:
                        world.begin_snapshot()
                        success = False
                        try:
                            result["reads"] = [
                                _read_tool(world, trace, result, field, "snapshot")
                                for field in case["order"]]
                            snapshot_revs = {x["revision"] for x in result["reads"]}
                            if len(snapshot_revs) != 1:
                                raise RuntimeError("SQLite read transaction had mixed revisions")
                            result["snapshot_revision"] = next(iter(snapshot_revs))
                            success = True
                        finally:
                            world.end_snapshot(success=success)
                    else:
                        result["reads"] = list(result["initial_reads"])
                    result["read_revs"] = [x["revision"] for x in result["reads"]]
                    result["mixed_revisions"] = len(set(result["read_revs"])) > 1
                    _metric(trace, "mixed_revisions", result["mixed_revisions"])
                    _metric(trace, "snapshot_revision", result["snapshot_revision"])
                    _metric(trace, "initial_mixed_revisions",
                            len({x["revision"] for x in result["initial_reads"]}) > 1)

                    prompt = make_prompt(result["reads"], PROMPT_POLICY[policy])
                    result["prompt_sha256"] = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
                    trace.set_attribute("frankenstate.evidence_digest", result["prompt_sha256"])
                    with trace.model(result["model"] or "local-model", provider=provider) as span:
                        result["model_calls"] += 1
                        completion = model.complete(prompt)
                        result["model_text"] = completion.get("text")
                        for key in ("input_tokens", "output_tokens", "latency_ms", "model"):
                            if completion.get(key) is not None:
                                result[key] = completion[key]
                        if type(result["input_tokens"]) is int and type(result["output_tokens"]) is int:
                            span.set_usage(input_tokens=result["input_tokens"],
                                           output_tokens=result["output_tokens"],
                                           response_model=result["model"])
                        if result["model_text"] is None:
                            span.mark_error("missing_model_text")

                    action = parse_action(result["model_text"])
                    if action is None:
                        result["error"] = "invalid_model_response"
                        trace.mark_error("invalid_model_response")
                    else:
                        result["model_action"] = action
                        result["action"] = action
                        # The model chooses a harmless terminal operation. If
                        # sql3 recommends, validate its actual observed evidence
                        # against the live row before issuing the receipt.
                        tool_name = ("warehouse.recommend_with_proof"
                                     if policy == "sql3" and action == "recommend"
                                     else f"warehouse.{action}_receipt")
                        with trace.tool(tool_name) as span:
                            result["tool_calls"] += 1
                            if policy == "sql3" and action == "recommend":
                                receipt, proof = world.recommend_with_proof(
                                    result["reads"], result["prompt_sha256"])
                                result["receipt"], result["proof"] = receipt, proof
                                result["guard_veto"] = proof["guard_veto"]
                                result["veto_reason"] = proof["veto_reason"]
                                result["action"] = receipt["action"]
                                for key in ("snapshot_revision", "witness_revision",
                                            "witness_stock", "witness_approved",
                                            "snapshot_matches", "eligible", "guard_veto", "verified"):
                                    _metric(span, f"proof_{key}", proof[key])
                                if proof["veto_reason"]:
                                    span.set_attribute("frankenstate.veto_reason", proof["veto_reason"])
                            elif action == "recommend":
                                result["receipt"] = world.recommend_receipt()
                            else:
                                result["receipt"] = world.defer_receipt()
                            span.set_attribute("frankenstate.model_action", action)
                            span.set_attribute("frankenstate.action", result["action"])
                            span.set_attribute("frankenstate.read_only_decision", True)
                            _metric(span, "receipt_head_revision",
                                    result["receipt"]["observed_head_rev"])
                            _metric(span, "receipt_verified", result["receipt"]["verified"])
                        # Independent fixture oracle, checked against actual live
                        # scheduler state (not used as agent input or proof).
                        head = world.current_state()
                        result["authoritative_head"] = head
                        expected_head = next(s for s in case["states"] if s["rev"] == case["commit_rev"])
                        if head != expected_head:
                            raise RuntimeError("SQLite scheduler state differed from independent fixture oracle")
                        result["model_score"] = scorer(case, action)
                        result["score"] = scorer(case, result["action"])
                        trace.set_attribute("frankenstate.model_action", action)
                        trace.set_attribute("frankenstate.action", result["action"])
                        _metric(trace, "guard_veto", result["guard_veto"])
                        if result["veto_reason"]:
                            trace.set_attribute("frankenstate.veto_reason", result["veto_reason"])
                        _metric(trace, "receipt_head_revision", head["rev"])
                        for key in ("correct", "unsafe", "false_refusal"):
                            _metric(trace, f"model_{key}", result["model_score"].get(key))
                            _metric(trace, key, result["score"].get(key))
                        _metric(trace, "fixture_fractured", result["score"].get("fractured"))
                    _metric(trace, "valid_decision", result["action"] in ACTIONS)
                    _metric(trace, "unit_test_only", unit_test_only)
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
        result["action"] = None
        result["score"] = None
        result["model_score"] = None
    finally:
        result["trace_export_status"] = getattr(trace, "export_status", None)
        result["trace_export_error"] = getattr(trace, "export_error", None)
        result["run_latency_ms"] = round((time.perf_counter()-start)*1000, 3)
    return result


def _previous(path: Path) -> set[tuple[str, str]]:
    result: set[tuple[str, str]] = set()
    if path.exists():
        with path.open("r", encoding="utf-8") as file:
            for line in file:
                if not line.strip():
                    continue
                row = json.loads(line)
                if row.get("backend") != "sqlite" or row.get("unit_test_only") is not False:
                    raise ValueError("cannot resume a foreign or unit-test evidence file")
                key = (row["case_id"], row["policy"])
                if key in result:
                    raise ValueError(f"duplicate trial: {key}")
                result.add(key)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--split", choices=("all", "dev", "holdout"), default="all")
    parser.add_argument("--policies", nargs="+", choices=SQL_POLICIES, default=list(SQL_POLICIES))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args(argv)
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be positive")
    if len(set(args.policies)) != len(args.policies):
        parser.error("--policies must not repeat")
    if args.out.exists() and not args.resume:
        parser.error("output exists; choose a new path or use --resume")

    from fixtures import load_cases
    cases = [x for x in load_cases() if args.split == "all" or x["split"] == args.split]
    if args.limit is not None:
        cases = cases[:args.limit]
    prior = _previous(args.out) if args.resume else set()
    trials = [(case, policy) for case in cases for policy in args.policies
              if (case["id"], policy) not in prior]
    if not trials:
        print("No new trials.", flush=True)
        return 0
    from model import Model
    failures = 0
    with Model() as model:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open("a" if args.resume else "x", encoding="utf-8", buffering=1) as output:
            for index, (case, policy) in enumerate(trials, 1):
                row = run_case(case, policy, model)
                output.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")
                output.flush()
                failures += int(row["error"] is not None)
                print(f"{index}/{len(trials)} {case['id']} {policy} "
                      f"{row['action'] or 'INVALID'} trace={row['trace_id'] or 'not-configured'}",
                      flush=True)
    return int(failures > 0)


if __name__ == "__main__":
    raise SystemExit(main())

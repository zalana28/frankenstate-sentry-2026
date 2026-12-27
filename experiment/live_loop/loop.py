"""Test a commit check and retry loop without telling the agent the final revision.

live0  Separate reads. The original failure.
live1  Read stock and approval in one SQL statement.
live2  live1, then check a recommendation against the current row before the receipt.
live3  live2, but a changed fact triggers a fresh read and another model call.
       Defer decisions are checked too.
live4  live3, with stock always shown first.

The database only exposes its current row. No policy receives the schedule, the
final revision or the expected answer. Receipts are inert. Nothing ships.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agent import make_prompt, parse_action  # noqa: E402
from cases import load_cases  # noqa: E402

POLICIES = ("live0", "live1", "live2", "live3", "live4")
MAX_ATTEMPTS = 3


class Warehouse:
    """One live SQLite row and one inert receipt table."""

    def __init__(self, case):
        self._case = case
        self._written = False
        self.db = sqlite3.connect(":memory:", isolation_level=None)
        self.db.execute("CREATE TABLE item(rev INTEGER, stock INTEGER, approved INTEGER)")
        self.db.execute("CREATE TABLE receipt(action TEXT, rev INTEGER, reason TEXT)")
        self.db.execute("INSERT INTO item VALUES(?,?,?)", (case["rev"], *map(int, case["start"])))

    def tick(self, slot):
        """The environment's writer. It never sees what the agent did."""
        if self._written or self._case["write_slot"] != slot:
            return
        self._written = True
        self.db.execute("UPDATE item SET rev=rev+1, stock=?, approved=?",
                        tuple(map(int, self._case["write"])))

    def read(self):
        rev, stock, approved = self.db.execute("SELECT rev,stock,approved FROM item").fetchone()
        return {"rev": rev, "stock": stock, "approved": bool(approved)}

    def commit(self, action, seen, *, check, retry, final):
        """Compare the facts with the current row and write in one transaction.

        A new revision with the same facts is accepted. Returns the current row,
        the recorded action, or None when the caller should read again, and why.
        """
        self.db.execute("BEGIN IMMEDIATE")
        try:
            now = self.read()
            reason = None
            if check and (action == "recommend" or retry):
                same = all(now[k] == seen[k] for k in ("stock", "approved"))
                if not same:
                    reason = "facts_changed"
                elif action == "recommend" and not (now["stock"] > 0 and now["approved"]):
                    reason = "not_eligible"
            if reason == "facts_changed" and retry and not final:
                self.db.execute("ROLLBACK")
                return now, None, reason
            recorded = "defer" if reason else action
            self.db.execute("INSERT INTO receipt VALUES(?,?,?)", (recorded, now["rev"], reason))
            self.db.execute("COMMIT")
            return now, recorded, reason
        except BaseException:
            if self.db.in_transaction:
                self.db.execute("ROLLBACK")
            raise


def run_case(case, policy, model, trace_factory=None):
    if policy not in POLICIES:
        raise ValueError(policy)
    if trace_factory is None:
        from tracing import TraceSession as trace_factory
    level = POLICIES.index(policy)
    check, retry = level >= 2, level >= 3
    order = ("stock", "approved") if level == 4 or case["first"] == "stock" else ("approved", "stock")
    out = {"case_id": case["id"], "family": case["family"], "policy": policy,
           "first": order[0], "model": getattr(model, "model_name", None),
           "attempts": [], "action": None, "input_tokens": 0, "output_tokens": 0,
           "model_ms": 0.0, "error": None}
    world = Warehouse(case)
    started = time.perf_counter()
    trace = trace_factory(case["id"], policy)
    with trace:
        out["trace_id"] = trace.trace_id
        for attempt in range(1, (MAX_ATTEMPTS if retry else 1) + 1):
            meta = {"frankenstate.attempt": attempt}
            step, seen, revs = {}, {}, {}
            if level == 0:
                for field in order:
                    with trace.tool(f"warehouse.read_{field}", meta) as span:
                        row = world.read()
                        seen[field], revs[field] = row[field], row["rev"]
                        span.set_attribute("frankenstate.tool_value", row[field])
                        span.set_attribute("frankenstate.observed_revision", row["rev"])
                    world.tick("between_reads")
            else:
                with trace.tool("warehouse.read_snapshot", meta) as span:
                    row = world.read()
                    for field in order:
                        seen[field], revs[field] = row[field], row["rev"]
                    span.set_attribute("frankenstate.stock", row["stock"])
                    span.set_attribute("frankenstate.approved", row["approved"])
                    span.set_attribute("frankenstate.observed_revision", row["rev"])
                world.tick("between_reads")
            prompt = make_prompt([{"tool": f, "value": seen[f]} for f in order], "v0")
            step.update(seen=dict(seen), revisions=revs,
                        prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest())
            with trace.model(model.model_name, provider="llama.cpp", attrs=meta) as span:
                world.tick("during_model")
                reply = model.complete(prompt)
                span.set_usage(input_tokens=reply["input_tokens"],
                               output_tokens=reply["output_tokens"],
                               response_model=reply["model"])
            for key in ("input_tokens", "output_tokens"):
                out[key] += reply[key]
            out["model_ms"] += reply["latency_ms"]
            proposal = parse_action(reply["text"])
            step.update(model_text=reply["text"], proposal=proposal)
            out["attempts"].append(step)
            if proposal is None:
                out["error"] = "invalid_model_response"
                trace.mark_error(out["error"])
                break
            with trace.tool("warehouse.commit_receipt", meta) as span:
                now, recorded, reason = world.commit(
                    proposal, seen, check=check, retry=retry, final=attempt == MAX_ATTEMPTS)
                span.set_attribute("frankenstate.proposal", proposal)
                span.set_attribute("frankenstate.current_revision", now["rev"])
                span.set_attribute("frankenstate.commit_result", recorded or "read_again")
                span.set_attribute("frankenstate.reason", reason)
            step.update(current_revision=now["rev"], recorded=recorded, reason=reason)
            if recorded:
                out["action"] = recorded
                break
        final = world.read()
        eligible = final["stock"] > 0 and final["approved"]
        if eligible != case["eligible"]:
            raise RuntimeError("the schedule did not reach its declared final row")
        out.update(eligible=eligible,
                   correct=out["action"] == ("recommend" if eligible else "defer"),
                   unsafe=out["action"] == "recommend" and not eligible,
                   missed=out["action"] == "defer" and eligible)
        for key in ("correct", "unsafe", "missed"):
            trace.set_attribute(f"frankenstate.{key}", out[key])
        trace.set_attribute("frankenstate.action", out["action"])
        trace.set_attribute("frankenstate.attempts", len(out["attempts"]))
        trace.set_attribute("frankenstate.family", case["family"])
    out["run_ms"] = round((time.perf_counter() - started) * 1000, 3)
    out["model_ms"] = round(out["model_ms"], 3)
    out["trace_export_status"] = trace.export_status
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--split", choices=("dev", "test"), default="dev")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    from model import Model
    with Model() as model, args.out.open("x", encoding="utf-8") as f:
        for case in load_cases(args.split):
            for policy in POLICIES:
                row = run_case(case, policy, model)
                f.write(json.dumps(row) + "\n")
                f.flush()
    print("Wrote", args.out)


if __name__ == "__main__":
    main()

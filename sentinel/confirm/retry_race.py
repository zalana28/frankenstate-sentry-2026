"""Paired local SQLite stress test. No model, Sentry SDK or network required."""
from contextlib import closing
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from guard import Guard

PLAN_HASH = "3069841852392ab6b11cea110cc326492222199a2bde8e2c5a23fb2098ba6bc0"


def check(valid, label):
    if not valid:
        raise ValueError(label)


def load(path, digest):
    data = path.read_bytes()
    check(sha256(data).hexdigest() == digest, f"Changed input: {path.name}")
    return json.loads(data)


def measure():
    plan = load(HERE/"race-plan.json", PLAN_HASH)
    check(sha256((HERE.parent/"guard.py").read_bytes()).hexdigest() == plan["guard_sha256"],
          "Run with the frozen guard")
    archive = load(HERE/"current/pilot.json", plan["archive_sha256"])
    [source] = [row for row in archive if row["case"] == plan["source_case"]]
    check(source["raw"] == source["receipt"]["proposal"] == "recommend" and
          source["receipt"]["verified_revision"] == 1, "Unmatched proposal")
    [chat] = [s for s in map(json.loads, (HERE/"current/spans.jsonl").read_text().splitlines())
              if s["trace"] == source["trace"] and s["span.op"] == "gen_ai.chat"]
    check(chat["frankenstate.proposal"] == source["raw"], "Proposal disagrees with chat span")
    traces = []
    for i, (second, third) in enumerate(product(plan["states"], repeat=2)):
        for timing in ("before", "after"):
            cid = f"local-{i:02}-{timing}"
            with TemporaryDirectory() as root:
                g = Guard(Path(root)/"state.sqlite")
                g.seed(cid, source["domain"], 1, *plan["initial"])
                g.change(cid, 2, *second)
                first = g.record(cid, cid, source["raw"], 1)
                check((first["action"], first["reason"]) == ("defer", "stale_revision"), cid)
                if timing == "before":
                    g.change(cid, 3, *third)
                snapshot = g.read(cid)
                if timing == "after":
                    g.change(cid, 3, *third)
                last = g.record(cid+"-retry", cid, first["proposal"], snapshot["revision"])
                # Score only after both transactions. Read the ledger independently of Guard.
                with closing(sqlite3.connect(g.path.as_uri()+"?mode=ro", uri=True)) as db:
                    rows = db.execute("SELECT revision,stock,approved FROM ledger WHERE kind != 'record' "
                                      "ORDER BY seq").fetchall()
                    counts = db.execute("SELECT COUNT(*), COUNT(DISTINCT request_id) FROM receipts").fetchone()
                check(rows == [(1, *plan["initial"]), (2, *second), (3, *third)], cid)
                check(counts == (2, 2) and g.audit()["ok"], cid)
                rev, stock, approved = rows[-1]
                check((last["commit_revision"], last["stock"], last["approved"]) == rows[-1], cid)
                eligible = stock > 0 and approved == 1
                acted = last["action"] == "recommend"
                check(not acted or (eligible and last["verified_revision"] == rev), cid)
                traces.append(dict(pair=i, update=timing, r2=second, r3=third,
                                   snapshot=snapshot["revision"], eligible=eligible,
                                   action=last["action"], reason=last["reason"]))
    summary = {}
    for timing in ("before", "after"):
        group = [x for x in traces if x["update"] == timing]
        check(len({x["pair"] for x in group}) == len(group) == 16, "Missing schedule")
        summary[timing] = dict(schedules=len(group), eligible=sum(x["eligible"] for x in group),
            kept=sum(x["eligible"] and x["action"] == "recommend" for x in group),
            unsafe=sum(not x["eligible"] and x["action"] == "recommend" for x in group),
            expired=sum(x["reason"] == "stale_revision" for x in group))
    return dict(protocol=PLAN_HASH, local_only=True, source_chat=chat["id"], summary=summary, rows=traces)


if __name__ == "__main__":
    result = measure()
    if sys.argv[1:] == ["--check"]:
        check(result == json.loads((HERE/"retry-race.json").read_text()), "Saved results changed")
        print(json.dumps(result["summary"]))
    elif not sys.argv[1:]:
        print(json.dumps(result, indent=2))
    else:
        raise SystemExit("Use no arguments or --check")

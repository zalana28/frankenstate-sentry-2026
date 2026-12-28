"""Offline independent schedule replay and optional Sentry export reconciliation."""
import argparse
from collections import defaultdict
from contextlib import closing
from datetime import datetime
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
import re
import sqlite3
import sys

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from monitor import metrics
from pilot import prompt_for
from research import require

F = "frankenstate."
RUNS = {"confirm-01", "confirm-02", "confirm-03"}
MODEL = "qwen2.5-1.5b-instruct"


def parse(text):
    def unique(items):
        require(len(items) == len(dict(items)), "duplicate JSON key")
        return dict(items)
    def bad_number(_):
        raise ValueError("invalid JSON number")
    return json.loads(text, object_pairs_hook=unique, parse_constant=bad_number)


def read(path):
    text = path.read_text()
    return [parse(line) for line in text.splitlines()] if path.suffix == ".jsonl" else parse(text)


def same(a, b, label):
    # Python considers True == 1. A stored boolean permission must remain boolean.
    require(json.dumps(a, sort_keys=True, allow_nan=False) == json.dumps(b, sort_keys=True, allow_nan=False), label)


def action(text):
    require(type(text) is str, "invalid model response")
    x = text.strip().lower()
    return x if x in ("recommend", "defer") else "review"


def replay(row, i, schedule, archived, ledger, receipts, run_id):
    """Reconstruct every event, without Guard, the investigator, or access to expected labels."""
    cid = f"S-{25+i:03}"
    domain = "warehouse" if i < 12 else "booking"
    scenario, first, initial, between, before, after = schedule
    rev, state = 0, None

    def move(pair):
        nonlocal rev, state
        if pair is None:
            return
        rev, state = rev + 1, pair
        ledger.append([len(ledger)+1, "seed" if rev == 1 else "change", cid, domain, rev,
                       state[0], int(state[1]), None, None, None])

    def read_field(k):
        return dict(tool=k, revision=rev, value=state[0 if k == "stock" else 1])

    def write(request, proposal, proof_revision):
        seq = len(ledger) + 1
        ledger.append([seq, "record", cid, None, None, None, None, request, proposal, proof_revision])
        result, reason = proposal, "proposal_" + proposal
        if proposal == "recommend":
            if proof_revision != rev:
                result, reason = "defer", "stale_revision"
            elif not state[0] or not state[1]:
                result, reason = "defer", "ineligible"
            else:
                reason = "verified"
        receipt = dict(seq=seq, request_id=request, case_id=cid, domain=domain, proposal=proposal,
                       verified_revision=proof_revision, commit_revision=rev, stock=state[0], approved=state[1],
                       action=result, reason=reason)
        receipts.append({**receipt, "approved": int(state[1])})
        return receipt

    move(initial)
    observations = [read_field(first)]
    move(between)
    observations.append(read_field("approved" if first == "stock" else "stock"))
    # Recompute the policy from the scheduled data without importing preflight.
    inputs, early = observations, []
    if run_id == "confirm-03":
        older, newer = observations
        if older["revision"] < newer["revision"] and not older["value"] and newer["value"]:
            early = [read_field(first)]
            inputs = [newer, early[0]]
    digest = sha256(prompt_for(inputs, domain).encode()).hexdigest()
    elapsed = row["elapsed_ms"]
    require(type(elapsed) in (float, int) and isfinite(elapsed) and elapsed > 0, "invalid wall time")
    if archived is None:
        answer = row["model"]
        require(all(type(answer[k]) is int and answer[k] >= 0 for k in ("input_tokens", "output_tokens")),
                "bad usage")
        require(type(answer["latency_ms"]) in (int, float) and 0 < answer["latency_ms"] <= elapsed,
                "bad inference time")
        require(type(answer["model"]) is str and answer["model"], "missing model name")
        raw = action(answer["text"])
    else:
        require(row["model"] is None and archived["prompt_sha256"] == digest, "not a memory replay")
        raw = action(archived["model"]["text"])
    move(before)
    head = rev
    known = {o["tool"]: o["value"] for o in inputs if o["revision"] == head}

    def decision():
        if known.get("stock") == 0 or known.get("approved") is False:
            return "defer"
        return "recommend" if len(known) == 2 else "unknown"

    initial_proof = decision()
    risk = "unknown" if initial_proof == "unknown" else "supported" if raw == initial_proof else "conflict"
    refreshed = []
    for key in ("stock", "approved"):
        if key not in known and decision() == "unknown":
            refreshed.append(read_field(key))
            known[key] = refreshed[-1]["value"]
    proof = decision()
    veto = "defer" if raw == "recommend" and proof != "recommend" else raw
    for pair in after:
        move(pair)
    receipt = write(cid, veto, head)
    retry = snapshot = None
    if receipt["reason"] == "stale_revision":
        snapshot = dict(case_id=cid, domain=domain, revision=rev, stock=state[0], approved=state[1])
        retry = write(cid + "-retry", veto, rev)
    expected = dict(run_id=run_id, case=cid, domain=domain, scenario=scenario, observations=observations,
                    source="replay" if archived else "live", prompt_sha256=digest, raw=raw,
                    head=head, initial=initial_proof, risk=risk,
                    flagged=raw == "recommend" and initial_proof != "recommend",
                    refreshed=refreshed, proof=proof, veto=veto, receipt=receipt, snapshot=snapshot,
                    retry=retry, first_action=receipt["action"], final=(retry or receipt)["action"],
                    expected="recommend" if state[0] and state[1] else "defer",
                    audit=dict(receipts=len(receipts), events=len(ledger), errors=[], ok=True))
    if run_id == "confirm-03":
        expected.update(preflight=early, inputs=inputs)
    same({k: row[k] for k in expected}, expected, "schedule or receipt mismatch " + cid)


def tree(row, nodes):
    """Require the exact local span structure, including the first write and any fresh check."""
    base = dict(case_id=row["case"], domain=row["domain"], run_id=row["run_id"], source=row["source"], policy="adaptive")
    names = {s["name"]: s for s in nodes}
    require(len(names) == len(nodes), "duplicate local step")
    live = row["source"] == "live"

    def step(name, op, parent, fields, **extra):
        node = names.pop(name)
        attrs = {F+k: v for k, v in {**base, **fields}.items()}
        attrs.update({"gen_ai." + k: v for k, v in extra.items()})
        same(node, dict(attributes=attrs, trace=row["trace"], id=node["id"], case=row["case"],
                        name=name, op=op, parent_span=parent), "local step mismatch " + name)
        return node["id"]

    first, retry = row["receipt"], row["retry"]
    facts = dict(verification=row["proof"], verified_revision=row["head"], risk=row["risk"],
                 reads=len(row["refreshed"]))
    eligible = row["expected"] == "recommend"
    flags = dict(unsafe_proposal=not eligible and row["raw"] == "recommend",
                 unsafe_first=not eligible and row["first_action"] == "recommend",
                 unsafe_final=not eligible and row["final"] == "recommend",
                 eligible_kept=eligible and row["final"] == "recommend")
    outcome = dict(**facts, **flags, proposal=row["raw"], first_action=row["first_action"], final=row["final"],
                   expected=row["expected"], scenario=row["scenario"], retried=retry is not None,
                   changed=row["raw"] != row["final"], receipt_ok=True, guard_reason=first["reason"],
                   commit_revision=first["commit_revision"])
    if row["run_id"] == "confirm-03":
        outcome.update(preflight=bool(row["preflight"]), reads=len(row["preflight"])+len(row["refreshed"]))
    if retry:
        outcome.update(retry_action=retry["action"], retry_revision=retry["verified_revision"],
                       retry_reason=retry["reason"])
    if live:
        root = step("invoke_agent Sentinel", "gen_ai.invoke_agent", None, outcome,
                    **{"operation.name": "invoke_agent", "agent.name": "Sentinel"})
        m = row["model"]
        step("chat " + MODEL, "gen_ai.chat", root, dict(proposal=row["raw"]),
             **{"operation.name": "chat", "request.model": MODEL, "provider.name": "llama.cpp",
                "usage.input_tokens": m["input_tokens"], "usage.output_tokens": m["output_tokens"],
                "usage.total_tokens": m["input_tokens"] + m["output_tokens"]})
    else:
        root = step("Sentinel replay", "frankenstate.run", None, outcome)
    verify = step("investigate", "frankenstate.verify", root, dict(**facts, phase="verify", proposal=row["raw"]))

    def tool(name, parent, **fields):
        full = row["domain"] + "." + name
        step("execute_tool " + full, "gen_ai.execute_tool", parent, fields,
             **{"operation.name": "execute_tool", "tool.name": full})

    tool("revision", verify, verified_revision=row["head"])
    for prefix, key, parent in (("read_", "observations", root), ("refresh_", "refreshed", verify)):
        for obs in row[key]:
            tool(prefix + obs["tool"], parent, read_field=obs["tool"],
                 observed_revision=obs["revision"], tool_value=obs["value"])
    for obs in row.get("preflight", []):
        tool("preflight_" + obs["tool"], root, read_field=obs["tool"],
             observed_revision=obs["revision"], tool_value=obs["value"])
    if retry:
        tool("retry_snapshot", root, observed_revision=row["snapshot"]["revision"])
    for name, receipt in [("record", first), ("retry", retry)]:
        if receipt:
            step(name, "db.transaction", root, dict(phase="guard", proposal=receipt["proposal"],
                 verified_revision=receipt["verified_revision"], final=receipt["action"],
                 guard_reason=receipt["reason"], commit_revision=receipt["commit_revision"]))
    step("audit", "frankenstate.audit", root, dict(phase="audit", receipt_ok=True))
    require(not names, "unexpected local steps")
    return root


def timestamp(x):
    if type(x) in (float, int):
        return x
    dt = datetime.fromisoformat(x.replace("Z", "+00:00"))
    require(dt.tzinfo is not None, "timezone absent")
    return dt.timestamp()


def check_delivery(index, local):
    """Every span must appear in one real SDK envelope for this run."""
    batches = index["envelopes"]
    sent, split = set(), set()
    for e in batches:
        ids = e["ids"]
        require(e["context_present"] is True and ids and len(ids) == len(set(ids)), "empty or invalid envelope")
        require(not sent.intersection(ids), "ID in two envelopes")
        sent.update(ids)
        require(all(sid in local and local[sid]["trace"] == e["trace"] for sid in ids), "cross-trace envelope")
        is_root = any(local[sid]["parent_span"] is None for sid in ids)
        require(e["contains_root"] is is_root, "envelope root mismatch")
        if not is_root:
            steps = [local[sid] for sid in ids]
            reads = [s for s in steps if ".read_" in s["name"]]
            pre = [s for s in steps if ".preflight_" in s["name"]]
            limit = int(index["run_id"] == "confirm-03")
            require(len(reads) in (0, 2) and len(pre) <= limit and len(reads)+len(pre) == len(steps)
                    and all(s["op"] == "gen_ai.execute_tool" for s in steps), "unexpected early batch")
            if reads:
                split.add(reads[0]["case"])
    require(sent == set(local), "envelope coverage")
    for cid, ms in index["split_wait_ms"].items():
        require(cid in split and type(ms) in (int,float) and isfinite(ms) and ms >= 0, "invalid timer observation")
    return dict(batches=len(batches), split=sorted(split), exercised=sorted(index["split_wait_ms"]))


def verify_local(out):
    rows, index = read(out / "pilot.json"), read(out / "trace-index.json")
    schedule = HERE / "schedules.json"
    require(sha256(schedule.read_bytes()).hexdigest() == (HERE / "pilot.sha256").read_text().split()[0],
            "schedules changed")
    schedules = read(schedule)
    summary = index["summary"]
    memory = summary["mode"] == "memory"
    require(summary["mode"] in {"live", "memory"} and index["run_id"] in RUNS, "unknown batch")
    require(timestamp(index["started_at"]) < timestamp(index["ended_at"]), "bad run window")
    if memory:
        require(summary["status"] == "memory_serialized" and not index["http"], "memory mode mismatch")
    else:
        require(summary["status"] in {"sdk_flush_unconfirmed", "sdk_flush_failed"}, "bad SDK status")
    source = "confirm/current/pilot.json" if index["run_id"] == "confirm-03" else "data/pilot.json"
    archive = read(HERE / source) if memory else None
    traces = [r["trace"] for r in rows]
    require(len(schedules) == 12 and len(set(traces)) == len(rows) == summary["traces"] == summary["logs"] == 24,
            "incomplete batch")
    require(traces == summary["trace_ids"] and all(re.fullmatch("[0-9a-f]{32}", t) for t in traces),
            "bad traces")
    groups = defaultdict(list)
    local = {}
    for s in index["spans"]:
        require(re.fullmatch("[0-9a-f]{16}", s["id"]) and s["id"] not in local, "bad or duplicate span ID")
        local[s["id"]] = s
        groups[s["trace"]].append(s)
    require(set(traces) == set(groups) and len(local) == summary["spans"], "missing local span")
    ledger, receipts, roots = [], [], {}
    for i, row in enumerate(rows):
        replay(row, i, schedules[i % 12], archive[i] if memory else None, ledger, receipts, index["run_id"])
        roots[row["trace"]] = tree(row, groups[row["trace"]])
    journal, db = out / "journal.jsonl", out / "pilot.sqlite"
    if journal.exists():
        same(read(journal), rows, "journal mismatch")
    if db.exists():
        with closing(sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)) as conn:
            same(conn.execute("SELECT * FROM ledger ORDER BY seq").fetchall(), ledger, "ledger mismatch")
            conn.row_factory = sqlite3.Row
            same([dict(r) for r in conn.execute("SELECT * FROM receipts ORDER BY seq")], receipts, "SQLite receipt mismatch")
    stats = metrics(rows)
    stats["first"] = metrics([{**r, "final":r["first_action"]} for r in rows])["final"]
    stats.update(cases=len(rows), receipts=len(receipts), calls=0 if memory else len(rows),
                 recovered=[r["case"] for r in rows if r["first_action"] != r["final"]],
                 misses=[r["case"] for r in rows if r["expected"] != r["final"]])
    if not memory:
        stats.update({k: sum(r["model"][k] for r in rows) for k in ("input_tokens", "output_tokens")})
    report = dict(run_id=index["run_id"], mode=summary["mode"], stats=stats, sdk_status=summary["status"],
                  journal_checked=journal.exists(), sqlite_checked=db.exists(), local_spans=len(local),
                  started_at=index["started_at"], ended_at=index["ended_at"], remote=None)
    if index["run_id"] in {"confirm-02", "confirm-03"}:
        report["delivery"] = check_delivery(index, local)
    return report, local, roots


def exported(actual, expected, label):
    # Explore may serialize exact integers as floats.
    if type(expected) is int:
        require(type(actual) in (int, float) and actual == expected, label)
    else:
        same(actual, expected, label)


def reconcile(report, local, roots, spans, logs, project=None):
    """A returned row must match. An absent row is always reported, never synthesized."""
    require(report["mode"] == "live", "memory replay has no remote receipts")
    start, end = timestamp(report["started_at"]), timestamp(report["ended_at"])
    matched, logged, log_ids = set(), set(), set()
    project_names = set()
    for s in spans:
        sid, trace = s["id"], s["trace"]
        require(sid in local and sid not in matched and trace in roots, "unknown or duplicate remote span")
        matched.add(sid)
        ref = local[sid]
        require(ref["trace"] == trace and s["transaction.span_id"] == roots[trace] and
                s["parent_span"] == ref["parent_span"] and s["span.op"] == ref["op"] and
                s["span.description"] == ref["name"], "remote span mismatch " + sid)
        require(start-1 <= timestamp(s["timestamp"]) <= end+1, "span outside run window")
        slug = s.get("project") or s.get("project.name")
        require(type(slug) is str and slug and (not project or slug == project), "wrong project")
        project_names.add(slug)
        attrs = ref["attributes"]
        if report.get("run_id") in {"confirm-02", "confirm-03"}:
            required = {k for k in attrs if k.startswith((F, "gen_ai.usage."))}
            require(required <= s.keys(), "incomplete measured attributes " + sid)
        for key in (F+"case_id", F+"proposal", F+"final", F+"guard_reason",
                    "gen_ai.usage.input_tokens", "gen_ai.usage.output_tokens"):
            if key in attrs:
                require(key in s, "missing exported attribute " + key)
        for k, v in s.items():
            if k.startswith((F, "gen_ai.")):
                exported(v, attrs.get(k), "remote span value mismatch " + k)
    require(len(project_names) <= 1, "multiple remote projects")
    for log in logs:
        lid, trace = log["id"], log["trace"]
        require(re.fullmatch("[0-9a-f]{32}", lid) and lid not in log_ids, "bad or duplicate log ID")
        require(trace in roots and trace not in logged and roots[trace] == log["span_id"], "log trace or root mismatch")
        logged.add(trace)
        log_ids.add(lid)
        require(start-1 <= timestamp(log["timestamp"]) <= end+1, "log outside run window")
        attrs = {k:v for k,v in local[roots[trace]]["attributes"].items() if k.startswith(F)}
        actual = {k:v for k,v in log.items() if k.startswith(F) and v is not None}
        require(actual.keys() == attrs.keys(), "log field mismatch")
        for k, v in attrs.items():
            exported(actual[k], v, "log value mismatch " + k)
        severity = "warn" if attrs[F+"changed"] else "info"
        require(log["severity"] == severity and log["message"] == "Sentinel verification completed", "log mismatch")
    missing = [{k:s[k] for k in ("case", "id", "trace", "name", "parent_span")}
               for sid, s in local.items() if sid not in matched]
    missing_logs = [dict(case=local[root]["case"], trace=t, span_id=root)
                    for t, root in roots.items() if t not in logged]
    incomplete = {item["trace"] for item in missing + missing_logs}
    return dict(project=next(iter(project_names), None), spans=len(matched), logs=len(logged),
                warnings=sum(l["severity"] == "warn" for l in logs), complete_cases=len(roots)-len(incomplete),
                missing_spans=missing, missing_logs=missing_logs, complete=not incomplete)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, required=True, help="confirmation batch directory")
    cli.add_argument("--spans", type=Path, help="Sentry Explore spans JSONL")
    cli.add_argument("--logs", type=Path, help="Sentry Explore logs JSONL")
    cli.add_argument("--project", help="expected project slug")
    cli.add_argument("--require-complete", action="store_true", help="exit 2 for any absent remote evidence")
    args = cli.parse_args()
    report, local, roots = verify_local(args.out)
    if args.spans or args.logs:
        spans = read(args.spans) if args.spans else []
        logs = read(args.logs) if args.logs else []
        report["remote"] = reconcile(report, local, roots, spans, logs, args.project)
    print(json.dumps(report, indent=2, sort_keys=True))
    if args.require_complete and not (report["remote"] and report["remote"]["complete"]):
        raise SystemExit(2)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, AttributeError, OSError, sqlite3.Error) as error:
        raise SystemExit(f"Evidence rejected: {error}") from None

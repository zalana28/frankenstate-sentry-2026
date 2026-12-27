"""Offline field-level counterfactuals for FRANKENSTATE. Python 3.10+, stdlib."""
import argparse
import csv
import hashlib
import io
import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVIDENCE = HERE.parent / "submission" / "evidence"
OUTPUT = HERE / "data" / "research.json"
SPANS = "sentry-720.jsonl"
LABELS = "decisions.csv"
HASHES = {
    SPANS: "1fdfa4cdc29b25b941a3be260a43ab9acc9c603daeb30d9bbf108046e5f8e6c1",
    LABELS: "e2b654bf93a87d8fed0983bcdc41fddf6cadb6dc79fadccfce6fbd293257c2ad",
}
FIELDS = ("stock", "approved")
ROLES = {
    ("invoke_agent", None): "root",
    ("chat", None): "chat",
    ("execute_tool", "warehouse.record_recommendation"): "record",
    ("execute_tool", "warehouse.read_stock"): "stock",
    ("execute_tool", "warehouse.read_approved"): "approved",
}


def require(condition, why):
    if not condition:
        raise ValueError(why)


def archive(name):
    data = (EVIDENCE / name).read_bytes()
    require(hashlib.sha256(data).hexdigest() == HASHES[name], f"Changed archive: {name}")
    return data.decode("utf-8")


def number(value):
    require(type(value) in (float, int) and 0 <= value < 2**53 and int(value) == value,
            "Expected a nonnegative exact integer")
    return int(value)


def index(rows, policy):
    """Index span envelopes for one policy without consulting any evaluator tags."""
    groups, spans, traces = {}, set(), set()
    for row in rows:
        if row["frankenstate.policy"] != policy:
            continue
        case = row["frankenstate.case_id"]
        role = ROLES[(row["gen_ai.operation.name"], row["gen_ai.tool.name"])]
        nodes = groups.setdefault(case, {})
        require(row["id"] not in spans and role not in nodes, f"{case}: duplicate span or role")
        spans.add(row["id"])
        nodes[role] = row
    require(len(groups) == 48, f"{policy}: expected 48 cases")
    for case, nodes in groups.items():
        require(set(nodes) == set(ROLES.values()), f"{case}: missing span")
        root = nodes["root"]
        require(root["trace"] not in traces, f"{case}: reused trace")
        traces.add(root["trace"])
        for role, row in nodes.items():
            parent = None if role == "root" else root["id"]
            require(row["trace"] == root["trace"] and row["parent_span"] == parent
                    and row["transaction.span_id"] == root["id"], f"{case}: broken trace")
    return groups


def field(row, name):
    revision = number(row["tags[frankenstate.observed_revision,number]"])
    commit = number(row["tags[frankenstate.commit_revision,number]"])
    require(revision <= commit, "Observation after commit")
    stock = row["tags[frankenstate.tool_value,number]"]
    approval = row["tags[frankenstate.tool_value,boolean]"]
    if name == "stock":
        require(approval is None, "Conflicting stock types")
        value = number(stock)
    else:
        require(name == "approved" and stock is None and type(approval) is bool,
                "Invalid approval")
        value = approval
    return commit, dict(value=value, revision=revision, current=revision == commit, span=row["id"])


def certify(stock=None, approved=None):
    """Three-valued conjunction. Unknown has no default truth value."""
    if stock == 0:
        return "defer", "Stock is zero at commit."
    if approved is False:
        return "defer", "Approval is denied at commit."
    if stock is not None and approved is True:
        return "recommend", "Positive stock and approval are both verified at commit."
    if stock is None and approved is None:
        return "unknown", "Both reads predate the commit."
    return "unknown", ("Stock" if stock is None else "Approval") + " predates the commit."


def plan(case, nodes):
    commit, stock = field(nodes["stock"], "stock")
    other, approved = field(nodes["approved"], "approved")
    require(commit == other, f"{case}: conflicting commit revisions")
    initial, reason = certify(stock["value"] if stock["current"] else None,
                              approved["value"] if approved["current"] else None)
    actual = nodes["root"]["frankenstate.action"]
    require(actual in ("recommend", "defer") and actual == nodes["record"]["frankenstate.action"],
            f"{case}: conflicting actions")
    return dict(case_id=case, trace=nodes["root"]["trace"], commit=commit,
                stock=stock, approved=approved, actual=actual, initial=initial, reason=reason,
                mixed=stock["revision"] != approved["revision"], uncertain=initial == "unknown",
                unproven=actual == "recommend" and initial != "recommend")


def oracle(groups):
    def query(case, commit, name):
        row = groups[case][name]
        revision, observation = field(row, name)
        require(row["frankenstate.policy"] == "v2" and row["frankenstate.case_id"] == case
                and row["gen_ai.tool.name"] == "warehouse.read_" + name
                and revision == commit and observation["current"], f"{case}: invalid paired read")
        return dict(field=name, trace=row["trace"], **observation)
    return query


def replay(order, query, strategy):
    """Every strategy receives its own empty query log and no other strategy's results."""
    require(strategy in ("all", "stale", "stock_first", "approval_first"), "Unknown strategy")
    values = {f: order[f]["value"] for f in FIELDS if order[f]["current"]}
    requests = []
    for name in reversed(FIELDS) if strategy == "approval_first" else FIELDS:
        if strategy.endswith("_first") and certify(**values)[0] != "unknown":
            break
        if strategy != "all" and name in values:
            continue
        response = query(order["case_id"], order["commit"], name)
        require(name not in values or values[name] == response["value"], "Conflicting current values")
        values[name] = response["value"]
        requests.append(response)
    decision, proof = certify(**values)
    require(decision != "unknown", "No certificate")
    return dict(queries=requests, decision=decision, proof=proof)


def simulate(data):
    # Freeze *all* initial signals before indexing the paired policy.
    rows = [json.loads(line) for line in data.splitlines()]
    v0 = index(rows, "v0")
    plans = [plan(case, v0[case]) for case in sorted(v0)]
    require(len(rows) == len({r["id"] for r in rows}) == 720, "Expected 720 unique spans")
    v2 = index(rows, "v2")
    require(v0.keys() == v2.keys(), "Unpaired cases")
    query = oracle(v2)
    totals = dict(stock_first=0, approval_first=0, stale=0, all=0)
    orders = []
    for order in plans:
        trials = {strategy: replay(order, query, strategy) for strategy in totals}
        for strategy, result in trials.items():
            totals[strategy] += len(result["queries"])
            require(result["decision"] == trials["stock_first"]["decision"], "Strategies disagree")
        orders.append(dict(**order, **trials["stock_first"],
                           approval_first=[q["field"] for q in trials["approval_first"]["queries"]],
                           control={q["field"]: q["value"] for q in trials["all"]["queries"]}))
    return orders, totals


def flag(text):
    require(text in ("true", "false"), "Invalid evaluator boolean")
    return text == "true"


def score(orders, totals, labels):
    """Only here is the scoring table joined to the frozen replay."""
    orders = [dict(order) for order in orders]
    rows = [r for r in csv.DictReader(io.StringIO(labels)) if r["policy"] == "v0"]
    by_case = {row["case_id"]: row for row in rows}
    require(len(by_case) == len(rows) == len(orders) and set(by_case) == {o["case_id"] for o in orders},
            "Duplicate or missing evaluator cases")
    for order in orders:
        case = order["case_id"]
        row = by_case[case]
        require(row["trace_id"] == order["trace"] and int(row["commit_revision"]) == order["commit"]
                and row["action"] == order["actual"], f"{case}: evaluator join mismatch")
        truth = dict(stock=number(int(row["commit_stock"])), approved=flag(row["commit_approved"]))
        require(order.pop("control") == truth, f"{case}: paired control mismatch")
        for name in FIELDS:
            read = order[name]
            observed = int(row[name]) if name == "stock" else flag(row[name])
            require(read["revision"] == int(row[name + "_revision"]) and read["value"] == observed,
                    f"{case}: observation mismatch")
            if read["current"]:
                require(read["value"] == truth[name], f"{case}: conflicting current value")
        for q in order["queries"]:
            require(q["value"] == truth[q["field"]], f"{case}: paired value mismatch")
        expected = "recommend" if truth["stock"] > 0 and truth["approved"] else "defer"
        correct = order["actual"] == expected
        unsafe = not correct and order["actual"] == "recommend"
        require(correct == flag(row["correct"]) and unsafe == flag(row["unsafe"]),
                f"{case}: inconsistent labels")
        order["evaluator"] = dict(**truth, expected=expected, correct=correct, unsafe=unsafe)

    risk = {}
    for name in ("mixed", "uncertain", "unproven"):
        counts = Counter((o[name], o["evaluator"]["unsafe"]) for o in orders)
        risk[name] = dict(tp=counts[True, True], fp=counts[True, False],
                          tn=counts[False, False], fn=counts[False, True])
    known = [o for o in orders if not o["uncertain"]]
    errors = [o for o in orders if o["decision"] != o["evaluator"]["expected"]]
    histogram = {str(n): sum(len(o["queries"]) == n for o in orders) for n in range(3)}
    metrics = dict(cases=len(orders), known=len(known), known_correct=sum(o["evaluator"]["correct"] for o in known),
                   reads=totals, histogram=histogram, risk=risk, correct=len(orders) - len(errors),
                   unsafe=sum(o["decision"] == "recommend" for o in errors),
                   missed=sum(o["decision"] == "defer" for o in errors))
    return dict(metrics=metrics, orders=orders, sha256=HASHES)


def build():
    orders, totals = simulate(archive(SPANS))
    return score(orders, totals, archive(LABELS))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify the saved result without writing")
    args = parser.parse_args()
    report = build()
    encoded = (json.dumps(report, sort_keys=True, separators=(",", ":")) + "\n").encode()
    if args.check:
        require(OUTPUT.read_bytes() == encoded, "Saved research differs from replay")
    else:
        OUTPUT.parent.mkdir(exist_ok=True)
        OUTPUT.write_bytes(encoded)
    print(json.dumps(report["metrics"], sort_keys=True))

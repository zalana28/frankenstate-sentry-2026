"""Read-only cross-check from the three private Explore exports. Python 3.10+."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SUB = HERE.parent / "submission"
EXPORTS = SUB / "Sentry-720-Privat" / "exports"
EVIDENCE = SUB / "evidence"
FIELDS = ("stock", "approved")
POLICIES = ("v0", "v1", "v2")


def check(ok, why):
    if not ok:
        raise ValueError(why)


def unique(pairs):
    out = dict(pairs)
    check(len(out) == len(pairs), "Repeated JSON key")
    return out


def read_json(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def join(paths):
    """Compare exact typed values, even for shared nulls and zeroes."""
    merged, hashes = {}, []
    for path in paths:
        data = path.read_bytes()
        hashes.append(sha256(data).hexdigest())
        seen = set()
        for line in data.splitlines():
            row = json.loads(line, object_pairs_hook=unique)
            key = row["trace"], row["id"]
            check(key not in seen, "Duplicate span")
            seen.add(key)
            dst = merged.setdefault(key, {})
            for column in row.keys() & dst.keys():
                check(type(row[column]) is type(dst[column]) and row[column] == dst[column],
                      f"Exports disagree on {column}")
            dst.update(row)
        check(len(seen) == 720 and seen == merged.keys(), "Different sets of spans")
    check(len(hashes) == 3 and len({span for _, span in merged}) == 720, "Expected three exports")
    check(sorted(hashes) == sorted(read_json(EVIDENCE / "sentry-audit.json")["raw_sha256"]),
          "Export digest mismatch")
    return merged.values()


def integer(n):
    check(type(n) in (int, float) and 0 <= n < 2**53 and int(n) == n, "Invalid integer")
    return int(n)


def decode(rows):
    traces = defaultdict(dict)
    for row in rows:
        op = row["gen_ai.operation.name"]
        check(row["span.op"] == "gen_ai." + op, "Operation mismatch")
        role = row["gen_ai.tool.name"] if op == "execute_tool" else op
        tree = traces[row["trace"]]
        check(role not in tree, "Repeated operation")
        tree[role] = row

    cases = defaultdict(dict)
    for tree in traces.values():
        root = tree["invoke_agent"]
        cid, policy = root["frankenstate.case_id"], root["frankenstate.policy"]
        check(len(tree) == 5 and policy not in cases[cid], "Wrong trace size or duplicate trial")
        for row in tree.values():
            check((row["frankenstate.case_id"], row["frankenstate.policy"]) == (cid, policy)
                  and row["transaction.span_id"] == root["id"]
                  and row["is_transaction"] is (row is root)
                  and row["parent_span"] == (None if row is root else root["id"]), "Broken trace")
        chat = tree["chat"]
        tokens = [integer(chat[f"gen_ai.usage.{k}_tokens"]) for k in ("input", "output", "total")]
        check(tokens[0] + tokens[1] == tokens[2], "Inconsistent token usage")
        action = root["frankenstate.action"]
        check(action in ("defer", "recommend")
              and tree["warehouse.record_recommendation"]["frankenstate.action"] == action,
              "Inconsistent action")
        reads = {}
        commit = integer(tree["warehouse.read_stock"]["tags[frankenstate.commit_revision,number]"])
        for field in FIELDS:
            tool = tree["warehouse.read_" + field]
            rev = integer(tool["tags[frankenstate.observed_revision,number]"])
            check(integer(tool["tags[frankenstate.commit_revision,number]"]) == commit,
                  "Conflicting revisions")
            number = tool["tags[frankenstate.tool_value,number]"]
            flag = tool["tags[frankenstate.tool_value,boolean]"]
            if field == "stock":
                check(flag is None, "Boolean stock")
                value = integer(number)
            else:
                check(type(flag) is bool and number is None, "Non-boolean approval")
                value = flag
            check(rev <= commit and (policy != "v2" or rev == commit), "Invalid read revision")
            reads[field] = dict(revision=rev, value=value, current=rev == commit, span=tool["id"])
        cases[cid][policy] = dict(root=root, reads=reads, commit=commit, action=action, tokens=tokens)
    check(len(cases) == 48 and all(set(v) == set(POLICIES) for v in cases.values()), "Wrong case set")
    return cases


def plan(v0):
    # Treat stale data as absent. A current veto resolves any missing field.
    known = {k: r["value"] for k, r in v0["reads"].items() if r["current"]}
    missing = [k for k in FIELDS if k not in known]
    initial = "defer" if not all(known.values()) else ("unknown" if missing else "recommend")
    signals = dict(mixed=len({r["revision"] for r in v0["reads"].values()}) == 2,
                   uncertain=initial == "unknown",
                   unproven=v0["action"] == "recommend" and initial != "recommend")
    return missing, initial, signals


def resolve(v0, v2, order, initial):
    # A second query is needed only if both fields were missing and
    # the first answer was positive. The known veto costs no queries.
    sequence = []
    if initial == "unknown":
        sequence = order if v2["reads"][order[0]]["value"] else order[:1]
    proof = [r["value"] for r in v0["reads"].values() if r["current"]]
    proof.extend(v2["reads"][k]["value"] for k in sequence)
    check(len(proof) == 2 or not all(proof), "Insufficient proof")
    return sequence, all(proof)


def recount(cases):
    plans = {cid: plan(group["v0"]) for cid, group in cases.items()}
    history = read_json(EVIDENCE / "history.json")["history"]
    check(cases.keys() == history.keys(), "Fixture set mismatch")
    scores = {p: Counter() for p in POLICIES}
    risk = {key: Counter(dict(tp=0, fp=0, tn=0, fn=0)) for key in ("mixed", "uncertain", "unproven")}
    counts, reads, histogram, outcomes, expected = Counter(), Counter(), Counter(), Counter(), {}
    for cid, group in cases.items():
        fixture = history[cid]
        states = {}
        for rev, stock, flag in fixture["rows"]:
            check(type(stock) is str and stock.isdecimal() and type(flag) is bool, "Bad fixture state")
            states[integer(rev)] = dict(stock=int(stock), approved=flag)
        check(len(states) == len(fixture["rows"]), "Duplicate fixture revision")
        commit = integer(fixture["commit"])
        truth = states[commit]
        eligible = truth["stock"] > 0 and truth["approved"]
        for p, trial in group.items():
            check(commit == trial["commit"], "Wrong commit")
            for k, r in trial["reads"].items():
                check(states[r["revision"]][k] == r["value"], "Read differs from fixture")
            yes = trial["action"] == "recommend"
            labels = dict(correct=yes == eligible, unsafe=yes and not eligible,
                          false_refusal=not yes and eligible)
            check(all(trial["root"][f"tags[frankenstate.{k},boolean]"] is v for k, v in labels.items()),
                  "Wrong outcome tag")
            scores[p].update(labels, input_tokens=trial["tokens"][0], output_tokens=trial["tokens"][1])

        v0, v2 = group["v0"], group["v2"]
        missing, initial, signals = plans[cid]
        proposed = v0["action"] == "recommend"
        unsafe = proposed and not eligible
        for signal, flagged in signals.items():
            risk[signal][("tp" if flagged else "fn") if unsafe else ("fp" if flagged else "tn")] += 1
        first, positive = resolve(v0, v2, missing, initial)
        reverse, alternate = resolve(v0, v2, missing[::-1], initial)
        check(positive == alternate, "Field orders disagree")
        outcomes.update(correct=positive == eligible, unsafe=positive and not eligible,
                        missed=not positive and eligible)
        reads.update(stock_first=len(first), approval_first=len(reverse), stale=len(missing), all=2)
        histogram[str(len(first))] += 1
        counts.update(eligible=eligible, known=initial != "unknown",
                      known_correct=initial != "unknown" and proposed == eligible,
                      recommendations=proposed, safe_recommendations=proposed and eligible,
                      veto_only_reads=len(first) if proposed else 0)
        queries = [dict(field=k, trace=v2["root"]["trace"], **v2["reads"][k]) for k in first]
        decision = "recommend" if positive else "defer"
        evaluator = dict(**truth, expected="recommend" if eligible else "defer",
                         correct=proposed == eligible, unsafe=unsafe)
        expected[cid] = dict(**v0["reads"], trace=v0["root"]["trace"], commit=commit, initial=initial,
                             actual=v0["action"], **signals, decision=decision, queries=queries,
                             approval_first=reverse, evaluator=evaluator)

    metrics = dict(cases=len(cases), **outcomes, reads=reads, risk=risk,
                   histogram=histogram, known=counts["known"], known_correct=counts["known_correct"])
    return scores, counts, metrics, expected


def compare(saved, expected, metrics):
    actual = {o["case_id"]: o for o in saved["orders"]}
    check(len(saved["orders"]) == len(actual) and expected.keys() == actual.keys(), "Order set mismatch")
    for cid, fields in expected.items():
        for k, value in fields.items():
            check(json.dumps(actual[cid][k], sort_keys=True) == json.dumps(value, sort_keys=True),
                  f"{cid}: saved {k} differs")
    check(json.dumps(metrics, sort_keys=True) == json.dumps(saved["metrics"], sort_keys=True),
          "Saved metrics differ")


def verify():
    rows = join(sorted(EXPORTS.glob("*.jsonl")))
    cases = decode(rows)
    scores, counts, metrics, expected = recount(cases)
    # Only consult the saved output after independently calculating every result.
    compare(read_json(HERE / "data" / "research.json"), expected, metrics)
    return dict(spans=len(rows), traces=sum(map(len, cases.values())),
                parent_links=sum(r["parent_span"] is not None for r in rows),
                policies=scores, controls=counts, metrics=metrics)


if __name__ == "__main__":
    print(json.dumps(verify(), sort_keys=True, indent=2))

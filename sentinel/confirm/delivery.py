"""Audit two real Sentry runs without conflating old IDs with new evidence."""
import json
from pathlib import Path
import sys

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from check import read, verify_local, reconcile, require, same, F, timestamp


def compare(before=BASE/"measured", after=BASE/"verified"):
    groups = []
    for folder in (before, after):
        report, local, roots = verify_local(folder)
        spans = read(folder/"spans.jsonl")
        logs = read(folder/"logs.jsonl")
        result = reconcile(report, local, roots, spans, logs, "frankenstate")
        groups.append((report, local, roots, result, spans))
    old, orig, old_roots, gap, old_spans = groups[0]
    new, fixed, new_roots, complete, spans = groups[1]
    require(old["run_id"] == "confirm-01" and new["run_id"] == "confirm-02", "unexpected run")
    require(not old_roots.keys() & new_roots.keys() and not orig.keys() & fixed.keys(), "reused IDs")
    require(len(orig) == len(fixed) == 218 and gap["spans"] == 204 and gap["logs"] == 24, "baseline changed")
    require(complete["complete"] and complete["spans"] == 218 and complete["logs"] == 24, "incomplete repair")
    same(old["stats"], new["stats"], "decision or usage totals changed")
    left, right = read(before/"pilot.json"), read(after/"pilot.json")
    for a,b in zip(left,right):
        for k in ("case","scenario","prompt_sha256","raw","first_action","final","expected","receipt","retry"):
            same(a[k], b[k], "paired case changed " + k)
        for k in ("model","text","input_tokens","output_tokens"):
            same(a["model"][k], b["model"][k], "model or tokens changed " + k)
    outcomes = read(after/"outcomes.json")
    require(timestamp(outcomes["start"]) <= timestamp(old["started_at"]) < timestamp(old["ended_at"])
            < timestamp(new["started_at"]) < timestamp(new["ended_at"]) <= timestamp(outcomes["end"]),
            "wrong Sentry stats window")
    for key, initial, delta in (("span.accepted.none",204,218), ("span_indexed.accepted.none",204,218),
                                ("span.invalid.missing_dsc",14,0), ("span_indexed.invalid.missing_dsc",14,0),
                                ("log_item.accepted.none",24,24)):
        require(outcomes["before"][key] == initial and outcomes["after"][key] == initial+delta,
                "Sentry ingestion counters disagree")
    remote = {(s[F+"case_id"],s["span.description"]):s for s in spans}
    envelopes = read(after/"trace-index.json")["envelopes"]
    early = {i for e in envelopes if not e["contains_root"] for i in e["ids"]}
    paired = []
    for ref in gap["missing_spans"]:
        s = remote[(ref["case"],ref["name"])]
        require(s["id"] in early and s["parent_span"] == new_roots[s["trace"]], "read was not sent early")
        for name in ("read_field","observed_revision","tool_value"):
            same(s[F+name],orig[ref["id"]]["attributes"][F+name],"different read")
        paired.append(dict(case=ref["case"],field=s[F+"read_field"],value=s[F+"tool_value"],
                           revision=s[F+"observed_revision"],old=ref["id"],new=s["id"],trace=s["trace"]))
    tested = new["delivery"]["exercised"]
    require(len(tested) == 7 and len(paired) == 14 and
            {(x["case"],x["field"]) for x in paired} == {(c,k) for c in tested for k in ("stock","approved")},
            "wrong split test cases")
    def tools(ss):
        return sum(x["span.op"]=="gen_ai.execute_tool" for x in ss)
    require([tools(old_spans),tools(spans)] == [78,92], "unexpected tool counts")
    return dict(earlier=gap["spans"],current=complete["spans"],logs=complete["logs"],tested=tested,
                paired=paired,delivery=new["delivery"],counts=outcomes)


if __name__=="__main__":
    print(json.dumps(compare(),indent=2))

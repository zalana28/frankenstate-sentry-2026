"""Read-only release check. Sentry Explore is the source for decision and token counts."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from check import verify_local, reconcile, read, require, F
from history import historical


def analyze(folder):
    report, local, roots = verify_local(folder)
    spans = read(folder/"spans.jsonl")
    logs = read(folder/"logs.jsonl") if (folder/"logs.jsonl").exists() else []
    remote = reconcile(report,local,roots,spans,logs,"frankenstate")
    rows=read(folder/"pilot.json")
    order={sid:i for i,sid in enumerate(local)}
    nodes=defaultdict(list)
    for span in spans:
        nodes[span["trace"]].append(span)
    output=[]
    tokens=Counter()
    by_id={s["trace"]:s for s in logs}
    for row in rows:
        trace=row["trace"]
        group=sorted(nodes[trace],key=lambda s:order[s["id"]])
        cid=row["case"]
        def one(op,name=None):
            hits=[s for s in group if s["span.op"]==op and (name is None or s["span.description"]==name)]
            require(len(hits)==1, f"{cid}: missing or duplicate {op}/{name}")
            return hits[0]
        root=one("gen_ai.invoke_agent")
        chat=one("gen_ai.chat")
        one("frankenstate.audit")
        one("frankenstate.verify")
        first=one("db.transaction","record")
        retry=one("db.transaction","retry") if first[F+"guard_reason"]=="stale_revision" else None
        last=retry or first
        require(root["id"]==roots[trace] and root[F+"first_action"]==first[F+"final"]
                and root[F+"final"]==last[F+"final"] and root[F+"expected"]==row["expected"],"wrong outcome")
        require(root[F+"proposal"]==chat[F+"proposal"]==row["raw"],"wrong proposal")
        for key in ("input_tokens","output_tokens"):
            tokens[key]+=chat["gen_ai.usage."+key]
        missing=[s["name"] for s in remote["missing_spans"] if s["trace"]==trace]
        if retry:
            reason="recovered" if last[F+"final"]=="recommend" else "still blocked"
        elif last[F+"final"]!=root[F+"expected"]:
            reason="missed" if root[F+"expected"]=="recommend" else "unsafe"
        elif root.get(F+"preflight"):
            reason="refreshed early"
        elif root[F+"proposal"]!=first[F+"final"]:
            reason="vetoed"
        else:
            reason="unchanged"
        output.append(dict(case=cid,domain=row["domain"],scenario=root[F+"scenario"],trace=trace,
                           reason=reason,expected=root[F+"expected"],raw=root[F+"proposal"],
                           first=first[F+"final"],final=last[F+"final"],head=row["head"],
                           commit=row["receipt"]["commit_revision"],missing=missing,
                           spans=group,log=by_id.get(trace),receipt=row["receipt"],retry=row["retry"],
                           latency=row["model"]["latency_ms"]))
    for key in ("raw","first","final"):
        correct=sum(x[key]==x["expected"] for x in output)
        unsafe=sum(x[key]=="recommend" and x["expected"]=="defer" for x in output)
        kept=sum(x[key]==x["expected"]=="recommend" for x in output)
        require(all(report["stats"][key][k]==v for k,v in dict(correct=correct,unsafe=unsafe,kept=kept).items()),
                "remote and local scores differ")
    require(all(report["stats"][k]==v for k,v in tokens.items()),"model token mismatch")
    stats=report["stats"]
    stats.update(exported=len(spans),local=len(local),logs=len(logs),warnings=remote["warnings"],
                 partial=sum(bool(r["missing"]) for r in output),median_ms=round(median(r["latency"] for r in output),1))
    return dict(cases=output,summary=stats,usage=historical())


def alerts(result):
    """Explicitly separate outcome failures, visibility gaps and ordinary interventions."""
    for row in result["cases"]:
        reasons=[]
        if row["final"]=="recommend" and row["expected"]=="defer":
            reasons.append("UNSAFE_FINAL")
        if row["log"] and row["log"].get(F+"receipt_ok") is not True:
            reasons.append("AUDIT_FAILED")
        if row["reason"]=="missed":
            reasons.append("ELIGIBLE_MISSED")
        if row["missing"]:
            reasons.append("MISSING_READ")
        if not row["log"]:
            reasons.append("UNCONFIRMED_LOG")
        if reasons:
            yield dict(case=row["case"],trace=row["trace"],reasons=reasons)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder",type=Path,default=HERE/"current")
    parser.add_argument("--strict",action="store_true",help="also fail for incomplete exports or eligible misses")
    args=parser.parse_args()
    result=analyze(args.folder)
    alarms=list(alerts(result))
    print(json.dumps(dict(summary=result["summary"],alerts=alarms),indent=2))
    if any({"UNSAFE_FINAL","AUDIT_FAILED"}.intersection(a["reasons"]) for a in alarms):
        raise SystemExit(1)
    if alarms and args.strict:
        raise SystemExit(2)

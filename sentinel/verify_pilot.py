"""Offline replay. Compare schedule, recorded model, SQLite and Sentry without calling an API."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from guard import Guard
from monitor import metrics
from pilot import prompt_for, agent

PREFIX = "frankenstate."


def check(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    data = (HERE/path).read_text()
    return [json.loads(line) for line in data.splitlines()] if path.endswith("jsonl") else json.loads(data)


def data():
    return [read(k) for k in ("schedules.json","data/pilot.json","data/trace-index.json",
                              "data/sentry-pilot.jsonl","data/logs.jsonl")]


def diagnose(spans, logs):
    """Uses only the two Sentry exports. No schedule, local trace index or expected answers."""
    grouped = defaultdict(list)
    for s in spans:
        grouped[s["trace"]].append(s)
    check(len({s["id"] for s in spans}) == len(spans), "duplicate remote ID")
    check(len({s["id"] for s in logs}) == len(logs), "duplicate log")
    check(len(logs)==len(grouped) and set(grouped)=={l["trace"] for l in logs}, "log coverage")
    out = {}
    for log in logs:
        f = {k[len(PREFIX):]:v for k,v in log.items() if k.startswith(PREFIX)}
        trace, root = log["trace"],log["span_id"]
        nodes = grouped[trace]
        by_op = defaultdict(list)
        for node in nodes:
            by_op[node["span.op"]].append(node)
            check(node[PREFIX+"case_id"] == f["case_id"] and node["transaction.span_id"] == root, "wrong tree")
        def one(op):
            check(len(by_op[op]) == 1, "missing or duplicate "+op)
            return by_op[op][0]
        run, chat, verify, tx, audit = map(one,["gen_ai.invoke_agent","gen_ai.chat","frankenstate.verify",
                                              "db.transaction","frankenstate.audit"])
        check(run["id"]==root and run["parent_span"] is None, "wrong root")
        check(all(s["parent_span"]==root for s in (chat,verify,tx,audit)), "broken parent")
        for a,b in [(run,"proposal"),(run,"final"),(chat,"proposal"),(verify,"risk"),(tx,"final"),(tx,"guard_reason")]:
            check(a[PREFIX+b]==f[b], "log and span disagree on "+b)
        tool = "execute_tool "+f["domain"]+"."
        expected = {tool+"read_stock",tool+"read_approved"}
        tools = by_op["gen_ai.execute_tool"]
        initial = {s["span.description"] for s in tools if s["parent_span"]==root}
        nested = [s["span.description"] for s in tools if s["parent_span"]==verify["id"]]
        check(len(nodes)==len(tools)+5, "unexpected node")
        check(len(tools)==len(initial)+len(nested) and initial<=expected, "unknown or duplicate tool")
        check(nested.count(tool+"revision")==1 and len(nested)==f["reads"]+1, "verifier tool count")
        check(len(set(nested))==len(nested) and set(nested)<={tool+s for s in ("revision","refresh_stock","refresh_approved")}, "refresh tools")
        check(f["receipt_ok"] and f["changed"]==(f["proposal"]!=f["final"]), "inconsistent receipt")
        check(log["severity"]==("warn" if f["changed"] else "info"), "unexpected log severity")
        moved = f["commit_revision"] != f["verified_revision"]
        guarded = tx[PREFIX+"proposal"]
        if moved and guarded=="recommend":
            check(f["final"]=="defer" and f["guard_reason"]=="stale_revision", "stale proof accepted")
            outcome = "revision changed"
        elif guarded != f["proposal"]:
            check(f["proposal"]=="recommend" and f["verification"]=="defer" and f["final"]=="defer","bad veto")
            outcome = "proof veto"
        else:
            check(guarded==f["final"], "unexplained change")
            outcome = "unchanged"
        check(f["case_id"] not in out, "duplicate case")
        out[f["case_id"]] = dict(outcome=outcome, absent=sorted(expected-initial), log=log["id"],
                                 severity=log["severity"], remote=len(nodes), root=root, trace=trace)
    return out


def recheck(g, cid, original):
    """Post-hoc policy. At most one new request. Never upgrade a veto or retry on a third revision."""
    if original["reason"] != "stale_revision":
        return original
    state = g.read(cid)
    return g.record(cid+"-retry",cid,original["proposal"],state["revision"])


def replay(g, cid, domain, schedule, row, retry=False):
    name,first,initial,between,before,after = schedule
    check((row["case"],row["domain"],row["scenario"])==(cid,domain,name), "schedule mismatch")
    g.seed(cid,domain,1,*initial)
    rev,state = 1,initial
    def advance(pair):
        nonlocal rev,state
        if pair:
            rev,state = rev+1,pair
            g.change(cid,rev,*state)
    def field(k):
        return dict(tool=k,revision=rev,value=state[0 if k=="stock" else 1])
    obs=[field(first)]
    advance(between)
    obs.append(field("stock" if first=="approved" else "approved"))
    check(json.dumps(obs,sort_keys=True)==json.dumps(row["observations"],sort_keys=True), "tool read mismatch")
    check(sha256(prompt_for(obs,domain).encode()).hexdigest()==row["prompt_sha256"],"prompt mismatch")
    raw=agent.parse_action(row["model"]["text"]) or "review"
    check(raw==row["raw"] and row["elapsed_ms"]>=row["model"]["latency_ms"]>0,"model mismatch")
    advance(before)
    head=rev
    values={s["tool"]:s["value"] for s in obs if s["revision"]==head}
    def decide():
        if any(v==0 for v in values.values()):
            return "defer"
        return "recommend" if len(values)==2 else "unknown"
    initial_proof=decide()
    check(row["initial"]==initial_proof and row["flagged"]==(raw=="recommend" and initial_proof!="recommend"), "flag mismatch")
    check(row["risk"]==("unknown" if initial_proof=="unknown" else "supported" if raw==initial_proof else "conflict"),"risk mismatch")
    extra=[]
    for key in ("stock","approved"):
        if key not in values and decide()=="unknown":
            extra.append(field(key))
            values[key]=extra[-1]["value"]
    proof=decide()
    veto="defer" if raw=="recommend" and proof=="defer" else raw
    check((row["proof"],row["refreshed"],row["head"],row["veto"])==(proof,extra,head,veto), "verifier mismatch")
    for state_after in after:
        advance(state_after)
    truth="recommend" if state[0] and state[1] else "defer"
    receipt=g.record(cid,cid,veto,head)
    check(truth==row["expected"] and receipt["action"]==row["final"],"truth or action mismatch")
    if retry:
        return recheck(g,cid,receipt)["action"]
    check(row["receipt"]==receipt and row["audit"]==g.audit() and row["audit"]["ok"], "receipt mismatch")
    return receipt["action"]


def verify(schedules,rows,index,spans,logs):
    check(len(schedules)==12 and len(rows)==24 and len(logs)==24, "incomplete cohort")
    dx=diagnose(spans,logs)
    local={s["id"]:s for s in index["spans"]}
    remote={s["id"]:s for s in spans}
    check(len(local)==len(index["spans"])==index["summary"]["spans"]==206, "local span count")
    check(index["summary"]["trace_ids"]==[r["trace"] for r in rows] and len(dx)==24,"trace coverage")
    for k,s in remote.items():
        check(k in local, "unknown span")
        v=local[k]
        check((s["trace"],s["parent_span"],s["span.op"],s["span.description"])==
              (v["trace"],v["parent_span"],v["op"],v["name"]), "span mismatch")
        for a,b in s.items():
            if a.startswith((PREFIX,"gen_ai.")):
                check(v["attributes"].get(a)==b, "wrong attribute "+a)
    bytrace={l["trace"]:l for l in logs}
    with TemporaryDirectory() as d:
        g=Guard(Path(d)/"base.sqlite")
        retry=Guard(Path(d)/"retry.sqlite")
        for i,r in enumerate(rows):
            cid,domain=f"S-{i+1:03}","warehouse" if i<12 else "booking"
            check(cid in dx and dx[cid]["trace"]==r["trace"] and re.fullmatch("[0-9a-f]{32}",r["trace"]), "case trace mismatch")
            replay(g,cid,domain,schedules[i%12],r)
            dx[cid]["retry"]=replay(retry,cid,domain,schedules[i%12],r,True)
            log=bytrace[r["trace"]]
            root=local[log["span_id"]]["attributes"]
            reported={k:v for k,v in log.items() if k.startswith(PREFIX)}
            check(reported=={k:v for k,v in root.items() if k.startswith(PREFIX)}, "log attributes mismatch")
            for key,value in dict(verified_revision=r["head"],commit_revision=r["receipt"]["commit_revision"],
                                  reads=len(r["refreshed"]),case_id=cid,domain=domain,scenario=r["scenario"],
                                  final=r["final"],proposal=r["raw"],verification=r["proof"],risk=r["risk"],
                                  guard_reason=r["receipt"]["reason"]).items():
                check(reported[PREFIX+key]==value, "remote result mismatch")
            group=[s for s in local.values() if s["trace"]==r["trace"]]
            check(len(group)==8+len(r["refreshed"]), "local tree size")
            hidden=[s for s in group if s["id"] not in remote]
            check(all(s["parent_span"]==log["span_id"] for s in hidden)
                  and sorted(s["name"] for s in hidden)==dx[cid]["absent"], "unaccounted span")
            chat=next(s for s in group if s["op"]=="gen_ai.chat")
            for key in ("input_tokens","output_tokens"):
                check(remote[chat["id"]]["gen_ai.usage."+key]==r["model"][key],"usage mismatch")
            for fact in r["observations"]+r["refreshed"]:
                op="refresh_" if fact in r["refreshed"] else "read_"
                step=next(s for s in group if s["name"]=="execute_tool "+domain+"."+op+fact["tool"])
                check(step["attributes"][PREFIX+"observed_revision"]==fact["revision"] and
                      step["attributes"][PREFIX+"tool_value"]==fact["value"], "field mismatch")
        check(g.audit()["receipts"]==24 and retry.audit()["ok"], "replay failed")
    stats=metrics(rows)
    stats["retry"]=metrics([{**r,"final":dx[r["case"]]["retry"]} for r in rows])["final"]
    stats.update(remote=len(remote), missing=len(local)-len(remote), complete=sum(not d["absent"] for d in dx.values()),
                 warnings=sum(l["severity"]=="warn" for l in logs))
    return dict(stats=stats,cases=dx)


def build():
    for line in (HERE/"pilot.sha256").read_text().splitlines():
        digest,path=line.split()
        check(sha256((HERE/path).read_bytes()).hexdigest()==digest,"changed archive "+path)
    return verify(*data())


if __name__=="__main__":
    result=build()
    print(json.dumps(result["stats"],indent=2))
    dest=HERE/"data/diagnosis.json"
    if "--write" in sys.argv:
        dest.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    else:
        check(result==read("data/diagnosis.json"), "diagnosis differs")

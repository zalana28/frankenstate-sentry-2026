"""Join the full SDK index to the independent Sentry Explore downloads and SQLite receipts."""
from collections import Counter,defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys
from design import HERE, digest, insist, load
from judge import evaluate, replay
sys.path.insert(0,str(HERE.parent/"confirm"))
from check import F, read, reconcile, same
from pilot import prompt_for


def validate(folder):
    scores=evaluate(folder)
    cases,lock=load()
    runs=read(folder/"records.jsonl")
    sdk=read(folder/"sdk.json")
    insist(sdk["transport"]=="live","A local SDK envelope is not an Explore result")
    sources={r["case"]:r for r in cases}
    indexed={s["id"]:s for s in sdk["spans"]}
    roots={s["trace"]:s["id"] for s in indexed.values() if s["op"]=="gen_ai.invoke_agent"}
    traced=[r for r in runs if r["arm"]!="D" and "failure" not in r]
    insist(len(traced)==len(roots)==96 and {r["trace"] for r in traced}==set(roots),"Trace set mismatch")
    insist(len(indexed)==len(sdk["spans"])==sdk["summary"]["spans"],"Repeated SDK id")
    insist(sdk["summary"]["logs"]==len(roots) and sdk["summary"]["traces"]==len(roots),"Incomplete SDK batch")
    tree=defaultdict(list)
    for s in indexed.values():
        tree[s["trace"]].append(s)
    for r in runs:
        c=sources[r["case"]]
        history=replay(c)
        first=c["first"]
        def obs(pos,field):
            _,version,amount,permission=history[pos]
            return dict(tool=field,revision=version,value=amount if field=="stock" else bool(permission))
        prev=obs(0,first)
        upto=len(c["between"])
        recent=obs(upto,"stock" if first=="approved" else "approved")
        before=[prev,recent]
        same(r["observations"],before,"Initial observations")
        early=r["arm"]!="A" and upto and not prev["value"] and recent["value"]
        changed=[obs(upto,first)] if early else []
        same(r["preflight"],changed,"Wrong treatment")
        same(r["inputs"],[recent,*changed] if changed else before,"Wrong model input")
        if r["arm"]=="D":
            yes=all(bool(x["value"]) for x in r["inputs"])
            insist(r["raw"]==("recommend" if yes else "defer"),"Rule mismatch")
            continue
        prompt=prompt_for(r["inputs"],r["domain"])
        insist(sha256(prompt.encode()).hexdigest()==r["prompt_sha256"],"Prompt digest")
        branch=tree[r["trace"]]
        root=roots[r["trace"]]
        attrs=indexed[root]["attributes"]
        txs=[r["receipt"]]+([r["retry"]] if r["retry"] else [])
        tools=3+len(r["refreshed"])+len(changed)+len(txs)-1
        wanted={"gen_ai.invoke_agent":1,"gen_ai.chat":1,"gen_ai.execute_tool":tools,
                "db.transaction":len(txs),"frankenstate.verify":1,"frankenstate.audit":1}
        insist(Counter(s["op"] for s in branch)==wanted,"Span counts")
        verify,=[s["id"] for s in branch if s["op"]=="frankenstate.verify"]
        for key,val in dict(proposal=r["raw"],final=r["final"],first_action=r["receipt"]["action"],
                            preflight=bool(changed),retried=bool(r["retry"]),receipt_ok=True,
                            reads=len(r["preflight"])+len(r["refreshed"])).items():
            same(attrs[F+key],val,"Root "+key)
        observations={}
        for label,items in [("read",before),("preflight",changed),("refresh",r["refreshed"])]:
            for o in items:
                observations[f'execute_tool {r["domain"]}.{label}_{o["tool"]}']=o
        for s in branch:
            a=s["attributes"]
            parent=verify if s["op"]=="gen_ai.execute_tool" and s["name"].endswith((".revision",".refresh_stock",".refresh_approved")) else root
            insist(s["parent_span"]==(None if s["id"]==root else parent),"Parent mismatch")
            insist(a[F+"case_id"]==r["case"] and a[F+"domain"]==r["domain"] and
                   a[F+"run_id"]=="blind-01-"+r["arm"].lower(),"Wrong trace cohort")
            if s["op"]=="gen_ai.chat":
                for k in ("input_tokens","output_tokens"):
                    same(a["gen_ai.usage."+k],r["model"][k],"Token usage")
                insist(a[F+"proposal"]==r["raw"],"Unmatched proposal")
            elif s["op"]=="db.transaction":
                receipt=r["receipt"] if s["name"]=="record" else r["retry"]
                insist(a[F+"commit_revision"]==receipt["commit_revision"] and a[F+"final"]==receipt["action"]
                       and a[F+"guard_reason"]==receipt["reason"],"Receipt trace mismatch")
            elif s["op"]=="gen_ai.execute_tool":
                if s["name"].endswith(".revision"):
                    insist(a[F+"verified_revision"]==r["head"],"Verification revision")
                elif s["name"].endswith(".retry_snapshot"):
                    insist(a[F+"observed_revision"]==r["snapshot"]["revision"],"Retry observation")
                else:
                    o=observations.pop(s["name"])
                    same(a[F+"tool_value"],o["value"],"Observed value")
                    same(a[F+"observed_revision"],o["revision"],"Observed revision")
        insist(not observations,"Missing field evidence")
    spans,logs=read(folder/"spans.jsonl"),read(folder/"logs.jsonl")
    for s in spans:
        required={k for k in indexed[s["id"]]["attributes"] if k.startswith((F,"gen_ai.usage."))}
        insist(required<=s.keys(),"Incomplete Explore fields")
    report=dict(mode=sdk["transport"],started_at=sdk["started"],ended_at=sdk["ended"])
    remote=reconcile(report,indexed,roots,spans,logs,"frankenstate")
    counts=Counter(s["span.op"] for s in spans)
    remote.update(expected_spans=len(indexed),links=sum(s["parent_span"] is not None for s in spans),
                  tools=counts["gen_ai.execute_tool"],transactions=counts["db.transaction"],
                  model_calls=counts["gen_ai.chat"],traces=len(roots))
    return scores,remote


def demo(folder=HERE/"data"):
    scores,remote=validate(folder)
    insist(remote["complete"],"Partial Sentry export")
    cases,lock=load()
    records={(r["case"],r["arm"]):r for r in read(folder/"records.jsonl")}
    judgments={(r["case"],r["arm"]):r for r in scores.pop("rows")}
    tree=defaultdict(list)
    sdk=read(folder/"sdk.json")
    order={s["id"]:i for i,s in enumerate(sdk["spans"])}
    for s in sorted(read(folder/"spans.jsonl"),key=lambda r:(bool(r["parent_span"]),order[r["id"]])):
        tree[s["trace"]].append([s["span.description"],s["id"],s["parent_span"]])
    log={s["trace"]:s["id"] for s in read(folder/"logs.jsonl")}
    for case in cases:
        cid=case["case"]
        case["truth"]=judgments[cid,"A"]["truth"]
        for arm in "ABD":
            r=records[cid,arm]
            v=judgments[cid,arm]
            needs=("raw","inputs","preflight","final","head","veto","trace","refreshed")
            info={k:r[k] for k in needs}
            info["writes"]=[{k:t[k] for k in ("action","reason","verified_revision","commit_revision")}
                            for t in (r["receipt"],r["retry"]) if t]
            info.update(correct=v["correct"],tokens=v["tokens"],unsafe=v["unsafe"])
            if r["trace"]:
                info.update(spans=tree[r["trace"]],log=log[r["trace"]])
            case[arm]=info
    insist(all(c["B"]["raw"]==c["D"]["raw"] and c["B"]["final"]==c["D"]["final"] for c in cases),
            "Revisit the rule comparison")
    flips=[c for c in cases if c["A"]["raw"]!=c["B"]["raw"]]
    insist(len(flips)==13 and all(c["B"]["raw"]=="recommend" for c in flips),"Revisit proposal flips")
    insist([c["case"] for c in flips if c["truth"] and not c["B"]["correct"]]==["S-093"],
            "Revisit the double expiry")
    return dict(**scores,cases=cases,remote=remote,manifest=lock["manifest"],policy=lock["base"],
                commit=read(folder/"sdk.json")["seal_commit"])


if __name__=="__main__":
    scores,remote=validate(Path(sys.argv[1]) if len(sys.argv)>1 else HERE/"data")
    print(json.dumps({k:v if type(v)!=list else len(v) for k,v in remote.items()}))
    if not remote["complete"]:
        sys.exit(2)

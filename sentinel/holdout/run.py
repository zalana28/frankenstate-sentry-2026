"""Execute a sealed draw once. Display progress only. Score separately, after shutdown."""
from contextlib import closing, contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import sys
from time import perf_counter
from design import HERE, ROOT, RUNTIME, digest, dump, environment, git, insist, load

sys.path.insert(0,str(HERE.parent))
from confirm.run import DecisionSpan, annotate, record, utc
from guard import Guard
from pilot import agent, attributes, investigate, model, prompt_for, read, select
from preflight import prepare_prompt
from telemetry import Telemetry


class Batch(Telemetry):
    arm=None

    @contextmanager
    def _span(self, op, name, attrs):
        with super()._span(op, name, attrs) as span:
            span.set_attribute("frankenstate.run_id","blind-01-"+self.arm.lower())
            yield DecisionSpan(span._raw,span._attributes)


class World:
    """The harness owns the future. The agent can read only the current SQLite row."""
    def __init__(self, path, case):
        self.g=Guard(path)
        self.case=case
        self.rev=0
        self.applied=[]

    def advance(self, window):
        for state in self.case[window]:
            self.rev+=1
            if window=="initial":
                self.g.seed(self.case["case"],self.case["domain"],self.rev,*state)
            else:
                self.g.change(self.case["case"],self.rev,*state)
            self.applied.append(window)

    def ledger(self):
        with closing(sqlite3.connect(self.g.path.as_uri()+"?mode=ro",uri=True)) as db:
            db.row_factory=sqlite3.Row
            events=[dict(x) for x in db.execute("SELECT * FROM ledger ORDER BY seq")]
            receipts=[dict(x) for x in db.execute("SELECT * FROM receipts ORDER BY seq")]
        return {"windows":self.applied,"events":events,"receipts":receipts}


def rule(inputs):
    facts={x["tool"]:x["value"] for x in inputs}
    return "recommend" if facts["approved"] and facts["stock"]>0 else "defer"


def observe(r,g,cid,domain,first,arm,advance):
    obs=[read(r,g,cid,domain,first)]
    advance("between")
    obs.append(read(r,g,cid,domain,"stock" if first=="approved" else "approved"))
    early=[]
    def reread(field):
        with r.step("gen_ai.execute_tool",domain+".preflight_"+field,attributes(read_field=field)) as s:
            fresh=select(g,cid,field)
            annotate(s,attributes(observed_revision=fresh["revision"],tool_value=fresh["value"]))
            early.append(fresh)
            return fresh
    inputs=obs if arm=="A" else prepare_prompt(obs,reread)
    return obs,early,inputs


def execute(m,t,arm,world,cid,domain,first):
    g=world.g
    world.advance("initial")
    t.arm=arm
    start=perf_counter()
    answer=prompt_hash=None
    with t.run(cid,"adaptive",domain,source="live" if arm!="D" else "replay") as r:
        obs,early,inputs=observe(r,g,cid,domain,first,arm,world.advance)
        if arm=="D":
            raw=rule(inputs)
        else:
            prompt=prompt_for(inputs,domain)
            prompt_hash=sha256(prompt.encode()).hexdigest()
            with r.step("gen_ai.chat","qwen2.5-1.5b-instruct") as s:
                answer=m.complete(prompt)
                for name in ("input_tokens","output_tokens"):
                    s.set_attribute("gen_ai.usage."+name,answer[name])
                s.set_attribute("gen_ai.usage.total_tokens",answer["input_tokens"]+answer["output_tokens"])
                raw=agent.parse_action(answer["text"]) or "review"
                s.set_attribute("frankenstate.proposal",raw)
        world.advance("before")
        with r.step("frankenstate.verify","investigate",attributes(phase="verify",proposal=raw)) as s:
            check=investigate(r,g,cid,domain,inputs,raw)
            facts=attributes(verification=check["proof"],risk=check["risk"],
                             reads=len(check["refreshed"]),verified_revision=check["head"])
            annotate(s,facts)
        world.advance("after")
        receipt=record(r,g,cid,check["veto"],check["head"])
        snapshot=retry=None
        if receipt["reason"]=="stale_revision":
            with r.step("gen_ai.execute_tool",domain+".retry_snapshot") as s:
                snapshot=g.read(cid)
                s.set_attribute("frankenstate.observed_revision",snapshot["revision"])
        world.advance("late")
        if snapshot is not None:
            retry=record(r,g,cid,receipt["proposal"],snapshot["revision"],retry=True)
        with r.step("frankenstate.audit","audit",attributes(phase="audit")) as s:
            audit=g.audit()
            s.set_attribute("frankenstate.receipt_ok",audit["ok"])
        final=(retry or receipt)["action"]
        fields=attributes(proposal=raw,final=final,changed=raw!=final,receipt_ok=audit["ok"],
                          guard_reason=receipt["reason"],commit_revision=receipt["commit_revision"],
                          reads=len(early)+len(check["refreshed"]))
        if arm!="D":
            fields.update(attributes(preflight=bool(early),first_action=receipt["action"],retried=bool(retry)))
            if retry:
                fields.update(attributes(retry_action=final,retry_revision=retry["verified_revision"],
                                         retry_reason=retry["reason"]))
        r.finish({**facts,**fields})
    return dict(case=cid,arm=arm,domain=domain,raw=raw,model=answer,trace=r.trace_id,observations=obs,
                preflight=early,inputs=inputs,prompt_sha256=prompt_hash,receipt=receipt,retry=retry,
                snapshot=snapshot,final=final,audit=audit,elapsed_ms=round(1000*(perf_counter()-start),3),
                ledger=world.ledger(),**check)


def batch(out,mode):
    cases,lock=load()
    insist(environment()==lock["environment"] and not os.getenv("FRANKENSTATE_LLAMA_URL"),"Runtime drift")
    insist(git("show","HEAD:sentinel/holdout/lock.json")== (HERE/"lock.json").read_text().strip(),"Commit draw first")
    insist(mode in {"live","memory"},"Select transport")
    os.environ.update({"FRANKENSTATE_MODEL_"+n.upper():str(RUNTIME[n]) for n in ("seed","max_tokens","threads")})
    os.environ["FRANKENSTATE_MODEL_NAME"]=RUNTIME["model"]
    model.LOCAL.mkdir(exist_ok=True)
    os.umask(0o077)
    t=Batch(mode)
    off=Telemetry("off")
    out.mkdir(exist_ok=False,parents=True)
    run={"started":utc(),"seal_commit":git("rev-parse","HEAD"),"lock":digest(HERE/"lock.json")}
    (out/"started.json").write_text(dump(run))
    try:
        with model.Model() as m,(out/"records.jsonl").open("x") as f:
            for n,case in enumerate(cases,1):
                for arm in case["order"]+"D":
                    cid=case["case"]
                    world=World(out/f"{cid}-{arm}.sqlite",case)
                    try:
                        result=execute(m if arm!="D" else None,t if arm!="D" else off,arm,
                                       world,cid,case["domain"],case["first"])
                    except Exception as exc:
                        result={"case":cid,"arm":arm,"failure":type(exc).__name__,"ledger":world.ledger()}
                    f.write(dump(result))
                    f.flush()
                if n%4==0:
                    print(n,"of 48 schedules attempted",flush=True)
    finally:
        summary=t.close()
        run.update(ended=utc(),transport=mode,summary=summary,http=t.http,spans=t.index,
                   records=digest(out/"records.jsonl") if (out/"records.jsonl").exists() else None)
        (out/"sdk.json").write_text(dump(run))
        print("SDK recorded",summary["traces"],"traces and",summary["logs"],"logs",flush=True)


if __name__=="__main__":
    if len(sys.argv)!=3 or sys.argv[1] not in ("--memory","--live"):
        raise SystemExit("Choose --memory or --live and a new output directory.")
    batch(Path(sys.argv[2]).resolve(),sys.argv[1][2:])

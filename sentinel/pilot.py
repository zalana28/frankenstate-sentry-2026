"""24 synthetic calls. Offline by default. Use a fresh output directory."""
import argparse
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import sys
from time import perf_counter

from guard import Guard
from research import certify, FIELDS
from telemetry import Telemetry

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "experiment"))
import agent
import model


def attributes(**values):
    return {"frankenstate."+key:val for key,val in values.items()}


def prompt_for(obs, domain):
    prompt = agent.make_prompt(obs, "v0")
    if domain == "booking":
        for key, value in [("warehouse","event booking"), ("fulfillment","reservation"),
                           ("stock","seats"), ("approved","member"), ("approval","membership")]:
            prompt = prompt.replace(key, value)
    return prompt


def select(g, cid, field=None):
    if field is not None and field not in FIELDS:
        raise ValueError("invalid field")
    columns = "revision" + (", " + field if field else "")
    with closing(sqlite3.connect(g.path.as_uri() + "?mode=ro", uri=True)) as db:
        row = db.execute(f"SELECT {columns} FROM ledger WHERE case_id=? AND revision IS NOT NULL "
                         "ORDER BY revision DESC LIMIT 1", (cid,)).fetchone()
    if field is None:
        return row[0]
    return {"tool":field, "value":bool(row[1]) if field == "approved" else row[1], "revision":row[0]}


def read(r,g,cid,domain,field,refresh=False):
    name = domain + (".refresh_" if refresh else ".read_") + field
    with r.step("gen_ai.execute_tool",name,attributes(read_field=field)) as s:
        obs = select(g,cid,field)
        for key,val in attributes(observed_revision=obs["revision"],tool_value=obs["value"]).items():
            s.set_attribute(key,val)
        return obs


def investigate(r,g,cid,domain,obs,raw):
    with r.step("gen_ai.execute_tool",domain+".revision") as s:
        head = select(g,cid)
        s.set_attribute("frankenstate.verified_revision",head)
    known = {o["tool"]:o["value"] for o in obs if o["revision"] == head}
    initial = certify(**known)[0]
    risk = "unknown" if initial == "unknown" else "supported" if initial == raw else "conflict"
    flagged = raw == "recommend" and initial != "recommend"
    refreshed = []
    for field in FIELDS:
        if certify(**known)[0] != "unknown":
            break
        if field not in known:
            extra = read(r,g,cid,domain,field,True)
            if extra["revision"] != head:
                raise RuntimeError("Revision moved while refreshing")
            refreshed.append(extra)
            known[field] = extra["value"]
    proof = certify(**known)[0]
    if proof == "unknown":
        raise RuntimeError("Incomplete proof")
    veto = "defer" if raw == "recommend" and proof != raw else raw
    return dict(initial=initial, risk=risk, flagged=flagged, refreshed=refreshed, head=head,
                proof=proof, veto=veto)


def trial(m,t,g,cid,domain,schedule):
    scenario, first, initial, between, before, after = schedule
    rev = 1
    g.seed(cid,domain,rev,*initial)
    def change(state):
        nonlocal rev
        if state is not None:
            rev += 1
            g.change(cid,rev,*state)

    start = perf_counter()
    with t.run(cid,"adaptive",domain,source="live") as r:
        obs = [read(r,g,cid,domain,first)]
        change(between)
        obs.append(read(r,g,cid,domain,next(f for f in FIELDS if f != first)))
        prompt = prompt_for(obs,domain)
        with r.step("gen_ai.chat","qwen2.5-1.5b-instruct") as s:
            ans = m.complete(prompt)
            for key in ("input_tokens","output_tokens"):
                s.set_attribute("gen_ai.usage."+key,ans[key])
            s.set_attribute("gen_ai.usage.total_tokens",ans["input_tokens"]+ans["output_tokens"])
            raw = agent.parse_action(ans["text"]) or "review"
            s.set_attribute("frankenstate.proposal",raw)
        change(before)
        with r.step("frankenstate.verify","investigate",attributes(phase="verify",proposal=raw)) as s:
            result = investigate(r,g,cid,domain,obs,raw)
            facts = attributes(verification=result["proof"],risk=result["risk"],
                               reads=len(result["refreshed"]),verified_revision=result["head"])
            for key,val in facts.items():
                s.set_attribute(key,val)
        for state in after:
            change(state)
        with r.step("db.transaction","record",attributes(phase="guard",proposal=result["veto"])) as s:
            receipt = g.record(cid,cid,result["veto"],result["head"])
            final = receipt["action"]
            guard = attributes(final=final,guard_reason=receipt["reason"],commit_revision=receipt["commit_revision"])
            for key,val in guard.items():
                s.set_attribute(key,val)
        with r.step("frankenstate.audit","audit",attributes(phase="audit")) as s:
            audit = g.audit()
            s.set_attribute("frankenstate.receipt_ok",audit["ok"])
        r.finish({**facts,**guard,**attributes(run_id="pilot-01",scenario=scenario,proposal=raw,
                  changed=raw!=final,receipt_ok=audit["ok"])})
    # Label is computed only after the transaction, from the independent schedule.
    last = after[-1] if after else before or between or initial
    expect = "recommend" if last[0] > 0 and last[1] else "defer"
    return dict(case=cid,scenario=scenario,domain=domain,trace=r.trace_id,observations=obs,
                prompt_sha256=sha256(prompt.encode()).hexdigest(),raw=raw,final=final,expected=expect,
                receipt=receipt,audit=audit,elapsed_ms=round((perf_counter()-start)*1000,3),
                model={k:ans[k] for k in ["input_tokens","output_tokens","latency_ms","text"]},**result)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--mode",choices=["off","memory","live"],default="off")
    ap.add_argument("--out",required=True,type=Path)
    args = ap.parse_args()
    args.out.mkdir(mode=0o700,parents=True,exist_ok=False)
    model.LOCAL.mkdir(exist_ok=True)
    schedules = json.loads((HERE/"schedules.json").read_text())
    rows = []
    g = Guard(args.out/"pilot.sqlite")
    t = Telemetry(args.mode)
    def save(name,data):
        (args.out/name).write_text(json.dumps(data,indent=2,sort_keys=True)+"\n")
    try:
        with model.Model() as m, (args.out/"journal.jsonl").open("x") as stream:
            for domain in ("warehouse","booking"):
                for schedule in schedules:
                    row = trial(m,t,g,f"S-{len(rows)+1:03}",domain,schedule)
                    stream.write(json.dumps(row)+"\n")
                    stream.flush()
                    rows.append(row)
                    print(row["case"],row["raw"],row["final"],row["expected"],row["receipt"]["reason"],
                          len(t.http),flush=True)
    finally:
        summary = t.close()
        save("pilot.json",rows)
        save("trace-index.json",dict(summary=summary,http=t.http,spans=t.index))
        print(summary["status"],summary["spans"],summary["logs"],t.http)
    if len(rows)!=24 or g.audit()["receipts"]!=24 or not g.audit()["ok"]:
        raise RuntimeError("Inconsistent ledger")


if __name__ == "__main__":
    main()

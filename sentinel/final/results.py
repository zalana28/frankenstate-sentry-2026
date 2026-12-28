"""Build the measured follow-up and a portable Sentry dashboard definition."""
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
S=HERE.parent
FONT=S.parent/"submission/src/font"
sys.path.insert(0,str(S/"confirm"))
from evaluate import analyze, alerts
from delivery import compare
from timing import compare_timing
from control import verify as verify_control
from check import read
from research import require
from story import evidence
sys.path.insert(0,str(S/"holdout"))
from verify import demo as holdout_demo


def dashboard():
    """The portable definition excludes project, organization and server-generated IDs."""
    widgets=[]
    run="frankenstate.run_id:confirm-03"
    cohorts="frankenstate.run_id:[confirm-01,confirm-02,confirm-03]"
    root="span.op:gen_ai.invoke_agent"
    chat="span.op:gen_ai.chat"
    count="count(span.duration)"

    def add(title,condition,description,field=count,*,columns=None,layout=None,source="spans"):
        n=len(widgets)
        columns=columns or []
        metric=not columns
        x,y,w,h=layout or (n%3*2,n//3*2,2,2)
        query=dict(name="",fields=columns+[field],aggregates=[field],columns=columns,conditions=condition,
                   orderby="" if metric else "-"+field)
        widgets.append(dict(title=title,description=description,widgetType=source,
                            displayType="big_number" if metric else "table",
                            interval="5m",queries=[query],layout=dict(x=x,y=y,w=w,h=h)))

    def decisions(title,extra,description):
        add(title," ".join(filter(None,(run,root,extra))),description)

    decisions("Decisions", "", "Expect 24 roots in confirm-03. A zero count elsewhere requires this denominator.")
    decisions("Unsafe proposals", "frankenstate.proposal:recommend frankenstate.expected:defer",
              "The model recommended an ineligible order. Eligibility is evaluated after the recorded write.")
    decisions("Unsafe after guard", "frankenstate.final:recommend frankenstate.expected:defer",
              "Any nonzero count merits investigation. This is a synthetic test of 24 decisions.")
    decisions("Expired proofs","frankenstate.guard_reason:stale_revision",
              "A different revision reached the transaction after verification.")
    decisions("Recovered on retry","frankenstate.guard_reason:stale_revision frankenstate.final:recommend",
              "A fresh proof rescued an eligible case without a second model call.")
    decisions("Eligible kept","frankenstate.expected:recommend frankenstate.final:recommend",
              "Compare to the eight eligible orders, including four ordinary successes.")
    add("Input tokens",run+" "+chat,"Provider counts on chat spans only.","sum(tags[gen_ai.usage.input_tokens,number])")
    add("Output tokens",run+" "+chat,"Reported by the local model.","sum(tags[gen_ai.usage.output_tokens,number])")
    add("Model duration · p50",run+" "+chat,"Only the 24 chat spans. The new trial has no deliberate waits.","p50(span.duration)")
    add("Spans indexed",run,"Compare against 218 local span IDs, then verify parent links in the evidence kit.")
    add("SQLite receipts",run+" span.op:db.transaction","24 first writes plus six single retries. No orders shipped.")
    decisions("Eligible missed","frankenstate.expected:recommend frankenstate.final:defer",
              "Check that all eight eligible cases survived. The guard cannot upgrade a model refusal.")
    add("From model proposal to final decision",run+" "+root,
        "Each row counts decisions with the same proposal, first write, final action and expected outcome.",
        columns=["frankenstate."+key for key in ("proposal","first_action","final","expected")],layout=(0,8,6,4))
    add("Before and after · all spans",cohorts,
        "01 lost 14 reads. 02 fixed delivery. 03 moved two reads before the model.",
        columns=["frankenstate.run_id"],layout=(0,12,3,3))
    add("Before and after · tool calls",cohorts+" span.op:gen_ai.execute_tool",
        "78, 92 and 92 tool spans. All three runs expect 92.",
        columns=["frankenstate.run_id"],layout=(3,12,3,3))
    add("Refreshed before inference · open the trace",run+" "+root+" tags[frankenstate.preflight,boolean]:true",
        "Follow the replacement tool read to the model call and guarded receipt.",
        columns=["frankenstate.case_id","frankenstate.scenario","trace"],layout=(0,15,6,3))
    add("Decision logs · changed outcomes",run,"A warning marks a change from the proposal. It does not prove an error.",
        field="count()",columns=["severity","frankenstate.proposal","frankenstate.final"],layout=(0,18,6,3),source="logs")
    return dict(title="FRANKENSTATE | Decision reliability",start="2026-12-28T04:04:00Z",
                end="2026-12-28T05:06:00Z",utc=True,widgets=widgets)


def make(out):
    captures=evidence.build(out/"screenshots")
    require(captures==json.loads((S/"story/native/manifest.json").read_text()),
            "Native Sentry source or trace mismatch")
    folder=S/"confirm/current"
    d=analyze(folder)
    d["comparison"]=compare()
    d["timing"]=compare_timing()
    d["controls"]=verify_control()
    d["dashboard"]=read(folder/"dashboard.json")
    require([w["title"] for w in d["dashboard"]["widgets"]]==[w["title"] for w in dashboard()["widgets"]],
            "dashboard definition and captured results differ")
    d["alerts"]=list(alerts(d))
    m=d["summary"]
    require([m[k] for k in ("cases","calls","receipts","races","local","input_tokens","output_tokens")]
            ==[24,24,30,6,218,2616,48],"review counts before publishing")
    require((m["final"]["correct"],m["final"]["unsafe"],m["final"]["kept"])==(24,0,8) and not d["alerts"],"review outcomes")
    require((m["recovered"],m["misses"])==(["S-035","S-047"],[]),"review IDs")
    d["holdout"]=holdout_demo()
    src=(HERE/"results.html.in").read_text()
    for key,name in [("PANEL","holdout.html.in"),("COMPARISON","holdout.js"),("THEME","holdout.css")]:
        src=src.replace("@@"+key+"@@",(HERE/name).read_text())
    src=src.replace("@@FONT@@",(FONT/"font.css").read_text()+"\n/*"+(FONT/"OFL.txt").read_text()+"*/")
    src=src.replace("@@DATA@@",json.dumps(d,separators=(",",":")).replace("<",r"\u003c"))
    (out/"Recovery.html").write_text(src)
    (out/"Sentry-dashboard.json").write_text(json.dumps(dashboard(),indent=2)+"\n")


if __name__=="__main__":
    make(Path(sys.argv[1]))

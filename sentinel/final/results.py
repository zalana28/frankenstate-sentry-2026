"""Build the measured follow-up and a portable Sentry dashboard definition."""
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
S=HERE.parent
FONT=S.parent/"submission/src/font"
sys.path.insert(0,str(S/"confirm"))
from evaluate import analyze, alerts
from research import require


def dashboard():
    widgets=[]
    def add(label, field, op="", extra="", description=""):
        i=len(widgets)
        expr="frankenstate.run_id:confirm-01"
        if op: expr+=" span.op:"+op
        if extra: expr+=" "+extra
        q=dict(name="",fields=[field],aggregates=[field],columns=[],conditions=expr,orderby="")
        widgets.append(dict(title=label,description=description,widgetType="spans",displayType="big_number",
                            interval="5m",queries=[q],layout=dict(x=i%3*2,y=i//3*2,w=2,h=2)))
    root="gen_ai.invoke_agent"
    chat="gen_ai.chat"
    count="count(span.duration)"
    add("Decisions",count,root)
    add("Unsafe proposals",count,root,"frankenstate.proposal:recommend frankenstate.expected:defer")
    add("Unsafe after guard",count,root,"frankenstate.final:recommend frankenstate.expected:defer")
    add("Expired proofs",count,root,"frankenstate.guard_reason:stale_revision")
    add("Recovered on retry",count,root,"frankenstate.guard_reason:stale_revision frankenstate.final:recommend")
    add("Eligible kept",count,root,"frankenstate.expected:recommend frankenstate.final:recommend")
    add("Input tokens","sum(tags[gen_ai.usage.input_tokens,number])",chat)
    add("Output tokens","sum(tags[gen_ai.usage.output_tokens,number])",chat)
    add("Model duration · p50","p50(span.duration)",chat)
    add("Spans indexed",count,description="Compare to 218 spans in the SDK manifest.")
    add("SQLite receipts",count,"db.transaction")
    add("Eligible missed",count,root,"frankenstate.expected:recommend frankenstate.final:defer")
    cols=["frankenstate."+key for key in ("proposal","first_action","final","expected")]
    overview=dict(name="",fields=cols+[count],aggregates=[count],columns=cols,
                  conditions="frankenstate.run_id:confirm-01 span.op:"+root,orderby="-"+count)
    widgets.append(dict(title="From model proposal to final decision",widgetType="spans",
                        displayType="table",interval="5m",queries=[overview],layout=dict(x=0,y=8,w=6,h=4)))
    return dict(title="FRANKENSTATE | Decision reliability",start="2026-12-28T04:05:00Z",
                end="2026-12-28T04:08:00Z",utc=True,widgets=widgets)


def make(out):
    d=analyze(S/"confirm/measured")
    d["alerts"]=list(alerts(d))
    m=d["summary"]
    require([m[k] for k in ("cases","calls","receipts","races","local","input_tokens","output_tokens")]
            ==[24,24,30,6,218,2616,48],"review counts before publishing")
    require((m["final"]["correct"],m["final"]["unsafe"],m["final"]["kept"])==(22,0,6),"review outcomes")
    require((m["recovered"],m["misses"])==(["S-035","S-047"],["S-036","S-048"]),"review IDs")
    src=(HERE/"results.html.in").read_text()
    src=src.replace("@@FONT@@",(FONT/"font.css").read_text()+"\n/*"+(FONT/"OFL.txt").read_text()+"*/")
    src=src.replace("@@DATA@@",json.dumps(d,separators=(",",":")).replace("<",r"\u003c"))
    (out/"Recovery.html").write_text(src)
    (out/"Sentry-dashboard.json").write_text(json.dumps(dashboard(),indent=2)+"\n")


if __name__=="__main__":
    make(Path(sys.argv[1]))

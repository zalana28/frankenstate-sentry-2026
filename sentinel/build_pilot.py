"""Render the private, network-free receipt inspector from validated measurements."""
import json
from pathlib import Path
from verify_pilot import build, read, check

HERE = Path(__file__).resolve().parent


def render():
    result = build()
    check(result == read("data/diagnosis.json"), "Update diagnosis first")
    cases = read("data/pilot.json")
    source = read("data/sentry-pilot.jsonl")
    local = read("data/trace-index.json")["spans"]
    logs = read("data/logs.jsonl")
    for r in cases:
        trace=r["trace"]
        r.update(result["cases"][r["case"]])
        r["logdata"]=next(s for s in logs if s["trace"]==trace)
        r["tree"]=[dict(name=s["name"],id=s["id"],parent=s["parent_span"],
                        exported=next((v for v in source if v["id"]==s["id"]),None))
                   for s in local if s["trace"]==trace]
    src = (HERE/"pilot.html.in").read_text()
    font = HERE.parent/"submission/src/font"
    return (src.replace("@@FONTS@@",(font/"font.css").read_text()+"\n/*"+(font/"OFL.txt").read_text()+"*/")
            .replace("@@PILOT@@",json.dumps(cases,separators=(",",":")).replace("<",r"\u003c")))


if __name__=="__main__":
    (HERE/"ui/Pilot.html").write_text(render())

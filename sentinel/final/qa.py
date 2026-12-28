"""Check a fresh extraction through the article, case explorer, inspector and Python toolkit."""
from pathlib import Path
import json
import os
import sys
import subprocess
import tempfile
import zipfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"submission/src/tests"))
from local_qa import browser, sync_playwright, page, ready, visible

def check(out, folder, shots, engine, b):
    errors=[]
    cases=json.loads((folder/"sentinel/confirm/measured/pilot.json").read_text())
    p=page(b,1366,850,errors)
    p.set_default_timeout(5500)
    p.goto((out/"Preview.html").as_uri())
    p.click('article a[href="Recovery.html"]')
    ready(p)
    assert p.input_value("#cases")=="S-035"
    assert "204 of 218" in p.inner_text("#coverage") and "24 Sentry logs" in p.inner_text("#coverage")
    assert "87.5%" in p.inner_text("#tokens")
    p.click("#proof > summary")
    for row in cases:
        cid=row["case"]
        p.select_option("#cases",cid)
        assert row["trace"] == p.text_content("#trace")
        assert p.get_attribute("#diagnose","href")=="Try.html#"+cid
        assert cid in p.text_content("#decision")
        raw=json.loads(p.text_content("#raw"))
        assert raw["sentry_log"]["frankenstate.final"]==row["final"]
        assert raw["local_retry"]==row["retry"] and raw["local_first"]==row["receipt"]
        assert p.locator("#evidence > div:not(.absent)").count()==len(raw["sentry_spans"])+1
    for k,n in [("missing",7),("stale",6),("missed",2),("recovered",2),("all",24)]:
        p.select_option("#filter",k)
        assert p.locator("#links button").count()==n,k
        p.locator("#links button").first.click()
    for w,h in [(1366,850),(768,1024),(390,844),(320,640)]:
        p.set_viewport_size(dict(width=w,height=h))
        for key in ("S-033","S-048","S-035"):
            p.click(f'.choice [data-id="{key}"]')
            visible(p,w)
        if w in (1366,390):
            p.evaluate("window.scrollTo(0,0)")
            p.screenshot(path=shots/f"{engine}-recovery-{w}.png")
    p.click("#diagnose")
    ready(p)
    assert "2 traces recovered" in p.inner_text("#counts")
    assert "7 traces with incomplete initial reads" in p.inner_text("#counts")
    assert "Recovered on retry" in p.inner_text("#finding"),p.inner_text("#finding")
    for row in cases:
        p.select_option("#traces",row["trace"])
        assert p.text_content("#traceId")==row["trace"]
        if row["case"] in ("S-035","S-047"):
            assert "Recovered on retry" in p.inner_text("#finding")
        if row["case"] in ("S-036","S-048"):
            assert "Eligible case missed" in p.inner_text("#finding")
        visible(p,320)
    p.click("#measured")
    p.set_viewport_size(dict(width=1366,height=850))
    p.screenshot(path=shots/f"{engine}-inspect.png")
    for name,n,total in [("sentinel/confirm/measured/spans.jsonl",24,204),("Toolkit/replay.jsonl",2,8),("Toolkit/fresh.jsonl",2,8)]:
        p.click("#clear")
        assert p.locator("#report").is_hidden()
        p.set_input_files("#file",folder/name)
        p.wait_for_selector("#report")
        assert p.locator("#traces option").count()==n and str(total)+" spans" in p.inner_text("#counts")
        if n==2:
            assert "Recommendation blocked" in p.inner_text("#finding")
        else:
            assert "2 traces recovered" in p.inner_text("#counts")
    assert not errors,errors[:3]
    print(engine,"24 trace joins, filters, logs, deep links, 4 widths, SDK and JSONL imports, no HTTP", flush=True)
    p.close()

def test_dashboard(out,folder):
    """Validate filters on observed rows. Span duration values were not exported."""
    from datetime import datetime
    def dt(text):
        return datetime.fromisoformat(text.replace("Z","+00:00"))
    spans=[json.loads(x) for x in (folder/"sentinel/confirm/measured/spans.jsonl").read_text().splitlines()]
    template=json.loads((out/"Sentry-dashboard.json").read_text())
    assert all(dt(template["start"]) <= dt(s["timestamp"]) < dt(template["end"]) for s in spans)
    occupied=set()
    values=[]
    for w in template["widgets"]:
        area=w["layout"]
        assert 0<=area["x"]<area["x"]+area["w"]<=6 and area["y"]>=0 and area["h"]>0
        for x in range(area["x"],area["x"]+area["w"]):
            for y in range(area["y"],area["y"]+area["h"]):
                assert (x,y) not in occupied
                occupied.add((x,y))
        query,=w["queries"]
        pairs=[x.split(":",1) for x in query["conditions"].split()]
        selected=[s for s in spans if all(s[k]==v for k,v in pairs)]
        if query["columns"]:
            assert all(s[c] is not None for s in selected for c in query["columns"])
            assert sum(s["frankenstate.proposal"]=="recommend" for s in selected)==18
        agg,=query["aggregates"]
        if agg.startswith("sum(tags["):
            attr=agg.removeprefix("sum(tags[").removesuffix(",number])")
            values.append(sum(s[attr] for s in selected))
        else:
            values.append(len(selected))
    assert values==[24,12,0,6,2,6,2616,48,24,204,30,2,24],values
    print("13 dashboard filters checked locally, including 24 model rows for the duration query",flush=True)


def test_review(folder):
    src=folder/"sentinel/confirm/measured/spans.jsonl"
    spans=[json.loads(line) for line in src.read_text().splitlines()]
    def inspect(file,n,code):
        p=subprocess.run(["node","review.cjs",str(file),str(n)],cwd=folder/"Toolkit",
                         text=True,capture_output=True,timeout=5)
        assert p.returncode==code,(p.returncode,p.stderr,p.stdout[:300])
        assert "recommend" not in p.stdout and "frankenstate." not in p.stdout
        return json.loads(p.stdout)
    result=inspect(src,24,2)
    assert [result[k] for k in ("traces","spans","stale","recovered","flaggedUnsafe","missed","incomplete")]==[24,204,6,2,0,2,7]
    assert inspect("replay.jsonl",2,2)["incomplete"]==2
    assert inspect("fresh.jsonl",2,2)["decisions"]==2
    single=[r for r in spans if r["frankenstate.case_id"]=="S-035"]
    path=folder/"example.jsonl"
    def export(rows):
        path.write_text("".join(json.dumps(r)+"\n" for r in rows))
    export(single)
    assert inspect(path,1,0)["recovered"]==1
    assert inspect(path,2,2)["wrongCount"]
    export([r for r in single if r["span.description"]!="retry"])
    assert "MISSING_RETRY_RECEIPT" in inspect(path,1,2)["alerts"][0]["issues"]
    # Regression fixture. This original, pre-guard proposal was actually unsafe.
    event=next(r for r in spans if r["frankenstate.expected"]=="defer" and r["frankenstate.proposal"]=="recommend")
    export([{**event,"frankenstate.final":event["frankenstate.proposal"]}])
    assert inspect(path,1,1)["flaggedUnsafe"]==1
    export([{**event,"frankenstate.receipt_ok":False}])
    assert "RECEIPT_FAILED" in inspect(path,1,1)["alerts"][0]["issues"]
    print("Release check passed for actual exports, retry gaps, count drift, a rejected proposal and audit failure",flush=True)


def run(z,shots):
    with tempfile.TemporaryDirectory() as d:
        folder=Path(d)
        out=folder/"Frankenstate-Sentinel"
        shots.mkdir(parents=True,exist_ok=True)
        for path in [z,out/"Toolkit.zip",out/"Sentinel-kit.zip"]:
            with zipfile.ZipFile(path) as archive:
                archive.extractall(folder)
        def py(*args,cwd=folder/"Toolkit"):
            env={k:v for k,v in os.environ.items() if not k.startswith("SENTRY_")}
            res=subprocess.run([sys.executable,"-B",*args],cwd=cwd,env=env,capture_output=True,text=True,timeout=30)
            assert res.returncode==0, res.stderr[-600:]
            return res.stdout
        assert "4 receipts" in py("demo.py")
        py("-m","unittest","-q")
        assert "2 traces, 8 spans" in py("demo.py","--trace","memory","--export","fresh.jsonl")
        py("-m","unittest","-q","sentinel.confirm.test_confirm",cwd=folder)
        print("Fresh toolkit, confirmation tests, SDK memory capture and new export passed",flush=True)
        test_review(folder)
        test_dashboard(out,folder)
        with sync_playwright() as pw:
            for engine in ("chromium","webkit"):
                b=browser(pw,engine)
                check(out,folder,shots,engine,b)
                b.close()

if __name__=="__main__":
    run(Path(sys.argv[1]),Path(sys.argv[2]))

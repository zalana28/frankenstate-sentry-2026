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

def check_holdout(p,folder,shots,engine):
    root=folder/"sentinel/holdout"
    rows=[json.loads(x) for x in (root/"data/records.jsonl").read_text().splitlines()]
    cases=json.loads((root/"manifest.json").read_text())
    bykey={(r["case"],r["arm"]):r for r in rows}
    p.click('article a[href="Recovery.html#holdout"]')
    ready(p)
    assert p.url.endswith("#holdout")
    assert p.locator("#holdCase option").count()==len(cases)==48
    assert p.locator("#holdScores tbody tr").count()==3
    p.click("#holdLedger summary")
    for c in cases:
        cid=c["case"]
        p.select_option("#holdCase",cid)
        both=[bykey[cid,a] for a in "AB"]
        assert cid in p.inner_text("#holdCaseLabel")
        assert p.locator("#holdBranches h3").all_text_contents()==[r["final"].capitalize() for r in both]
        assert all(r["trace"] in p.inner_text("#holdTrees") for r in both)
        assert p.locator("#holdEvents li").count()==len(both[0]["ledger"]["windows"])
        assert "recorded "+bykey[cid,"D"]["final"] in p.inner_text("#holdRule")
    p.click("#holdLedger summary")
    for w in (1366,768,390,320):
        p.set_viewport_size(dict(width=w,height=865))
        for k in ("restock","permission","split","verification","late","retry","all"):
            p.select_option("#holdFilter",k)
            assert p.locator("#holdCase option").count()==(48 if k=="all" else 8)
            prev=p.input_value("#holdCase")
            p.focus("#holdNext")
            p.keyboard.press("Enter")
            assert p.input_value("#holdCase")!=prev
        if w in (1366,390):
            p.evaluate("document.getElementById('holdout').scrollIntoView()")
            p.screenshot(path=shots/f"{engine}-blind-{w}.png")
        for kind in ("gains","missed","losses","rule"):
            if p.locator(f'#holdFilter option[value="{kind}"]').is_disabled():
                continue
            p.select_option("#holdFilter",kind)
            cid=p.input_value("#holdCase")
            a,b,d=(bykey[cid,k] for k in "ABD")
            if kind=="gains":assert a["final"]!="recommend" and b["final"]=="recommend"
            if kind=="missed":assert b["final"]!="recommend" and "Eligible" in p.inner_text("#holdOutcome")
            if kind=="rule":assert d["final"]!=b["final"]
        for section in ("holdLedger","holdMethod"):
            p.click("#"+section+" > summary")
            visible(p,w)
            p.click("#"+section+" > summary")
        if w in (1366,390):
            p.evaluate("document.getElementById('holdControls').scrollIntoView()")
            p.screenshot(path=shots/f"{engine}-blind-case-{w}.png")
    p.set_viewport_size(dict(width=1366,height=850))
    print(engine,"48 comparisons, trace IDs, history filters, keyboard and 4 widths passed",flush=True)


def check(out, folder, shots, engine, b):
    errors=[]
    cases=json.loads((folder/"sentinel/confirm/current/pilot.json").read_text())
    p=page(b,1366,850,errors)
    p.set_default_timeout(5500)
    p.goto((out/"Preview.html").as_uri())
    check_holdout(p,folder,shots,engine)
    p.goto((out/"Preview.html").as_uri())
    p.click('article a[href="Recovery.html"]')
    ready(p)
    assert p.input_value("#cases")=="S-036"
    for cid, names in (("S-036",["S-036-before","S-036-after","S-036-value"]),
                       ("S-048",["S-048"]),("S-033",["S-033"]),("S-035",[])):
        p.click(f'.choice [data-id="{cid}"]')
        assert p.locator("#nativeProof").is_visible()==bool(names)
        assert p.locator("#photos a").count()==len(names)
        if names:
            p.click("#nativeProof > summary")
            ready(p)
            assert cid in p.inner_text("#nativeTitle")
            for name in names:
                asset=name+"-timing" if name in ("S-036-before","S-036-after") else name
                im=p.locator(f'#photos a[href="screenshots/{asset}.png"] img[src="screenshots/{name}.png"]')
                if asset!=name:
                    with p.expect_popup() as next_view:
                        im.click()
                    timing=next_view.value
                    timing.wait_for_load_state()
                    assert timing.locator("img").evaluate("i=>i.naturalWidth===2296 && i.naturalHeight===496")
                    timing.close()
                assert im.is_visible() and im.evaluate("i=>i.naturalWidth>=886 && i.naturalHeight>=496")
    p.click('.choice [data-id="S-036"]')
    p.click("#nativeDashboard > summary")
    ready(p)
    assert p.locator("#nativeDashboard img").evaluate("i=>i.naturalWidth===2208")
    p.click("#nativeDashboard > summary")
    for cid in ("S-036","S-048"):
        p.click(f'button[data-timing="{cid}"]')
        after=next(x for x in cases if x["case"]==cid)
        assert p.get_attribute("#timingLink","href")=="Try.html#"+cid
        assert after["trace"] in p.inner_text("#pairedDecisions")
        assert p.locator("#pairedDecisions h3").all_text_contents()==["Defer","Recommend"]
        p.click("#control > summary")
        assert cid in p.inner_text("#controlCaption")
        assert p.locator("#matrix small").all_text_contents()==["Sentry","Local","Local","Sentry"]
        assert p.inner_text("#matrix").count("Defer")==p.inner_text("#matrix").count("Recommend")==2
        p.click("#control > summary")
    assert "24/24" in p.inner_text(".intro >> nth=0")
    assert "8/8" in p.inner_text("#scores tr:last-child")
    assert "218 of 218" in p.inner_text("#coverage") and "24 Sentry logs" in p.inner_text("#coverage")
    assert "87.5%" in p.inner_text("#tokens")
    assert p.inner_text("#spanChange")=="204 → 218"
    assert p.inner_text("#toolChange")=="78 → 92"
    assert p.inner_text("#rejectChange")=="14 → 0"
    assert p.locator("#blocks > div").count()==12 and p.locator("#queries details").count()==5
    assert p.locator("#checkPair option").count()==7
    historic=[json.loads(t) for t in (folder/"sentinel/confirm/verified/spans.jsonl").read_text().splitlines()]
    for cid in p.locator("#checkPair option").evaluate_all("items=>items.map(i=>i.value)"):
        p.select_option("#checkPair",cid)
        ids=p.locator("#pairedReads .readPair div:last-child code").all_text_contents()
        assert len(ids)==2 and len(set(ids))==2
        previous=p.locator("#pairedReads .readPair div:nth-child(3) code").all_text_contents()
        assert len(previous)==2 and set(previous).isdisjoint(ids)
        assert set(previous)=={s["id"] for s in historic if s["frankenstate.case_id"]==cid and ".read_" in s["span.description"]}
        p.click("#openPair")
        assert p.input_value("#cases")==cid
        assert all(x in p.inner_text("#evidence") for x in ids)
    p.click("#proof > summary")
    assert not p.locator("#proof").evaluate("el => el.open")
    p.click("#proof > summary")
    assert p.locator("#proof").evaluate("el => el.open")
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
    for k,n in [("split",7),("stale",6),("refreshed early",2),("recovered",2),("all",24)]:
        p.select_option("#filter",k)
        assert p.locator("#links button").count()==n,k
        p.locator("#links button").first.click()
    for w,h in [(1366,850),(768,1024),(390,844),(320,640)]:
        p.set_viewport_size(dict(width=w,height=h))
        for target in ("timing", "delivery", "dashboard"):
            p.click(f'nav a[href="#{target}"]')
            p.wait_for_function("id => Math.abs(document.getElementById(id).getBoundingClientRect().top) < 55", arg=target)
            assert p.url.endswith("#"+target)
            if target=="timing" and w in (1366,390):
                p.screenshot(path=shots/f"{engine}-timing-{w}.png")
        p.click("#control > summary")
        visible(p,w)
        p.click("#control > summary")
        for det in p.locator("#queries details").all():
            if not det.evaluate("node=>node.open"):
                det.locator("summary").click()
            visible(p,w)
        if w in (1366,390):
            p.evaluate('document.getElementById("delivery").scrollIntoView()')
            p.screenshot(path=shots/f"{engine}-proof-{w}.png")
        for key in ("S-036","S-033","S-048","S-035"):
            p.click(f'.choice [data-id="{key}"]')
            if key!="S-035":
                p.click("#nativeProof > summary")
                ready(p)
            visible(p,w)
        if w in (1366,390):
            p.evaluate("window.scrollTo(0,0)")
            p.screenshot(path=shots/f"{engine}-recovery-{w}.png")
    p.click("#diagnose")
    ready(p)
    assert "2 traces recovered" in p.inner_text("#counts")
    assert "218 spans" in p.inner_text("#counts") and "incomplete initial reads" not in p.inner_text("#counts")
    assert "Recovered on retry" in p.inner_text("#finding"),p.inner_text("#finding")
    for row in cases:
        p.select_option("#traces",row["trace"])
        assert p.text_content("#traceId")==row["trace"]
        if row["case"] in ("S-035","S-047"):
            assert "Recovered on retry" in p.inner_text("#finding")
        if row["case"] in ("S-036","S-048"):
            assert "Refreshed before inference" in p.inner_text("#finding")
        visible(p,320)
    p.click("#measured")
    p.set_viewport_size(dict(width=1366,height=850))
    p.screenshot(path=shots/f"{engine}-inspect.png")
    for name,n,total in [("sentinel/confirm/measured/spans.jsonl",24,204),("sentinel/confirm/verified/spans.jsonl",24,218),("sentinel/confirm/current/spans.jsonl",24,218),("Toolkit/replay.jsonl",2,8),("Toolkit/fresh.jsonl",2,8)]:
        p.click("#clear")
        assert p.locator("#report").is_hidden()
        p.set_input_files("#file",folder/name)
        p.wait_for_selector("#report")
        assert p.locator("#traces option").count()==n and str(total)+" spans" in p.inner_text("#counts")
        if n==2:
            assert "Recommendation blocked" in p.inner_text("#finding")
        else:
            assert "2 traces recovered" in p.inner_text("#counts")
            assert ("7 traces with incomplete initial reads" in p.inner_text("#counts")) == (total == 204)
            if "/current/" not in name:
                p.select_option("#traces",label="S-036 · Eligible case missed")
                assert "Eligible case missed" in p.inner_text("#finding")
    assert not errors,errors[:3]
    print(engine,"24 trace joins, filters, logs, deep links, 4 widths, SDK and JSONL imports, no HTTP", flush=True)
    p.goto((out/"Preview.html").as_uri())
    p.click('article a[href="Recovery.html#dashboard"]')
    p.locator("#queries details").nth(3).locator("summary").click()
    link=p.locator("#queries a").first
    cid=link.get_attribute("href").split("#")[1]
    link.click()
    assert "Refreshed before inference" in p.inner_text("#finding") and cid in p.locator("#traces option:checked").inner_text()
    assert not errors,errors[:3]
    p.close()

def test_dashboard(out,folder):
    """Validate the actual saved Sentry results using both exports and the template."""
    from datetime import datetime
    from collections import Counter
    def dt(text):
        return datetime.fromisoformat(text.replace("Z","+00:00"))
    base=folder/"sentinel/confirm"
    def readlines(path):return [json.loads(x) for x in (base/path).read_text().splitlines()]
    spans=readlines("measured/spans.jsonl")+readlines("verified/spans.jsonl")+readlines("current/spans.jsonl")
    logs=readlines("current/logs.jsonl")
    capture=json.loads((base/"current/dashboard.json").read_text())["widgets"]
    template=json.loads((out/"Sentry-dashboard.json").read_text())
    assert all(dt(template["start"]) <= dt(s["timestamp"]) < dt(template["end"]) for s in spans+logs)
    occupied=set()
    values=[]
    assert len(capture)==len(template["widgets"])==17
    for w,real in zip(template["widgets"],capture):
        assert w["title"]==real["title"]
        area=w["layout"]
        assert 0<=area["x"]<area["x"]+area["w"]<=6 and area["y"]>=0 and area["h"]>0
        for x in range(area["x"],area["x"]+area["w"]):
            for y in range(area["y"],area["y"]+area["h"]):
                assert (x,y) not in occupied
                occupied.add((x,y))
        query,=w["queries"]
        pairs=[x.split(":",1) for x in query["conditions"].split()]
        source=logs if w["widgetType"]=="logs" else spans
        def match(s,k,v):
            if k.startswith("tags[") and k.endswith(",boolean]"):
                return s.get(k[5:-9]) is (v=="true")
            return s.get(k) in v.strip("[]").split(",")
        selected=[s for s in source if all(match(s,k,v) for k,v in pairs)]
        agg,=query["aggregates"]
        if query["columns"]:
            cols=query["columns"]
            assert [c["name"] for c in real["data"]["columns"]]==query["fields"]
            assert all(s[c] is not None for s in selected for c in cols)
            counts=Counter(tuple(s[c] for c in cols) for s in selected)
            actual={tuple(r[c] for c in cols):r[agg] for r in real["data"]["rows"]}
            assert len(counts)==len(real["data"]["rows"]) and counts==actual,w["title"]
            if "frankenstate.first_action" in cols:
                assert sum(s["frankenstate.proposal"]=="recommend" for s in selected)==20
        if agg.startswith("sum(tags["):
            attr=agg.removeprefix("sum(tags[").removesuffix(",number])")
            values.append(sum(s[attr] for s in selected))
        else:
            values.append(len(selected))
        if not query["columns"]:
            if agg=="p50(span.duration)":
                assert real["data"]["unit"]=="millisecond" and real["data"]["value"]==2495.8245
            else:
                assert real["data"]["value"]==values[-1]
    assert values==[24,12,0,6,2,8,2616,48,24,218,30,0,24,640,262,2,24],values
    print("17 saved widgets matched, p50 from Sentry and all 24 model rows counted",flush=True)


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
    src=folder/"sentinel/confirm/verified/spans.jsonl"
    spans=[json.loads(line) for line in src.read_text().splitlines()]
    result=inspect(src,24,2)
    assert [result[k] for k in ("traces","spans","stale","recovered","flaggedUnsafe","missed","incomplete")]==[24,218,6,2,0,2,0]
    src=folder/"sentinel/confirm/current/spans.jsonl"
    spans=[json.loads(line) for line in src.read_text().splitlines()]
    result=inspect(src,24,0)
    assert [result[k] for k in ("traces","spans","decisions","stale","recovered","flaggedUnsafe","missed","incomplete","alerts")]==[24,218,24,6,2,0,0,0,[]]
    assert inspect("replay.jsonl",2,2)["incomplete"]==2
    assert inspect("fresh.jsonl",2,2)["decisions"]==2
    single=[r for r in spans if r["frankenstate.case_id"]=="S-035"]
    path=folder/"example.jsonl"
    def export(rows):
        path.write_text("".join(json.dumps(r)+"\n" for r in rows))
    move=[r for r in spans if r["frankenstate.case_id"]=="S-036"]
    export([r for r in move if ".preflight_" not in r["span.description"]])
    assert "MISSING_PREFLIGHT_EVIDENCE" in inspect(path,1,2)["alerts"][0]["issues"]
    export(single)
    assert inspect(path,1,0)["recovered"]==1
    assert inspect(path,2,2)["wrongCount"]
    export([r for r in single if r["span.description"]!="retry"])
    assert "MISSING_RETRY_RECEIPT" in inspect(path,1,2)["alerts"][0]["issues"]
    # Regression fixture. This original, pre-guard proposal was actually unsafe.
    event=next(r for r in spans if r["span.op"]=="gen_ai.invoke_agent" and r["frankenstate.expected"]=="defer" and r["frankenstate.proposal"]=="recommend")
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

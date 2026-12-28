"""Run against an extracted copy of the deliverable. No writes to the review ZIP."""
import hashlib
from html.parser import HTMLParser
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile

ROUTES={"difference":"compareChecks","test":"challengeInput"}
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"submission/src/tests"))
from local_qa import sync_playwright, browser, page, ready, visible


class Assets(HTMLParser):
    def __init__(self,html):
        super().__init__()
        self.urls=[]
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        for key,value in attrs:
            if key in {"href","src","poster"}:
                assert value and value.strip()==value,tag
                self.urls.append(value)


def scan(blob):
    with zipfile.ZipFile(io.BytesIO(blob)) as arc:
        assert arc.testzip() is None
        for name in arc.namelist():
            assert not name.startswith("/") and ".." not in Path(name).parts
            assert not any(part.startswith((".env",".git","__pycache__")) for part in Path(name).parts)
            content=arc.read(name)
            if name.endswith(".zip"):
                scan(content)
            elif Path(name).suffix in {".md",".html",".json",".txt",".js",".jsonl",".csv",".py",".cjs"}:
                assert not re.search(rb"/Users/|@o\d+\.ingest\.|https://[a-f0-9]{32}@|gh[pousr]_[A-Za-z0-9]{30}|sntrys_[a-zA-Z0-9]{30}|BEGIN [A-Z ]*PRIVATE KEY",content),name


def check_archive(path,folder):
    scan(path.read_bytes())
    with zipfile.ZipFile(path) as z:
        z.extractall(folder)
    out=folder/"Frankenstate-Sentinel"
    manifest=(out/"SHA256SUMS").read_text().splitlines()
    for line in manifest:
        h,k=line.split("  ",1)
        assert hashlib.sha256((out/k).read_bytes()).hexdigest()==h
    assert len(manifest)+1==len([p for p in out.rglob("*") if p.is_file()])
    with zipfile.ZipFile(out/"Sentinel-kit.zip") as kit:
        kit.extractall(folder/"kit")
    def run(*args,expected=0,cwd=folder/"kit"):
        p=subprocess.run([sys.executable,"-B",*args],cwd=cwd,capture_output=True,text=True)
        assert p.returncode==expected,(p.stderr[-600:],p.stdout[-120:])
    run("sentinel/verify_pilot.py")
    run("sentinel/audit_export.py","--require-complete",expected=2)
    run("sentinel/research.py","--check")
    run("sentinel/monitor.py")
    run("sentinel/confirm/evaluate.py")
    run("sentinel/confirm/evaluate.py","--strict")
    run("sentinel/confirm/evaluate.py","--folder","sentinel/confirm/verified","--strict",expected=2)
    run("sentinel/confirm/timing.py")
    run("sentinel/confirm/retry_race.py","--check")
    run("sentinel/holdout/judge.py")
    run("sentinel/holdout/verify.py")
    run("sentinel/holdout/test_evidence.py")
    run("sentinel/confirm/control.py")
    run("sentinel/confirm/history.py")
    run("sentinel/confirm/delivery.py")
    for run_dir, expected in (("current",0),("verified",0),("measured",2)):
        data = "sentinel/confirm/" + run_dir
        run("sentinel/confirm/check.py","--out",data,"--spans",data+"/spans.jsonl",
            "--logs",data+"/logs.jsonl","--project","frankenstate","--require-complete",expected=expected)
    run("-m","unittest","sentinel.test_guard","sentinel.test_pilot","sentinel.test_research")
    run("prepare-dev.py","https://example.invalid/offline/",cwd=out)
    draft=(out/"DEV-linked-draft.md").read_text()
    assert draft.count("https://example.invalid/offline/")==29 and draft.count("published: false")==1
    assert "<!--PILOT-->" not in draft
    for file in ("DEV.md","Preview.html","Sentinel.html","Pilot.html","Recovery.html","Try.html"):
        src=(out/file).read_text()
        links=re.findall(r"\]\(([^)]+)\)",src) if file=="DEV.md" else Assets(src).urls
        for link in links:
            if link.startswith(("https://","data:","#")):
                continue
            dest=out/link.split("#")[0]
            assert dest.is_file(),(file,link[:70])
            if "#" in link:
                target=link.split("#")[1]
                assert 'id="'+ROUTES.get(target,target)+'"' in dest.read_text(),link
    print("ZIP, nested privacy scan, files, checksums, offline kit, strict failure, draft and links passed",flush=True)
    return out


def inspect(out,engine,b,shots):
    rows=json.loads((HERE/"data/pilot.json").read_text())
    diagnosis=json.loads((HERE/"data/diagnosis.json").read_text())
    errors=[]
    p=page(b,1366,812,errors)
    p.set_default_timeout(5500)
    p.goto((out/"Preview.html").as_uri())
    ready(p)
    assert p.locator("article img").count()==9 and p.locator("video").count()==2
    for i,(duration,time) in enumerate([(118,76),(38,32)]):
        video=p.locator("video").nth(i)
        assert video.locator("track").get_attribute("src")==video.get_attribute("src").replace(".mp4",".vtt")
        video.scroll_into_view_if_needed()
        result=video.evaluate("""async (v,t)=>{
            const wait=event=>new Promise((ok,no)=>{let id=setTimeout(()=>no(Error(event)),5500);v.addEventListener(event,()=>{clearTimeout(id);ok()},{once:true})});
            v.muted=true;
            if(v.readyState<1)await wait('loadedmetadata');
            const seek=wait('seeked');v.currentTime=t;await seek;
            const run=wait('timeupdate');await v.play();await run;v.pause();
            return [v.duration,v.currentTime,v.videoWidth,v.error?.message||'']
        }""",time)
        assert abs(result[0]-duration)<0.1 and result[1]>time and result[2]>=1280 and not result[-1],result
    p.click("header a.cta")
    p.wait_for_selector("#cases")
    assert p.input_value("#cases")=="S-036" and "Stock 0 → 3" in p.inner_text("#decision")
    p.goto((out/"Preview.html").as_uri())
    p.click('article a[href="Sentinel.html"]')
    p.wait_for_selector("#stock")
    p.click("#approved")
    p.click("#reset")
    p.click("#stock")
    p.click('nav a[href="Pilot.html"]')
    p.wait_for_selector("#retry")
    ready(p)
    assert "S-009" in p.inner_text("#decision")
    p.click('[data-case="S-011"]')
    p.click("#retry")
    assert "Offline replay · Recommend" in p.inner_text("#retryNote")
    p.click('[data-case="S-021"]')
    assert p.locator("#proof").get_attribute("open") is not None
    assert p.locator("#tree tr.missing").count()==2
    for row in rows:
        key=row["case"]
        p.select_option("#cases",key)
        d=diagnosis["cases"][key]
        assert key in p.inner_text("#decision") and d["log"] in p.text_content("#log")
        assert p.locator("#tree tr").count()==8+len(row["refreshed"])
        assert p.locator("#tree tr.missing").count()==len(d["absent"])
        assert ("r"+str(row["receipt"]["commit_revision"])) in p.text_content("#decision")
        p.click("#retry")
        assert "Offline replay · "+d["retry"].capitalize() in p.inner_text("#retryNote")
    p.click('nav a[href="DecisionLab.html"]')
    p.wait_for_selector("#ship")
    p.click("#ship")
    p.click("#pin")
    p.click("#byteOpen")
    assert "r1005" in p.inner_text("#caseVerdict")
    for key,target in {**ROUTES,"all":"all","guard":"guard","diagnose":"diagnose"}.items():
        p.goto((out/"Preview.html").as_uri())
        p.click(f'article a[href="DecisionLab.html#{key}"]')
        p.wait_for_selector("#"+target,state="visible")
        if key=="test":
            assert p.locator("#challengeInput").get_attribute("open") is not None
    for w in (320,390,768,1366):
        p.set_viewport_size({"width":w,"height":850})
        for file in ("Preview.html","Pilot.html"):
            p.goto((out/file).as_uri())
            ready(p)
            visible(p,w)
            if file=="Pilot.html":
                if w in (390,1366) and engine=="chromium":
                    p.screenshot(path=shots/f"pilot-{w}.png")
                p.click('[data-case="S-021"]')
                p.locator("#proof details summary").first.click()
                visible(p,w)
                p.click('[data-case="S-011"]')
                p.click("#retry")
                visible(p,w)
    p.close()
    assert not errors,errors[:2]
    print(engine,"2 videos, navigation, 24 trace trees, 24 retry paths, 4 viewport sizes passed",flush=True)


if __name__=="__main__":
    archive=Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory() as tmp:
        folder=check_archive(archive,Path(tmp))
        with sync_playwright() as pw:
            for name in ("chromium","webkit"):
                b=browser(pw,name)
                try:
                    inspect(folder,name,b,Path(sys.argv[2]) if len(sys.argv)>2 else Path(tmp))
                finally:
                    b.close()

"""Capture local demos for the silent, captioned intro. Requires Playwright and ffmpeg."""
import base64
import html
import os
from pathlib import Path
import subprocess
import sys
import re
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"submission/src/tests"))
from local_qa import sync_playwright,browser,page,ready,visible

story=HERE/"story"
cues=(story/"Intro.vtt").read_text().strip().split("\n\n")[1:]


def capture(tmp):
    with sync_playwright() as pw:
        b=browser(pw,"chromium")
        errs=[]
        pg=page(b,1366,768,errs)
        pg.set_default_timeout(4500)
        poster=page(b,1366,868,errs)
        def frame(i, tag, align=None):
            ready(pg)
            visible(pg,1366)
            if align:
                pg.locator(align).first.evaluate("(e)=>window.scrollTo(0, e.getBoundingClientRect().top+scrollY-34)")
            pg.mouse.move(1,1)
            regions={4:("#evidence","#evidence"),5:("#cost","#budget"),6:("#tour",".tourMessage"),
                     8:("#byteView","#bytePanel"),10:(".intro","#decision")}
            if i in regions:
                a,z=regions[i]
                box=pg.evaluate("""([a,z])=>{
                 const top=document.querySelector(a).getBoundingClientRect().top+scrollY;
                 const bottom=document.querySelector(z).getBoundingClientRect().bottom+scrollY;
                 return {x:42,y:Math.floor(top)-8,width:1282,height:Math.ceil(bottom-top)+18}
                }""",[a,z])
                image=pg.screenshot(clip=box,full_page=True,animations="disabled")
            else:
                image=pg.screenshot(animations="disabled")
            pic=base64.b64encode(image).decode()
            text=html.escape(" ".join(cues[i-1].splitlines()[2:]))
            poster.set_content(f"""<style>body{{margin:0;background:#071d1b;color:#fefdf9;font:600 31px system-ui}}
            img{{display:block;background:#f8f6ee;object-fit:contain;height:768px;width:1366px}}footer{{display:flex;align-items:center;height:100px;padding:0 42px;gap:38px}}
            span{{font-size:15px;text-transform:uppercase;letter-spacing:2px;color:#a1e9bd;white-space:nowrap}}</style>
            <img src="data:image/png;base64,{pic}" alt=""><footer><span>{tag}</span>{text}</footer>""")
            ready(poster)
            poster.screenshot(path=tmp/f"{i}.png")
        pg.goto((HERE/"ui/Sentinel.html").as_uri())
        frame(1,"Trace replay")
        pg.click("#approved")
        frame(2,"Trace replay")
        pg.click("#reset")
        pg.click("#stock")
        frame(3,"Trace replay")
        pg.click("#evidence summary")
        frame(4,"Trace replay","#evidence")
        frame(5,"Trace replay","#budget")
        pg.goto((HERE.parent/"submission/Frankenstate-720/DecisionLab.html").as_uri())
        pg.click("#ship")
        assert "No row has both" in pg.inner_text("#commits")
        frame(6,"Decision Lab","#commits")
        pg.click("#peek")
        pg.wait_for_selector("dialog[open]")
        frame(7,"Sentry")
        pg.keyboard.press("Escape")
        pg.click("#pin")
        pg.click("#byteOpen")
        frame(8,"Decision Lab",".byteTop")
        pg.click('nav a[href="#all"]')
        pg.click("#fix")
        assert pg.inner_text("#unsafe")=="3"
        frame(9,"48 orders","#all")
        subprocess.run([sys.executable,"-B",str(HERE/"final/results.py"),str(tmp)],check=True)
        pg.goto((tmp/"Recovery.html").as_uri()+"#S-036")
        assert "S-036" in pg.text_content("#decision")
        frame(10,"New run","#timing")
        pg.goto((HERE/"adopt/Try.html").as_uri()+"#S-036")
        pg.wait_for_selector("#finding")
        frame(11,"Try it")
        b.close()
        if errs:
            raise RuntimeError(str(errs[:2]))


def encode(tmp):
    chunks=[]
    for i,cue in enumerate(cues,1):
        a,z=map(float,re.findall(r"00:00:(\d+\.\d+)",cue))
        chunks.append(f"file '{i}.png'\noption framerate 24\nduration {z-a}\n")
    (tmp/"cuts.txt").write_text("".join(chunks)+f"file '{i}.png'\noption framerate 24\n")
    subprocess.run(["ffmpeg","-loglevel","error","-y","-f","concat","-safe","0","-i","cuts.txt",
                    "-vf","fps=24,format=yuv420p","-t","38","-c:v","libx264","-threads","3",
                    "-preset","veryfast","-crf","16","-movflags","+faststart","-an",str(story/"Intro.mp4")],
                   check=True,cwd=tmp)


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as d:
        temp=Path(d)
        capture(temp)
        encode(temp)
        print("11 local screens • 38 s • silent")

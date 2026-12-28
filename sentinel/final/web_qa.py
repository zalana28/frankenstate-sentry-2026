"""Exercise the staged ZIP anonymously on loopback, including WebVTT and byte ranges."""
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
import re
import sys
import tempfile
from time import monotonic
from threading import Thread
from urllib.request import urlopen
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from stage_web import FILES
from check_package import sync_playwright, browser, visible, ready


class Handler(SimpleHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def send_head(self):
        # A standard static host supports video metadata and seeking with byte ranges.
        self.limit=None
        path=Path(self.translate_path(self.path))
        header=self.headers.get("Range","")
        m=re.fullmatch(r"bytes=(\d+)-(\d*)",header)
        if not (m and path.suffix==".mp4" and path.is_file()):
            return super().send_head()
        size=path.stat().st_size
        start=int(m[1])
        end=min(int(m[2] or size-1),size-1)
        if start>end:
            self.send_error(416)
            return None
        self.limit=end-start+1
        self.send_response(206)
        self.send_header("Content-Range",f"bytes {start}-{end}/{size}")
        self.send_header("Content-Type","video/mp4")
        self.send_header("Accept-Ranges","bytes")
        self.send_header("Content-Length",str(self.limit))
        self.end_headers()
        f=path.open("rb")
        f.seek(start)
        return f

    def copyfile(self,src,out):
        try:
            if self.limit is not None:
                out.write(src.read(self.limit))
            else:
                super().copyfile(src,out)
        except (ConnectionResetError,BrokenPipeError):
            pass


def check(b,engine,url,shots):
    ctx=b.new_context(viewport=dict(width=1366,height=880),reduced_motion="reduce")
    errors=[]
    def only_local(route):
        # WebKit creates temporary media blobs scoped to this exact loopback origin.
        if route.request.url.startswith((url,"blob:"+url)):
            route.continue_()
        else:
            errors.append(route.request.url[:80])
            route.abort()
    ctx.route("**/*",only_local)
    ctx.on("response",lambda r:errors.append((r.status,r.url)) if r.status>=400 else None)
    pg=ctx.new_page()
    pg.set_default_timeout(8000)
    pg.on("pageerror",lambda e:errors.append(str(e)))
    def wait_for(test, arg=None):
        stop=monotonic()+8
        while not pg.evaluate(test,arg):
            if monotonic()>stop:
                raise TimeoutError(test)
            pg.wait_for_timeout(50)
    pg.goto(url)
    ready(pg)
    assert not ctx.cookies()
    assert pg.locator("article img").evaluate_all("a=>a.length===9 && a.every(i=>i.naturalWidth>0)")
    for w in (1366,390,320):
        pg.set_viewport_size(dict(width=w,height=865))
        pg.evaluate("window.scrollTo(0,0)")
        visible(pg,w)
        if w!=320:
            pg.screenshot(path=shots/f"{engine}-article-{w}.png")
        pg.click("a.watch")
        wait_for("""()=>{let v=document.querySelector("#film-Frankenstate video"), f=v.parentElement;
             let offset=parseFloat(getComputedStyle(document.documentElement).scrollPaddingTop)
                         +parseFloat(getComputedStyle(f).scrollMarginTop);
             return location.hash==="#film-Frankenstate" && Math.abs(v.getBoundingClientRect().top-offset)<2
                    && v.getBoundingClientRect().bottom<innerHeight}""")
        if w!=320:
            pg.locator("video").first.evaluate("""async v=>{
                const poster=new Image(); poster.src=v.poster; await poster.decode();
                if(poster.naturalWidth!==1920 || poster.naturalHeight!==1080) throw Error("Invalid poster");
                await new Promise(ok=>requestAnimationFrame(()=>requestAnimationFrame(ok)));
            }""")
            pg.screenshot(path=shots/f"{engine}-player-{w}.png")
        if w==1366:
            for i,(length,n) in enumerate([(118,26),(38,11)]):
                video=pg.locator("video").nth(i)
                video.scroll_into_view_if_needed()
                video.evaluate("""v=>{v.muted=true;v.textTracks[0].mode="hidden";v.load()}""")
                wait_for("""i=>{let v=document.querySelectorAll("video")[i];
                    return v.readyState>0 && v.textTracks[0]?.cues?.length>0}""",arg=i)
                values=video.evaluate("""v=>{let cues=[...v.textTracks[0].cues];return [v.duration,cues.length,
                    cues[0].startTime,cues.at(-1).endTime,cues.every((c,i)=>!i || cues[i-1].endTime===c.startTime)]}""")
                assert values==[length,n,0,length,True],values
                video.evaluate("""v=>{v.currentTime=v.duration-3;return v.play()}""")
                wait_for("i=>{let v=document.querySelectorAll('video')[i];return v.currentTime>v.duration-2.9}",arg=i)
                video.evaluate("v=>v.pause()")
            pg.locator("details.playback summary").first.click()
            assert "01:54" in pg.locator("details.playback").first.inner_text()
            pg.locator("details.playback summary").first.click()
        pg.goto(url)
    pg.click("header a.cta")
    assert pg.input_value("#cases")=="S-036"
    pg.click('#nativeProof > summary')
    ready(pg)
    visible(pg,320)
    assert pg.locator('#photos img').count()==3
    for a in pg.locator('#photos a').all():
        with pg.expect_popup() as popup:
            a.click()
        pic=popup.value
        pic.wait_for_load_state()
        assert pic.locator("img").evaluate("i=>i.naturalWidth>800")
        pic.close()
    pg.click("#diagnose")
    pg.wait_for_url("**/Try.html#S-036")
    wait_for("""()=>document.querySelector("#finding")?.textContent.includes("Refreshed before inference")""")
    assert "Refreshed before inference" in pg.inner_text("#finding")
    assert not errors,errors
    assert not ctx.cookies()
    ctx.close()
    print(engine,"anonymous playback, seeking, captions, article, native proof and diagnosis passed",flush=True)


def run(archive,shots):
    shots.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory() as d:
        with ZipFile(archive) as z:
            assert set(z.namelist())==FILES|{"index.html"}
            assert z.read("index.html")==z.read("Preview.html")
            z.extractall(d)
        server=ThreadingHTTPServer(("127.0.0.1",0),partial(Handler,directory=d))
        Thread(target=server.serve_forever,daemon=True).start()
        url=f"http://127.0.0.1:{server.server_port}/"
        try:
            for name in FILES:
                with urlopen(url+name,timeout=5) as r:
                    assert r.status==200 and r.read()==(Path(d)/name).read_bytes()
            with sync_playwright() as pw:
                for name in ("chromium","webkit"):
                    b=browser(pw,name)
                    try:
                        check(b,name,url,shots)
                    finally:
                        b.close()
        finally:
            server.shutdown()
            server.server_close()


if __name__=="__main__":
    run(Path(sys.argv[1]),Path(sys.argv[2]))

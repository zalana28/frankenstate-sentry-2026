"""Make the offline, captioned 118 s master from native stills and recorded local runs."""
import base64
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import textwrap

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT/'submission/src/tests'))
from local_qa import sync_playwright, browser, page, ready
SRC=ROOT/'submission/Frankenstate-720/Frankenstate.mp4'
STYLE=(ROOT/'submission/src/font/font.css').read_text()+(HERE/'cut.css').read_text()
LOGO='''<div class="brand"><svg viewBox="0 0 50 46" stroke-width="5">
<path d="M1 5H40M1 39H40" stroke="#9df1c8"/><path d="M11 22H50" stroke="#ffbd79"/>
</svg>FRANKENSTATE&nbsp; / &nbsp;SENTINEL</div>'''


def cartons():
    boxes=[]
    for x,y in ((400,16),(206,118),(401,220)):
        bars=''.join(f'<rect x="{n*4}" width="{w}" height="30" fill="#173b33"/>' for n,w in
                     enumerate([2,1,3,1,2,3,2,1,2,1,1,3,1,2,1,3,3,1,1,2]))
        boxes.append(f'''<g transform="translate({x},{y})">
          <g class="box"><path d="M0 0L193 100L0 200L-193 100Z" fill="#9df1c8"/>
          <path d="M-193 100L0 200V393L-193 293Z" fill="#5fb092"/>
          <path d="M193 100L0 200V393L193 293Z" fill="#28634f"/></g>
          <path d="M-114 59L-74 39L119 139V206L79 227V159Z" fill="#ffbd79"/>
          <g transform="matrix(1 .518 0 1 -155 186)">
          <rect x="-10" y="-9" width="101" height="48" rx="2" fill="#faf7eb"/>{bars}</g></g>''')
    return f'''<svg viewBox="0 0 700 650" aria-hidden="true">
      <g stroke="#3d6358" fill="none" stroke-dasharray="7 7" stroke-width="2">
      <path d="M70 392L314 517L60 646M360 570L664 413M638 163L306 335"/></g>{''.join(boxes)}</svg>'''


def hero(cover=False):
    start=LOGO if cover else '<div class="k">Warehouse order &nbsp; / &nbsp; S-036</div>'
    end='<p>What the Sentry trace revealed</p>' if cover else ''
    return f'''<section class="hero"><div class="col">{start}
    <h1>Three in stock.<br>Why did my<br>agent <em>say no?</em></h1>{end}</div>{cartons()}</section>'''


def capture(b, path, errors):
    tmp=path/'screenshots'
    subprocess.run([sys.executable,'-B',str(HERE.parent/'final/results.py'),str(path)],check=True)
    shutil.copyfile(HERE.parent/'adopt/Try.html',path/'Try.html')
    pg=b.new_page(viewport=dict(width=1200,height=1050),device_scale_factor=1.5,offline=True,reduced_motion="reduce")
    pg.on("pageerror",lambda e:errors.append(str(e)))
    pg.set_default_timeout(5000)
    def frame(tag, first, last, margin=18):
        ready(pg)
        clip=pg.evaluate('''([first,last,m])=>{
          const y=document.querySelector(first).getBoundingClientRect().top+scrollY;
          const end=document.querySelector(last).getBoundingClientRect().bottom+scrollY;
          return {x:25,y:Math.floor(y)-m,width:1150,height:Math.ceil(end-y)+2*m};
        }''',[first,last,margin])
        pg.mouse.move(0,0)
        pg.screenshot(full_page=True,clip=clip,path=tmp/(tag+'.png'),animations='disabled')
    pg.goto((path/'Recovery.html').as_uri())
    for cid in ('S-033','S-035'):
        pg.click(f'[data-id="{cid}"]')
        assert cid in pg.inner_text('#decision')
        frame('replay'+cid,'.choice','#decision',11)
    pg.click('[data-timing="S-048"]')
    frame('pair','#pickTiming','#pairedDecisions',9)
    pg.click('[data-example="S-093"]')
    assert "Both missed" in pg.inner_text("#holdOutcome") and "41/48" in pg.inner_text("#holdScores")
    pg.click("#holdMethod > summary")
    assert "981 of 981" in pg.inner_text("#holdCoverage")
    pg.click("#holdMethod > summary")
    frame('holdout','#holdDetail','#holdDetail',10)
    pg.goto((path/'Try.html').as_uri()+'#S-036')
    assert 'Refreshed before inference' in pg.inner_text('#finding')
    frame('inspect','#report','#rows > :nth-child(3)',10)
    pg.close()


def picture(path,name,css=''):
    enc=base64.b64encode((path/'screenshots'/(name+'.png')).read_bytes()).decode()
    return f'<img class="{css}" src="data:image/png;base64,{enc}">'


def table(head,rows):
    def cells(items,tag):
        return '<tr>'+''.join(f'<{tag} class="{style}">{t}</{tag}>' for style,t in items)+'</tr>'
    return '<table>'+cells([('',t) for t in head],'th')+''.join(cells(r,'td') for r in rows)+'</table>'


def rail(*items):
    return '<div class="rail">'+''.join(f'<div>{a}<strong>{b}</strong></div>' for a,b in items)+'</div>'


def render(b,path,errors):
    pg=page(b,1920,1080,errors)
    def show(file,content):
        pg.set_content('<meta charset="utf-8"><style>'+STYLE+'</style>'+content)
        ready(pg)
        overflow=pg.evaluate('''()=>[...document.querySelectorAll("main>*,footer,header,.hero h1")].filter(el=>{
          const r=el.getBoundingClientRect();
          return r.right>innerWidth+0.5 || r.left<0 || r.bottom>innerHeight+0.5 ||
           el.scrollWidth>el.clientWidth+1 || (el.parentElement.tagName==="MAIN" &&
            (r.top<el.parentElement.getBoundingClientRect().top-1 || r.bottom>el.parentElement.getBoundingClientRect().bottom+1));
        }).map(el=>el.outerHTML.slice(0,58))''')
        if overflow: raise ValueError((file,overflow))
        pg.screenshot(path=path/file)
    pg.set_viewport_size(dict(width=1500,height=630))
    show('Cover.png','<body class="cover"><main>'+hero(True)+'</main></body>')
    pg.set_viewport_size(dict(width=1920,height=1080))
    shots=[]
    def shot(t,topic,tag,cap,body):
        assert not shots or t>shots[-1][0]
        name=f'f{len(shots):02d}.png'
        show(name,f'<header>{LOGO}<div>{topic}</div></header><main>{body}</main><footer><span>{tag}</span><div>{cap}</div></footer>')
        shots.append((t,name,cap))
    def waterfall(name,title,points):
        pointers=''.join(f'<span class="pointer {style}" style="top:{100*y/(544 if name=="S-033" else 496):.3f}%">{word}</span>' for y,word,style in points)
        return f'<h2>{title}</h2><div class="lens" style="margin-top:24px"><div style="position:relative">{picture(path,name)}{pointers}</div></div>'
    def still(title,name):
        return f'<h2>{title}</h2><div class="imgwrap">{picture(path,name,"still")}</div>'
    shot(0,'Sentry Agent Tracing Challenge','S-036','Zero unsafe recommendations. I was still losing good orders.',hero())
    for t,focus,cap in [
        (5,[(218,'Chat','')],'Qwen saw zero stock and deferred. The call took 3.52 seconds.'),
        (9,[(218,'Chat',''),(362,'Refresh','yes')],'The refresh found three in 0.41 ms. Qwen had already answered.')]:
        shot(t,'Sentry trace  /  S-036  /  confirm-02','BEFORE',cap,waterfall('S-036-before','The stock refresh came <em>after</em> the model call.',focus))
    for t,focus,cap in [
        (13,[(218,'Refresh','yes')],'Stock was older than the approval. I checked the zero before asking Qwen.'),
        (17,[(218,'Refresh','yes'),(266,'Chat','yes')],'Now the prompt includes the restock. Qwen recommends fulfillment.')]:
        shot(t,'Sentry trace  /  S-036  /  confirm-03','AFTER',cap,waterfall('S-036-after','I moved the same check <b>above</b> chat.',focus))
    shot(21,'Sentry tool span  /  warehouse.preflight_stock','S-036','The tool returned three at revision 2. SQLite accepted the same revision.',
        f'<div class="proof"><div class="col"><div class="k">What Qwen saw</div><div class="huge"><em>0</em> → <b>3</b> units</div><p>Check the last two attributes on the stock span.</p>{rail(("observed_revision","2"),("tool_value","3"))}</div>{picture(path,"S-036-value")}</div>')
    shot(26,'Sentry trace  /  S-048  /  confirm-03','BOOKING','Three seats opened up. A fresh read put them in the prompt.',waterfall('S-048','The same bug cost me a booking.',[(218,'Refresh','yes'),(266,'Chat','yes')]))
    shot(31,'Case explorer  /  recorded decisions','S-048','Compare the two runs. Only two of the 24 prompts changed.',still('Same tools. Same model. Different input.','pair'))
    for t,focus,cap in [
        (36,[(362,'Write','')],'In a different order, someone took the last unit after verification.'),
        (40,[(410,'Read','yes'),(458,'Retry','yes')],'The write rejected stale proof. My guard allowed one fresh check.')]:
        shot(t,'Sentry trace  /  S-033  /  confirm-03','LAST UNIT',cap,waterfall('S-033','What if stock changes <em>after</em> the answer?',focus))
    shot(44,'Case explorer  /  recorded decisions','S-033','The last unit was still gone. The retry kept the order blocked.',still('The model said yes. The database said no.','replayS-033'))
    shot(48,'Case explorer  /  recorded decisions','S-035','Here permission returned before the retry. The new proof passed.',still('A retry can also rescue a good order.','replayS-035'))
    shot(52,'Sentry dashboard  /  6 of 17 widgets  /  confirm-03','24 CASES','The verifier blocked eight unsafe proposals. The transaction stopped four more.',still('Twelve unsafe proposals. <b>Zero</b> got through.','Decision-reliability'))
    scores=table(['Same 24 cases','Later read','Earlier read'],[
        [('', 'Correct decisions'),('','22 / 24'),('good','24 / 24')],
        [('', 'Eligible cases kept'),('','6 / 8'),('good','8 / 8')],
        [('', 'Unsafe final actions'),('','0'),('good','0')]])
    body='<h2>Two more good decisions at the same budget.</h2>'+scores+rail(('Model calls per run','24'),('Tokens per run','2,664'),('Field refreshes per run','14'))
    shot(58,'Paired runs  /  confirm-02 and confirm-03','REGRESSION','I reran the same 12 synthetic schedules in two domains.',body)
    shot(62,'Paired runs  /  confirm-02 and confirm-03','REGRESSION','These are known cases. I designed the fix after seeing the misses.',body)
    shot(66,'Earlier experiment  /  Local Qwen on CPU  /  Waits shortened','D-01','The opposite mistake started this project. Qwen recommended both orders.','')
    for t,pick,cap in [(74,1,'In B, the agent read five units at revision 1004.'),(77,2,'It read approval at 1005. No row ever had both facts.')]:
        diag=table(['Order D-01-B','Stock','Approved'],[
            [('', 'Revision 1004'),('sel','5'),('','No')],
            [('', 'Revision 1005'),('','0'),('sel' if pick==2 else '','Yes')]])
        shot(t,'Earlier experiment  /  two successful tool reads','D-01-B',cap,'<h2>The agent read <b>diagonally.</b></h2>'+diag+rail(('What Qwen saw','5 and yes'),('At decision time','0 and yes')))
    shot(81,'Earlier experiment  /  48 synthetic orders','PROMPT LIMIT','Eighteen identical prompt pairs required opposite answers.',
        '<div class="col" style="width:100%"><h2>How far could a prompt alone get?</h2><div class="huge"><b>18</b> + 6 × 2 = <b>30 / 48</b></div><p>One point per conflicting pair. Two per remaining pair.</p></div>'+rail(('Qwen baseline','28 / 48'),('Deterministic prompt ceiling','30 / 48'),('Qwen with aligned reads','45 / 48')))
    for t,cap in [(87,'Seven traces lacked their first two reads. I reproduced an empty trace header.'),(91,'I initialized sampling context before the first read. All 14 new IDs arrived.')]:
        shot(t,'Sentry Python SDK  /  forced early flush','DELIVERY',cap,'<h2>Fourteen reads were missing in Sentry.</h2><div class="code">with sentry_sdk.start_span(<em>...</em>):<br>&nbsp;&nbsp;&nbsp;&nbsp;<b>sentry_sdk.get_baggage()</b><br>&nbsp;&nbsp;&nbsp;&nbsp;# Read stock and approval here.</div>'+rail(('Initial export','204 / 218'),('Fresh run','218 / 218'),('Original IDs still missing','14')))
    shot(96,'Sentry Explore  /  confirm-03  /  offline ID comparison','VERIFIED','I joined each exported span and decision log back to its local record.',
        '<div class="col" style="width:100%"><h2>Can I account for every span?</h2><div class="huge"><b>218 / 218</b> matched</div></div>'+rail(('Tool spans','92 / 92'),('Parent links','194 / 194'),('Decision logs','24 / 24')))
    paired=table(['New cases','Correct','Eligible kept','Unsafe'],[
        [('', 'Qwen · later read'),('', '35 / 48'),('','11 / 24'),('','0')],
        [('', 'Qwen · earlier read'),('good','41 / 48'),('good','17 / 24'),('','0')],
        [('', 'Rule · earlier read'),('','41 / 48'),('','17 / 24'),('','0')]])
    for t,cap in [(101,'I froze the policy, drew 48 new histories and ran both versions.'),
                  (105,'The rule matched all 48 earlier-read decisions without calling Qwen.')]:
        shot(t,'Prospective holdout  /  96 local Qwen calls','HOLDOUT',cap,
             '<h2>Six more correct. <em>Seven still missed.</em></h2>'+paired+
             rail(('Sentry spans','981 / 981'),('Extra Qwen tokens','9'),('Extra field refreshes','7')))
    shot(110,'Case explorer  /  blind-01  /  S-093','LIMIT','Stock returned after the last check. The guard deferred again.',
         still('S-093 changed again after the retry read.','holdout'))
    shot(114,'Local inspector  /  Try.html  /  S-036','TRY IT','Load the sample or drop in a compatible Sentry export. It stays in your tab.',still('Which good orders did your agent miss?','inspect'))
    pg.close()
    shutil.copyfile(path/'f00.png',path/'Poster.png')
    return shots


def encode(shots,path):
    def ts(t):
        return f'00:{t//60:02}:{t%60:02}.000'
    cues=['WEBVTT']
    notes=['# Three in stock. Why did my agent say no?',
           'This silent walkthrough combines native Sentry captures, a recorded local Qwen run with shorter waits and offline case replays. All orders and bookings are synthetic.']
    concat=[]
    for i,(t,name,cap) in enumerate(shots):
        end=shots[i+1][0] if i+1<len(shots) else 118
        concat.extend((f"file '{name}'","option framerate 30",f"duration {end-t}"))
        cues.append(f'{i+1}\n{ts(t)} --> {ts(end)}\n'+textwrap.fill(cap,43,break_long_words=False))
        notes.append(f'**{ts(t)[3:8]}** {cap}')
    concat.extend((f"file '{shots[-1][1]}'","option framerate 30"))
    (path/'frames.txt').write_text('\n'.join(concat)+'\n')
    (path/'Walkthrough.md').write_text('\n\n'.join(notes)+'\n')
    (path/'Frankenstate.vtt').write_text('\n\n'.join(cues)+'\n')
    chapters=[(0,'The missed order'),(13,'Move the stock check'),(26,'The booking'),(36,'The last unit'),(52,'Sentry dashboard'),(66,'Two true reads'),(87,'Fourteen missing spans'),(101,'48 unseen schedules'),(110,'The missed restock'),(118,'')]
    (path/'chapters.txt').write_text(';FFMETADATA1\n'+''.join(f'[CHAPTER]\nTIMEBASE=1/1000\nSTART={t*1000}\nEND={e*1000}\ntitle={title}\n' for (t,title),(e,_) in zip(chapters,chapters[1:])))
    # Keep the original recorded inference, removing its older chapter navigation.
    layers=("[0:v]fps=30,format=yuv420p[base];"
            "[1:v]trim=start=4:end=12,setpts=PTS-STARTPTS+66/TB,crop=1920:798:0:118[run];"
            "[base][run]overlay=0:118:enable='gte(t,66)*lt(t,74)':eof_action=pass[film];"
            "color=c=0x9df1c8:s=1920x8:r=30:d=118[prog];"
            "[film][prog]overlay=x='-1920+1920*t/118':y=1072:shortest=1,format=yuv420p[out]")
    subprocess.run(['ffmpeg','-y','-v','error','-xerror','-f','concat','-safe','0','-i','frames.txt',
                    '-t','12','-i',str(SRC),'-f','ffmetadata','-i','chapters.txt','-filter_complex',layers,
                    '-map','[out]','-map_metadata','2','-map_chapters','2','-an','-t','118',
                    '-c:v','libx264','-crf','16','-preset','veryfast','-threads','3','-g','60',
                    '-pix_fmt','yuv420p','-movflags','+faststart','Frankenstate.mp4'],cwd=path,check=True)
    for name in ('Poster.png','Cover.png','Frankenstate.mp4','Frankenstate.vtt','Walkthrough.md'):
        shutil.copyfile(path/name,HERE/name)


def build(path):
    path.mkdir(parents=True,exist_ok=True)
    errors=[]
    with sync_playwright() as pw:
        b=browser(pw,'chromium')
        capture(b,path,errors)
        shots=render(b,path,errors)
        b.close()
    assert not errors,errors
    print('Captured',len(shots),'cuts. Encoding the 118-second film.',flush=True)
    encode(shots,path)


if __name__=='__main__':
    if len(sys.argv)>1:
        build(Path(sys.argv[1]).resolve())
    else:
        with tempfile.TemporaryDirectory() as d:
            build(Path(d))

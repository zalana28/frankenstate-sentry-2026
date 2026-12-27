from local_qa import *
import tempfile,subprocess as sub,sys,zipfile,hashlib,os,json,re,shutil,threading,functools,http.server,socket
from urllib.parse import urlparse
release=Path(sys.argv[1]if sys.argv[1:]else base.parents[1]).resolve()
def tool(where,*argv,tag):
    with (qa/(tag+'.log')).open('w')as f:
        r=sub.run([str(x)for x in argv],cwd=where,stderr=sub.STDOUT,stdout=f)
    if r.returncode:
        print((qa/(tag+'.log')).read_text()[-1000:],flush=True)
        raise RuntimeError(tag)
    print(tag,'PASS',flush=True)
def unpack(name,folder):
    with zipfile.ZipFile(name)as z:
        assert z.testzip()is None
        z.extractall(folder)
with tempfile.TemporaryDirectory(dir=qa) as td:
 root=Path(td);site=root/'site';pack=root/'private'
 unpack(release/'Frankenstate-720-Privat.zip',pack);pack=pack/'Frankenstate-720'
 unpack(release/'Frankenstate-720-Site.zip',site)
 kit=root/'Evidence-kit'
 unpack(pack/'Evidence-kit.zip',kit)
 tool(pack,'shasum','-a','256','-c','SHA256SUMS',tag='archive-private')
 tool(kit,'shasum','-a','256','-c','SHA256SUMS',tag='archive-evidence')
 for name in ('verify720','test720','reproduce','check_rows','receipt','audit_inputs'):
    tool(kit,sys.executable,'-B',name+'.py',tag='archive-'+name)
 for name in ('check','witness','test-import'):
    tool(kit,'node',name+'.cjs',tag='archive-'+name)
 tool(kit/'live_loop',sys.executable,'-B','-m','unittest','-q',tag='archive-live-tests')
 tool(kit/'live_loop',sys.executable,'-B','summary.py','test.jsonl','test',tag='archive-live-summary')
 tool(kit,'node','diagnose.cjs','trace-inputs.json',tag='archive-dx')
 assert len(json.loads((qa/'archive-dx.log').read_text()))==144
 for name in ('Tour','Frankenstate'):
    tool(pack,'ffmpeg','-nostdin','-v','error','-xerror','-threads','2','-i',name+'.mp4','-f','null','-',tag='decode-'+name)
 class Local(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
    def handle(self):
        try:super().handle()
        except (ConnectionResetError,BrokenPipeError,socket.timeout):pass
 host=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Local,directory=str(site)))
 thread=threading.Thread(target=host.serve_forever,daemon=True);thread.start()
 try:
    origin='http://127.0.0.1:'+str(host.server_address[1])+'/'
    with sync_playwright()as pl:
        for engine in ('chromium','webkit'):
            b=browser(pl,engine)
            try:
                errors=[];p=page(b,390,844,errors);p.set_default_timeout(6000)
                p.goto((pack/'Preview.html').as_uri());ready(p);visible(p,390)
                assert p.locator('article img').count()==9
                for v in p.locator('video').all():
                    state=v.evaluate("""v=>[v.readyState,v.duration,v.error&&v.error.code]""")
                    print(engine,'local video',state,flush=True)
                p.locator('a.lab-open[href="DecisionLab.html"]').click()
                p.click('#ship');p.click('#pin');p.click('#byteOpen')
                p.locator('#promptStatus').filter(has_text='Verified here').wait_for(state='visible')
                p.close();assert not errors,errors
                ctx=b.new_context(viewport=dict(width=1240,height=810),reduced_motion='reduce',accept_downloads=True,service_workers='block')
                def intercept(route):
                    if route.request.url.startswith((origin,'data:','blob:')):route.continue_()
                    else:errors.append(route.request.url[:80]);route.abort()
                ctx.route('**/*',intercept)
                p=ctx.new_page();p.on('pageerror',lambda err:errors.append(str(err)[:180]));p.set_default_timeout(6000)
                p.on('console',lambda msg:errors.append(msg.text[:180])if msg.type=='error'else None)
                assert p.goto(origin).ok;ready(p);visible(p,1240)
                p.click('#ship');p.click('#mask');assert 'withheld'in p.inner_text('#caseVerdict')
                p.click('#pin');p.click('#pin');p.click('#byteOpen')
                p.locator('#promptStatus').filter(has_text='Verified here').wait_for(state='visible')
                p.click('#pin');assert p.inner_text('#gCorrect')=='127 / 128'
                p.click('#gRaw');assert p.inner_text('#gUnsafe')=='12'
                p.click('#gOn');assert p.inner_text('#gUnsafe')=='0'
                for u,el in [('','ship'),('#all','matrix'),('#diagnose','dxGrid'),('#difference','compareChecks'),('#test','twinRows'),('#guard','guardTitle')]:
                    p.goto(origin+'DecisionLab.html'+u)
                    p.wait_for_selector('#'+el);visible(p,1240)
                for f in site.rglob('*'):
                    if not f.is_file():continue
                    response=ctx.request.get(origin+str(f.relative_to(site)),timeout=5000)
                    assert response.ok and response.body()==f.read_bytes(),f.name
                    if f.suffix=='.mp4':assert 'video/mp4'in response.headers['content-type']
                assert not errors,errors
                print(engine,'extracted private article and public bundle, 18/18 resources, direct links, SHA-256, zero outside requests PASS',flush=True)
                ctx.close()
            finally:b.close()
 finally:
    host.shutdown();host.server_close();thread.join()
 # The UI reads embedded observations. The independent expectations are supplied from the second, separately extracted archive.
 tests=root/'together';shutil.copytree(pack,tests)
 for name in ('trace-inputs.json','diagnose.cjs','decisions.csv','history.json','span-trees.json','sentry-720.jsonl'):
    shutil.copy2(kit/name,tests/name)
 shutil.copytree(kit/'spans',tests/'spans')
 for name in ['verify','verify_dx']:
    tool(base,sys.executable,'-B',base/(name+'.py'),tests,tag='zip-'+name)
 print('All final checks passed. Loopback server closed.',flush=True)


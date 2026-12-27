from local_qa import *
import json,sys,hashlib
folder=Path(sys.argv[1] if sys.argv[1:] else out).resolve()
home=(folder/'DecisionLab.html').as_uri()
preview=(folder/'Preview.html').as_uri()
def drive(p,w,engine):
    c=p.click;txt=p.inner_text
    p.goto(preview);ready(p);visible(p,w)
    assert p.locator('article img').count()==9 and p.locator('article video').count()==2
    if engine=='chromium':
        p.screenshot(path=qa/f'article-{w}.png')
    for i in range(2):
        p.locator('details.playback summary').nth(i).click()
        visible(p,w)
        assert len(p.locator('details.playback').nth(i).inner_text())>220
    c('.lab-open[href="DecisionLab.html"]');ready(p);visible(p,w)
    p.focus('#ship');p.keyboard.press('Enter');visible(p,w)
    assert 'No row has both' in txt('#commits') and 'Together at r1004'in txt('#commits')
    c('#peek');p.wait_for_selector('dialog[open]');assert 'tool' in txt('#picTitle').lower()
    p.keyboard.press('Escape');p.wait_for_selector('dialog[open]',state='hidden')
    c('#mask');assert txt('#caseVerdict')=='Diagnosis withheld'
    assert 'Stock observation hidden'in txt('#commits')
    assert '871e89' not in p.text_content('#caseEvidence')
    c('#pin');assert txt('#caseVerdict')=='Only stock changes the rule.'
    c('#pin');assert 'r1005' in txt('#caseVerdict') and '392' in txt('#caseWhy')
    assert p.is_visible('#byteView') and '346' in txt('#byteCount')
    c('#byteOpen');visible(p,w)
    assert [txt('#prompt'+k+' mark')for k in ('0','2')]==['5','0']
    for k in ('0','2'):
        a=p.text_content('#prompt'+k)
        assert len(a.encode())==392 and hashlib.sha256(a.encode()).hexdigest() in {x['prompt_sha256']for x in json.loads((evidence/'history.json').read_text())['runs'].values()if x['policy']=='v'+k and x['case_id']=='D-01-B'}
    if p.evaluate("Boolean(globalThis.crypto&&globalThis.crypto.subtle)"):
        p.locator('#promptStatus').filter(has_text='Verified here').wait_for(state='visible')
    if engine=='chromium'and w in [390,1366]:
        p.locator('#byteView').screenshot(path=qa/f'bytes-{w}.png')
    c('#byteOpen')
    c('#caseSource summary');visible(p,w)
    assert '9b23e93527c92845'in txt('#caseEvidence')
    c('#peekRoots');p.wait_for_selector('dialog[open]');assert 'root' in txt('#picTitle').lower()
    c('#close');c('#caseSource summary');c('#pin')
    def guard(score,unsafe,kept,miss):
        assert [txt('#g'+k)for k in ('Correct','Unsafe','Kept','Miss')]==[score+' / 128',str(unsafe),str(kept)+' / 64',str(miss)],txt('#guard')
        assert p.locator('#gPlot i').count()==128
        assert p.locator('#gPlot i.bad').count()==unsafe and p.locator('#gPlot i.wait').count()==miss
        visible(p,w)
    guard('127',0,63,1)
    assert 'ST-036-B'in txt('#gReceipt') and 'Blocked'in txt('#gReceipt')
    c('#gRaw');guard('115',12,63,1)
    c('#gOn');guard('127',0,63,1)
    c('#gPass');assert 'ST-036-A' in txt('#gReceipt')
    c('#gLoss');assert 'ST-010-B' in txt('#gReceipt') and '2147483647' in txt('#gReceipt')
    c('#gSmol');guard('64',0,0,64);assert not p.is_visible('#gVeto')
    c('#gLoss');assert 'ST-010-B' in txt('#gReceipt')
    c('#gOn')
    if w==1366:
        got=p.evaluate("""()=>{const e=document.getElementById('gChoice'), all={};
        for(const k of ['gOn','gSmol']){document.getElementById(k).click();all[k]=[];
        for(const o of e.options){e.value=o.value;e.dispatchEvent(new Event('change'));all[k].push(document.getElementById('gReceipt').textContent)}}
        return all}""")
        data=p.evaluate("JSON.parse(document.getElementById('receiptData').textContent).sets")
        for m,k in [('Qwen','gOn'),('SmolLM2','gSmol')]:
            byid={x['case_id']:x for x in data[m]}
            assert len(got[k])==128
            for line in got[k]:
                rx=byid[line[:8]]
                assert all(v in line for v in ['r'+rx['rev'],rx['stock']+' units','Model'+rx['proposal'],'Inert receipt'+rx['receipt']]),(rx,line)
    c('#gOn');c('#gStudy');p.wait_for_selector('#compareChecks')
    visible(p,w)
    assert '16 in common'in txt('#compareChecks')
    for i,state in [('D-11-A','input'),('D-12-B','unchanged'),('D-10-B','decision')]:
        c('[data-see="'+i+'"]')
        assert p.input_value('#dxCase')==i
        assert p.locator('#dxReport').get_attribute('data-kind')==state,txt('#dxReport')
    c('#challengeInput summary')
    for i,word in [(0,'Never together'),(1,'Together at r2'),(2,'Unknown')]:
        c(f'[data-test="{i}"]');assert word in txt('#twinVerdict')
        visible(p,w)
    c('#checkExport summary');visible(p,w)
    p.set_input_files('#inspectFile',{'name':'malformed.jsonl','mimeType':'application/x-ndjson','buffer':b'not a row'})
    p.locator("#importResult").filter(has_text="invalid JSON").wait_for(state="visible")
    assert p.input_value('#inspectFile')==''
    c('#forgetFile');assert 'No file selected' in txt('#importResult')
    c('nav a[href="#proof"]');c('#auditFlag summary')
    assert '18 of 48' in txt('#scheduleCount') and '0 of 48' in txt('#scheduleCount')
    visible(p,w);c('#reset');p.wait_for_selector('#ship')
    p.goto(home+'#guard');p.wait_for_selector('#guard');guard('127',0,63,1)
    c('#backTour');assert p.url.endswith('#one') and not p.is_visible('#guard')
    assert not p.is_visible('#tour')
    c('nav a[href="#guard"]');p.wait_for_selector('#guard');c('nav a[href="#one"]')
    p.wait_for_selector('#guard',state='hidden')
    p.goto(home+'#test');p.wait_for_selector('#twinRows')
    assert 'Never together' in txt('#twinVerdict')
    p.goto(home+'#difference');p.wait_for_selector('#compareChecks')
    c('#reset');p.wait_for_selector('#ship')
    return True
with sync_playwright() as pl:
 for engine in ('chromium','webkit'):
    b=browser(pl,engine)
    try:
        for w,h in [(1366,810),(390,844),(320,680),(768,980)]:
            err=[];p=page(b,w,h,err);p.set_default_timeout(5000)
            try:
                drive(p,w,engine)
                assert not err,err
                print(engine,w,'PASS · story, withholding, screenshots, all guard modes, exceptions, controls, import, route reset',flush=True)
            except Exception:
                print(engine,w,'FAIL',p.url,err,flush=True)
                p.screenshot(path=qa/'tour-bug.png')
                raise
            finally:p.close()
    finally:b.close()

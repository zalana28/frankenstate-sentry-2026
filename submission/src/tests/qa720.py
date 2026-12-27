from local_qa import *
import json,sys,hashlib
target=Path(sys.argv[1]).resolve()if sys.argv[1:]else out
raw=list(map(json.loads,(evidence/'sentry-720.jsonl').read_text().splitlines()))
groups={}
for r in raw:groups.setdefault((r['frankenstate.case_id'],r['frankenstate.policy']),[]).append(r)
with sync_playwright()as pl:
 for engine in ('chromium','webkit'):
    b=browser(pl,engine)
    try:
        for w,h in [(1366,810),(390,844),(320,700),(768,990)]:
            err=[];p=page(b,w,h,err);p.set_default_timeout(7000)
            try:
                p.goto((target/'Preview.html').as_uri());ready(p)
                assert '99.92%'in p.inner_text('article') and '142 decisions' not in p.inner_text('article')
                p.click('a.lab-open[href$="#diagnose"]')
                p.wait_for_selector('#treeSummary');ready(p)
                visible(p,w)
                if engine=='chromium'and w in(390,1366):
                    p.locator('#exportGraph').screenshot(path=qa/f'tree-{w}.png',animations='disabled')
                assert '8c7e5a6337917f69' in p.inner_text('#treeStatus')
                p.click('#dxOmit')
                assert '871e89fed209a569'not in p.inner_text('#selectedSpans') and '3 child' in p.inner_text('#treeStatus')
                p.click('#dxOmit')
                assert '871e89fed209a569' in p.inner_text('#selectedSpans')
                if w==1366:
                    observed=p.evaluate("""()=>{const a=document.querySelector('#dxCase'),vals=[];
                    for(const b of document.querySelectorAll('[data-policy]')){
                     b.click();
                     for(const o of a.options){
                       a.value=o.value;a.dispatchEvent(new Event('change'));
                       let read=k=>document.getElementById(k).textContent;
                       vals.push([a.value,b.dataset.policy,read('treeHint'),read('treeStatus'),read('selectedSpans'),read('dxSource')])
                     }
                    }return vals}""")
                    assert len(observed)==144
                    for c,policy,hint,status,display,source in observed:
                        own=groups[c,policy]
                        assert len(own)==5 and 'Sentry export'in source
                        assert all(x['id']in display and x['trace']in hint for x in own)
                        assert all(x['parent_span']in status for x in own if x['parent_span'])
                    p.click('#checkExport summary')
                    p.set_input_files('#inspectFile',evidence/'sentry-720.jsonl')
                    p.locator('#importResult').filter(has_text='Complete match').wait_for(state='visible')
                    result=p.inner_text('#importResult')
                    assert '720 spans' in result and '144 of 144'in result and '41 incorrect' in result and '0 unassessed' in result,result
                    p.click('#forgetFile')
                p.click('nav a[href="#proof"]')
                assert p.inner_text('#traceCount')=='720 spans · 144 traces · 576 direct children'
                visible(p,w);p.click('#treeShortcut')
                p.wait_for_selector('#exportGraph')
                assert p.input_value('#dxCase')=='D-01-B'
                assert not err,err
                print(engine,w,'PASS. D-01-B trace tree, mask, restore, totals, navigation'+(' and all 144 trees and real import' if w==1366 else ''),flush=True)
            except Exception:
                print(engine,w,err,flush=True);p.screenshot(path=qa/'problem.png');raise
            finally:p.close()
    finally:b.close()

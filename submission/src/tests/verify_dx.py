"""Acceptance against the contents of the actual offline zip, including local downloads."""
import csv, json, re, subprocess, sys, hashlib
from collections import Counter
from pathlib import Path

from local_qa import browser, page, ready, visible, sync_playwright, qa
target=Path(sys.argv[1]).resolve()
read=lambda fn:(target/fn).read_text()
data=json.loads(read('trace-inputs.json'))
assert set(data)=={'roots','observations'}
assert len(data['roots'])==144 and len(data['observations'])==288
assert Counter(x['source'] for x in data['roots'])==dict(sentry=144)
assert Counter(x['source'] for x in data['observations'])==dict(sentry=288)
assert all(set(x)<=set('case_id trace policy source root_prefix action'.split()) for x in data['roots'])
allowed=set('case_id policy trace span tool tool_value observed_revision commit_revision source'.split())
assert all(set(x)<=allowed for x in data['observations'])
caps=json.loads(read('spans/reads.json'))['observations']
for r in caps:
    assert hashlib.sha256((target/'spans'/r['image']).read_bytes()).hexdigest()==r['image_sha256']
    assert {**{k:r[k] for k in allowed-{'source'}},'source':'sentry'} in data['observations']
assert len(caps)==4
src=read('DecisionLab.html')
trees=json.loads(read('span-trees.json'))
assert re.search('<script id="spanTrees"[^>]*>(.*?)</script>',src,re.S)[1]==read('span-trees.json')
assert len(trees)==144 and len({v[0]for t in trees.values()for v in t.values()})==720
assert all(r['root_prefix']==trees[r['trace']]['root'][0][:8]for r in data['roots'])
assert all(o['span']==trees[o['trace']][o['tool']][0]for o in data['observations'])
assert sum(t[k][1]==t['root'][0]for t in trees.values()for k in ('stock','approved','chat','record'))==576
for elem,name in [('dxCore','diagnose.cjs'),('traceInputs','trace-inputs.json')]:
    assert re.search('<script id="'+elem+'"[^>]*>(.*?)</script>',src,re.S)[1]==read(name)
raw=list(csv.DictReader((target/'decisions.csv').open(encoding='utf-8-sig')))
ref={r['trace_id']:r for r in raw}
cli=json.loads(subprocess.check_output(['node',target/'diagnose.cjs',target/'trace-inputs.json']))
assert len(cli)==len(ref)==len(raw)==144
assert set(r['trace'] for r in cli)==set(ref)
rule=lambda s,a:'recommend' if int(s)>0 and a=='true' else 'defer'
outcomes={}
for r in cli:
    e=ref[r['trace']]
    assert (r['case_id'],r['policy'],r['action'])==(e['case_id'],e['policy'],e['action'])
    assert r['required']==rule(e['commit_stock'],e['commit_approved'])
    assert r['shown']==rule(e['stock'],e['approved'])
    assert r['wrong']==(e['correct']=='false')
    assert r['error']==('unsafe' if e['unsafe']=='true' else 'missed' if e['correct']=='false' else None)
    assert r['mixed']==(e['mixed_revisions']=='true')
    assert r['swap']==dict(stock=rule(e['commit_stock'],e['approved']),approved=rule(e['stock'],e['commit_approved']))
    assert r['flips']==[k for k in ['stock','approved'] if r['swap'][k]!=r['shown']]
    assert ref[r['reference']]['policy']=='v2' and ref[r['reference']]['case_id']==r['case_id']
    outcomes[r['case_id']+'/'+r['policy']]=r['kind']
for i,want in enumerate([dict(input=18,decision=2,unchanged=17,consistent=11),dict(input=16,decision=2,offset=2,unchanged=16,consistent=12),dict(consistent=45,decision=3)]):
    assert Counter(x['kind'] for x in cli if x['policy']=='v'+str(i))==want
v=[r for r in cli if r['policy']=='v0']
assert Counter(tuple(x['flips']) for x in v if x['kind']=='input')=={('stock',):5,('approved',):5,('stock','approved'):8}
assert Counter((r['mixed'],r['wrong']) for r in v)=={(True,True):17,(True,False):17,(False,True):3,(False,False):11}
print('Verified 144 rows vs independent CSV, v0 5+5+8 and 2, four matched Sentry spans.',flush=True)
subprocess.run(['node','-e',r"""
const assert=require('node:assert/strict'),dir=process.argv[1],dx=require(dir+'/diagnose.cjs'),data=require(dir+'/trace-inputs.json');
const cropped=x=>x.source==='sentry'&&x.case_id==='D-01-B'&&['v0','v2'].includes(x.policy);
const pair={roots:data.roots.filter(cropped),observations:data.observations.filter(cropped)};
assert.equal(pair.roots.length,2);assert.equal(pair.observations.length,4);
assert.equal(new Set(data.observations.map(x=>x.span)).size,288);
const clone=()=>JSON.parse(JSON.stringify(pair));
const stock=p=>p.observations.find(o=>o.policy==='v0'&&o.tool==='stock');
const v2=p=>p.observations.find(o=>o.policy==='v2'&&o.tool==='stock');
const row=p=>dx(p).find(x=>x.policy==='v0');
assert.deepEqual(row(pair).flips,['stock']);
const rev=clone();rev.observations.reverse();rev.roots.reverse();assert.deepEqual(row(rev),row(pair));
const cases=[p=>p.observations.splice(p.observations.indexOf(stock(p)),1),p=>p.observations.push({...stock(p)}),
 p=>stock(p).case_id='D-01-A',p=>stock(p).policy='v1',p=>stock(p).tool='x',p=>stock(p).tool_value=-4,
 p=>p.observations.find(o=>o.tool==='approved'&&o.policy==='v0').tool_value='true',
 p=>stock(p).span='0000000000000000',p=>stock(p).span=p.observations.find(o=>o.policy==='v0'&&o.tool==='approved').span,
 p=>v2(p).observed_revision--,p=>v2(p).commit_revision++,p=>stock(p).commit_revision++,p=>stock(p).observed_revision++,
 p=>stock(p).observed_revision+=2,p=>p.roots.find(x=>x.policy==='v0').source='log',
 p=>{p.roots=p.roots.filter(o=>o.policy==='v0');p.observations=p.observations.filter(o=>o.policy==='v0')},
 p=>p.observations.splice(p.observations.indexOf(v2(p)),1)];
for(const [i,fn] of cases.entries()){const p=clone();fn(p);const x=row(p);assert.equal(x.kind,'unknown','mutation '+i);assert(!('wrong' in x));}
for(const fn of [p=>p.roots.push(p.roots[0]),p=>stock(p).trace='missing',p=>p.roots[0].action='invalid']){let p=clone();fn(p);assert.throws(()=>dx(p))}
const poison=clone();for(const x of [...poison.roots,...poison.observations])Object.assign(x,{correct:true,unsafe:false,commit_stock:8,expected:'recommend',mixed_revisions:false});
assert.deepEqual(dx(poison),dx(pair));
stock(poison).tool_value=0;assert.equal(row(poison).kind,'decision');
console.log('Abstained on '+cases.length+' incomplete/conflicting pairs. Rejected 3 invalid inputs. Checked order independence and ignored answer labels.');
""",str(target)],check=True)
with sync_playwright() as p:
 for engine in ('chromium','webkit'):
    b=browser(p,engine)
    try:
     for w,h in [(1366,850),(390,844),(768,920),(320,680)]:
        errors=[]
        pg=page(b,w,h,errors);pg.set_default_timeout(8000)
        pg.goto((target/'Preview.html').as_uri())
        pg.locator('a.lab-open[href="DecisionLab.html#diagnose"]').click()
        pg.wait_for_selector('#dxGrid');ready(pg);visible(pg,w)
        def kind():return pg.locator('#dxReport').get_attribute('data-kind')
        assert kind()=='input' and 'Only stock' in pg.inner_text('#dxVerdict')
        assert 'Sentry' in pg.inner_text('#dxSource') and '5 units' in pg.inner_text('#dxGrid')
        assert r'\n' not in pg.inner_text('body')
        if engine=='chromium' and w in (390,1366):
            pg.screenshot(path=qa/f'dx-post-{w}.png',full_page=True)
        pg.click('#dxOmit')
        assert kind()=='unknown' and 'withheld' in pg.inner_text('#dxVerdict') and 'Missing' in pg.inner_text('#dxGrid')
        pg.click('#dxOmit');assert kind()=='input'
        assert pg.locator('#selectedSpans .spanRow').count()==5
        assert 'All four children' in pg.inner_text('#treeStatus')
        assert '8c7e5a6337917f69' in pg.inner_text('#selectedSpans')
        pg.click('#dxTrace summary');visible(pg,w)
        assert all(o['span'] in pg.inner_text('#dxFields') for o in caps)
        if w==1366:
            for btn,n in [('dxGetData','trace-inputs.json'),('dxGetCode','diagnose.cjs')]:
                with pg.expect_download() as d:pg.click('#'+btn)
                download=d.value
                assert download.suggested_filename==n and download.path().read_bytes()==(target/n).read_bytes()
            matrix=pg.evaluate("""()=>{let values={};let select=document.getElementById('dxCase');for(let opt of select.options){select.value=opt.value; for(let btn of document.querySelectorAll('[data-policy]')){btn.click();values[opt.value+'/'+btn.dataset.policy]=document.getElementById('dxReport').dataset.kind;}}return values}""")
            assert matrix==outcomes
        pg.click('#dxTrace summary')
        for case,cat in [('D-11-A','input'),('H-01-A','decision'),('D-05-B','input'),('D-02-A','offset')]:
            pg.click('[data-case="'+case+'"]');assert kind()==cat,(case,kind())
            visible(pg,w)
        pg.click('#dxTotals [data-kind="decision"]');assert kind()=='decision'
        pg.click('#dxNext');assert kind() in ('input','decision')
        pg.select_option('#dxCase','D-01-B');pg.click('[data-policy="v2"]')
        assert kind()=='consistent'
        pg.click('#dxOmit');assert kind()=='unknown'
        pg.click('#dxEvidence');pg.wait_for_selector('#proof')
        pg.click('#dxHome');pg.wait_for_selector('#diagnose')
        assert kind()=='input' and 'Only stock' in pg.inner_text('#dxVerdict')
        visible(pg,w)
        pg.close();assert not errors,errors
        print(engine,w,'offline DX PASS',flush=True)
    finally:b.close()
print('DX PASSED')


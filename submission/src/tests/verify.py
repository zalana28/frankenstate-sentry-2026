from pathlib import Path
import sys, csv, re, math, json, hashlib, base64, collections, os

from local_qa import *
target=Path(sys.argv[1]).resolve()
src=(target/'DecisionLab.html').read_text()
payload=json.loads(re.search(r'<script id="records" type="application/json">(.+?)</script>',src)[1])
data=list(csv.DictReader((target/'decisions.csv').open()))
assert len(data)==144
raw={(x['policy'],x['case_id']):x for x in data}
assert len(raw)==len(data)
groups=collections.defaultdict(list)
rows=sorted([x for x in data if x['policy']=='v1'],key=lambda r:r['case_id'])
truth=0;observed=0;fixed=0
for i,x in enumerate(rows):
    groups[x['evidence_digest']].append(i)
    truth|=int(int(x['commit_stock'])>0 and x['commit_approved']=='true')<<i
    observed|=int(x['action']=='recommend')<<i
    fixed|=int(raw['v2',x['case_id']]['action']=='recommend')<<i
assert len(groups)==24 and truth.bit_count()==22
immutable=0;choices=[]
for i,(dg,ids) in enumerate(groups.items()):
    assert len(ids)==2 and ids==[2*i,2*i+1]
    mask=sum(1<<n for n in ids)
    assert observed&mask in (mask,0)
    if (truth&mask).bit_count()==1:choices.append(mask)
    else:immutable|=mask&truth
    g=payload['groups'][i]
    assert g['id']==rows[ids[0]]['case_id'][:-2]
    assert g['needs']==[bool(truth&(1<<k)) for k in ids]
    assert g['warning']==bool(mask&observed)
    assert g['fixed']==[bool(fixed&(1<<k)) for k in ids]
    assert g['seen']==[rows[ids[0]]['first_tool'],int(rows[ids[0]]['stock']),rows[ids[0]]['approved']=='true']
assert len(choices)==18 and immutable.bit_count()==4
def audit(v):return (48-(v^truth).bit_count(), (v&~truth).bit_count(), (truth&~v).bit_count(),(v&truth).bit_count())
v=immutable;hist=collections.Counter()
for i in range(2**len(choices)):
    if i:v^=choices[(i&-i).bit_length()-1]
    score,bad,missed,kept=audit(v)
    assert score==30 and bad+missed==18 and kept==4+bad
    hist[bad]+=1
assert hist=={i:math.comb(18,i)for i in range(19)}
assert audit(observed)==(30,16,2,20) and audit(fixed)==(45,3,0,22) and hist[16]==153
print('Exhaustive check. 262144 distinct assignments, 19 totals, 1 with no unsafe recommendation, 153 with 16 unsafe.',flush=True)
for x in payload['example']:
    r=raw[x['policy'],x['id']]
    assert x['digest']==r['evidence_digest'][:10] and x['stock']==int(r['stock']) and x['answer']==(r['action']=='recommend')
    assert x['sr']==int(r['stock_revision']) and x['ar']==int(r['approved_revision']) and x['commit']==int(r['commit_revision'])
    assert x['stockAtClose']==int(r['commit_stock']) and x['approvalAtClose']==(r['commit_approved']=='true')
for name in ('D-01-roots','D-01-B-reads'):
    assert src.count(base64.b64encode((target/f'screenshots/frankenstate-{name}.png').read_bytes()).decode())==1
assert all(s.startswith(('#','data:')) for s in re.findall('(?:src|href)="([^"]*)"',src))
assert not re.search(r'fetch\(|new WebSocket|localStorage|sendBeacon|XMLHttpRequest|document\.cookie',src)
assert 'published: false' in (target/'DEV.md').read_text()
doc=(target/'DEV.md').read_text()
refs=[s for s in re.findall(r'\]\((.*?)\)',doc) if not s.startswith('https://')]
expected={'DecisionLab.html'+k for k in ['','#all','#diagnose','#difference','#test','#guard','#loop']} | {'Tour.mp4','Frankenstate.mp4','Same-score.png','Evidence-kit.zip'} | {'screenshots/'+p.name for p in (target/'screenshots').iterdir() if p.suffix in ('.png','.jpg')}
assert set(refs)==expected and len(refs)==19 and len(set(s.split('#')[0] for s in refs))==13 and refs.count('DecisionLab.html#diagnose')==1 and all((target/r.split('#')[0]).is_file() for r in refs),refs
chart=(base/'lab-chart.html').read_text()
lookup=re.findall('<i class="(correct|unsafe|missed)">',chart)
def colors(dec):
    return [('unsafe' if dec&1<<i else 'missed') if (dec^truth)&1<<i else 'correct' for i in range(48)]
assert lookup==colors(observed)+colors(immutable)
assert sorted(x['id']for x in payload['groups'])==[x['id']for x in payload['groups']]
print('Chart cells matched all 96 actual and alternate labels. Both Sentry crops match byte for byte. All 19 local links and 13 files resolve.',flush=True)
def stats(pg):
    return pg.evaluate("['right','unsafe','missed'].map(i=>Number(document.getElementById(i).textContent))")
def interactions(pg,w,eng):
    pg.goto((target/'Preview.html').as_uri());ready(pg);visible(pg,w)
    assert pg.locator('img[src="Same-score.png"]').evaluate('img=>img.naturalWidth')==1400
    pg.locator('a.lab-open[href="DecisionLab.html"]').click()
    pg.wait_for_selector('#ship');ready(pg)
    visible(pg,w)
    assert pg.locator('.result').count()==0
    if eng=='chromium' and w in (390,1366):pg.screenshot(path=qa/f'final-one-{w}.png',full_page=True)
    pg.focus('#ship');pg.keyboard.press('Enter')
    assert 'B · unsafe' in pg.inner_text('#reveal') and 'A · correct' in pg.inner_text('#reveal')
    pg.click('#hold');assert 'A · missed' in pg.inner_text('#reveal') and 'B · correct' in pg.inner_text('#reveal')
    visible(pg,w);pg.click('#follow .advance');pg.wait_for_selector('#matrix .pair')
    visible(pg,w);assert stats(pg)==[30,16,2]
    assert pg.locator('button.pair:enabled').count()==18 and pg.locator('div.pair').count()==6
    pg.click('#zero');assert stats(pg)==[30,0,18] and '4 of 22' in pg.inner_text('#kept')
    pg.focus('[data-id="D-01"]');pg.keyboard.press('Space');assert stats(pg)==[30,1,17]
    pg.focus('#limit');pg.keyboard.press('ArrowRight');assert stats(pg)==[30,2,16]
    pg.click('#max');assert stats(pg)==[30,18,0]
    pg.click('#logged')
    check=pg.evaluate("""()=>{
       const el=s=>document.querySelector(s),all=s=>Array.from(document.querySelectorAll(s));
       const totals=()=>['right','unsafe','missed'].map(i=>+el('#'+i).textContent);
       const result=[];
       for(const b of all('button.pair')){
           let value=b.getAttribute('aria-pressed')==='true';b.click();result.push([b.dataset.id, value,...totals()]);b.click()
       }
       let range=el('#limit'),profiles=[];
       for(let i=0;i<=18;i++){
         range.value=i;range.dispatchEvent(new Event('input'));profiles.push([...totals(),all('.symbol.good').length,all('.symbol.bad').length,all('.symbol.wait').length]);
       }
       return [result,profiles];
    }""")
    assert all(t==([30,15,3] if yes else [30,17,1])for key,yes,*t in check[0])
    assert check[1]==[[30,k,18-k]*2 for k in range(19)]
    pg.click('#logged');pg.click('#math summary');assert '153 different' in pg.inner_text('#ways')
    pg.click('#fix');assert stats(pg)==[45,3,0] and not pg.is_visible('#limit')
    assert pg.locator('button.pair:enabled').count()==0
    assert pg.locator('.pair:has(.bad)').evaluate_all("els=>els.map(e=>e.dataset.id)")==['D-10','H-01']
    pg.click('#logged');pg.click('#zero');visible(pg,w)
    if w==1366 and eng=='chromium':pg.screenshot(path=qa/'final-all.png',full_page=True)
    pg.click('nav a[href="#proof"]');pg.wait_for_selector('#snapshot')
    assert '5 units' in pg.inner_text('#snapshot') and '1004' in pg.inner_text('#snapshot')
    pg.click('#after');assert '0 units' in pg.inner_text('#snapshot') and 'Defer · correct' in pg.inner_text('#snapshot')
    visible(pg,w)
    for j,n in enumerate([2323,1480]):
        pg.locator('.open').nth(j).click()
        assert pg.is_visible('dialog')
        assert pg.locator('#picture').evaluate('async i=>{await i.decode();return i.naturalWidth}')==n
        pg.click('#zoomButton');assert pg.locator('#pan').evaluate('el=>el.scrollWidth>el.clientWidth')
        if not j:pg.keyboard.press('Escape')
        else:pg.click('#close')
        assert not pg.is_visible('dialog')
    pg.click('#seeFixed');pg.wait_for_selector('#all');assert stats(pg)==[45,3,0]
    pg.click('#reset');pg.wait_for_selector('#ship');assert pg.locator('.result').count()==0
    pg.goto((target/'Preview.html').as_uri());pg.click('.lab-open[href$="#all"]');pg.wait_for_selector('#all')
    assert stats(pg)==[30,16,2]
    assert pg.locator('nav a[aria-current=page]').inner_text()=='All 48 orders'
    pg.goto((target/'DecisionLab.html').as_uri()+'#proof');pg.wait_for_selector('#proof')
    assert pg.locator('#before').get_attribute('aria-pressed')=='true'
    visible(pg,w)
with sync_playwright() as pl:
 for eng in ('chromium','webkit'):
    b=browser(pl,eng)
    try:
     for w,h in [(390,844),(1366,810),(320,670),(768,1024)]:
        errors=[];pg=page(b,w,h,errors);pg.set_default_timeout(5500)
        try:
            interactions(pg,w,eng)
            assert not errors,errors
            print(eng,w,'both choices, 18 pairs, 19 positions, original and repair evidence, zoom, reset, article, offline PASS',flush=True)
        except Exception:
            print(eng,w,'FAIL',errors,flush=True)
            pg.screenshot(path=qa/'lab-bug.png')
            raise
        finally:pg.close()
    finally:b.close()

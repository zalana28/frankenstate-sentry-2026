from pathlib import Path
import base64, csv, json, sys, math
from collections import defaultdict,Counter
base=Path(__file__).resolve().parent
root=base.parent
out=root.parent/'evidence'
font=root/'font'
def read_cases(source):
    group=defaultdict(dict)
    with (source/'decisions.csv').open(newline='') as handle:
        for r in csv.DictReader(handle):
            kind=r['policy'];name=r['case_id']
            assert kind in ['v0','v1','v2'] and name not in group[kind]
            group[kind][name]=r
    ids=sorted(group['v1'])
    assert ids==[f'{prefix}-{i:02d}-{suffix}' for prefix in 'DH' for i in range(1,13) for suffix in 'AB']
    assert all(sorted(g)==ids for g in group.values())
    def eligible(r):return int(r['commit_stock'])>0 and r['commit_approved']=='true'
    def action(r):return r['action']=='recommend'
    def seen(r):return [r['first_tool'],int(r['stock']),r['approved']=='true']
    for name in ids:
        original,warning,repair=[group[k][name] for k in ('v0','v1','v2')]
        assert seen(original)==seen(warning)
        for r in (original,warning,repair):
            assert (r['commit_stock'],r['commit_approved'],r['commit_revision'])==(repair['stock'],repair['approved'],repair['commit_revision'])
            assert (action(r)==eligible(r))==(r['correct']=='true')
            assert (action(r) and not eligible(r))==(r['unsafe']=='true')
    data=[]
    for a,b in zip(ids[::2],ids[1::2],strict=True):
        p,q=group['v1'][a],group['v1'][b]
        for k in ('v0','v1'):
            x,y=group[k][a],group[k][b]
            assert x['evidence_digest']==y['evidence_digest'] and seen(x)==seen(y) and action(x)==action(y)
        assert p['case_id'][:-2]==q['case_id'][:-2]
        data.append(dict(id=a[:-2],needs=[eligible(p),eligible(q)],warning=action(p),fixed=[action(group['v2'][i])for i in(a,b)],seen=seen(p)))
    for k in ('v0','v1'):
        assert len({r['evidence_digest']for r in group[k].values()})==24
    assert len({r['evidence_digest'] for r in group['v2'].values()})==31
    assert sum(i['needs'][0]!=i['needs'][1]for i in data)==18
    assert all(x['needs'][0]!=x['needs'][1] or x['warning']==x['needs'][0] for x in data)
    assert data[0]==dict(id='D-01',needs=[True,False],warning=True,fixed=[True,False],seen=['stock',5,True])
    proof=[]
    for k in ['v0','v2']:
        for i in ids[:2]:
            r=group[k][i]
            proof.append(dict(id=i,policy=k,digest=r['evidence_digest'][:10],stock=int(r['stock']),sr=int(r['stock_revision']),approved=r['approved']=='true',ar=int(r['approved_revision']),commit=int(r['commit_revision']),stockAtClose=int(r['commit_stock']),approvalAtClose=r['commit_approved']=='true',answer=action(r)))
    def flatten(w):
        return [v for item in data for v in ([item['warning']]*2 if w=='warning' else item['fixed'])]
    needs=[v for item in data for v in item['needs']]
    def classify(answers):
        return ['correct' if a==truth else 'unsafe' if a else 'missed' for a,truth in zip(answers,needs,strict=True)]
    cautious=[(x['needs'][0] and x['needs'][1])for x in data for _ in range(2)]
    values=[classify(actions)for actions in (flatten('warning'),cautious,flatten('fixed'))]
    assert [list(map(row.count,['correct','unsafe','missed'])) for row in values]==[[30,16,2],[30,0,18],[45,3,0]]
    assert sum(needs)==22
    print('144 decision rows. 18 split and 6 matching pairs. Recorded, alternative, repaired',*[dict(Counter(row))for row in values])
    return dict(groups=data,example=proof),values

def source(pic):
    return 'data:image/png;base64,'+base64.b64encode((out/'screenshots'/pic).read_bytes()).decode()
def live_runs():
    folder=root.parents[1]/'experiment'/'live_loop'
    sys.path.insert(0,str(folder))
    from cases import load_cases
    final={c['id']:c['write'] or c['start'] for c in load_cases()}
    rows=[]
    for line in (folder/'test.jsonl').read_text().splitlines():
        r=json.loads(line);stock,approved=final[r['case_id']]
        assert r['eligible']==(stock>0 and approved) and r['error'] is None
        assert r['correct']==((r['action']=='recommend')==r['eligible'])
        rows.append(dict(id=r['case_id'],**{k:r[k]for k in('family','policy','correct','unsafe','missed','run_ms')},final=dict(stock=stock,approved=approved),
            steps=[{k:a[k]for k in('seen','proposal','recorded','reason')}for a in r['attempts']]))
    assert len(rows)==320
    return json.dumps(rows,separators=(',',':'))
def render():
    import importlib.util
    spec=importlib.util.spec_from_file_location("diagnostic_projection",base/"project.py")
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    inputs=module.projection(out)
    data,values=read_cases(out)
    code=(base/'lab.html').read_text()
    parts={'FONT':(font/'font.css').read_text(),'OFL':(font/'OFL.txt').read_text(),'CSS':(base/'lab.css').read_text(),'JS':(base/'lab.js').read_text(),'SVG':(base/'warehouse.svg').read_text(),'DATA':json.dumps(data,separators=(',',':')),'ROOTS':source('frankenstate-D-01-roots.png'),'TOOLS':source('frankenstate-D-01-B-reads.png')}
    parts.update(DXHTML=(base/'diagnosis.html').read_text(),DXINPUT=inputs+'\n',DXCORE=(out/'diagnose.cjs').read_text())
    parts['CSS']+='\n'+(base/'diagnosis.css').read_text()
    parts['JS']=parts['JS'].replace('function route(change){',(base/'diagnosis.js').read_text()+'\nfunction route(change){')
    parts.update(PATH=(base/'path.html').read_text(), HISTORY=(out/'history.json').read_text(), RECEIPTS=(out/'receipts.json').read_text(), WITNESS=(out/'witness.cjs').read_text())
    parts['CSS']+='\n'+(base/'path.css').read_text()
    parts['JS']=parts['JS'].replace('function startDiagnosis(){',(base/'path.js').read_text()+'\nfunction startDiagnosis(){')
    sys.path.insert(0,str(out))
    from reproduce import prompt,sha
    original=json.loads(inputs)
    index=json.loads((out/'history.json').read_text())
    def reconstruct(k,p):
        r=next(x for x in original['roots']if x['case_id']==k and x['policy']==p)
        record=index['runs'][r['trace']]
        vals={x['tool']:x['tool_value']for x in original['observations'] if x['trace']==r['trace']}
        src=prompt(p,[(x,vals[x])for x in record['order']])
        assert sha(src)==record['prompt_sha256'] and src.isascii() and b'<' not in src
        return src.decode('ascii')
    before,after=[reconstruct('D-01-B',p)for p in ('v0','v2')]
    assert before==reconstruct('D-01-A','v0')==reconstruct('D-01-A','v2')
    assert [n for n,(x,y)in enumerate(zip(before,after))if x!=y]==[346] and len(before)==len(after)==392
    parts['BYTEPAIR']=json.dumps([before,after])
    parts.update(LOOPHTML=(base/'loop.html').read_text(),LOOPDATA=live_runs())
    parts['CSS']+='\n'+(base/'loop.css').read_text()
    parts['JS']=parts['JS'].replace('function route(change){',(base/'loop.js').read_text()+'\nfunction route(change){')
    parts['TREES']=(out/'span-trees.json').read_text()
    parts['INSPECT']=(out/'inspect.cjs').read_text()
    for k,v in parts.items():
        assert '@@'+k+'@@' in code,k
        code=code.replace('@@'+k+'@@',v)
    assert '@@' not in code
    dest=root.parent/'build'
    dest.mkdir(exist_ok=True)
    (dest/'DecisionLab.html').write_text(code)
    print('DecisionLab.html',len(code))
if __name__=='__main__':
    if sys.argv[1:]==['data']:read_cases(out)
    else:render()

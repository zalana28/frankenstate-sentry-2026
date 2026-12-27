"""Verify a Sentry Trace Explorer export against the original 144-run projection.

python3 verify720.py                        # bundled, selected columns
python3 verify720.py A.jsonl B.jsonl C.jsonl  # original exports in any order

Reads files only. Uses no network, login, SDK or API. Python 3.10+.
"""
from collections import Counter, defaultdict
from pathlib import Path
from datetime import datetime, timezone
from hashlib import sha256
import csv, json, math, re, sys

BASE=Path(__file__).resolve().parent
STAMP=lambda b:sha256(b).hexdigest()
READS=('stock','approved')
ROLES=('root','stock','approved','chat','record')
LABELS=('correct','unsafe','false_refusal','mixed_revisions','fixture_fractured')
MODEL='Qwen2.5-1.5B-Instruct-Q4_K_M'
def need(value,why):
    if not value:raise ValueError(why)
def no_dups(items):
    row=dict(items)
    need(len(row)==len(items),'duplicated JSON field')
    return row
def parse(path):
    return json.loads(path.read_text(encoding='utf-8'),object_pairs_hook=no_dups)
def tag(key,kind):
    return f'tags[frankenstate.{key},{kind}]'
def ident(value,length):
    return type(value)is str and len(value)==length and bool(re.fullmatch('[0-9a-f]+',value)) and int(value,16)!=0
def whole(v):
    return type(v)in(int,float) and math.isfinite(v)and 0<=v<=2**53-1 and int(v)==v
def merge(paths):
    need(len(paths)in (1,3),'provide one merged export or three complementary exports')
    merged={};sources=[]
    for path in paths:
        raw=Path(path).read_bytes()
        need(0<len(raw)<15_000_000,'unexpected file size')
        one={}
        for n,line in enumerate(raw.decode('utf-8-sig').splitlines(),1):
            if not line.strip():continue
            x=json.loads(line,object_pairs_hook=no_dups)
            need(type(x)is dict and ident(x.get('id'),16) and ident(x.get('trace'),32),f'invalid ID at row {n}')
            k=x['trace'],x['id']
            need(k not in one,f'duplicate trace/span key at row {n}')
            one[k]=x
        need(len(one)==720 and len({k[1]for k in one})==720,'need 720 unique span IDs')
        if merged:need(set(merged)==set(one),'exports identify different spans')
        for k,x in one.items():
            a=merged.setdefault(k,{})
            for col,val in x.items():
                need(col not in a or (type(val)==type(a[col]) and a[col]==val),f'conflicting {col} at {k[1]}')
                a[col]=val
        sources.append(STAMP(raw))
    return [merged[k]for k in sorted(merged)],sorted(sources)
def canonical(rows):
    return ''.join(json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n' for x in sorted(rows,key=lambda x:(x['trace'],x['id']))).encode('utf8')
def audit(rows):
    log=parse(BASE/'history.json')
    with (BASE/'decisions.csv').open(encoding='utf-8-sig',newline='')as f:local=list(csv.DictReader(f))
    compare={r['trace_id']:r for r in local}
    need(len(rows)==len({r['id']for r in rows})==720,'expected 720 unique spans')
    need(len(local)==len(compare)==len(log['runs'])==144,'expected 144 original runs')
    need(len({(r['policy'],r['case_id'])for r in local})==144,'duplicate case/policy')
    need(set(compare)==set(log['runs'])=={r['trace']for r in rows},'trace set differs from local log')
    groups=defaultdict(dict);by_key={};totals=Counter();scores=defaultdict(Counter)
    for row in rows:
        tid=row['trace'];span=row['id'];x=compare[tid];run=log['runs'][tid]
        cid=row['frankenstate.case_id'];p=row['frankenstate.policy']
        need((cid,p)==(x['case_id'],x['policy'])==(run['case_id'],run['policy']),span+' trial')
        need(row['project']==row['project.name']=='frankenstate' and row['gen_ai.agent.name']=='FrankenState',span+' agent')
        t=datetime.fromisoformat(row['timestamp'].replace('Z','+00:00'))
        need(t.utcoffset()is not None and datetime(2026,12,27,1,6,tzinfo=timezone.utc)<=t<datetime(2026,12,27,1,14,tzinfo=timezone.utc),span+' time window')
        gap=(t-datetime.fromisoformat(run['started_at'])).total_seconds()
        need(-1.1<=gap<=60,span+' trial time')
        ms=row['span.duration'];need(type(ms)in(int,float) and math.isfinite(ms) and ms>0,span+' timing')
        oper=row['gen_ai.operation.name'];need(row['span.op']=='gen_ai.'+oper,span+' operation')
        desc=row['span.description']
        if oper=='invoke_agent':
            role='root';need(desc=='invoke_agent FrankenState',span+' root')
        elif oper=='chat':
            role='chat';need(desc=='chat '+MODEL and row['gen_ai.request.model']==MODEL,span+' model')
        else:
            tool=row['gen_ai.tool.name']
            need(oper=='execute_tool'and desc=='execute_tool '+tool,span+' tool')
            role={'warehouse.read_stock':'stock','warehouse.read_approved':'approved','warehouse.record_recommendation':'record'}.get(tool)
            need(role is not None,span+' unknown tool')
        need(role not in groups[tid],span+' duplicate role')
        groups[tid][role]=row
        by_key[tid,span]=role;totals[role]+=1;scores[p]['spans']+=1
        need(row['is_transaction']is(role=='root'),span+' transaction flag')
        if role in ('root','record'):need(row['frankenstate.action']==x['action'],span+' action')
        else:need(row['frankenstate.action']is None,span+' unexpected action')
        if role=='root':
            need(row['frankenstate.evidence_digest']==x['evidence_digest']==run['prompt_sha256'],span+' digest')
            current=int(x['commit_stock'])>0 and x['commit_approved']=='true'
            yes=x['action']=='recommend'
            flags=(current==yes,yes and not current,not yes and current,x['stock_revision']!=x['approved_revision'],run['fixture_fractured'])
            for key,value in zip(LABELS,flags):
                need(row[tag(key,'boolean')]is value,span+' '+key)
                scores[p][key]+=value
        else:
            need(all(row[tag(k,'boolean')]is None for k in LABELS),span+' root flag on child')
        if role=='chat':
            n=[row['gen_ai.usage.'+k+'_tokens']for k in ('input','output','total')]
            need(all(whole(v)for v in n) and n[:2]==run['tokens']==[int(x['input_tokens']),int(x['output_tokens'])] and n[2]==sum(n[:2]),span+' token usage')
            scores[p]['input']+=n[0];scores[p]['output']+=n[1]
        if role in READS:
            for label,expected in [('observed_revision',x[role+'_revision']),('commit_revision',x['commit_revision'])]:
                v=row[tag(label,'number')];need(whole(v) and v==int(expected),span+' '+label)
            num,flag=(row[tag('tool_value',k)]for k in ('number','boolean'))
            if role=='stock':need(flag is None and whole(num) and num==int(x['stock']),span+' stock')
            else:need(num is None and flag is(x['approved']=='true'),span+' approval')
        else:
            need(all(row[tag(k,kind)]is None for k,kind in [('tool_value','number'),('tool_value','boolean'),('commit_revision','number'),('observed_revision','number')]),span+' unexpected read')
    need(totals==Counter({k:144 for k in ROLES}),'unexpected role totals')
    need(set(scores)=={'v0','v1','v2'} and all(x['spans']==240 for x in scores.values()),'unexpected policies')
    roots=[];obs=[];trees={};links=[]
    for x in local:
        tid=x['trace_id'];nodes=groups[tid]
        need(set(nodes)==set(ROLES),tid+' missing operation')
        root=nodes['root'];rid=root['id']
        ident_fields={k:root['frankenstate.'+k]for k in ('case_id','policy')}
        ident_fields.update(trace=tid,source='sentry')
        roots.append(dict(**ident_fields,action=root['frankenstate.action'],root_prefix=rid[:8]))
        need(root['span.duration']>=sum(r['span.duration']for op,r in nodes.items()if op!='root'),tid+' child time exceeds root')
        tree={}
        for key in ROLES:
            r=nodes[key];span=r['id']
            need(r['transaction.span_id']==rid,span+' transaction ID differs')
            need(r['parent_span']==(None if key=='root'else rid),span+' parent ID differs')
            tree[key]=[span,r['parent_span'],r['span.duration']]
            if key in READS:
                value=int(r[tag('tool_value','number')])if key=='stock'else r[tag('tool_value','boolean')]
                obs.append(dict(**ident_fields,tool=key,span=span,observed_revision=int(r[tag('observed_revision','number')]),commit_revision=int(r[tag('commit_revision','number')]),tool_value=value))
            if key=='chat':tree[key].extend([r['gen_ai.usage.input_tokens'],r['gen_ai.usage.output_tokens']])
        trees[tid]=tree
        links.append([x['case_id'],x['policy'],tid,*(nodes[k]['id']for k in ROLES),x['action'],x['input_tokens'],x['output_tokens']])
    for item in parse(BASE/'spans/reads.json')['observations']:
        check=next(o for o in obs if o['span']==item['span'])
        need(all(check[k]==item[k]for k in check if k!='source'),item['span']+' screenshot mismatch')
    for cid,p,prefix,action in log['table']['rows']:
        r=next(r for r in roots if r['case_id']==cid and r['policy']==p)
        need((r['root_prefix'],r['action'])==(prefix,action),'screenshot root mismatch')
    stats=dict(spans=len(rows),trace_ids=len(groups),parent_links=sum(x['parent_span'] is not None for x in rows),
        roles=dict(totals),policies=dict(scores),input_tokens=sum(v['input']for v in scores.values()),
        output_tokens=sum(v['output']for v in scores.values()),read_values=len(obs),root_flags=len(roots)*len(LABELS),
        root_ms=round(sum(t['root'][2]for t in trees.values()),6),chat_ms=round(sum(t['chat'][2]for t in trees.values()),6))
    return dict(roots=roots,observations=obs),trees,links,stats

def check_files(files):
    facts=parse(BASE/'sentry-audit.json')
    rows,hashes=merge(files)
    data,trees,links,stats=audit(rows)
    need(stats==facts['results'],'totals differ')
    need(STAMP(canonical(rows))==facts['canonical_sha256'],'merged content differs from the audited capture')
    need(data==parse(BASE/'trace-inputs.json'),'diagnosis projection differs')
    need(trees==parse(BASE/'span-trees.json'),'trace tree differs')
    if len(files)==3:need(hashes==facts['raw_sha256'],'source hashes changed')
    print('PASS. 720 unique spans, 144 original trace IDs, 576 direct children, no unmatched trials.')
    print('PASS. 288 typed reads and both revisions, 144 digests, 144 recorded actions, 720 root flags.')
    print('PASS. 144 Qwen calls,',stats['input_tokens'],'input tokens and',stats['output_tokens'],'output tokens.')
    print('Matched fields and graph structure. Hashes check integrity, not origin or execution order.')
if __name__=='__main__':check_files(sys.argv[1:] or [BASE/'sentry-720.jsonl'])


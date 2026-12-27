from pathlib import Path
import sys,csv,json
base=Path(__file__).resolve().parents[1]
out=base/'evidence'
dst=base/'build'/'audit'
dst.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(out))
import verify720 as v
raw=base/'Sentry-720-Privat/exports'
paths=sorted(raw.glob('Explore_*.jsonl'))
rows,hashes=v.merge(paths)
log=v.parse(out/'history.json')
original=(base.parent/'experiment/runs/full.jsonl').read_bytes()
v.need(v.STAMP(original)==log['source_sha256'],'raw ledger hash')
for line in original.splitlines():
 x=json.loads(line)
 v.need(v.STAMP(line)==log['runs'][x['trace_id']]['record_sha256'],'record hash')
d,trees,links,stats=v.audit(rows)
canonical=v.canonical(rows)
(dst/'sentry-720.jsonl').write_bytes(canonical)
statsDoc={'source':'Sentry Explore / Traces / Span Samples, three complementary JSONL exports','project':'frankenstate','window_utc':['2026-12-27T01:06:00Z','2026-12-27T01:14:00Z'],'query':'frankenstate.policy:[v0,v1,v2]','raw_sha256':hashes,'canonical_sha256':v.STAMP(canonical),'log_sha256':log['source_sha256'],'results':stats}
(dst/'sentry-audit.json').write_text(json.dumps(statsDoc,indent=2,sort_keys=True)+'\n')
for name,data in [('trace-inputs.json',d),('span-trees.json',trees)]:
 (dst/name).write_text(json.dumps(data,separators=(',',':'))+'\n')
v.check_files(paths)
v.check_files([out/'sentry-720.jsonl'])
with (dst/'144-trace.csv').open('w',encoding='utf-8-sig',newline='')as f:
 w=csv.writer(f);w.writerow(['case_id','policy','trace_id','root_span','stock_span','approved_span','model_span','record_span','action','input_tokens','output_tokens']);w.writerows(links)
with (dst/'720-span.csv').open('w',encoding='utf-8-sig',newline='')as f:
 w=csv.writer(f);w.writerow(['case_id','policy','trace_id','span_id','parent_span','operation','description','timestamp_utc','duration_ms','matched_transaction','matched_parent','observed_revision','commit_revision','stock','approved','action','input_tokens','output_tokens'])
 for r in rows:
    w.writerow([r['frankenstate.case_id'],r['frankenstate.policy'],r['trace'],r['id'],r['parent_span'],r['span.op'],r['span.description'],r['timestamp'],r['span.duration'],r['transaction.span_id']==trees[r['trace']]['root'][0],r['parent_span']==(None if r['is_transaction']else r['transaction.span_id']),r[v.tag('observed_revision','number')],r[v.tag('commit_revision','number')],r[v.tag('tool_value','number')],r[v.tag('tool_value','boolean')],r['frankenstate.action'],r['gen_ai.usage.input_tokens'],r['gen_ai.usage.output_tokens']])
for folder,names in [
 (out,['sentry-720.jsonl','sentry-audit.json','trace-inputs.json','span-trees.json']),
 (base/'Sentry-720-Privat',['144-trace.csv','720-span.csv','sentry-audit.json'])
]:
 for name in names:
    v.need((folder/name).read_bytes()==(dst/name).read_bytes(), 'rebuild mismatch '+name)
print('Verified the original ledger, all three exports and every rebuilt audit file.')

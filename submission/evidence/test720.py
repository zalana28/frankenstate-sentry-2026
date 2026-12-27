"""Fault-injection tests using copies of the recorded rows. All changes stay in memory."""
import verify720 as v
rows,_=v.merge([v.BASE/'sentry-720.jsonl'])
case=lambda row:row['frankenstate.case_id']=='D-01-B'and row['frankenstate.policy']=='v0'
at=lambda s:next(i for i,r in enumerate(rows)if case(r) and s in r['span.description'])
root,stock,approved,chat,record=map(at,('invoke_agent','read_stock','read_approved','chat','record_recommendation'))
def reject(rs,why):
    try:v.audit(rs)
    except ValueError as err:
        v.need(why in str(err),(why,str(err)))
        return
    raise RuntimeError('change was not rejected: '+why)
v.need(v.audit(rows)==v.audit(rows[::-1]),'row order must not matter')
reject(rows[:-1],'unique spans')
reject(rows[:-1]+rows[:1],'unique spans')
edits=[(stock,'parent_span',rows[chat]['id'],'parent ID'),
       (approved,'transaction.span_id',rows[stock]['id'],'transaction ID'),
       (root,'is_transaction',False,'transaction flag'),
       (root,'parent_span',rows[stock]['id'],'parent ID'),
       (stock,v.tag('tool_value','number'),0,'stock'),
       (approved,v.tag('tool_value','boolean'),1,'approval'),
       (stock,v.tag('observed_revision','number'),1005,'observed_revision'),
       (approved,v.tag('commit_revision','number'),1006,'commit_revision'),
       (root,'frankenstate.evidence_digest','f'*64,'digest'),
       (chat,'gen_ai.usage.input_tokens',109,'token usage'),
       (chat,'gen_ai.usage.total_tokens',111,'token usage'),
       (record,'frankenstate.action','defer','action'),
       (root,v.tag('unsafe','boolean'),False,'unsafe'),
       (chat,'frankenstate.policy','v1','trial'),
       (chat,'timestamp','2000-01-01T00:00:00Z','time window'),
       (root,'span.duration',0.1,'child time exceeds root')]
for i,col,value,why in edits:
    changed=rows.copy()
    changed[i]={**rows[i],col:value}
    reject(changed,why)
print('PASS. Input order has no effect. Rejected',len(edits)+2,'incomplete, duplicated or conflicting data sets.')


'use strict';
// Completely synthetic in-memory format tests. These records are never mixed
// with captured data and never go to Sentry. No user account or login is used.
const assert=require('node:assert/strict'),read=require('./inspect.cjs');
const trace='1'.repeat(32),case_id='SYNTHETIC',policy='v2',action='recommend';
const timestamp='2001-01-01T00:00:00Z',digest='a'.repeat(64);
const archive={runs:{[trace]:{case_id,policy,tokens:[3,1],started_at:timestamp,prompt_sha256:digest}},table:{rows:[]},history:{[case_id]:{case_id,commit:1,rows:[[1,'4',true]]}}};
const root={case_id,policy,trace,action};
const inputs={roots:[root],observations:['stock','approved'].map((tool,i)=>({case_id,policy,trace,tool,observed_revision:1,commit_revision:1,tool_value:i?true:4}))};
const rec=(i,op,x)=>({trace,id:String(i).repeat(16),'span.op':'gen_ai.'+op,timestamp,'frankenstate.case_id':case_id,'frankenstate.policy':policy,...x});
const obs=(i,name,t,value)=>rec(i,'execute_tool',{'gen_ai.tool.name':'warehouse.read_'+name,'frankenstate.observed_revision':1,'frankenstate.commit_revision':1,['tag[frankenstate.tool_value,'+t+']']:value});
const rows=[rec(1,'invoke_agent',{'frankenstate.action':action,'frankenstate.evidence_digest':digest}),obs(2,'stock','number',4),obs(3,'approved','boolean',true),rec(4,'chat',{'span.description':'chat Qwen2.5-1.5B-Instruct-Q4_K_M','gen_ai.usage.input_tokens':3,'gen_ai.usage.output_tokens':1}),rec(5,'execute_tool',{'span.description':'execute_tool warehouse.record_recommendation','frankenstate.action':action})];
const parsed=x=>read(x.map(r=>JSON.stringify(r)).join('\n'),archive,inputs);
const saved=parsed(rows.slice().reverse());
assert.equal(saved.typed,1);
assert.equal(require('./witness.cjs').audit(saved.projection,archive,require('./diagnose.cjs'))[0].kind,'consistent');
assert.equal(parsed(rows.slice(0,4)).complete,0);
const noValue=structuredClone(rows);delete noValue[1]['tag[frankenstate.tool_value,number]'];
assert.equal(parsed(noValue).complete,1);assert.equal(parsed(noValue).typed,0);
assert.throws(()=>parsed([...rows,rows[2]]));
assert.throws(()=>parsed([...rows,{...rows[1],id:'f'.repeat(16)}]));
assert.throws(()=>read('{invalid',archive,inputs));
assert.throws(()=>read('',archive,inputs));
const bad=[
 [0,{trace:'e'.repeat(32)}],[0,{id:'1'}],[0,{timestamp:'2001-01-01T00:00:00'}],[0,{timestamp:'2001-01-01T00:01:01Z'}],
 [0,{'frankenstate.policy':'v0'}],[0,{'frankenstate.evidence_digest':'0'.repeat(64)}],[0,{'frankenstate.case_id':'other'}],
 [1,{'frankenstate.tool_value':0}],[1,{'tag[frankenstate.tool_value,boolean]':true}],[1,{'frankenstate.observed_revision':2}],
 [1,{'gen_ai.tool.name':'other'}],[2,{'tag[frankenstate.tool_value,boolean]':'maybe'}],
 [3,{'gen_ai.usage.output_tokens':2}],[3,{'span.description':'chat test'}],[4,{'frankenstate.action':'defer'}]];
for(const [i,updates]of bad){const a=structuredClone(rows);Object.assign(a[i],updates);assert.throws(()=>parsed(a))}
console.log('Parser controls passed. Complete, reordered, partial, 19 malformed or conflicting inputs. Synthetic unit test only.')


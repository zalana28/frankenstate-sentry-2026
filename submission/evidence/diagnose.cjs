'use strict';
// Offline projection of the Frankenstate tool attributes. See trace-inputs.json.
// Read-only. Save the two files together and run: node diagnose.cjs trace-inputs.json
// Works for one pair of traces or multiple complete pairs. Use one run per case and policy.
function diagnoseTraces(input) {
  const validID=(v,n)=>typeof v==='string' && v.length===n && /^[0-9a-f]+$/.test(v) && !/^0+$/.test(v);
  const nat=v=>Number.isSafeInteger(v) && v>=0;
  const same=(x,y)=>x.case_id===y.case_id && x.policy===y.policy && x.trace===y.trace;
  const key=r=>JSON.stringify([r.case_id,r.policy]);
  const refs=new Map(), buckets=new Map(), seen=new Map(), spans=new Map();
  const {roots,observations}=input||{};
  if(!Array.isArray(roots)||!roots.length||!Array.isArray(observations))throw Error('Expected roots and observations.');
  for(const r of roots) {
    if(!r||!validID(r.trace,32)||typeof r.case_id!=='string'||!r.case_id.trim()||
       !['v0','v1','v2'].includes(r.policy)||!['recommend','defer'].includes(r.action))
      throw Error('Invalid root fields.');
    if(buckets.has(r.trace)||seen.has(key(r)))throw Error('Repeated root or ambiguous case and policy.');
    buckets.set(r.trace,[]);seen.set(key(r),r);
    if(r.policy==='v2')refs.set(r.case_id,r);
  }
  for(const row of observations) {
    if(!row||!buckets.has(row.trace))throw Error('Read with no matching trace.');
    buckets.get(row.trace).push(row);
    if(row.span) {
      const id=row.trace+'/'+row.span;
      spans.set(id,(spans.get(id)||0)+1);
    }
  }
  function read(root) {
    if(!root)return {problem:'Missing matched v2 run.'};
    const rows=buckets.get(root.trace);
    if(rows.some(x=>!same(x,root)))return {problem:'The case or policy differs from the root.'};
    if(rows.some(x=>!['stock','approved'].includes(x.tool)))return {problem:'Unexpected read tool.'};
    const obj={};
    for(const k of ['stock','approved']){
      const matches=rows.filter(x=>x.tool===k);
      if(matches.length!==1)return {problem:(!matches.length?'Missing ':'Repeated ')+k+' read.'};
      const x=matches[0];
      if(!['sentry','log'].includes(x.source))return {problem:'Unknown data source.'};
      if((x.source==='sentry'||x.span!=null)&&(!validID(x.span,16)||spans.get(x.trace+'/'+x.span)!==1))
        return {problem:'Missing or ambiguous span ID.'};
      if(!nat(x.observed_revision)||!nat(x.commit_revision)||x.observed_revision>x.commit_revision)
        return {problem:'Invalid read revision.'};
      if(k==='stock'?!nat(x.tool_value):typeof x.tool_value!=='boolean')
        return {problem:'Unexpected tool value type.'};
      obj[k]=x;
    }
    if(obj.stock.commit_revision!==obj.approved.commit_revision)return {problem:'Reads disagree on the decision revision.'};
    if(obj.stock.source!==obj.approved.source||obj.stock.source!==root.source)return {problem:'Unmatched evidence sources.'};
    return obj;
  }
  // Only the declared rule is replayed. We never infer what Qwen would have answered.
  const rule=(s,a)=>s.tool_value>0 && a.tool_value?'recommend':'defer';
  return roots.map(root=>{
    const reference=refs.get(root.case_id),observed=read(root),current=read(reference);
    const base={case_id:root.case_id,policy:root.policy,trace:root.trace,action:root.action};
    const unknown=reason=>({...base,kind:'unknown',reason});
    if(observed.problem)return unknown(observed.problem);
    if(current.problem)return unknown('Reference unavailable. '+current.problem);
    const rev=observed.stock.commit_revision;
    const keys=['stock','approved'];
    if(keys.some(k=>current[k].commit_revision!==rev||current[k].observed_revision!==rev))
      return unknown('Reference is stale or belongs to another decision revision.');
    if(keys.some(k=>observed[k].observed_revision===rev&&observed[k].tool_value!==current[k].tool_value))
      return unknown('Conflicting values at the same revision.');
    const old=keys.filter(k=>observed[k].observed_revision!==rev);
    const mixed=observed.stock.observed_revision!==observed.approved.observed_revision;
    const shown=rule(observed.stock,observed.approved);
    const required=rule(current.stock,current.approved);
    const swap={stock:rule(current.stock,observed.approved),approved:rule(observed.stock,current.approved)};
    const flips=keys.filter(k=>swap[k]!==shown);
    const changed=shown!==required;
    const disagrees=root.action!==shown, wrong=root.action!==required;
    let kind;
    if(changed)kind=wrong?'input':'offset';
    else if(wrong)kind='decision';
    else kind=old.length?'unchanged':'consistent';
    return {...base,kind,source:observed.stock.source,reference:reference.trace,commit:rev,
      old,mixed,shown,required,swap,flips,changed,disagrees,wrong,
      error:wrong?(root.action==='recommend'?'unsafe':'missed'):null};
  });
}
if(typeof module!=='undefined'&&module.exports){
  module.exports=diagnoseTraces;
  if(require.main===module){
    try {
      if(process.argv.length!==3)throw Error('Run node diagnose.cjs trace-inputs.json');
      const input=JSON.parse(require('node:fs').readFileSync(process.argv[2],'utf8'));
      const result=diagnoseTraces(input);
      console.log(JSON.stringify(result,null,2));
      if(result.some(row=>row.kind==='unknown'))process.exitCode=2;
    } catch(e){console.error(e.message);process.exitCode=1}
  }
}

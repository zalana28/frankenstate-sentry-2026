'use strict';
// Local-only Sentry Explore adapter. The row count is never treated as proof.
// Input must be uncompressed JSON Lines with explicit non-truncated IDs.
// Strict original-run scope, not the SQLite or stress experiments.
function inspectExport(raw, archive, inputs){
 if(typeof raw!=='string'||!raw.trim())throw Error('An uncompressed JSONL export is required.');
 const lines=raw.replace(/^\uFEFF/,'').split(/\r?\n/).filter(x=>x.trim());
 if(lines.length>5000||raw.length>15000000)throw Error('Narrow the export to the three recorded policies.');
 const id=(s,len)=>typeof s==='string'&&s.length===len&&/^[0-9a-f]+$/.test(s)&&!/^[0]+$/.test(s);
 const one=(obj,...keys)=>{
    let items=keys.map(k=>obj[k]).filter(v=>v!==undefined&&v!==null&&v!==''&&v!=='(no value)');
    if(items.length>1&&items.some(v=>v!==items[0]))throw Error('Conflicting values for a field.');
    return items[0];
 };
 const attr=(x,k,t)=>one(x,'frankenstate.'+k,'tag[frankenstate.'+k+','+t+']','tags[frankenstate.'+k+','+t+']');
 const matches=(v,expected)=>typeof v===typeof expected?v===expected:typeof v==='string'&&v===String(expected);
 const groups=new Map(),seen=new Set(),ids=new Set();
 const roots=new Map(inputs.roots.map(r=>[r.trace,r]));
 const slots=['root','stock','approved','model','record'];
 const toolNames={'warehouse.read_stock':'stock','warehouse.read_approved':'approved','warehouse.record_recommendation':'record'};
 for(let i=0;i<lines.length;i++){
   function check(ok,what){if(!ok)throw Error('Row '+(i+1)+': '+what+'. No changes made.')}
   let row;
   try{row=JSON.parse(lines[i])}catch{check(false,'invalid JSON')}
   check(row&&typeof row==='object'&&!Array.isArray(row),'expected one object');
   const trace=one(row,'trace','trace_id','trace.id'),span=one(row,'id','span_id','span.id');
   check(id(trace,32)&&id(span,16),'full trace and span IDs required');
   check(!seen.has(trace+'/'+span),'repeated span');seen.add(trace+'/'+span);
   const root=roots.get(trace),run=archive.runs[trace];
   check(root&&run&&root.case_id===run.case_id&&root.policy===run.policy,'outside the selected original benchmark');
   check(attr(row,'case_id','string')===root.case_id&&attr(row,'policy','string')===root.policy,'case or policy differs');
   const stamp=one(row,'timestamp','precise.start_ts','start_timestamp');
   const time=typeof stamp==='string'&&/^\d{4}-\d\d-\d\d[T ]\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:?\d\d)$/.test(stamp)?Date.parse(stamp):NaN;
   // The archived clock is the host start, not a span timestamp. A small tolerance
   // covers timestamp rounding, local trial overhead and the model call.
   check(Number.isFinite(time)&&Math.abs(time-Date.parse(run.started_at))<=60000,'missing time zone or outside the one-minute start window');
   const op=one(row,'span.op','op'),desc=one(row,'span.description')||one(row,'span.name');
   let slot,typed=false,observed;
   if(op==='gen_ai.invoke_agent'){
     slot='root';check(attr(row,'action','string')===root.action,'root action differs');
     check(attr(row,'evidence_digest','string')===run.prompt_sha256,'prompt digest differs');
     const capture=archive.table.rows.find(([cid,p])=>cid===run.case_id&&p===run.policy);
     if(capture)check(span.startsWith(capture[2]),'span prefix differs from the screenshot');
   }else if(op==='gen_ai.chat'){
     slot='model';
     const model=one(row,'gen_ai.request.model')||String(desc||'').replace(/^chat /,'');
     check(model==='Qwen2.5-1.5B-Instruct-Q4_K_M','unexpected model');
     if(desc)check(desc==='chat '+model||desc===model,'model name and description differ');
     for(const [j,key]of ['input','output'].entries()){
       const k='gen_ai.usage.'+key+'_tokens';
       check(matches(one(row,k,'tag['+k+',number]'),run.tokens[j]),'token count differs');
     }
   }else if(op==='gen_ai.execute_tool'){
     const name=one(row,'gen_ai.tool.name')||String(desc||'').replace(/^execute_tool /,'');
     slot=Object.hasOwn(toolNames,name)?toolNames[name]:null;
     check(!!slot,'unrecognized warehouse tool');
     if(desc)check(desc==='execute_tool '+name||desc===name,'tool name and description differ');
     if(slot==='record')check(attr(row,'action','string')===root.action,'recorded action differs');
     else {
       const local=inputs.observations.find(k=>k.trace===trace&&k.tool===slot);
       check(local&&(!local.span||span===local.span),'span differs from the transcribed tool');
       const rev=attr(row,'observed_revision','number'),commit=attr(row,'commit_revision','number');
       const val=attr(row,'tool_value',slot==='stock'?'number':'boolean');
       const opposite=slot==='stock'?'boolean':'number';
       check(one(row,'tag[frankenstate.tool_value,'+opposite+']','tags[frankenstate.tool_value,'+opposite+']')===undefined,'contradictory value types');
       const fields=[[rev,local.observed_revision],[commit,local.commit_revision],[val,local.tool_value]];
       check(fields.every(([x,y])=>x===undefined||matches(x,y)),'read value or revision differs');
       typed=fields.every(([x])=>x!==undefined);
       if(typed){
         observed={trace,span,case_id:root.case_id,policy:root.policy,tool:slot,observed_revision:Number(rev),commit_revision:Number(commit),tool_value:slot==='stock'?Number(val):String(val)==='true',source:'sentry'};
       }
     }
   }else check(false,'unsupported span operation');
   if(!groups.has(trace))groups.set(trace,new Map());
   const group=groups.get(trace);check(!group.has(slot),'ambiguous repeated operation');group.set(slot,{span,trace,slot,typed,observed,at:stamp});
   ids.add(trace);
 }
 let complete=0,typed=0,rootCount=0;
 const projection={roots:[],observations:[]},entries=[];
 for(const [trace,g]of groups){
    if(g.has('root'))rootCount++;
    const all=slots.every(k=>g.has(k));
    if(all)complete++;
    if(all&&g.get('stock').typed&&g.get('approved').typed){
      typed++;const r=roots.get(trace);
      projection.roots.push({case_id:r.case_id,policy:r.policy,trace,action:r.action,source:'sentry',root_prefix:g.get('root').span.slice(0,8)});
      projection.observations.push(g.get('stock').observed,g.get('approved').observed);
    }
    for(const v of g.values())entries.push({trace,span:v.span,slot:v.slot,at:v.at,typed:v.typed});
 }
 const total=roots.size;
 return {rows:lines.length,distinct:ids.size,rootCount,complete,typed,total,unseen:total-ids.size,
    scope:'Compared with the supplied local archive. A matching file alone cannot certify its origin.',projection,entries};
}
if(typeof module!=='undefined'&&module.exports){
 module.exports=inspectExport;
 if(require.main===module) {
   try{
     const fs=require('node:fs');
     if(process.argv.length!==3)throw Error('Usage: node inspect.cjs path/to/export.jsonl');
     const src=fs.readFileSync(process.argv[2]);
     const log=require('./history.json');
     const a=inspectExport(src.toString('utf8'),log,require('./trace-inputs.json'));
     const result=a.typed?require('./witness.cjs').audit(a.projection,log,require('./diagnose.cjs')):[];
     console.log(JSON.stringify({...a,file_sha256:require('node:crypto').createHash('sha256').update(src).digest('hex'),diagnoses:result},null,2));
     if(a.typed!==a.total)process.exitCode=2;
   }catch(e){console.error(e.message);process.exitCode=1}
 }
}

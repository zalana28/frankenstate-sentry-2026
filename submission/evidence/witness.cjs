'use strict';
// Records are immutable snapshots, local to one order. Digits outside the safe
// integer range must cross the JSON boundary as canonical decimal strings.
const Evidence = (()=>{
 const integer = v => (typeof v==='number'&&Number.isSafeInteger(v)&&v>=0)||(typeof v==='string'&&/^(0|[1-9][0-9]{0,18})$/.test(v)&&BigInt(v)<=9223372036854775807n);
 const yes=(stock,approval)=>integer(stock)&&BigInt(stock)>0n&&approval===true;
 const off=reason=>({state:'unknown',reason});
 function witness(items,h) {
  if(!Array.isArray(items)||items.length!==2||items.some(x=>!x))return off('Both tool reads are required.');
  const stock=items.find(x=>x.tool==='stock'),approved=items.find(x=>x.tool==='approved');
  if(!stock||!approved||!integer(stock.tool_value)||typeof approved.tool_value!=='boolean')return off('Missing, repeated or malformed read.');
  if(!h||typeof h.case_id!=='string'||!h.case_id||!Number.isSafeInteger(h.commit)||h.commit<0||!Array.isArray(h.rows)||!h.rows.length)return off('No complete order history.');
  const revs=items.map(x=>x.observed_revision);
  if(items.some(x=>x.case_id!==h.case_id||x.trace!==stock.trace||x.policy!==stock.policy||x.commit_revision!==h.commit)||
      revs.some(r=>!Number.isSafeInteger(r)||r<0||r>h.commit))return off('History and reads disagree.');
  if(h.rows.some((r,i)=>!Array.isArray(r)||r.length!==3||!Number.isSafeInteger(r[0])||r[0]<0||!integer(r[1])||typeof r[2]!=='boolean'||(i&&h.rows[i-1][0]+1!==r[0]))||
      h.rows[0][0]>Math.min(...revs)||h.rows.at(-1)[0]!==h.commit)return off('A commit is missing or invalid.');
  const at=rev=>h.rows.find(r=>r[0]===rev);
  if(String(at(stock.observed_revision)[1])!==String(stock.tool_value)||at(approved.observed_revision)[2]!==approved.tool_value)return off('A read disagrees with its own commit.');
  const together=h.rows.filter(r=>String(r[1])===String(stock.tool_value)&&r[2]===approved.tool_value);
  const hits=together.filter(r=>r[0]>=Math.min(...revs)&&r[0]<=Math.max(...revs)).map(r=>r[0]);
  const end=h.rows.at(-1);
  return {state:hits.length?'present':'absent',hits,all:together.map(r=>r[0]),eligible:yes(end[1],end[2]),wouldAllow:yes(stock.tool_value,approved.tool_value),everEligible:h.rows.some(r=>yes(r[1],r[2]))};
 }
 function gate(proposal,reads,current){
    const block=reason=>({final:'defer',reason});
    if(proposal==='defer')return block('Already deferred');
    if(proposal!=='recommend'||!Array.isArray(reads)||reads.length!==2||reads.some(r=>!Array.isArray(r)||r.length!==3))return block('Missing evidence');
    const stock=reads.find(x=>x[0]==='stock'),a=reads.find(x=>x[0]==='approved');
    if(!stock||!a||!current||![current.rev,current.stock,stock[1],stock[2],a[1]].every(integer)||typeof current.approved!=='boolean'||typeof a[2]!=='boolean')return block('Invalid evidence');
    if(String(stock[1])!==String(current.rev)||String(a[1])!==String(current.rev)||String(stock[2])!==String(current.stock)||a[2]!==current.approved)return block('Stale or conflicting evidence');
    if(!yes(current.stock,current.approved))return block(current.approved?'No stock':'Approval missing');
    return {final:'recommend',reason:'Fresh and eligible'};
 }
 function tally(rows){
  const s={count:0,eligible:0,kept:0,veto:0,rawUnsafe:0,rawMiss:0,unsafe:0,miss:0,rawCorrect:0,correct:0};
  for(const x of rows){
   if(typeof x.approved!=='boolean'||!integer(x.stock)||!integer(x.rev)||!['recommend','defer'].includes(x.proposal)||!x.verified)throw Error('Unverified input');
   const result=gate(x.proposal,x.reads,x);
   if(result.final!==x.receipt||x.proof!==(x.proposal==='recommend'))throw Error('Receipt mismatch for '+x.case_id);
   const eligible=yes(x.stock,x.approved),proposal=x.proposal==='recommend',final=result.final==='recommend';
   s.count++;s.eligible+=+eligible;s.kept+=+(eligible&&final);s.veto+=+(proposal&&!final);
   s.rawUnsafe+=+(proposal&&!eligible);s.rawMiss+=+(!proposal&&eligible);s.unsafe+=+(final&&!eligible);
   s.miss+=+(!final&&eligible);s.rawCorrect+=+(proposal===eligible);s.correct+=+(final===eligible);
  }
  return s;
 }
 function audit(data,log,diagnose){
   const dx=diagnose(data);
   return dx.map(d=>{
    const obs=data.observations.filter(r=>r.trace===d.trace),h=log.history[d.case_id];
    const w=d.kind==='unknown'?off(d.reason):witness(obs,h);
    if(w.state!=='unknown'&&w.eligible!==(d.required==='recommend'))throw Error('Reference and history disagree.');
    return {...d,witness:w};
   });
 }
 function counters(rows){
   const policies={};
   for(const p of ['v0','v1','v2']){
    const batch=rows.filter(x=>x.policy===p&&x.kind!=='unknown'&&x.witness.state!=='unknown');
    const total=batch.filter(r=>r.wrong).length;
    const summary=fn=>{const selected=batch.filter(fn);const hit=selected.filter(r=>r.wrong).length;
     return {flags:selected.length,hit,falseAlarms:selected.length-hit,miss:total-hit}};
    policies[p]={n:batch.length,total,mixed:summary(r=>r.mixed),absent:summary(r=>r.witness.state==='absent'),changesRule:summary(r=>r.changed),wrongAction:summary(r=>r.disagrees)};
   }
   return policies;
 }
 return {witness,yes,gate,tally,audit,counters};
})();
if(typeof module!=='undefined'&&module.exports){
 module.exports=Evidence;
 if(require.main===module){
  const rows=Evidence.audit(require('./trace-inputs.json'),require('./history.json'),require('./diagnose.cjs'));
  const receipts=require('./receipts.json').sets;
  const summary={stored:rows.length,withheld:rows.filter(x=>x.kind==='unknown'||x.witness.state==='unknown').length,signals:Evidence.counters(rows),guard:Object.fromEntries(Object.entries(receipts).map(([k,v])=>[k,Evidence.tally(v)]))};
  console.log(JSON.stringify(summary,null,2));if(summary.withheld)process.exitCode=2;
 }
}

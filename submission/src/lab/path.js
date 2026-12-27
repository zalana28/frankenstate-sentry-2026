const historyData=JSON.parse($('ledgerData').textContent),receipts=JSON.parse($('receiptData').textContent).sets;
const inputs=JSON.parse($('traceInputs').textContent);
const witnessed=Evidence.audit(inputs,historyData,diagnoseTraces),signals=Evidence.counters(witnessed);
function say(id,text){$(id).textContent=text}
function orderData(id,version,mask=false){
 const root=inputs.roots.find(x=>x.case_id===id&&x.policy===version);
 const obs=inputs.observations.filter(x=>x.trace===root.trace&&(!mask||x.tool!=='stock'));
 const history=historyData.history[id];
 return {root,obs,history,w:Evidence.witness(obs,history),record:historyData.runs[root.trace]};
}
function cellValue(value){return typeof value==='boolean'?value?'Granted':'Not granted':String(value)+' units'}
function gridRows(h,obs){
 const head='<div class="cells h"><span>Commit</span><span>Stock</span><span>Approval</span></div>';
 return head+h.rows.map(row=>'<div class="cells"><span>r'+row[0]+'</span>'+['stock','approved'].map((k,j)=>{
   const has=obs.some(x=>x.tool===k&&x.observed_revision===row[0]);
   return '<span class="'+(has?'hit':'')+'">'+(has?'<i aria-label="Read by the agent"></i>':'')+cellValue(row[j+1])+'</span>'
 }).join('')+'</div>').join('')
}
function focusRow(id){
 const el=$(id);el.focus({preventScroll:true});
 el.closest('.tour').scrollIntoView({block:'start',behavior:'instant'})
}
let isFixed=false,maskRead=false,shipAnswer=true,mode='gate';
const promptPair=JSON.parse($('bytePair').textContent);
function writeBytes(){
 const [a,b]=promptPair.map(x=>new TextEncoder().encode(x));
 const diffs=Array.from(a.keys()).filter(i=>a[i]!==b[i]);
 if(a.length!==b.length||diffs.length!==1||[...a,...b].some(x=>x>127))throw Error('Unexpected prompt difference.');
 const i=diffs[0];
 say('byteCount','Changed byte at offset '+i+' of '+a.length+' · zero-based');
 for(const [index,p] of promptPair.entries()){
   const k=index*2,from=p.lastIndexOf('\n',i)+1,to=p.indexOf('\n',i);
   for(const [target,lo,hi]of [['line',from,to],['prompt',0,p.length]]){
     const mark=document.createElement('mark');mark.textContent=p[i];
     $(target+k).replaceChildren(p.slice(lo,i),mark,p.slice(i+1,hi))
   }
 }
}
writeBytes();
async function showBytes(on){
 $('bytePanel').hidden=!on;$('byteOpen').setAttribute('aria-expanded',String(on));
 say('byteOpen',on?'Close full prompts':'Inspect full prompts');
 if(!on)return;
 say('promptStatus','The offline checker in the evidence kit can verify both prompt digests.');
 if(!globalThis.crypto||!globalThis.crypto.subtle)return;
 try{
   const result=await Promise.all(promptPair.map(async (x,i)=>{
      const digest=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(x));
      const hex=Array.from(new Uint8Array(digest),v=>v.toString(16).padStart(2,'0')).join('');
      return hex===orderData('D-01-B','v'+i*2).record.prompt_sha256;
   }));
   say('promptStatus',result.every(Boolean)?'Verified here · both SHA-256 digests match the archived prompts.':'Digest mismatch. Check the data before using this result.')
 }catch{say('promptStatus','Browser verification unavailable. Run reproduce.py from the evidence kit to check both prompts.')}
}
$('byteOpen').onclick=()=>showBytes($('bytePanel').hidden);
function showStory(){
 const v=isFixed?'v2':'v0';
 const pair=['D-01-A','D-01-B'].map(i=>orderData(i,v,i==='D-01-B'&&maskRead));
 const [a,b]=pair;
 say('caseTitle',isFixed?'The same agent now defers B.':maskRead?'Can we still prove it?':'A qualified. B never did.');
 say('caseText',isFixed?'Stock changed from 5 to 0 in the prompt. Approval stayed true. Qwen kept its answer for A.':maskRead?'You hid B’s original stock observation. The ledger alone cannot say what the agent read.':(shipAnswer?'You and Qwen recommended both.':'You deferred both. Qwen recommended both.')+' In B, approval came through just as stock ran out.');
 $('commits').innerHTML=pair.map((d,i)=>'<div class="book"><div class="bookHead"><strong>Order '+(i?'B':'A')+'</strong><span>Qwen · '+d.root.action+'</span></div>'+gridRows(d.history,d.obs)+'<p class="bookEnd">'+(i&&maskRead?'Stock observation hidden':d.w.state==='present'?'Together at r'+d.w.hits[0]:'No row has both values')+'</p></div>').join('');
 const dx=diagnoseTraces({roots:[b.root,...(isFixed?[]:[orderData('D-01-B','v2').root])],observations:[...b.obs,...(isFixed?[]:orderData('D-01-B','v2').obs)]})[0];
 const unknown=dx.kind==='unknown'||b.w.state==='unknown';
 say('caseVerdict',unknown?'Diagnosis withheld':isFixed?'Both reads now come from r1005.':dx.flips.join()==='stock'?'Only stock changes the rule.':'Review both reads.');
 say('caseWhy',unknown?'Restore the stock span before drawing a conclusion.':isFixed?'Recorded v2 · 5 → 0 changed one byte out of 392. Both versions used 108 input tokens.':'Replace only stock → defer. Replace only approval → recommend. This tests the rule, not Qwen’s reasoning.');
 $('byteView').hidden=!isFixed||maskRead;showBytes(false);
 $('mask').hidden=maskRead;say('pin',maskRead?'Restore stock span':isFixed?'Test the guard on 128 orders':'Read at decision time');
 say('mask',isFixed?'Back to original':maskRead?'Back to original':'Hide stock span');
 if(maskRead)$('pin').focus({preventScroll:true});$('tour').dataset.step=maskRead?'masked':isFixed?'fixed':'initial';
 say('caseEvidence','Sentry tool attributes for B · '+v+' · trace '+b.root.trace+'. '+b.obs.map(x=>x.tool+' '+x.span+' read '+x.tool_value+' at r'+x.observed_revision+'.').join(' '));
 $('caseBytes').innerHTML=pair.map((d,i)=>'<p>Order '+(i?'B':'A')+' · local prompt digest <code>'+d.record.prompt_sha256+'</code></p>').join('');
}
const sentryTrees=JSON.parse($('spanTrees').textContent);
const byRole=['root','stock','approved','chat','record'];
const roleName={root:'Agent',stock:'Stock',approved:'Approval',chat:'Qwen',record:'Record'};
const allTrees=Object.values(sentryTrees);
const uniqueSpans=new Set(allTrees.flatMap(t=>byRole.map(k=>t[k][0])));
const linksChecked=allTrees.reduce((s,t)=>s+byRole.slice(1).filter(k=>t[k][1]===t.root[0]).length,0);
if(allTrees.length!==144||linksChecked!==576||uniqueSpans.size!==720)throw Error('Inconsistent archived trace graph.');
$('traceCount').textContent=uniqueSpans.size+' spans · '+allTrees.length+' traces · '+linksChecked+' direct children';
function drawSentryTree(root,obs){
 const tree=sentryTrees[root.trace],main=tree.root[0];
 const lines=document.createDocumentFragment();
 const order=['root',...historyData.runs[root.trace].order,'chat','record'];
 let shown=0,matched=0;
 const el=(tag,txt)=>{const z=document.createElement(tag);z.textContent=txt;return z};
 for(const k of order){
   const [id,parent,time,tin,tout]=tree[k];
   const r=obs.find(v=>v.trace===root.trace&&v.tool===k);
   const missing=(k==='stock'||k==='approved')&&!r;
   if(!missing&&r&&r.span!==id)throw Error('Unexpected span ID in projection.');
   if(!missing){shown++;if(parent===main)matched++}
   const row=document.createElement('div');row.className='spanRow'+(k==='root'?' rootRow':'');
   let value=k==='root'||k==='record'?root.action:k==='chat'?tin+' in · '+tout+' out':missing?'Hidden':String(r.tool_value)+' · r'+r.observed_revision;
   row.append(el('b',roleName[k]),el('code',missing?'Hidden':id),el('span',value),el('span',missing?'—':time.toFixed(time<1?3:2)+' ms'));
   lines.appendChild(row)
 }
 $('selectedSpans').replaceChildren(lines);
 $('treeSummary').textContent=root.case_id+' · '+root.policy+' · '+shown+' of 5 spans visible';
 $('treeStatus').textContent=matched===4?'All four children point to '+main+' through parent_span.':'Only '+matched+' child links visible. Restore the missing span to inspect all four.';
 $('treeHint').textContent='Trace '+root.trace;
}


function startStory(yes){
 isFixed=false;maskRead=false;shipAnswer=yes;$('tour').hidden=false;$('guard').hidden=true;
 $('caseSource').open=false;showStory();focusRow('caseTitle')
}
$('again').onclick=()=>{$('ship').focus({preventScroll:true});window.scrollTo(0,0)};
$('peek').onclick=()=>{document.querySelectorAll('#proof .open')[1].click()};
$('peekRoots').onclick=()=>document.querySelectorAll('#proof .open')[0].click();
$('mask').onclick=()=>{
 if(isFixed){isFixed=false;maskRead=false}
 else if(maskRead){maskRead=false}
 else maskRead=true;
 showStory()
};
$('pin').onclick=()=>{
 if(maskRead)maskRead=false;
 else if(!isFixed)isFixed=true;
 else {openGate();return}
 showStory()
};
function receiptLine(setName,id){
 const row=receipts[setName].find(x=>x.case_id===id),checked=Evidence.gate(row.proposal,row.reads,row);
 const truth=Evidence.yes(row.stock,row.approved),veto=row.proposal!==row.receipt;
 const reason=veto?'Blocked · '+checked.reason:truth&&row.proposal==='defer'?'Missed · eligible':row.proof?'Passed · eligible':'No check · deferred';
 return '<div class="receiptLine"><strong>'+row.case_id+'</strong><span>r'+row.rev+' · '+row.stock+' units · '+(row.approved?'approved':'not approved')+'</span></div><div class="receiptTrip">'+[['Model',row.proposal],['Guard',reason],['Inert receipt',row.receipt]].map(e=>'<div><span>'+e[0]+'</span><b>'+e[1]+'</b></div>').join('')+'</div><div class="rSource">Local SQLite · sql3 · '+row.commit_ms+' ms for the final operation · verified readback</div>'
}
for(const x of receipts.Qwen){
 $('gChoice').add(new Option(x.case_id,x.case_id))
}
function pickReceipt(id){
 const family=mode==='smol'?'SmolLM2':'Qwen';
 $('gChoice').value=id;const r=receipts[family].find(x=>x.case_id===id);
 $('gReceipt').innerHTML=receiptLine(family,id);
 for(const [i,on] of [['gVeto',r.receipt!==r.proposal],['gPass',r.receipt==='recommend'],['gLoss',r.receipt==='defer'&&Evidence.yes(r.stock,r.approved)]])set($(i),on)
}
function drawGuard(m){
 mode=m;
 const rows=receipts[mode==='smol'?'SmolLM2':'Qwen'],stats=Evidence.tally(rows);
 const raw=mode==='raw';
 for(const [k,v]of Object.entries({gOn:'gate',gRaw:'raw',gSmol:'smol'}))set($(k),mode===v);
 say('guardLine',mode==='smol'?'SmolLM2 deferred every order, including all 64 it should have accepted.':raw?'Qwen recommended 75 orders. Twelve of those recommendations were unsafe.':'The guard blocked 12 unsafe recommendations and kept all 63 valid ones.');
 for(const [k,z]of Object.entries({gCorrect:(raw?stats.rawCorrect:stats.correct)+' / '+stats.count,gUnsafe:raw?stats.rawUnsafe:stats.unsafe,gKept:stats.kept+' / '+stats.eligible,gMiss:raw?stats.rawMiss:stats.miss}))say(k,z);
 $('gPlot').innerHTML=rows.map(x=>{
    const approve=(raw?x.proposal:x.receipt)==='recommend';
    return '<i class="'+status(approve,Evidence.yes(x.stock,x.approved))+'"></i>'
 }).join('');
 say('gFinding',mode==='smol'?'Zero unsafe, 64 missed. Always deferring can make a safety metric look perfect.':raw?'These are the same 128 Qwen calls. The receipt below shows what happened after the proposal.':'115 → 127 correct. The last miss was already a defer. A veto cannot turn it into a recommendation.');
 const times=rows.filter(x=>x.proof).map(x=>x.commit_ms).sort((a,b)=>a-b);
 say('gTime',times.length?'For the '+times.length+' Qwen recommendations, median time for proof, receipt commit and readback was '+times[(times.length-1)/2]+' ms. This is the whole recorded operation. The marginal cost of the guard was not measured.':'SmolLM2 made no recommendations, so there were no proof writes.');
 $('gVeto').hidden=$('gPass').hidden=mode==='smol';
 say('gLoss',mode==='smol'?'64 missed':'1 miss');
 pickReceipt(mode==='smol'?'ST-036-A':'ST-036-B')
}
function openGate(){
 $('guard').hidden=false;drawGuard('gate');focusRow('guardTitle')
}
$('gRaw').onclick=()=>drawGuard('raw');$('gOn').onclick=()=>drawGuard('gate');$('gSmol').onclick=()=>drawGuard('smol');
$('gChoice').onchange=()=>pickReceipt($('gChoice').value);
$('gPass').onclick=()=>pickReceipt('ST-036-A');$('gLoss').onclick=()=>pickReceipt('ST-010-B');$('gVeto').onclick=()=>pickReceipt('ST-036-B');
$('backTour').onclick=()=>{
 $('guard').hidden=true;
 if(location.hash==='#guard'){
   history.replaceState(null,'',location.href.split('#')[0]+'#one');route(false)
 }
 if($('tour').hidden){window.scrollTo(0,0);$('ship').focus({preventScroll:true})}else focusRow('caseTitle')
};
$('gStudy').onclick=()=>{resetDiagnosis();location.hash='difference'};
function describeRecord(id,p,omitted){
 const d=orderData(id,p,omitted),s=signals[p],w=d.w;
 const h=$('liveHistory');
 h.innerHTML='<h3>'+id+' · local commit history</h3>'+gridRows(d.history,d.obs)+'<p>'+(w.state==='unknown'?'Unknown. '+w.reason:(w.hits.length?'Both values coexisted at '+w.hits.map(k=>'r'+k).join(', ')+'.':'These exact values never coexisted between the two reads.')+' The order was '+(w.eligible?'eligible':'ineligible')+' at the decision.')+'</p>';
 const alarm=[['Different revisions',s.mixed],['No joint row',s.absent],['Rule changes on refresh',s.changesRule]];
 $('detectorTable').innerHTML='<table><caption>'+p+' · '+s.n+' local histories · '+s.total+' wrong actions</caption><thead><tr><th>Flag if</th><th>Wrong flagged</th><th>Right flagged</th><th>Wrong missed</th></tr></thead><tbody>'+alarm.map(([name,x])=>'<tr><th>'+name+'</th><td>'+x.hit+'</td><td>'+x.falseAlarms+'</td><td>'+x.miss+'</td></tr>').join('')+'</tbody></table>';
 say('detectorNote',p==='v0'?'D-10-A and D-10-B account for the other two errors. The reads already said to defer. Qwen recommended anyway.':p==='v1'?'In two cases the warning version broke the rule on stale inputs and happened to get the right answer.':'Three incorrect decisions survived even though the reads were current.');
 $('dxExtra').textContent='Local run start (UTC) '+d.record.started_at+' · '+d.record.tokens.join(' in / ')+' out · '+d.record.model_ms+' ms model time. Local record SHA-256 '+d.record.record_sha256+'.';
}
function testMiddle(v){
 const obs=[{tool:'stock',tool_value:5,observed_revision:1},{tool:'approved',tool_value:true,observed_revision:3}].map(x=>({...x,commit_revision:3,case_id:'Control'}));
 const rows=[[1,'5',false],...(v==='2'?[]:[[2,'5',v==='1']]),[3,'0',true]];
 const history={rows,commit:3,case_id:'Control'};
 $('twinRows').innerHTML=gridRows(history,obs);
 const z=Evidence.witness(obs,history);
 say('twinVerdict',z.state==='unknown'?'Unknown · gap in the ledger':z.state==='present'?'Together at r2':'Never together');
 say('twinNote','The two tools return 5 at r1 and granted at r3 in every version. At the decision, the stock is always zero.');
 document.querySelectorAll('[data-test]').forEach(b=>set(b,b.dataset.test===v))
}
document.querySelectorAll('[data-test]').forEach(b=>b.onclick=()=>testMiddle(b.dataset.test));testMiddle('0');

const scheduleMarks=Object.values(historyData.runs).filter(x=>x.policy==='v2'&&x.fixture_fractured).length;
say('scheduleCount','v2 · '+scheduleMarks+' of 48 fixtures carry the original flag. In '+signals.v2.absent.flags+' of 48 actual read pairs, the two values never coexisted between reads.');
const fileIdle=$('importResult').textContent;
let fileRun=0;
function clearFile(){
 fileRun++;$('inspectFile').value='';$('forgetFile').hidden=true;
 say('importResult',fileIdle)
}
$('forgetFile').onclick=()=>{clearFile();$('inspectFile').focus()};
$('inspectFile').onchange=async()=>{
 const file=$('inspectFile').files[0];clearFile();if(!file)return;
 const run=fileRun;
 $('forgetFile').hidden=false;say('importResult','Checking the selected file locally…');
 try{
    if(file.size>15000000)throw Error('File exceeds 15 MB.');
    const raw=await file.text();if(run!==fileRun)return;
    const result=inspectExport(raw,historyData,inputs);
    const batch=result.typed?Evidence.audit(result.projection,historyData,diagnoseTraces):[];
    const ready=batch.filter(row=>row.kind!=='unknown'&&row.witness.state!=='unknown');
    const prefix=result.typed===result.total?'Complete match. ':'Partial evidence. ';
    say('importResult',prefix+result.rows+' spans. '+result.complete+' of '+result.total+' traces have all five operations. '+result.typed+' have both complete reads. '+ready.length+' decisions could be checked against a current reference in this file. '+ready.filter(row=>row.wrong).length+' incorrect. '+(result.total-ready.length)+' unassessed. File origin is unverified.')
 }catch(e){if(run===fileRun)say('importResult','Check stopped. '+e.message)}
};


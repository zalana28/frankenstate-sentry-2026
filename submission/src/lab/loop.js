const loopRuns=JSON.parse($('loopData').textContent);
const loopNames=[['live0','Separate reads'],['live1','Read together'],['live2','Check at commit'],['live3','Check + read again'],['live4','Same, stock first']];
const loopNotes={
 live0:'The original failure on new orders. Each fact was true when it was read.',
 live1:'A consistent snapshot can still go stale before the write.',
 live2:'The check stops every unsafe recommendation. Without a retry, 24 good orders are missed.',
 live3:'Changed facts trigger a fresh read and a new model call. The check also blocked seven wrong recommendations made on current facts.',
 live4:'Same score with stock always listed first. The check had no wrong recommendation left to block.'};
let loopPolicy='live3',loopCase='';
const loopState=r=>r.correct?'good':r.unsafe?'bad':'wait';
const factsText=s=>s.stock+' in stock, '+(s.approved?'approved':'not approved');
function drawLoop(){
 const rows=loopRuns.filter(r=>r.policy===loopPolicy),count=k=>rows.filter(r=>loopState(r)===k).length;
 document.querySelectorAll('#loopPick button').forEach(b=>set(b,b.dataset.live===loopPolicy));
 $('lRight').textContent=count('good');$('lUnsafe').textContent=count('bad');$('lMissed').textContent=count('wait');
 const times=rows.map(r=>r.run_ms).sort((a,b)=>a-b);
 $('lCalls').textContent=rows.reduce((n,r)=>n+r.steps.length,0)+' model calls';
 $('lTime').textContent='Median run '+((times[31]+times[32])/2000).toFixed(1)+' s';
 $('lFinding').textContent=loopNotes[loopPolicy];
 $('lPlot').replaceChildren(...rows.map(r=>{
  const b=document.createElement('button');b.className=loopState(r);set(b,r.id===loopCase);
  b.title=r.id+' · '+label[loopState(r)];b.setAttribute('aria-label',b.title);
  b.onclick=()=>{loopCase=r.id;drawLoop();$('lPlot').children[rows.indexOf(r)].focus()};return b}));
 const r=rows.find(x=>x.id===loopCase),list=document.createElement('ol');
 r.steps.forEach(s=>{
  const li=document.createElement('li');
  const end=s.recorded===null?'The facts had changed by the write. Read again.':
   s.reason==='facts_changed'?'The facts had changed by the write. Recorded '+s.recorded+'.':
   s.reason==='not_eligible'?'The check blocked it. Recorded '+s.recorded+'.':'Recorded '+s.recorded+'.';
  li.textContent='Read '+factsText(s.seen)+'. Qwen said '+s.proposal+'. '+end;list.append(li)});
 const head=document.createElement('strong');
 head.textContent=r.id+' · '+label[loopState(r)]+' · final row: '+factsText(r.final);
 $('lReplay').replaceChildren(head,list);
}
function resetLoop(){loopPolicy='live3';loopCase=loopRuns.find(r=>r.family==='never_joint').id;drawLoop()}
for(const [k,name]of loopNames){
 const b=document.createElement('button');b.textContent=name;b.dataset.live=k;b.onclick=()=>{loopPolicy=k;drawLoop()};$('loopPick').append(b)
}
resetLoop();

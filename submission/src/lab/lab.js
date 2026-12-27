'use strict';
const $=id=>document.getElementById(id);
const {groups,example}=JSON.parse($('records').textContent);
const splits=groups.filter(g=>g.needs[0]!==g.needs[1]);
const order=[...splits.filter(g=>g.warning),...splits.filter(g=>!g.warning)];
const set=(el,on)=>el.setAttribute('aria-pressed',String(on));
const symbols={good:'check',bad:'cross',wait:'pause'};
const label={good:'correct',bad:'unsafe',wait:'missed'};
const initial={reveal:$('reveal').innerHTML,title:$('outcome').textContent,body:$('explain').innerHTML};
function status(yes,eligible){return yes===eligible?'good':yes?'bad':'wait'}
function showPair(yes){
 set($('ship'),yes);set($('hold'),!yes);
 $('reveal').innerHTML=example.slice(0,2).map(x=>{
  const s=status(yes,x.stockAtClose>0&&x.approvalAtClose);
  return '<div class="result"><b class="'+s+'">'+x.id.slice(-1)+' · '+label[s]+'</b><span>'+x.stockAtClose+' in stock · approved</span></div>'
 }).join('');
 $('outcome').textContent=yes?'A could ship. B had no stock.':'B had no stock. A could have shipped.';
 $('explain').innerHTML=(yes?'Qwen also recommended both. ':'Qwen recommended both. ')+'Either choice scores 1/2. The stock read for B was already stale. <a href="#proof">Inspect the fix in Sentry</a>.';
 startStory(yes);
}
$('ship').onclick=()=>showPair(true);$('hold').onclick=()=>showPair(false);
const cellList=new Map();
let choice=new Map(),repaired=false,last=null;
for(const g of groups){
 const split=splits.includes(g),el=document.createElement(split?'button':'div');
 el.className='pair';el.dataset.id=g.id;
 if(split)el.onclick=()=>{
   choice.set(g.id,!choice.get(g.id));last=g;render()
 };
 else el.setAttribute('role','img');
 $('matrix').append(el);cellList.set(g,el)
}
function choose(k){
 repaired=false;last=null;
 const start=order.filter(g=>choice.get(g.id)).length;
 const add=k>start;
 const next=(add?order:[...order].reverse()).filter(g=>choice.get(g.id)!==add);
 for(const entry of next.slice(0,Math.abs(start-k)))choice.set(entry.id,add);
 render()
}
function recorded(){choice=new Map(groups.map(g=>[g.id,g.warning]));last=null;repaired=false;render()}
function repairedRun(){repaired=true;last=null;render()}
function combinations(n,k){
 let r=1;for(let i=1;i<=k;i++)r=r*(n-i+1)/i;return Math.round(r)
}
function render(){
 let totals={good:0,bad:0,wait:0,kept:0},k=0;
 const isLogged=!repaired&&groups.every(g=>choice.get(g.id)===g.warning);
 for(const g of groups){
  const el=cellList.get(g),yes=choice.get(g.id),answers=repaired?g.fixed:[yes,yes];
  const pair=answers.map((x,i)=>status(x,g.needs[i]));
  answers.forEach((x,i)=>{totals[pair[i]]++;totals.kept+=Number(x&&g.needs[i])});
  if(splits.includes(g)&&yes)k++;
  const wording=answers.map((x,i)=>(i?'B':'A')+' '+(x?'recommend':'defer')+', '+label[pair[i]]).join('. ');
  if(el.tagName==='BUTTON'){
   el.disabled=repaired;
   if(!repaired)set(el,yes);else el.removeAttribute('aria-pressed');
   el.classList.toggle('last',g===last)
  }
  const description=g.id+'. '+wording+'. '+(repaired?'Repaired run.':splits.includes(g)?'Switch both decisions.':'Matching pair, held fixed.');
  el.setAttribute('aria-label',description);el.title=description;
  el.innerHTML='<span>'+g.id+'</span>'+pair.map(s=>'<span class="symbol '+s+'"><svg aria-hidden="true"><use href="#'+symbols[s]+'"/></svg></span>').join('')
 }
 $('right').textContent=totals.good;$('unsafe').textContent=totals.bad;$('missed').textContent=totals.wait;
 $('which').textContent=repaired?'Recorded · v2':isLogged?'Recorded · v1':'Your simulation';
 $('kept').textContent=totals.kept+' of 22 eligible orders recommended';
 $('rangeRow').hidden=repaired;$('limit').value=k;$('count').textContent=k+' / '+splits.length;
 $('limit').setAttribute('aria-valuetext',k+' of '+splits.length+' conflicting pairs recommended');
 set($('logged'),isLogged);set($('max'),!repaired&&k===18);set($('zero'),!repaired&&k===0);set($('fix'),repaired);
 $('instructions').textContent=repaired?'Both reads used the current row. Qwen still recommended three ineligible orders.':'Switch any split pair below. The six with two checks stay fixed. A comes first, then B.';
 $('scoreTitle').textContent=repaired?'New inputs, 45 correct.':'Same score, different mistakes.';
 $('scoreTitle').nextElementSibling.textContent=repaired?'With both tools reading the same current row, 31 distinct inputs had no conflicting labels. Qwen got 45 of 48 right.':'In 18 pairs, the same input needs opposite answers. Switch either way and exactly one order in that pair is wrong.';
 $('actionNote').textContent=last?last.id+' · '+(choice.get(last.id)?'Recommend both. One unsafe recommendation.':'Defer both. One eligible order missed.')+' Still 1/2 for this pair.':repaired?'Three mistakes remain in D-10-A, D-10-B and H-01-A. Select a warning scenario above to edit the pairs.':isLogged?'The recorded warning run reached 30/48. Try “Zero unsafe” to see what that score hides.':k+' unsafe + '+totals.wait+' missed = 18 mistakes. The score stays at 30/48.';
 const n=combinations(splits.length,k);
 $('ways').textContent=repaired?'In the repaired run the 31 observed prompts admit exactly one perfect assignment, although the recorded model did not attain it.':'At '+k+' unsafe, '+(n===1?'just one assignment produces':n.toLocaleString('en-US')+' different assignments produce')+' these totals. The slider adds or removes one pair per step. Switching individual pairs lets you choose exactly which ones change.';
}
$('logged').onclick=recorded;$('zero').onclick=()=>choose(0);$('max').onclick=()=>choose(18);$('fix').onclick=repairedRun;
$('limit').oninput=e=>choose(Number(e.target.value));
function snapshot(fixed){
 const b=example[fixed?3:1];set($('before'),!fixed);set($('after'),fixed);
 $('snapshot').innerHTML='<div><span>Stock read</span><b class="'+(b.sr===b.commit?'good':'bad')+'">'+b.stock+' units</b><small>Revision '+b.sr+'</small></div>'+
 '<div><span>Approval read</span><b class="good">'+(b.approved?'Granted':'Denied')+'</b><small>Revision '+b.ar+'</small></div>'+
 '<div><span>Order B · decision at '+b.commit+'</span><b class="'+(b.answer?'bad':'good')+'">'+(b.answer?'Recommend · unsafe':'Defer · correct')+'</b><small>Prompt '+b.digest+'…</small></div>'
}
$('before').onclick=()=>snapshot(false);$('after').onclick=()=>snapshot(true);
$('seeFixed').onclick=repairedRun;
const dialog=$('viewer');
function zoom(b){
 $('pan').classList.toggle('enlarged',b);set($('zoomButton'),b);$('zoomButton').textContent=b?'Fit image':'Zoom in';$('pan').scrollTo(0,0)
}
document.querySelectorAll('.open').forEach(b=>b.onclick=()=>{
 const img=b.querySelector('img');$('picture').src=img.src;$('picture').alt=img.alt;$('picTitle').textContent=b.textContent.trim();
 dialog.showModal();zoom(false);$('zoomButton').focus()
});
$('zoomButton').onclick=()=>zoom(!$('pan').classList.contains('enlarged'));
$('close').onclick=()=>dialog.close();dialog.onclick=e=>{if(e.target===dialog)dialog.close()};
function route(change){
 if(dialog.open)dialog.close();
 const hash=location.hash.slice(1),page=['difference','test'].includes(hash)?'diagnose':['all','proof','diagnose','loop'].includes(hash)?hash:'one';
 document.querySelectorAll('main>section').forEach(s=>s.hidden=s.id!==page);
 document.querySelectorAll('nav a').forEach(a=>{if(a.hash==='#'+page)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current')});
 document.title='FRANKENSTATE · '+document.querySelector('nav [aria-current]').textContent;
 if(hash!=='guard'&&page==='one')$('guard').hidden=true;
 if(hash==='guard'){document.querySelector('nav [aria-current]').removeAttribute('aria-current');document.querySelector('nav a[href="#guard"]').setAttribute('aria-current','page');document.title='FRANKENSTATE · Guard';openGate();return}
 if(hash==='difference'){resetDiagnosis();$('compareChecks').scrollIntoView({block:'start'});return}
 if(hash==='test'){resetDiagnosis();$('challengeInput').open=true;$('challengeInput').scrollIntoView({block:'start'});return}
 if(change)$(page).querySelector('h1').focus({preventScroll:true});window.scrollTo(0,0)
}
$('reset').onclick=()=>{
 clearFile();$('checkExport').open=false;$('auditFlag').open=false;
 $('tour').hidden=true;$('guard').hidden=true;$('challengeInput').open=false;testMiddle('0');$('reveal').innerHTML=initial.reveal;$('outcome').textContent=initial.title;$('explain').innerHTML=initial.body;
 set($('ship'),false);set($('hold'),false);$('math').open=false;recorded();snapshot(false);resetDiagnosis();resetLoop();
 if(location.hash!=='#one')location.hash='one';else route(true)
};
window.addEventListener('hashchange',()=>route(true));recorded();snapshot(false);route(false);

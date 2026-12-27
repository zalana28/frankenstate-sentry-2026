function startDiagnosis(){
 const source=JSON.parse($('traceInputs').textContent);
 const results=diagnoseTraces(source);
 const select=$('dxCase'),format=key=>key==='approved'?'Approval':'Stock';
 const readable=value=>typeof value==='boolean'?(value?'Granted':'Denied'):value+' units';
 const uniqueCases=[...new Set(source.roots.map(r=>r.case_id))].sort();
 for(const id of uniqueCases)select.add(new Option(id,id));
 let policy='v0',omitted=false;
 const all=(q)=>Array.from(document.querySelectorAll(q));
 const txt=(k,s)=>$(k).textContent=s;
 const rootOf=(id,p)=>source.roots.find(t=>t.case_id===id&&t.policy===p);
 const reads=t=>source.observations.filter(x=>x.trace===t.trace);
 const summary={input:'Input reversed the rule',decision:'Action broke the rule',offset:'Errors cancelled',unchanged:'Old read, same outcome',consistent:'Current and correct',unknown:'Insufficient evidence'};
 function explain(x){
   if(x.kind==='unknown')return ['Diagnosis withheld',x.reason+' A read pair is required to identify the decisive substitution.','Restore the missing evidence before assigning a cause.'];
   const fresh=x.old.length?(x.mixed?'The reads came from different revisions. ':'Both reads agree on an old revision. '):'Both reads match the decision revision. ';
   const info='Qwen chose “'+x.action+'”. The rule on current values says “'+x.required+'”.';
   if(x.kind==='input'){
     const title=x.flips.length===2?'Either read alone flips the rule.':x.flips.length===1?'Only '+format(x.flips[0]).toLowerCase()+' flips the rule.':'Both values must change together.';
     return [title,fresh+info,x.flips.length===2?'Read both fields from one current snapshot. Either substitution blocks this recommendation.':'Read both fields from the decision revision. Recheck eligibility before writing.']
   }
   if(x.kind==='decision')return [x.old.length?'The reads already supported the right answer.':'Current reads, wrong action.',fresh+info,'Inspect the decision step. Refreshing the values alone does not change the rule. Enforce eligibility at the write.'];
   if(x.kind==='offset')return ['Two errors cancelled out.',fresh+'The displayed values say “'+x.shown+'”, but Qwen chose “'+x.action+'”. That happens to match the current row.','Keep this as a regression case. A correct final answer can hide inconsistent reads.'];
   if(x.kind==='unchanged')return ['An old read, but the same verdict.',fresh+info,'Refresh the snapshot. The revision mismatch by itself does not explain a wrong decision here.'];
   return ['The decision matches current evidence.',fresh+info,'No conflict found for this order. Keep the transaction check in place.'];
 }
 function pairDetails(roots,observations){
    const part=document.createDocumentFragment();
    for(const r of roots){
     const h=document.createElement('h3');h.textContent=r.case_id+' · '+r.policy+' · '+'Sentry';part.appendChild(h);
     const p=document.createElement('code');
     p.textContent='Trace '+r.trace+'\nRoot action '+r.action+' · span '+sentryTrees[r.trace].root[0];
     for(const o of observations.filter(y=>y.trace===r.trace)){
       p.textContent+='\nwarehouse.read_'+o.tool+(o.span?' · '+o.span:'')+'\n  tool_value '+o.tool_value+' · observed_revision '+o.observed_revision+' · commit_revision '+o.commit_revision
     }
     part.appendChild(p)
    }
    $('dxFields').replaceChildren(part)
 }
 function show(){
   const id=select.value,root=rootOf(id,policy),ref=rootOf(id,'v2');
   const roots=root===ref?[root]:[root,ref];
   const list=roots.flatMap(reads).filter(x=>!(omitted&&x.trace===root.trace&&x.tool==='stock'));
   const x=diagnoseTraces({roots,observations:list})[0];
   const rated=x.kind!=='unknown';
   const [title,reason,tip]=explain(x);
   $('dxReport').dataset.kind=x.kind;
   txt('dxSource',id+' · '+policy+' · Sentry export');
   txt('dxRev',rated?'Decision revision '+x.commit:'Evidence test');
   txt('dxVerdict',title);txt('dxReason',reason);txt('dxTip',tip);
   txt('dxOmit',omitted?'Restore stock span':'Hide stock span');set($('dxOmit'),omitted);
   const grid=$('dxGrid');grid.replaceChildren();
   function cell(text,style,tag='div'){
    const node=document.createElement(tag);node.className=style;node.textContent=text;grid.appendChild(node)
   }
   const compare=ref!==root;
   grid.classList.toggle('single',!compare);
   cell('Tool','dx-label');cell('Observed · '+policy,'dx-label');
   if(compare){cell('Current · v2','dx-label');cell('Replace this alone','dx-label')}
   else cell('Freshness','dx-label');
   for(const k of ['stock','approved']){
     const val=(r)=>list.find(s=>s.trace===r.trace&&s.tool===k);
     const entry=val(root),other=val(ref);
     const describe=e=>e?readable(e.tool_value)+' · r'+e.observed_revision:'Missing';
     cell(format(k),'dx-label tool');
     cell(describe(entry),entry&&entry.observed_revision===entry.commit_revision?'':'wait');
     if(compare){
       cell(describe(other),'');
       cell(!rated?'Unknown':x.swap[k]+(x.flips.includes(k)?' · flips':' · unchanged'),!rated?'wait':x.flips.includes(k)?'good':'')
     }else cell(entry?'Current':'Unknown',entry?'good':'wait');
   }
   drawSentryTree(root,list);pairDetails(roots,list);describeRecord(id,policy,omitted);
   $('dxEvidence').textContent=id==='D-01-B'&&policy!=='v1'?'Inspect the Sentry screenshots →':'See the D-01-B example in Sentry →';
   const batch=results.filter(t=>t.policy===policy);
   const mixed=batch.filter(t=>t.mixed),wrong=batch.filter(t=>t.wrong);
   txt('dxBatchTitle','All '+batch.length+' orders · '+policy+' · complete records');
   txt('dxBatchText',mixed.length?mixed.length+' runs mixed revisions. '+mixed.filter(t=>t.wrong).length+' were wrong and '+mixed.filter(t=>!t.wrong).length+' were correct. A mixed-only alert missed '+wrong.filter(t=>!t.mixed).length+' other errors.':'All reads were current. The model still made '+wrong.length+' wrong decisions.');
   const dest=$('dxTotals');dest.replaceChildren();
   for(const [kind,meaning]of Object.entries(summary)){
     const rows=batch.filter(q=>q.kind===kind);
     if(rows.length===0)continue;
     const b=document.createElement('button'),num=document.createElement('b');
     b.dataset.kind=kind;num.textContent=rows.length;b.append(num,meaning);b.onclick=()=>pick(rows[0].case_id,policy,true);
     dest.append(b)
   }
   const changed=batch.filter(t=>t.kind==='input');
   const n=k=>changed.filter(t=>t.flips.join(',')===k).length;
   txt('dxSummary',changed.length?'Of '+changed.length+' wrong decisions where the reads changed the rule, stock alone was decisive in '+n('stock')+', approval alone in '+n('approved')+', and either change was sufficient in '+n('stock,approved')+'. Select a group to see its first case.':'Select a group to inspect its first case. The v2 check uses each run’s own current reads.');
   all('[data-policy]').forEach(b=>set(b,b.dataset.policy===policy));
   all('[data-case]').forEach(b=>set(b,b.dataset.run===policy&&b.dataset.case===id));
 }
 function pick(id,p,focus=false){
   select.value=id;policy=p;omitted=false;show();
   if(focus){select.focus({preventScroll:true});document.querySelector('.dx-choices').scrollIntoView({block:'start'})}
 }
 all("[data-see]").forEach(b=>b.onclick=()=>pick(b.dataset.see,"v0",true));
 select.onchange=()=>pick(select.value,policy);
 all('[data-policy]').forEach(b=>b.onclick=()=>pick(select.value,b.dataset.policy));
 all('[data-case]').forEach(b=>b.onclick=()=>pick(b.dataset.case,b.dataset.run,true));
 $('dxOmit').onclick=()=>{omitted=!omitted;show()};
 $('dxNext').onclick=()=>{
   const flagged=results.filter(x=>x.policy===policy&&x.wrong).map(x=>x.case_id).sort();
   pick(flagged.find(id=>id>select.value)||flagged[0],policy,true)
 };
 const download=(name,content)=>{
   const url=URL.createObjectURL(new Blob([content],{type:'text/plain;charset=utf-8'}));
   const a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),3000)
 };
 $('dxGetData').onclick=()=>download('trace-inputs.json',$('traceInputs').textContent);
 $('dxGetCode').onclick=()=>download('diagnose.cjs',$('dxCore').textContent);
 function reset(){pick('D-01-B','v0');$('dxTrace').open=false}
 $('treeShortcut').onclick=reset;
 $('dxHome').onclick=reset;
 reset();return reset
}
const resetDiagnosis=startDiagnosis();

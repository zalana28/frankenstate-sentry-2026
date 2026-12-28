(()=>{
 const h=d.holdout, options=$("holdFilter"), pick=$("holdCase");
 const families={restock:"Restock",permission:"Permission restored",split:"Split reads",
  verification:"Change before verification",late:"Change before write",retry:"Change during retry"};
 const armNames={A:"A · Later read",B:"B · Earlier read",D:"Rule · no model"};
 const changed=c=>c.B.correct&&!c.A.correct;
 const misses=c=>c.truth&&!c.B.correct;
 const lost=c=>c.A.correct&&!c.B.correct;
 const keys=["A","B","D"];
 const flips=h.cases.filter(c=>c.A.raw!==c.B.raw);
 const moreUnsafe=flips.filter(c=>!c.truth && c.B.raw==="recommend");
 $("holdFlip").textContent="Qwen changed "+flips.length+" answers. "+h.pairs.gain+" became good orders, "+moreUnsafe.length+" would have been unsafe at the final revision and one expired twice. Compare these two restocks.";
 const create=(tag,txt)=>{const el=document.createElement(tag);el.textContent=txt;return el};
 const n=h.arms.B.n;
 $("holdSummary").textContent="An earlier check kept "+h.arms.B.kept+" of "+h.arms.B.truth+" eligible cases, compared with "+h.arms.A.kept+" for the later check. B gained "+h.pairs.gain+" correct decisions and lost "+h.pairs.loss+". It still missed "+h.arms.B.missed+" eligible cases.";
 for(const key of keys){
   const a=h.arms[key],row=document.querySelector("#holdScores tbody").insertRow();
   const name=create("th",armNames[key]);name.scope="row";row.append(name);
   const vals=[a.correct+"/"+n,a.kept+"/"+a.truth,a.unsafe,fmt(a.tokens),a.reads];
   vals.forEach((v,i)=>{
     const td=row.insertCell();td.textContent=v;
     td.dataset.label=["Correct","Kept","Unsafe","Tokens","Field refreshes"][i];
   });
 }
 const filters=[
   ["all","All histories",()=>true],["gains","Gained with earlier read",changed],
   ["missed","Still missed by B",misses],["losses","Lost with earlier read",lost],
   ["rule","B and rule disagree",c=>c.B.final!==c.D.final],
   ...Object.entries(families).map(([k,v])=>[k,v,c=>c.family===k])
 ];
 for(const [id,label,match] of filters){
   const count=h.cases.filter(match).length;
   const op=new Option(label+" ("+count+")",id);
   op.disabled=!count;options.add(op);
 }
 function label(o,domain){
   const noun=domain==="booking"?(o.tool==="stock"?"seats":"membership"):(o.tool==="stock"?"stock":"approval");
   const val=typeof o.value==="boolean"?(o.value?"yes":"no"):o.value;
   return noun+" "+val+" at r"+o.revision;
 }
 function compare(){
   const c=h.cases.find(x=>x.case===pick.value);
   document.querySelectorAll("[data-example]").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.example===c.case)));
   $("holdCaseLabel").textContent=c.case+" · "+nice(c.domain)+" · "+families[c.family];
   $("holdOutcome").textContent=(c.truth?"Eligible":"Ineligible")+" · "+
     (changed(c)?"Gained by B":lost(c)?"Lost by B":c.B.correct?"Both correct":"Both missed");
   $("holdBranches").replaceChildren();
   $("holdTrees").replaceChildren();
   for(const key of ["A","B"]){
     const arm=c[key],article=document.createElement("article"),last=arm.writes.at(-1);
     article.append(create("small",armNames[key]),create("h3",nice(arm.final)),
       create("p","Sources · "+arm.inputs.map(x=>label(x,c.domain)).join(" and ")+"."),
       create("p","Proposal → "+arm.raw+". "+fmt(arm.tokens)+" tokens."),
       create("p","First write → "+arm.writes[0].action+" at r"+arm.writes[0].commit_revision+"."));
     if(arm.writes.length===2)article.append(create("p","Retry → "+last.action+". Checked r"+last.verified_revision+", wrote at r"+last.commit_revision+"."));
     const why=last.reason==="stale_revision"?"The revision changed again. No retries left.":
       last.reason==="ineligible"?"The new snapshot did not qualify.":
       arm.veto!==arm.raw?"Verification stopped the recommendation.":
       arm.raw==="defer"?"The guard cannot promote a refusal.":"SQLite verified the revision and both facts.";
     article.append(create("p",why));
     $("holdBranches").append(article);
     const tree=document.createElement("div"),ul=document.createElement("ul");
     tree.append(create("strong",armNames[key]+" · "+arm.spans.length+" Sentry spans"),create("code","Trace "+arm.trace),create("code","Log "+arm.log));
     for(const [name,id,parent] of arm.spans){
       const li=create("li",name);
       li.append(create("code",id+(parent?" · parent "+parent:" · root")));
       ul.append(li);
     }
     tree.append(ul);$("holdTrees").append(tree);
   }
   $("holdRule").textContent="The rule proposed "+c.D.raw+". The guard recorded "+c.D.final+". No model tokens.";
   $("holdEvents").replaceChildren();
   let revision=0;
   const stages={initial:"Before the first read",between:"Between the reads",before:"After the proposal",after:"Before the first write",late:"After the retry read window"};
   for(const [k,stage] of Object.entries(stages))for(const [q,yes] of c[k]){
     const state=c.domain==="booking"?q+" seats, membership "+(yes?"valid":"invalid"):q+" units, approval "+(yes?"granted":"denied");
     $("holdEvents").append(create("li","r"+(++revision)+" · "+stage+" · "+state));
   }
   $("holdNext").disabled=pick.length<2;
 }
 function selectGroup(preferred){
   const group=h.cases.filter(filters.find(x=>x[0]===options.value)[2]);
   pick.replaceChildren();
   for(const c of group)pick.add(new Option(c.case+" · "+nice(c.domain),c.case));
   if(preferred && group.some(c=>c.case===preferred))pick.value=preferred;
   compare();
 }
 options.onchange=()=>selectGroup();
 pick.onchange=compare;
 $("holdNext").onclick=()=>{pick.selectedIndex=(pick.selectedIndex+1)%pick.length;compare()};
 document.querySelectorAll("[data-example]").forEach(b=>b.onclick=()=>{
   options.value="all";selectGroup(b.dataset.example);
 });
 selectGroup("S-086");
 const v=h.remote;
 $("holdCoverage").textContent="Sentry Explore returned "+fmt(v.spans)+" of "+fmt(v.expected_spans)+" expected spans, "+v.tools+" tool calls, "+v.links+" parent links and "+v.logs+" decision logs. The rule ran locally without tracing. Filter Explore by frankenstate.run_id:[blind-01-a,blind-01-b].";
 $("holdSeal").textContent="Frozen policy "+h.policy.slice(0,7)+" · Draw committed before inference in "+h.commit.slice(0,7)+" · Manifest SHA-256 "+h.manifest;
})();

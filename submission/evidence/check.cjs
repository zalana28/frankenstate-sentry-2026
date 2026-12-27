'use strict';
// Run with Node.js 18 or later from the extracted folder.
const assert=require('node:assert/strict'),crypto=require('node:crypto'),path=require('node:path'),fs=require('node:fs');
const at=n=>path.join(__dirname,n),sha=n=>crypto.createHash('sha256').update(fs.readFileSync(at(n))).digest('hex');
const e=require('./witness.cjs'),dx=require('./diagnose.cjs'),inputs=require('./trace-inputs.json'),log=require('./history.json'),proof=require('./spans/reads.json'),receipts=require('./receipts.json').sets;
const rows=e.audit(inputs,log,dx),plan=require('./control-plan.json');
assert.equal(inputs.roots.length,144);assert.equal(new Set(rows.map(r=>r.trace)).size,144);
assert.equal(inputs.observations.length,288);assert.equal(Object.keys(log.history).length,48);
assert.equal(sha(log.table.asset),log.table.sha256);
for(const img of Object.values(log.images))assert.equal(sha(img.asset),img.sha256);
assert.equal(proof.observations.length,4);
for(const o of proof.observations){
 const a=inputs.observations.find(k=>k.span===o.span&&k.trace===o.trace);
 for(const name of ['case_id','policy','observed_revision','commit_revision','tool','tool_value'])assert.equal(a[name],o[name]);
 assert.equal(o.image_sha256,sha('spans/'+o.image));
}
for(const r of rows){
 const a=log.runs[r.trace];
 assert.equal(a.case_id,r.case_id);assert.equal(a.policy,r.policy);
 assert.notEqual(r.kind,'unknown');assert.notEqual(r.witness.state,'unknown');
}
const get=(id,v='v0')=>rows.find(r=>r.case_id===id&&r.policy===v);
const b=get('D-01-B'),a=get('D-01-A');
assert.equal(log.runs[a.trace].prompt_sha256,log.runs[b.trace].prompt_sha256);
assert.deepEqual(b.flips,['stock']);assert.equal(b.witness.everEligible,false);
assert.equal(get('D-01-B','v2').required,'defer');assert.equal(get('D-01-B','v2').action,'defer');
const first=rows.filter(x=>x.policy==='v0'),broken=first.filter(x=>x.witness.state==='absent'),changed=first.filter(x=>x.changed);
assert.equal(broken.length,18);assert.equal(changed.length,18);
assert.deepEqual(broken.filter(x=>!x.changed).map(x=>x.case_id).sort(),['D-12-B','H-12-A']);
assert.deepEqual(changed.filter(x=>x.witness.state==='present').map(x=>x.case_id).sort(),['D-11-A','H-11-A']);
assert.deepEqual(first.filter(x=>x.kind==='decision').map(r=>r.case_id).sort(),['D-10-A','D-10-B']);
assert.equal(first.filter(x=>x.mixed&&x.wrong).length,17);
assert.equal(first.filter(x=>x.mixed&&!x.wrong).length,17);
assert.equal(rows.filter(x=>x.policy==='v2'&&x.witness.state==='absent').length,0);
const stress=e.tally(receipts.Qwen),smol=e.tally(receipts.SmolLM2);
assert.deepEqual([stress.count,stress.rawCorrect,stress.rawUnsafe,stress.correct,stress.kept,stress.unsafe,stress.miss],[128,115,12,127,63,0,1]);
assert.deepEqual([smol.unsafe,smol.kept,smol.miss],[0,0,64]);
const raw=(tool,tool_value,observed_revision,commit_revision)=>({case_id:'control',tool,tool_value,observed_revision,commit_revision});
const stock=raw('stock',5,1,3),approval=raw('approved',true,3,3),no=[[1,'5',false],[2,'5',false],[3,'0',true]],ok=[[1,'5',true]];
const pair=[stock,approval],both=ok.map(()=>[raw('stock',5,1,1),raw('approved',true,1,1)])[0];
const tests=[
 [both,ok],[pair,[no[0],[2,'5',true],no[2]]],[pair,no],[pair,[no[0],no[2]]],[[approval],no],[[stock,stock,approval],no],
 [[{...stock,tool_value:7},approval],no],[[stock,{...approval,observed_revision:1}],[[1,'5',true],[2,'0',true],[3,'0',true]]],
 [[...both].reverse(),ok],[[{...stock,observed_revision:'1'},approval],no],
 [[{...stock,tool_value:'9223372036854775806'},approval],[[1,'9223372036854775806',false],[2,'9223372036854775805',true],no[2]]],
 [[{...stock,case_id:'other'},approval],no]];
assert.equal(plan.diagnostics.length,12);assert.equal(tests.length,12);
tests.forEach(([xs,rs],i)=>assert.equal(e.witness(xs,{case_id:'control',commit:rs.at(-1)[0],rows:rs}).state,plan.diagnostics[i][1],plan.diagnostics[i][0]));
const reduced=structuredClone(inputs);reduced.observations=reduced.observations.filter(x=>!(x.trace===b.trace&&x.tool==='stock'));
assert.equal(e.audit(reduced,log,dx).find(x=>x.trace===b.trace).kind,'unknown');
console.log('144 rows. Four Sentry read captures and root table checked. Two sets of 18, intersection 16. All 12 planned history controls passed.');
console.log('Qwen 115 to 127 correct on 128. Vetoed 12, kept 63, missed 1. SmolLM2 missed 64.');

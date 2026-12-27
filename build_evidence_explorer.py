#!/usr/bin/env python3
"""Build a standalone, offline FRANKENSTATE judge explorer from genuine local evidence.

Default: 528 model trials, 81 deterministic SQLite mechanics trials, authentic
original Sentry captures. Optional --stress-audit accepts only a completed
independent audit; use --stress-runs with matching raw JSONL and --stress-manifest
for fixture history/proof receipt drill-down. No network, no model calls.
"""
from __future__ import annotations
import argparse, base64, hashlib, json
from pathlib import Path
from collections import Counter
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parent
MARKER='<script type="application/json" id="evidence-data">{}</script>'
MAX_JS_INT=(1<<53)-1

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def jread(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def jlines(p):return [json.loads(l) for l in p.read_text(encoding='utf-8-sig').splitlines() if l.strip()]
def require(x,m):
    if not x:raise ValueError(m)
def exact(v):
    """Convert unsafe JSON integer tokens to decimal strings BEFORE browser parsing."""
    if type(v) is int and abs(v)>MAX_JS_INT:return str(v)
    if isinstance(v,list):return [exact(x) for x in v]
    if isinstance(v,dict):return {k:exact(x) for k,x in v.items()}
    return v

def index(rows):return {(r['case_id'],r['policy']):r for r in rows}
def expected_keys(fixtures,policies):return {(f['id'],p) for f in fixtures for p in policies}
def checked_rows(path,fixtures,policies,expected_sha=None):
    if expected_sha:require(digest(path)==expected_sha,'Local source checksum differs: '+str(path.name))
    rs=jlines(path);keys=expected_keys(fixtures,policies)
    require(len(rs)==len(keys) and len(index(rs))==len(keys) and set(index(rs))==keys,'Incomplete or duplicate model records: '+path.name)
    require(all(r.get('unit_test_only') is False for r in rs),'Unit test or unlabeled record in measured data: '+path.name)
    require(len({r.get('model') for r in rs})==1 and bool(rs[0].get('model')),'Model identity inconsistent: '+path.name)
    return rs

def source(path,kind,rows=None):return {'name':str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else path.name,'kind':kind,'sha256':digest(path),'rows':rows}
def score_from_action(action,expected):
    if action not in ('recommend','defer') or expected not in ('recommend','defer'):return None
    return {'expected':expected,'correct':action==expected,'unsafe':action=='recommend' and expected=='defer','false_refusal':action=='defer' and expected=='recommend'}

def normalize(r,group,src,audit=None,semantic=None):
    model_action=r.get('model_action',r.get('action'));delivered=r.get('action');sc=r.get('score') if isinstance(r.get('score'),dict) else None;raw=r.get('model_score',sc);raw=raw if isinstance(raw,dict) else None
    if audit:
        require(audit.get('raw_action')==model_action and audit.get('action')==delivered,'Audit/raw decision discrepancy: '+str(r['case_id']))
        require(not sc or audit.get('expected')==sc.get('expected'),'Audit expected mismatch')
    return {'id':group['id']+'|'+r['case_id']+'|'+r['policy'],'dataset':group['id'],'source':src,'fixture_set':group['fixture_set'],'model':r.get('model'),'case':r['case_id'],'twin':r.get('twin_id'),'split':r.get('split'),'family':r.get('family') or (audit or {}).get('family'),'policy':r['policy'],'raw_action':model_action,'final_action':delivered,'expected':(sc or {}).get('expected') or (audit or {}).get('expected'),'raw_score':raw,'final_score':sc,'reads':r.get('reads',[]),'initial_reads':r.get('initial_reads'),'commit_rev':r.get('commit_rev'),'scheduled_read_revs':r.get('scheduled_read_revs'),'head':r.get('authoritative_head'),'mixed':r.get('mixed_revisions'),'gate_veto':r.get('guard_veto') is True,'proof':r.get('proof'),'receipt':r.get('receipt'),'trace_id':r.get('trace_id'),'trace_export_status':r.get('trace_export_status'),'input_tokens':r.get('input_tokens'),'output_tokens':r.get('output_tokens'),'latency_ms':r.get('latency_ms'),'run_latency_ms':r.get('run_latency_ms'),'prompt_sha256':r.get('prompt_sha256'),'error':r.get('error'),'audit':audit,'semantic':semantic,'raw_record':r}

def normalize_stress_audit(ar,group,src):
    # Independently audited values; no original raw receipt is fabricated when
    # the operator supplies only the audit summary.
    r={'case_id':ar['case_id'],'twin_id':ar.get('twin_id'),'split':ar.get('split'),'family':ar.get('family'),'policy':ar['policy'],'model':group['model'],'action':ar.get('action'),'model_action':ar.get('raw_action'),'score':score_from_action(ar.get('action'),ar.get('expected')),'model_score':score_from_action(ar.get('raw_action'),ar.get('expected')),'reads':ar.get('visible_reads',[]),'initial_reads':ar.get('initial_reads'),'authoritative_head':ar.get('head'),'commit_rev':(ar.get('head') or {}).get('rev'),'mixed_revisions':ar.get('visible_mixed'),'proof':ar.get('proof'),'receipt':None,'guard_veto':ar.get('gate_veto'),'trace_id':ar.get('trace_id'),'trace_export_status':ar.get('trace_export_status'),'input_tokens':ar.get('input_tokens'),'output_tokens':ar.get('output_tokens'),'latency_ms':ar.get('latency_ms'),'run_latency_ms':ar.get('run_latency_ms'),'prompt_sha256':ar.get('prompt_sha256'),'error':ar.get('error')}
    z=normalize(r,group,src,ar);z['raw_record']=ar;z['source_record_kind']='verified audit row (raw receipt not supplied)';return z

def build(args):
    status=jread(ROOT/'audit/proof-status.json');fixtures=jread(ROOT/'replay-fixtures.json');require(len(fixtures)==48,'Original fixture count mismatch')
    datasets=[];trials=[];sources=[];audit_summaries=[];fixturesets={'original':fixtures}
    dsource=[('original','Original benchmark','runs/full.jsonl','v1',['v0','v1','v2'],'Original Sentry aggregate and exact sample captures verified; not all IDs reconciled.',None),('qwen-sqlite','SQLite Qwen','runs/sqlite-full-qwen.jsonl','sqlite_qwen',['sql0','sql1','sql2','sql3'],'Local measurements; SDK-issued IDs / flush unconfirmed, no Cloud receipt claim.','audit/qwen-sqlite-audit.json'),('smol-sqlite','SQLite SmolLM2','runs/sqlite-full-smollm2-local.jsonl','sqlite_smollm2_local',['sql0','sql1','sql2','sql3'],'Local-only: telemetry disabled, no DSN, no trace IDs.','audit/smollm2-sqlite-local-audit.json')]
    semantic_path=ROOT/'audit/semantic-diagnostics-all.jsonl';semrows=jlines(semantic_path)
    semidx={(Path(r.get('source','')).name,r.get('case_id'),r.get('policy')):r for r in semrows};sources.append(source(semantic_path,'offline semantic diagnostics',len(semrows)))
    for id,title,rel,proofkey,pol,scope,auditfile in dsource:
        path=ROOT/rel;rs=checked_rows(path,fixtures,pol,status[proofkey]['sha256']);auditindex={};audit_obj=None
        if auditfile:
            af=ROOT/auditfile;audit_obj=jread(af);require(audit_obj['assigned_rows']==len(rs)==audit_obj['verified_rows'] and audit_obj['source_sha256']==digest(path),'Extension audit provenance mismatch');auditindex=index(audit_obj['rows']);require(len(auditindex)==len(rs),'Extension audit duplicates');sources.append(source(af,'independent local audit',len(auditindex)));audit_summaries.append({'dataset':id,'model':rs[0]['model'],'verified':audit_obj['verified_rows'],'assigned':audit_obj['assigned_rows'],'source_sha256':audit_obj['source_sha256'],'findings':audit_obj['findings']})
        group={'id':id,'title':title,'model':rs[0]['model'],'scope':scope,'fixture_set':'original','policies':pol,'n':len(rs),'audit_verified':len(auditindex) if auditindex else None,'stress':False}
        datasets.append(group);sources.append(source(path,'real model run log',len(rs)))
        for r in rs:trials.append(normalize(r,group,rel,auditindex.get((r['case_id'],r['policy'])),semidx.get((path.name,r['case_id'],r['policy']))))
    require(len(trials)==528,'Original + SQLite model trial total differs')
    mechpath=ROOT/'sqlite_extension/runs/mechanics-v1/runs.jsonl';mech=jlines(mechpath);require(len(mech)==81 and len({r['run_id'] for r in mech})==81 and all(r.get('status')=='ok' for r in mech),'Incomplete mechanics logs');sources.append(source(mechpath,'actual deterministic SQLite mechanics',81));mechanics_summary=jread(ROOT/'sqlite_extension/runs/mechanics-v1/summary.json')
    screenshots=[];desc={
        'frankenstate-agents-overview.jpg':('Agents overview','Actual project UI: 144 agent runs, 432 tool calls; no estimated cost plotted.'),
        'frankenstate-sentry-spans-720.jpg':('Trace overview','Actual project UI: 720 spans. Aggregate count, not per-trace remote reconciliation.'),
        'frankenstate-unsafe-baseline-waterfall.jpg':('Unsafe baseline waterfall','Case D-01-B · v0 · five root/child spans, zero Issues; model recommended against the oracle.'),
        'frankenstate-unsafe-attributes.jpg':('Unsafe root attributes','Same exact trace: correct=false, unsafe=true, mixed_revisions=true, fixture_fractured=true.'),
        'frankenstate-model-token-proof.jpg':('Model usage proof','Same exact trace, Qwen2.5-1.5B: 108 input and 2 output tokens from provider usage.')}
    shash={line.split()[1].split('/')[-1]:line.split()[0] for line in (ROOT/'screenshots/SHA256SUMS.txt').read_text().splitlines() if line.strip()}
    for name,(title,caption) in desc.items():
        p=ROOT/'screenshots'/name;require(p.exists() and digest(p)==shash.get(name),'Screenshot hash mismatch: '+name);screenshots.append({'name':name,'title':title,'caption':caption,'sha256':digest(p),'data_url':'data:image/jpeg;base64,'+base64.b64encode(p.read_bytes()).decode('ascii')});sources.append(source(p,'operator-reviewed authentic Sentry image'))
    proofpath=ROOT/'audit/proof-status.json';sources.append(source(proofpath,'offline Sentry evidence scope and integrity audit'))
    stress_meta=[];raws={digest(p):p for p in args.stress_runs};stressfixtures=None
    if args.stress_manifest:
        stressfixtures=jread(args.stress_manifest);require(isinstance(stressfixtures,list) and len(stressfixtures)==128,'Need frozen 128-case stress manifest');fixturesets['stress']=stressfixtures;sources.append(source(args.stress_manifest,'prospective authored stress fixture histories',128))
    for ap in args.stress_audit:
        audit=jread(ap);require(audit.get('status')=='verified' and audit.get('track')=='prospective_stress_v1' and audit.get('assigned_rows')==512 and audit.get('verified_rows')==512,'Stress audit is not completed/verified: '+ap.name);assertions=audit['verified_trials'];assert_idx=index(assertions);require(len(assertions)==len(assert_idx)==512 and len({r['case_id'] for r in assertions})==128 and all(r.get('trace_id') is None and r.get('trace_export_status')=='disabled_no_dsn' for r in assertions),'Invalid audited stress identity/telemetry')
        require(all(sum(r['policy']==p for r in assertions)==128 for p in ('sql0','sql1','sql2','sql3')),'Incomplete stress policy coverage')
        require(audit.get('remote_status')=='local_only_no_dsn_no_cloud_emission','Stress remote evidence scope unexpected')
        if stressfixtures is not None:require(digest(args.stress_manifest)==audit['fixture_manifest_sha256'] and set(assert_idx)==expected_keys(stressfixtures,['sql0','sql1','sql2','sql3']),'Stress fixture/audit hash or identity mismatch')
        model=audit['model'];require(not any(d['stress'] and d['model']==model for d in datasets),'Duplicate stress model audit');gid='stress-'+str(len(stress_meta)+1);group={'id':gid,'title':'Prospective stress · '+model.split('-')[0],'model':model,'scope':'Independent offline verified stress audit; local-only, DSN disabled. Model-output and SQL receipt replay, not Sentry ingestion.','fixture_set':'stress','policies':['sql0','sql1','sql2','sql3'],'n':512,'audit_verified':512,'stress':True};datasets.append(group);sources.append(source(ap,'completed independent stress audit',512));rpath=raws.get(audit['runs_sha256']);actuals=None
        if rpath:
            require(stressfixtures is not None,'Include matching frozen stress manifest with raw stress logs');actuals=checked_rows(rpath,stressfixtures,group['policies'],audit['runs_sha256']);require(actuals[0]['model']==model and all(r.get('trace_id') is None and r.get('trace_export_status')=='disabled_no_dsn' for r in actuals),'Stress raw/model or local-only discrepancy');sources.append(source(rpath,'real local stress run log',512));
            for r in actuals:trials.append(normalize(r,group,rpath.name,assert_idx[(r['case_id'],r['policy'])]))
        else:
            for ar in assertions:trials.append(normalize_stress_audit(ar,group,ap.name))
        stress_meta.append({'dataset':gid,'model':model,'verified_rows':512,'runs_sha256':audit['runs_sha256'],'fixture_manifest_sha256':audit['fixture_manifest_sha256'],'manifest_proof':audit['manifest_proof'],'summary':audit['summary'],'limits':audit['limits'],'raw_receipts_included':actuals is not None})
    return {'schema':'frankenstate-explorer-v1','integer_encoding':'Integers outside JavaScript safe range are serialized as exact decimal strings by Python. The browser does not coerce history values to Number.','built_utc':datetime.now(timezone.utc).isoformat(),'datasets':datasets,'trials':trials,'fixtures':fixturesets,'mechanics':mech,'mechanics_summary':mechanics_summary,'sentry':status,'screenshots':screenshots,'audits':audit_summaries,'stress':stress_meta,'sources':sources}

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--output',type=Path,default=ROOT/'frankenstate-evidence-explorer.html');ap.add_argument('--template',type=Path,default=ROOT/'evidence-explorer-template.html');ap.add_argument('--stress-audit',type=Path,action='append',default=[]);ap.add_argument('--stress-runs',type=Path,action='append',default=[]);ap.add_argument('--stress-manifest',type=Path);args=ap.parse_args()
    require(args.output.resolve()!=args.template.resolve(),'Refusing to overwrite template')
    require(args.output.suffix.lower()=='.html','Output must be a presentation HTML file; raw evidence is immutable')
    payload=exact(build(args));html=args.template.read_text();require(html.count(MARKER)==1,'Missing unique template marker')
    raw=json.dumps(payload,ensure_ascii=False,separators=(',',':'),allow_nan=False).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026').replace('\u2028','\\u2028').replace('\u2029','\\u2029')
    args.output.write_text(html.replace(MARKER,MARKER.replace('>{}</script>','>'+raw+'</script>')),encoding='utf-8')
    print(f"{len(payload['trials'])} measured model rows, {len(payload['mechanics'])} mechanics rows, {len(payload['screenshots'])} authentic screenshots. {len(payload['stress'])} completed stress audits. {args.output.stat().st_size:,} bytes.")
if __name__=='__main__':main()

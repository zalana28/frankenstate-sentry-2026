"""Recompute and verify the combined semantic summary, with exact integers.

No output files are changed. No network, telemetry, model inference or SQLite
benchmark calls. This cross-checks all completed source JSONL, both independent
stress audits, and the two previously generated diagnostic sets.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from semantic_trace_lens import SemanticTraceLens, analyze, PROJECT
from fixtures import load_cases


def ck(condition, message):
    if not condition:
        raise ValueError(message)


def records(path):
    return [json.loads(s) for s in path.read_text(encoding="utf-8").splitlines() if s.strip()]


def main():
    stress_cases=json.loads((PROJECT/"stress_extension/cases.json").read_text(encoding="utf-8"))
    case_map={c["id"]:c for c in stress_cases}
    stress_records=records(PROJECT/"audit/stress-semantic-diagnostics.jsonl")
    stress_map={(d["source"],d["case_id"],d["policy"]):d for d in stress_records}
    ck(len(stress_records)==len(stress_map)==1024,"stress diagnostic coverage")
    ck(all(d["trace_id"] is None and d["sentry_lookup"] is None
           and d["trace_export_status"]=="disabled_no_dsn" for d in stress_records),"stress local-only status")
    ck(all(not {"record_integrity_mismatch","receipt_proof_mismatch","invalid"}.intersection(d["tags"])
           for d in stress_records),"invalid or mismatched stress diagnostics")
    large_counts=Counter()
    inputs=(
        ("stress-qwen-local.jsonl","stress-qwen-independent-audit.json"),
        ("stress-smollm2-local.jsonl","stress-smollm2-independent-audit.json"),
    )
    for name,audit_name in inputs:
        rows=records(PROJECT/"runs"/name)
        ck(len(rows)==512,f"incomplete stress records: {name}")
        for row in rows:
            c=case_map[row["case_id"]]; states={s["rev"]:s for s in c["states"]};head=states[c["commit_rev"]]
            diagnostic=stress_map[name,row["case_id"],row["policy"]]
            ck(type(head["stock"]) is int and head["stock"]<=2**63-1,"head integer range/type")
            for field in ("initial_reads","reads"):
                for obs in row[field]:
                    stock=obs["tool"]=="stock"
                    ck(type(obs["value"]) is (int if stock else bool),"exact typed observation")
                    ck(type(obs["revision"]) is int and obs["value"]==states[obs["revision"]][obs["tool"]],
                       "exact observation value/revision")
                    if stock and obs["value"]>2**53-1:large_counts[name,field]+=1
            ck(type(row["authoritative_head"]["stock"]) is int and row["authoritative_head"]==head,
               "authoritative head exact integer/value")
            if head["stock"]>2**53-1:large_counts[name,"head"]+=1
            proof=row["proof"]
            if proof is not None:
                ck(type(proof["witness_stock"]) is int and proof["witness_stock"]==head["stock"],
                   "proof stock not exact")
                ck(type(proof["witness_revision"]) is int and proof["witness_revision"]==head["rev"],
                   "proof revision not exact")
                if proof["witness_stock"]>2**53-1:large_counts[name,"proof"]+=1
            ck(diagnostic["raw_model_action"]==row["model_action"] and diagnostic["delivered_action"]==row["action"],
               "raw/delivered actions")
            ck(("guard_veto" in diagnostic["tags"])==row["guard_veto"],"guard transition")
            for scorer,label in (("raw_score","model_score"),("delivered_score","score")):
                ck(all(diagnostic[scorer][key]==row[label][key] for key in ("expected","correct","unsafe","false_refusal")),
                   "independent score mismatch")
        independent=json.loads((PROJECT/"audit"/audit_name).read_text(encoding="utf-8"))
        for policy,report in independent["summary"]["by_policy"].items():
            ds=[d for d in stress_records if d["source"]==name and d["policy"]==policy]
            ck(len(ds)==128,"stress policy coverage")
            for lens_key,aud_key in (("raw_score","raw"),("delivered_score","post")):
                for metric in ("correct","unsafe","false_refusal"):
                    ck(sum(d[lens_key][metric] is True for d in ds)==report["by_family"]["all"][aud_key][metric],
                       f"audit mismatch: {name} {policy} {metric}")
    old_paths=[PROJECT/"runs"/f for f in ("full.jsonl","sqlite-full-qwen.jsonl","sqlite-full-smollm2-local.jsonl")]
    paths=old_paths+[PROJECT/"runs"/name for name,_ in inputs]
    summary,recomputed=analyze(paths,SemanticTraceLens(load_cases()+stress_cases))
    ck(summary["record_count"]==1552,"combined coverage")
    old_names={p.name for p in old_paths}
    ck([r for r in recomputed if r["source"] in old_names]==records(PROJECT/"audit/semantic-diagnostics-all.jsonl"),
       "prior 528 diagnostic records changed")
    ck([r for r in recomputed if r["source"] not in old_names]==stress_records,
       "stress 1024 diagnostic records changed")
    maximum=max(s["stock"] for c in stress_cases for s in c["states"])
    summary["exact_integer_check"]={
        "max_fixture_stock":maximum,
        "max_fixture_stock_decimal":str(maximum),
        "fixture_values_above_javascript_safe_integer":sum(s["stock"]>2**53-1 for c in stress_cases for s in c["states"]),
        "recorded_stress_stock_values_above_javascript_safe_integer":{
            f"{name}:{field}":n for (name,field),n in sorted(large_counts.items())},
        "precision":"Python integer JSON parsing and exact type/equality checks on all observed stock/revision, authoritative head and proof witness. Do not round these values in JS consumers.",
    }
    summary["previous_528_diagnostics_unchanged"]=True
    summary["stress_matches_independent_audits"]=True
    summary["stress_trace_ids_present"]=0
    summary["source_fixture_counts"]={"prior":48,"stress":128}
    expected=json.loads((PROJECT/"audit/semantic-summary-combined.json").read_text(encoding="utf-8"))
    ck(summary==expected,"combined summary differs")
    print("VERIFIED: 1,552 semantic classes; previous 528 preserved; 1,024 stress records match independent audits.")
    print("VERIFIED: all stress trace identifiers null, exact integer stock/revision/head/proof values.")
    print("No model, SQL benchmark or network calls.")


if __name__=="__main__":
    main()

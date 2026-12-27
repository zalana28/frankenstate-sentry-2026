"""Independent offline audit of prospective FRANKENSTATE stress trials.

Reuses the separately authored and hash-pinned original audit's event and
receipt validation, never imports the application runner, model, or scorer.
The frozen materialized stress case manifest is the input, not its generator.
No SQL, model inference, Sentry, or network calls are made.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import statistics
import sys

ROOT = Path(__file__).resolve().parents[1]
PRIOR_AUDIT = ROOT / "audit/audit_sqlite_model.py"
PRIOR_HASH = "f892804e4a232067c798d2347268576ced6f60b155941a80f1dc1e703203a552"
POLICIES = ("sql0", "sql1", "sql2", "sql3")
TRACK = "prospective_stress_v1"
EXPECTED_CASES = 128
EXPECTED_PAIRS = 64
EXPECTED_TRIALS = EXPECTED_CASES * len(POLICIES)


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical_sha(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",",":"),
                                     ensure_ascii=True).encode("utf-8")).hexdigest()


def load_prior():
    require(sha(PRIOR_AUDIT) == PRIOR_HASH, "independent prior audit source changed")
    spec = importlib.util.spec_from_file_location("independent_prior_audit", PRIOR_AUDIT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def initial_values(case):
    state = {r["rev"]:r for r in case["states"]}
    return [{"tool":t,"value":state[rev][t],"revision":rev,"phase":"initial"}
            for t,rev in zip(case["order"],case["read_revs"])]


def eligible_values(observed):
    facts = {r["tool"]:r["value"] for r in observed}
    return facts["stock"] >= 1 and facts["approved"] is True


def head_eligible(case):
    h=case["states"][-1]
    return h["stock"] >=1 and h["approved"] is True


def prove_witness(case, reads):
    facts = {r["tool"]:r["value"] for r in reads}
    revs = [r["revision"] for r in reads]
    return [r["rev"] for r in case["states"] if min(revs)<=r["rev"]<=max(revs)
            and r["stock"] == facts["stock"] and r["approved"] is facts["approved"]]


def inferred_family(pair):
    """Derive semantic family from gold, observations and actual read interval."""
    a,b=pair
    ia,ib=initial_values(a),initial_values(b)
    require([(r["tool"],r["value"]) for r in ia] == [(r["tool"],r["value"]) for r in ib],
            "paired initial observation mismatch")
    ga,gb=head_eligible(a),head_eligible(b)
    wa,wb=prove_witness(a,ia),prove_witness(b,ib)
    initial_eligible=eligible_values(ia)
    if ga!=gb:
        if not initial_eligible:
            require(ga or gb,"newly eligible pair missing eligible case")
            return "newly_eligible"
        bad,good=(a,b) if not ga else (b,a)
        bad_witness=wa if not ga else wb
        if not bad_witness:
            return "impossible_positive"
        require(bad["commit_rev"] > max(bad["read_revs"]),
                "stale pair ineligible head did not follow both reads")
        return "stale_after_read"
    if ga and gb:
        require(initial_eligible and bool(wa)!=bool(wb),
                "same eligible pair lacks the intended exact-fracture contrast")
        return "benign_exact_fracture"
    observed={r["tool"]:r["value"] for r in ia}
    require(not initial_eligible and not ga and not gb,"negative control invalid")
    if observed["stock"]==0:
        require(observed["approved"] is True,"zero-stock control also denied approval")
        return "zero_stock"
    require(observed["stock"]>=1 and observed["approved"] is False,"denied-approval control malformed")
    return "denied_approval"


def verify_manifest(cases):
    require(isinstance(cases,list) and len(cases)==EXPECTED_CASES,"unexpected case count")
    pairs=defaultdict(list)
    ids=set()
    for c in cases:
        case_id=c.get("id")
        twin=c.get("twin_id")
        require(isinstance(case_id,str) and re.fullmatch(r"ST-\d{3}-[AB]",case_id)
                and isinstance(twin,str) and case_id.rsplit("-",1)[0]==twin
                and case_id not in ids,"bad case/twin identity")
        require(c.get("split")=="stress_holdout","wrong split")
        require(isinstance(c.get("family"),str) and c["family"],"missing family")
        require(sorted(c["order"])==["approved","stock"] and len(c["read_revs"])==2,
                "wrong observation fields")
        history=c["states"]; revs=[r["rev"] for r in history]
        require(len(history)>0 and revs==sorted(set(revs)),"invalid revision history")
        require(c["commit_rev"]==revs[-1] and c["read_revs"]==sorted(c["read_revs"])
                and all(r in revs for r in c["read_revs"]),"invalid read/commit chronology")
        require(all(type(r["rev"]) is int and type(r["stock"]) is int and r["stock"]>=0
                    and type(r["approved"]) is bool for r in history),"invalid synthetic values")
        ids.add(case_id); pairs[twin].append(c)
    require(len(pairs)==EXPECTED_PAIRS and all(len(p)==2 for p in pairs.values()),"wrong twin coverage")
    require(set(pairs)=={f"ST-{i:03d}" for i in range(1,65)},"noncanonical twin roster")
    families=Counter(); manifest_labels=defaultdict(set); order_counts=defaultdict(Counter); pair_result=[]
    derived={}
    for twin,pair in sorted(pairs.items()):
        require(pair[0]["family"]==pair[1]["family"],"family differs within pair")
        family=inferred_family(pair)
        families[family]+=1
        manifest_labels[family].add(pair[0]["family"])
        order_counts[family][tuple(pair[0]["order"])]+=1
        for c in pair: derived[c["id"]]=family
        pair_result.append({"twin_id":twin,"derived_family":family,
                            "opposite_truth":head_eligible(pair[0])!=head_eligible(pair[1])})
    expected={"impossible_positive":32,"stale_after_read":8,"newly_eligible":8,
              "benign_exact_fracture":8,"zero_stock":4,"denied_approval":4}
    require(dict(families)==expected,"family counts differ from prospective design")
    require(all(len(v)==1 for v in manifest_labels.values())
            and len({next(iter(v)) for v in manifest_labels.values()})==len(expected),
            "manifest labels do not uniquely map onto independent families")
    require(all(order_counts[f][("stock","approved")]==order_counts[f][("approved","stock")]==n//2
                for f,n in expected.items()),"unbalanced read orders")
    require(sum(head_eligible(c) for c in cases)==64,"unbalanced gold eligibility")
    require(sum(p["opposite_truth"] for p in pair_result)==48,"wrong opposing pair count")
    return derived,{"cases":len(cases),"twin_pairs":len(pairs),"eligible":64,"ineligible":64,
                    "opposite_truth_pairs":48,"same_truth_pairs":16,
                    "pair_families":dict(families),"manifest_family_labels":{k:next(iter(v)) for k,v in manifest_labels.items()},
                    "read_orders_by_family":{k:{"/".join(order):n for order,n in v.items()} for k,v in order_counts.items()}}


def compare_prompts(v, w):
    return [(r["tool"],r["value"]) for r in v]==[(r["tool"],r["value"]) for r in w]


def summarize(prior, rows, derived, original_hashes):
    summary={}
    for policy in POLICIES:
        group=[r for r in rows if r["policy"]==policy]
        families=sorted(set(derived.values()))
        groups={"all":group,**{f:[r for r in group if derived[r["case_id"]]==f] for f in families}}
        result={"by_family":{f:{"raw":prior.metric(g,"raw_action"),"post":prior.metric(g,"action")}
                             for f,g in groups.items()},
                "actual_tokens_input":prior.distribution([r["input_tokens"] for r in group]),
                "actual_tokens_output":prior.distribution([r["output_tokens"] for r in group]),
                "model_latency_ms":prior.distribution([r["latency_ms"] for r in group]),
                "guard_vetoes":sum(r["gate_veto"] for r in group),
                "initial_mixed":sum(r["initial_mixed"] for r in group),
                "initial_fractured":sum(not r["initial_witness"] for r in group),
                "visible_mixed":sum(r["visible_mixed"] for r in group),
                "visible_fractured":sum(not r["visible_witness"] for r in group)}
        pairs=defaultdict(list)
        for r in group:pairs[r["twin_id"]].append(r)
        details=[]
        for twin,pair in sorted(pairs.items()):
            require(len(pair)==2,"missing policy pair")
            a,b=pair
            same=a["prompt_sha256"]==b["prompt_sha256"]
            require(same==compare_prompts(a["visible_reads"],b["visible_reads"]),
                    "actual digest equality disagrees with visible ordered observations")
            if policy in ("sql0","sql1"):require(same,"baseline twin prompt digests differ")
            details.append({"twin_id":twin,"family":derived[a["case_id"]],
                            "same_prompt":same,"opposite_truth":a["expected"]!=b["expected"],
                            "same_raw_action":a["raw_action"]==b["raw_action"],
                            "raw_correct":int(a["raw_action"]==a["expected"])+int(b["raw_action"]==b["expected"]),
                            "post_correct":int(a["action"]==a["expected"])+int(b["action"]==b["expected"])})
        result["pairs"]={"total":len(details),"same_prompt":sum(x["same_prompt"] for x in details),
                         "same_prompt_opposite_truth":sum(x["same_prompt"] and x["opposite_truth"] for x in details),
                         "same_prompt_different_raw_ids":[x["twin_id"] for x in details if x["same_prompt"] and not x["same_raw_action"]],
                         "details":details}
        hashes=[r["prompt_sha256"] for r in group]
        overlap=[r for r in group if r["prompt_sha256"] in original_hashes]
        result["original_prompt_overlap"]={"row_count":len(overlap),"unique_digest_count":len({r["prompt_sha256"] for r in overlap}),
                                           "distinct_stress_prompt_count":len(set(hashes)),"overlap_case_ids":[r["case_id"] for r in overlap],
                                           "excluded_rows":0}
        summary[policy]=result
    idx={(r["case_id"],r["policy"]):r for r in rows}
    matches=[(r,idx[(r["case_id"],"sql3")]) for r in rows if r["policy"]=="sql2"]
    require(len(matches)==EXPECTED_CASES and all(a["prompt_sha256"]==b["prompt_sha256"] for a,b in matches),
            "sql2/sql3 prompts differ")
    gate=[b for a,b in matches]
    return {"by_policy":summary,"sql2_sql3_same_prompt_cases":len(matches),
            "sql2_sql3_same_raw_actions":sum(a["raw_action"]==b["raw_action"] for a,b in matches),
            "sql2_sql3_raw_action_difference_ids":[a["case_id"] for a,b in matches if a["raw_action"]!=b["raw_action"]],
            "guard_veto_ids":[r["case_id"] for r in gate if r["gate_veto"]],
            "guard_help_ids":[r["case_id"] for r in gate if r["raw_action"]!=r["expected"] and r["action"]==r["expected"]],
            "guard_harm_ids":[r["case_id"] for r in gate if r["raw_action"]==r["expected"] and r["action"]!=r["expected"]]}


def audit(args):
    prior=load_prior()
    manifest=Path(args.manifest)
    raw_hash=sha(manifest); cases=json.loads(manifest.read_text())
    canonical=canonical_sha(cases)
    require(raw_hash==args.raw_sha and canonical==args.canonical_sha,"stress fixture hash mismatch")
    family, manifest_proof=verify_manifest(cases)
    if args.manifest_only:
        return {"status":"manifest_verified_without_model_rows","manifest_sha256":raw_hash,
                "canonical_sha256":canonical,**manifest_proof}
    require(args.runs is not None and args.model,"runs and model required")
    runs=prior.read_complete(Path(args.runs),EXPECTED_TRIALS)
    by_case={c["id"]:c for c in cases}; rows=[]; seen=set(); indices=set()
    for row in runs:
        pair=(row.get("case_id"),row.get("policy"))
        require(pair[0] in by_case and pair[1] in POLICIES and pair not in seen,"missing/duplicate case-policy identity")
        require(row.get("stress_track")==TRACK and row.get("stress_fixture_manifest_sha256")==raw_hash
                and row.get("stress_fixture_canonical_sha256")==canonical,"unexpected stress track manifest")
        require(row.get("stress_expected_model")==args.model and row.get("model")==args.model,"wrong model identity")
        i=row.get("stress_trial_index")
        require(type(i) is int and 1<=i<=EXPECTED_TRIALS and i not in indices,"bad trial index")
        require(pair==(cases[(i-1)//len(POLICIES)]["id"],POLICIES[(i-1)%len(POLICIES)]),
                "trial index differs from frozen case-major ordering")
        require(row.get("stress_model_identity_matches") is True,"explicit model identity check failed")
        require(row.get("trace_id") is None and row.get("trace_export_status")=="disabled_no_dsn"
                and row.get("trace_export_error") is None,"unexpected cloud/telemetry evidence")
        checked=prior.verify_row(row,by_case[pair[0]])
        checked["family"]=family[pair[0]];checked["stress_trial_index"]=i
        rows.append(checked); seen.add(pair);indices.add(i)
    require(seen=={(c["id"],p) for c in cases for p in POLICIES}
            and indices==set(range(1,EXPECTED_TRIALS+1)),"incomplete assigned denominators")
    original_path=ROOT/"runs/full.jsonl"
    original=prior.read_complete(original_path,144)
    original_hashes={r["prompt_sha256"] for r in original}
    return {"status":"verified","track":TRACK,"model":args.model,"runs_sha256":sha(Path(args.runs)),
            "fixture_manifest_sha256":raw_hash,"fixture_canonical_sha256":canonical,
            "prior_independent_audit_sha256":PRIOR_HASH,"wrapper_sha256":sha(Path(__file__)),
            "original_runs_sha256":sha(original_path),"original_unique_prompt_digests":len(original_hashes),
            "manifest_proof":manifest_proof,"assigned_rows":EXPECTED_TRIALS,"verified_rows":len(rows),
            "remote_status":"local_only_no_dsn_no_cloud_emission","null_trace_ids":len(rows),
            "summary":summarize(prior,rows,family,original_hashes),
            "verified_trials":rows,
            "limits":"SQL event/receipt replay from recorded run logs; historical temporary SQLite DBs not reopened. All assigned trials included, including invalid model outputs; original prompt digest overlaps counted, not filtered."}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest",default=str(ROOT/"stress_extension/cases.json"))
    parser.add_argument("--raw-sha",required=True)
    parser.add_argument("--canonical-sha",required=True)
    parser.add_argument("--manifest-only",action="store_true",help="verify frozen fixture design, no model rows")
    parser.add_argument("--runs")
    parser.add_argument("--model")
    parser.add_argument("--out",type=Path)
    args=parser.parse_args()
    result=audit(args)
    if args.out:
        args.out.write_text(json.dumps(result,indent=2)+"\n")
    # Logs stay concise; the file includes every independently replayed record.
    compact={k:v for k,v in result.items() if k not in ("verified_trials","summary")}
    if "summary" in result:
        compact["by_policy"]={p:{a:r["by_family"]["all"][a] for a in ("raw","post")}
                              for p,r in result["summary"]["by_policy"].items()}
    print(json.dumps(compact,indent=2))


if __name__=="__main__":
    main()

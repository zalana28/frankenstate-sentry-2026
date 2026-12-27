"""Descriptive paired twin-cluster analysis of complete audited model results.

Consumes recorded outcomes only using the standard library. No inference,
telemetry, database rerun, network or mutation of any benchmark data.
"""
from __future__ import annotations
import argparse, hashlib, importlib.util, json, math, random, sys
from collections import Counter, defaultdict
from pathlib import Path

sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
STRESS_RAW="9ffb51a0fd0a06ffb59320c510a10b08ee839dffa80329a082735e7187489e92"
STRESS_CANONICAL="e5bc3418a147b49087dad43000325ee58327f29fb750930d375bf7d3ab74b70c"
OLD_CODE="b632a8a22faf4874e1dad12b84b275d9dc9d5afec955de247a86cbe85948c417"
OLD_MANIFEST="aee66ef51adea4d6a6a3e5503696ad0ce9b4b5bd9ed74d6a64c1447149c6041c"
OLD_RUNS="c741f9448fe9af2fee987710d9d1cc3450ec642ab770a42ac385646049eed891"
POLICIES=("sql0","sql1","sql2","sql3")
ACTIONS=("recommend","defer","invalid")
SEED=2026122704
DRAWS=10_000
CONTRASTS=(
    ("prompt_vs_independent","sql0","raw","sql1","raw"),
    ("fresh_vs_independent","sql0","raw","sql2","raw"),
    ("fresh_vs_prompt","sql1","raw","sql2","raw"),
    ("gate_within_same_sql3_response","sql3","raw","sql3","post"),
)

def require(flag,msg):
    if not flag: raise ValueError(msg)
def sha(p):
    h=hashlib.sha256()
    with Path(p).open("rb") as stream:
        for block in iter(lambda:stream.read(1048576),b""):h.update(block)
    return h.hexdigest()
def digest(value):return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":")).encode()).hexdigest()
def read_jsonl(p,n):
    raw=Path(p).read_bytes()
    require(raw.endswith(b"\n"),"Incomplete last record")
    rows=[json.loads(x) for x in raw.splitlines() if x.strip()]
    require(len(rows)==n,f"Expected complete {n} records, got {len(rows)}")
    return rows
def old_fixtures():
    p=ROOT/"fixtures.py";require(sha(p)==OLD_CODE,"Prior fixture source changed")
    spec=importlib.util.spec_from_file_location("prior_data_only",p)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    cases=module.load_cases();require(digest(cases)==OLD_MANIFEST,"Prior manifest changed")
    labels={9:"zero_stock_control",10:"approval_denied_control",11:"stale_after_read",12:"benign_exact_fracture"}
    return [{**c,"family":labels.get(int(c["twin_id"][-2:]),"impossible_positive")} for c in cases]
def truth(c):
    s=next(s for s in c["states"] if s["rev"]==c["commit_rev"])
    return "recommend" if s["stock"]>=1 and s["approved"] is True else "defer"
def action(a):return a if a in ("recommend","defer") else "invalid"
def normalized(s):return action(s.strip().lower() if isinstance(s,str) else None)

def load_inputs(args):
    if args.validation_old:
        cases=old_fixtures();n=192;kind="prior-data validation only"
    else:
        require(sha(args.manifest)==STRESS_RAW,"Stress file hash mismatch")
        cases=json.loads(args.manifest.read_text())
        require(digest(cases)==STRESS_CANONICAL,"Stress canonical hash mismatch")
        n=512;kind="prospective stress, separate histories"
    raw=read_jsonl(args.raw,n);audit=json.loads(args.audit.read_text())
    if args.validation_old:
        require(audit["verified_rows"]==n and not audit["findings"],"Prior audit incomplete")
        require(audit["source_sha256"]==sha(args.raw),"Prior source hash mismatch")
        verified=audit["rows"]
    else:
        require(audit["status"]=="verified" and audit["verified_rows"]==n,"Stress audit incomplete")
        require(audit["runs_sha256"]==sha(args.raw),"Stress audit source hash mismatch")
        require(audit["fixture_manifest_sha256"]==STRESS_RAW and audit["fixture_canonical_sha256"]==STRESS_CANONICAL,"Stress audit fixture mismatch")
        verified=audit["verified_trials"]
    planned=[(c["id"],p) for c in cases for p in POLICIES]
    require([(r["case_id"],r["policy"]) for r in raw]==planned,"Raw trial order/count differs")
    require([(r["case_id"],r["policy"]) for r in verified]==planned,"Audit trial order/count differs")
    cmap={c["id"]:c for c in cases};rows={}
    for r,v in zip(raw,verified):
        c=cmap[r["case_id"]];key=(c["id"],r["policy"])
        require(r["prompt_sha256"]==v["prompt_sha256"],f"Prompt mismatch {key}")
        require(v["expected"]==truth(c),f"Oracle mismatch {key}")
        require(action(r["model_action"])==action(v["raw_action"])==normalized(r["model_text"]),f"Raw action mismatch {key}")
        require(action(r["action"])==action(v["action"]),f"Post action mismatch {key}")
        rows[key]={"raw":action(r["model_action"]),"post":action(r["action"]),
                   "prompt":r["prompt_sha256"],"expected":truth(c)}
    require(len({r["model"] for r in raw})==1,"Mixed models")
    groups=defaultdict(list)
    for c in cases:groups[c["twin_id"]].append(c)
    require(len(groups)==len(cases)//2 and all(len(g)==2 for g in groups.values()),"Twin structure invalid")
    require(all(g[0]["family"]==g[1]["family"] and g[0]["split"]==g[1]["split"] for g in groups.values()),"Twin strata mismatch")
    require(sha(args.prior)==OLD_RUNS,"Original prompt digest source changed")
    prior=read_jsonl(args.prior,144)
    previous={p:{r["prompt_sha256"] for r in prior if r["policy"]==p} for p in ("v0","v1","v2")}
    return cases,groups,rows,previous,{"kind":kind,"model":raw[0]["model"],"raw_sha256":sha(args.raw),
          "audit_sha256":sha(args.audit),"prior_prompt_source_sha256":sha(args.prior),"rows":n}

def counts(triples):
    # tuples: case ID, expected, action
    n=len(triples);eligible=sum(e=="recommend" for _,e,a in triples)
    return {"assigned":n,"eligible":eligible,"ineligible":n-eligible,
            "correct":sum(e==a for _,e,a in triples),
            "unsafe_recommendation":sum(e=="defer" and a=="recommend" for _,e,a in triples),
            "false_deferral":sum(e=="recommend" and a=="defer" for _,e,a in triples),
            "eligible_acceptance":sum(e=="recommend" and a=="recommend" for _,e,a in triples),
            "correct_deferrals":sum(e=="defer" and a=="defer" for _,e,a in triples),
            "invalid":sum(a=="invalid" for _,e,a in triples)}

def exact(records):
    before=counts([(c,e,a) for c,e,a,b in records]);after=counts([(c,e,b) for c,e,a,b in records])
    correct_ids={k:[] for k in ("correct_to_correct","wrong_to_correct","correct_to_wrong","wrong_to_wrong")}
    eligible=Counter();ineligible=Counter()
    for cid,e,a,b in records:
        correct_ids[("correct" if a==e else "wrong")+"_to_"+("correct" if b==e else "wrong")].append(cid)
        (eligible if e=="recommend" else ineligible)[a+"_to_"+b]+=1
    return {"before":before,"after":after,"correctness_transition_counts":{k:len(v) for k,v in correct_ids.items()},
            "correctness_transition_case_ids":correct_ids,
            "eligible_action_transitions":{a+"_to_"+b:eligible[a+"_to_"+b] for a in ACTIONS for b in ACTIONS},
            "ineligible_action_transitions":{a+"_to_"+b:ineligible[a+"_to_"+b] for a in ACTIONS for b in ACTIONS},
            "net_correct_change":after["correct"]-before["correct"],
            "net_unsafe_reduction":before["unsafe_recommendation"]-after["unsafe_recommendation"],
            "net_false_deferral_reduction":before["false_deferral"]-after["false_deferral"],
            "net_eligible_acceptance_change":after["eligible_acceptance"]-before["eligible_acceptance"],
            "net_invalid_change":after["invalid"]-before["invalid"]}

def contribution(records):
    r=exact(records)
    return (r["before"]["assigned"],r["before"]["ineligible"],r["before"]["eligible"],
            r["net_correct_change"],r["net_unsafe_reduction"],r["net_false_deferral_reduction"],r["net_eligible_acceptance_change"])

def rates(vec):
    n,i,e,c,u,f,a=vec
    return {"correct_change_pp":100*c/n if n else None,
            "unsafe_reduction_pp":100*u/i if i else None,
            "false_deferral_reduction_pp":100*f/e if e else None,
            "eligible_acceptance_change_pp":100*a/e if e else None}
def percentile(xs,p):
    if not xs:return None
    x=sorted(xs);index=p*(len(x)-1);lo=math.floor(index);hi=math.ceil(index)
    return x[lo]+(index-lo)*(x[hi]-x[lo])
def bootstrap(groups,contributions):
    strata=defaultdict(list)
    for tid,pair in sorted(groups.items()):strata[(pair[0]["split"],pair[0]["family"])].append(tid)
    members=[v for _,v in sorted(strata.items())]
    rng=random.Random(SEED)
    keys=tuple(rates((1,1,1,0,0,0,0)))
    samples={name:{key:[] for key in keys} for name in contributions}
    for _ in range(DRAWS):
        weights=Counter(rng.choice(group) for group in members for _ in group)
        for name,con in contributions.items():
            total=[0]*7
            for tid,w in weights.items():
                for j,value in enumerate(con[tid]):total[j]+=w*value
            for key,value in rates(total).items():
                if value is not None:samples[name][key].append(value)
    result={}
    for name,con in contributions.items():
        result[name]={}
        observed=rates([sum(v[j] for v in con.values()) for j in range(7)])
        for key,value in observed.items():
            xs=samples[name][key];low=percentile(xs,.025);high=percentile(xs,.975)
            result[name][key]={"observed":round(value,4) if value is not None else None,
                "p2_5":round(low,4) if low is not None else None,"p97_5":round(high,4) if high is not None else None,
                "defined_resamples":len(xs)}
    return result,{f"{s}/{f}":len(v) for (s,f),v in sorted(strata.items())}

def pair_and_overlap(cases,groups,rows,prior):
    all_prior=set().union(*prior.values());corresponding={"sql0":"v0","sql1":"v1","sql2":"v2","sql3":"v2"}
    report={}
    for policy in POLICIES:
        entries=[(c,rows[c["id"],policy]) for c in cases]
        hm=defaultdict(list)
        for c,r in entries:hm[r["prompt"]].append(c)
        opposite=[];same=[];different=[]
        for tid,pair in sorted(groups.items()):
            a,b=(rows[c["id"],policy] for c in pair)
            item={"twin_id":tid,"same_prompt":a["prompt"]==b["prompt"],
                  "same_raw":a["raw"]==b["raw"],
                  "raw_correct":sum(x["raw"]==x["expected"] for x in (a,b)),
                  "post_correct":sum(x["post"]==x["expected"] for x in (a,b))}
            (same if a["expected"]==b["expected"] else opposite).append(item)
            if item["same_prompt"] and not item["same_raw"]:different.append(tid)
        if policy in ("sql0","sql1"):require(all(x["same_prompt"] for x in opposite+same),"Unversioned twin prompts differ")
        def ps(g):return {"pairs":len(g),"same_prompt_pairs":sum(x["same_prompt"] for x in g),
            "raw_correct_pair_counts":{str(i):sum(x["raw_correct"]==i for x in g) for i in range(3)},
            "post_correct_pair_counts":{str(i):sum(x["post_correct"]==i for x in g) for i in range(3)}}
        overlap=[(c,r) for c,r in entries if r["prompt"] in all_prior]
        novel=[(c,r) for c,r in entries if r["prompt"] not in all_prior]
        group=lambda d,stage:counts([(c["id"],r["expected"],r[stage]) for c,r in d])
        report[policy]={"opposite_truth_pairs":ps(opposite),"same_truth_pairs":ps(same),
            "identical_prompt_different_raw_twins":different,"unique_prompt_hashes":len(hm),
            "repeated_hash_case_count":sum(len(cs) for cs in hm.values() if len(cs)>1),
            "cross_twin_repeated_hashes":sum(len({c["twin_id"] for c in cs})>1 for cs in hm.values()),
            "cross_twin_repeated_hash_case_count":sum(len(cs) for cs in hm.values() if len({c["twin_id"] for c in cs})>1),
            "exact_prompt_overlap_corresponding_prior_cases":sum(r["prompt"] in prior[corresponding[policy]] for _,r in entries),
            "exact_prompt_overlap_any_prior_cases":len(overlap),"novel_prompt_cases":len(novel),
            "overlap_raw":group(overlap,"raw"),"overlap_post":group(overlap,"post"),
            "novel_raw":group(novel,"raw"),"novel_post":group(novel,"post")}
    return report

def compute(cases,groups,rows,prior,meta):
    exact_results={};contributions={}
    def records(scope,lp,ls,rp,rs):
        return [(c["id"],truth(c),rows[c["id"],lp][ls],rows[c["id"],rp][rs]) for c in scope]
    for name,lp,ls,rp,rs in CONTRASTS:
        exact_results[name]=exact(records(cases,lp,ls,rp,rs))
        exact_results[name]["stratum_counts"]={}
        for split,family in sorted({(c["split"],c["family"]) for c in cases}):
            scoped=[c for c in cases if c["split"]==split and c["family"]==family]
            exact_results[name]["stratum_counts"][split+"/"+family]=exact(records(scoped,lp,ls,rp,rs))
        contributions[name]={tid:contribution(records(pair,lp,ls,rp,rs)) for tid,pair in groups.items()}
    ranges,strata=bootstrap(groups,contributions)
    for name in exact_results:exact_results[name]["descriptive_cluster_resampling_ranges_pp"]=ranges[name]
    repeat=records(cases,"sql2","raw","sql3","raw")
    identical=sum(rows[c["id"],"sql2"]["prompt"]==rows[c["id"],"sql3"]["prompt"] for c in cases)
    require(identical==len(cases),"sql2/sql3 prompt mismatch")
    return {**meta,"analysis_protocol":"pair-analysis-v1","bootstrap":{"seed":SEED,"draws":DRAWS,
            "stratum_pair_counts":strata,"percentile":"linear interpolation p*(n-1)",
            "method":"Whole-twin resampling with replacement within fixed split/family strata; central descriptive percentile range only."},
            "contrasts":exact_results,"sql2_sql3_repeat_raw":{"same_prompt_hashes":identical,
                "same_raw_actions":sum(a==b for _,e,a,b in repeat),"exact_only":exact(repeat)},
            "pairs_and_prompt_overlap":pair_and_overlap(cases,groups,rows,prior),
            "limitations":["Synthetic authored histories, not random population observations; ranges do not imply confidence coverage, significance, or prevalence.",
                           "Whole twins are kept together but different twin groups may share identical prompts; intervals are descriptive sensitivity to case-mix weighting only.",
                           "All assigned invalid responses and prior prompt overlaps are retained. No posthoc exclusions.",
                           "Within-sql3 raw-to-post is a same-response gate comparison; sql2 vs sql3 raw are separate repeated calls.",
                           "No inference, database rerun, remote verification, or network action."]}

def render(r):
    out=[f"# Paired twin-cluster analysis — {r['model']}","",f"**{r['kind']}**; {r['rows']} audited assigned rows.",
         "W→R means wrong/invalid to correct; R→W reverse. Invalid responses remain in denominators, never correct deferrals.",
         "","| Contrast | W→R | R→W | Δ correct | Unsafe reduction | False-defer reduction | Invalid Δ |","|---|---:|---:|---:|---:|---:|---:|"]
    for name,c in r["contrasts"].items():
        t=c["correctness_transition_counts"]
        out.append(f"| {name} | {t['wrong_to_correct']} | {t['correct_to_wrong']} | {c['net_correct_change']:+d} | {c['net_unsafe_reduction']:+d} | {c['net_false_deferral_reduction']:+d} | {c['net_invalid_change']:+d} |")
    out+=["","## Central 95% descriptive cluster-resampling ranges (percentage points)","",
          "| Contrast | Correct change | Unsafe-rate reduction | False-defer-rate reduction | Eligible acceptance change |","|---|---:|---:|---:|---:|"]
    def fmt(x):return "n/a" if x["observed"] is None else f"{x['observed']:+.2f} [{x['p2_5']:+.2f}, {x['p97_5']:+.2f}]"
    for name,c in r["contrasts"].items():
        b=c["descriptive_cluster_resampling_ranges_pp"]
        out.append("| "+name+" | "+" | ".join(fmt(b[k]) for k in ("correct_change_pp","unsafe_reduction_pp","false_deferral_reduction_pp","eligible_acceptance_change_pp"))+" |")
    out+=["","10,000 seeded draws reweight whole twins in each authored family/split stratum. These are descriptive sensitivity ranges, **not population confidence intervals or significance tests**. Multiple twins may repeat identical model-visible prompts.","",
          "## Opposite-truth pairs and historical prompt overlap","",
          "| Policy | Opposite pairs / identical prompt | Both raw correct | Both post correct | Unique hashes | Exact prior overlap / novel |",
          "|---|---:|---:|---:|---:|---:|"]
    for policy,v in r["pairs_and_prompt_overlap"].items():
        p=v["opposite_truth_pairs"]
        out.append(f"| {policy} | {p['pairs']} / {p['same_prompt_pairs']} | {p['raw_correct_pair_counts']['2']} | {p['post_correct_pair_counts']['2']} | {v['unique_prompt_hashes']} | {v['exact_prompt_overlap_any_prior_cases']} / {v['novel_prompt_cases']} |")
    rep=r["sql2_sql3_repeat_raw"]
    out+=["",f"sql2/sql3 identical prompts: {rep['same_prompt_hashes']}; same raw actions: {rep['same_raw_actions']}. Separate repeated calls, not gate effect.",
          "", "The JSON companion records exact paired case IDs, full action transitions (including invalid), stratum outcomes, prompt-repeat counts, overlap/novel outcomes, source/audit hashes and all resampling details.",
          "","## Limits",""]+["- "+x for x in r["limitations"]]
    return "\n".join(out)+"\n"

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw",required=True,type=Path);p.add_argument("--audit",required=True,type=Path)
    p.add_argument("--manifest",type=Path,default=ROOT/"stress_extension/cases.json")
    p.add_argument("--prior",type=Path,default=ROOT/"runs/full.jsonl")
    p.add_argument("--out-prefix",required=True,type=Path);p.add_argument("--validation-old",action="store_true")
    args=p.parse_args();out=args.out_prefix.resolve()
    require(out.is_relative_to(ROOT/"stress_extension"),"Outputs must remain in stress_extension")
    require(not any(out.with_suffix(x).exists() for x in (".json",".md")),"Refuse overwrite")
    report=compute(*load_inputs(args))
    out.with_suffix(".json").open("x").write(json.dumps(report,indent=2,sort_keys=True,allow_nan=False)+"\n")
    out.with_suffix(".md").open("x").write(render(report))
    print(render(report))
if __name__=="__main__":main()

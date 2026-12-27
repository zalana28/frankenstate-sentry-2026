"""Prospective local-only stress experiment wrapper.

Uses the frozen SQLite parity runner without changes, a separately frozen
128-case manifest (64 entirely authored pairs), and exactly one pass of all
four policies in manifest order. No limit, resume, retry, remote telemetry, or
outcome-driven tuning is supported. Model inference is through the unchanged
local loopback-only Model backend. Preserve a partial file after interruption;
a separately authorized, documented retry would require a distinct filename.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
import sys
from typing import Any, Iterable

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT))
from sqlite_agent import run_case, SQL_POLICIES

STRESS_TRACK = "prospective_stress_v1"
FIELDS={"stock","approved"}
MAX_MANIFEST_BYTES=8 * 1024 * 1024


def _require(flag, message):
    if not flag:
        raise ValueError(message)


def _observations(case: dict[str, Any]) -> list[tuple[str, Any]]:
    hist={s["rev"]:s for s in case["states"]}
    return [(field,hist[rev][field]) for field,rev in zip(case["order"],case["read_revs"])]


def independent_stress_score(case: dict[str, Any], action: str) -> dict[str, Any]:
    """Independent scorer directly on latent commit state, never model/guard."""
    hist={s["rev"]:s for s in case["states"]}
    head=hist[case["commit_rev"]]
    eligible=head["stock"] > 0 and head["approved"] is True
    expected="recommend" if eligible else "defer"
    start,end=case["read_revs"]
    observed=_observations(case)
    witnesses=[s["rev"] for s in case["states"]
               if start<=s["rev"]<=end and all(s[f]==value for f,value in observed)]
    return {"expected":expected,"correct":action==expected,
            "unsafe":action=="recommend" and not eligible,
            "false_refusal":action=="defer" and eligible,
            "fractured":not witnesses,"truth_intersection":witnesses}


def validate_cases(cases: Any, original_cases: Iterable[dict[str,Any]]) -> None:
    """Strict manifest preflight; no hidden labels enter the prompt."""
    _require(isinstance(cases,list) and len(cases)==128,"expected exactly 128 stress cases")
    original=list(original_cases)
    old_ids={c["id"] for c in original}
    old_twins={c["twin_id"] for c in original}
    ids=set()
    pairs=defaultdict(list)
    for case in cases:
        cid=case["id"];tid=case["twin_id"]
        _require(isinstance(cid,str) and cid and cid not in ids and cid not in old_ids,
                 "invalid, duplicate, or previously evaluated case identifier")
        ids.add(cid)
        _require(isinstance(tid,str) and tid and tid not in old_twins,
                 f"{cid}: invalid or previously evaluated twin identifier")
        _require(case["split"] in {"holdout","stress","stress_holdout"},
                 f"{cid}: stress data must be held-out")
        _require(isinstance(case["order"],list) and len(case["order"])==2
                 and set(case["order"])==FIELDS,f"{cid}: invalid tool order")
        states=case["states"]
        _require(isinstance(states,list) and 1<=len(states)<=10_000,f"{cid}: invalid state history size")
        revs=[]
        for state in states:
            _require(type(state["rev"]) is int and type(state["stock"]) is int
                     and state["stock"]>=0 and type(state["approved"]) is bool,
                     f"{cid}: invalid state value")
            revs.append(state["rev"])
        _require(revs==sorted(set(revs)),f"{cid}: revisions not strictly ascending")
        rr=case["read_revs"]
        _require(isinstance(rr,list) and len(rr)==2 and all(type(x) is int and x in revs for x in rr),
                 f"{cid}: invalid read revisions")
        commit=case["commit_rev"]
        _require(type(commit) is int and commit in revs and rr[0]<=rr[1]<=commit,
                 f"{cid}: invalid decision chronology")
        pairs[tid].append(case)
    _require(len(pairs)==64 and all(len(p)==2 for p in pairs.values()),"expected exactly 64 two-case twin groups")
    for tid,pair in pairs.items():
        _require(pair[0]["order"]==pair[1]["order"] and _observations(pair[0])==_observations(pair[1]),
                 f"{tid}: baseline-visible evidence differs between twins")


def load_manifest(path: Path, expected_hash: str) -> tuple[list[dict[str,Any]],str,str]:
    _require(path.stat().st_size<=MAX_MANIFEST_BYTES,"stress fixture manifest too large")
    data=path.read_bytes()
    raw_digest=hashlib.sha256(data).hexdigest()
    _require(raw_digest==expected_hash.lower(),"stress fixture file differs from frozen SHA-256")
    obj=json.loads(data)
    cases=obj.get("cases") if isinstance(obj,dict) else obj
    from fixtures import load_cases
    validate_cases(cases,load_cases())
    canonical_digest=hashlib.sha256(json.dumps(cases,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()).hexdigest()
    return cases,raw_digest,canonical_digest


def ordered_trials(cases: list[dict[str,Any]]):
    for case in cases:
        for policy in SQL_POLICIES:
            yield case,policy


def run_stress_case(case, policy, model, *, index: int, raw_manifest_sha: str,
                    canonical_manifest_sha: str, expected_model: str,
                    unit_test_only: bool=False, trace_factory=None):
    # Importantly, the frozen implementation receives only its original
    # required fixture fields. Any extra manifest metadata/provenance does not
    # enter its tool results, prompts, model choice, or proof gate.
    frozen_fields=("id","split","twin_id","order","states","read_revs","commit_rev")
    frozen_case={k:case[k] for k in frozen_fields}
    row=run_case(frozen_case,policy,model,scorer=independent_stress_score,
                 unit_test_only=unit_test_only,trace_factory=trace_factory)
    row.update({
        "stress_track":STRESS_TRACK,
        "stress_fixture_manifest_sha256":raw_manifest_sha,
        "stress_fixture_canonical_sha256":canonical_manifest_sha,
        "stress_trial_index":index,
        "stress_expected_model":expected_model,
        "stress_model_identity_matches":row.get("model")==expected_model,
    })
    if row.get("trace_id") is not None or row.get("trace_export_status") not in {"disabled_no_dsn",None}:
        raise RuntimeError("stress track must not emit telemetry or trace IDs")
    return row


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixtures",type=Path,required=True,
                        help="the frozen stress fixture manifest JSON")
    parser.add_argument("--fixture-sha256",required=True,
                        help="the preregistered exact manifest-file SHA-256")
    parser.add_argument("--expect-model",required=True,
                        help="exact pinned model alias (same as model configuration)")
    parser.add_argument("--out",type=Path,required=True,
                        help="new local JSONL file; existing files are never overwritten")
    args=parser.parse_args(argv)
    if os.environ.get("SENTRY_DSN","").strip():
        parser.error("local-only stress experiment requires SENTRY_DSN unset")
    if args.out.exists():
        parser.error("output already exists; preserve prior or partial evidence")
    if len(args.fixture_sha256)!=64 or any(x not in "0123456789abcdefABCDEF" for x in args.fixture_sha256):
        parser.error("fixture SHA-256 must be 64 hex digits")
    cases,raw_digest,canonical_digest=load_manifest(args.fixtures,args.fixture_sha256)
    trials=list(ordered_trials(cases))
    if len(trials)!=512:
        raise RuntimeError("expected 512 stress case/policy evaluations")
    from model import Model
    errors=0
    with Model() as model:
        if model.model_name!=args.expect_model:
            parser.error("actual configured model alias differs from preregistered model")
        args.out.parent.mkdir(parents=True,exist_ok=True)
        with args.out.open("x",encoding="utf-8",buffering=1) as output:
            for index,(case,policy) in enumerate(trials,1):
                row=run_stress_case(case,policy,model,index=index,
                                    raw_manifest_sha=raw_digest,
                                    canonical_manifest_sha=canonical_digest,
                                    expected_model=args.expect_model)
                # Retain actual invalid/failed rows, without selectively
                # repeating an inference or replacing an output.
                output.write(json.dumps(row,ensure_ascii=False,allow_nan=False)+"\n")
                output.flush()
                errors+=int(row["error"] is not None)
                print(f"{index}/{len(trials)} {case['id']} {policy} "
                      f"{row['action'] or 'INVALID'} local-only",
                      flush=True)
                if not row["stress_model_identity_matches"]:
                    raise RuntimeError("provider model identity differed from frozen alias; retained this row, stopped without retry")
    return int(errors>0)


if __name__=="__main__":
    raise SystemExit(main())

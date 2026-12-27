#!/usr/bin/env python3
"""Final FRANKENSTATE release readiness and explicit ZIP assembly.

Separate from the delivered checkpoint. Validates full prospective stress runs,
exact unreconstructed JSON integers, independently audited source digests and
local-only trace state. No networking, model calls or research runner imports.
A final artifact hash manifest and explicit --build are required to create ZIP.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import stat
import sys
import zipfile
import zlib

import package_release as base

ROOT = Path(__file__).resolve().parents[1]
CONFIG = "tools/final_release_allowlist.json"
DECIMAL_BOUNDARY = 2**53
SQLITE_MAX = 2**63 - 1


def require(flag, message):
    if not flag:
        raise ValueError(message)


def strict_int(value):
    return type(value) is int


def strict_same(value, expected):
    return type(value) is type(expected) and value == expected


def rows_from(data):
    return [json.loads(line) for line in data.splitlines() if line.strip()]


def verify_checkpoint(config, issues):
    rel = config["checkpoint"]["file"]
    if rel != "FRANKENSTATE-review-checkpoint.zip":
        issues.append("unexpected checkpoint filename")
        return
    p = ROOT / rel
    try:
        st = p.lstat()
        require(stat.S_ISREG(st.st_mode) and not p.is_symlink(), "checkpoint is not a regular file")
        require(base.digest(p.read_bytes()) == config["checkpoint"]["sha256"], "checkpoint digest mismatch")
    except (OSError, ValueError):
        issues.append("previous private checkpoint unavailable or modified; refuse final build")


def verify_manifest(config, contents):
    spec = config["stress"]
    data = contents[spec["cases"]]
    require(base.digest(data) == spec["raw_sha256"], "stress raw manifest digest differs from frozen value")
    cases = json.loads(data)
    require(type(cases) is list and len(cases) == spec["case_count"], "stress case count or shape differs")
    canonical = hashlib.sha256(json.dumps(cases, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()).hexdigest()
    require(canonical == spec["canonical_sha256"], "stress canonical fixture digest differs")
    ids, twins, large = set(), Counter(), Counter()
    for case in cases:
        cid = case["id"]
        require(type(cid) is str and cid not in ids, "duplicate stress fixture identity")
        ids.add(cid)
        twins[case["twin_id"]] += 1
        revs = []
        for row in case["states"]:
            rev, stock, approval = row["rev"], row["stock"], row["approved"]
            require(strict_int(rev) and strict_int(stock) and 0 <= stock <= SQLITE_MAX and type(approval) is bool, "non-exact integer or boolean in frozen fixture")
            revs.append(rev)
            if stock > DECIMAL_BOUNDARY: large[stock] += 1
        require(revs == sorted(set(revs)), "invalid fixture revision timeline")
        require(strict_int(case["commit_rev"]) and case["commit_rev"] in revs, "invalid fixture commit revision")
        require(len(case["read_revs"]) == 2 and all(strict_int(x) and x in revs for x in case["read_revs"]), "invalid fixture read revision")
    require(len(twins) == spec["pair_count"] and set(twins.values()) == {2}, "invalid twin group count")
    require((2**53 + 1) in large and (2**63 - 2) in large, "frozen large-integer edge values missing")
    return cases, canonical, {str(k):v for k,v in sorted(large.items())}


def require_observation(observation, history, large_counts):
    revision, tool = observation["revision"], observation["tool"]
    require(strict_int(revision) and revision in history and tool in {"stock", "approved"}, "invalid stress observation identity")
    require(strict_same(observation["value"], history[revision][tool]), "stress observation differs from exact integer/boolean in committed fixture")
    if tool == "stock" and observation["value"] > DECIMAL_BOUNDARY:
        large_counts["read_values"] += 1


def require_proof(proof, history, large_counts):
    if proof is None:
        return
    witness = proof["witness_revision"]
    require(strict_int(witness) and witness in history, "invalid proof witness revision")
    require(strict_same(proof["witness_stock"], history[witness]["stock"]) and strict_same(proof["witness_approved"], history[witness]["approved"]), "proof witness differs from exact committed state")
    if proof["witness_stock"] > DECIMAL_BOUNDARY: large_counts["proof_values"] += 1


def verify_stress_rows(config, contents, rel, cases, canonical):
    spec = config["stress"]
    model = spec["models"][rel]["model"]
    policies = spec["policies"]
    expected = [(c, p) for c in cases for p in policies]
    rows = rows_from(contents[rel])
    require(len(rows) == len(expected) == 512, "must contain exactly 512 assigned stress attempts")
    counts, large = Counter(), Counter()
    for index, (row, (case, policy)) in enumerate(zip(rows, expected), 1):
        require(row.get("case_id") == case["id"] and row.get("twin_id") == case["twin_id"] and row.get("policy") == policy, "stress trial order or identity differs")
        require(strict_int(row.get("stress_trial_index")) and row["stress_trial_index"] == index, "non-exact or unexpected stress trial index")
        require(row.get("model") == model == row.get("stress_expected_model") and row.get("stress_model_identity_matches") is True and row.get("unit_test_only") is False, "unexpected stress model identity or unit-test record")
        require(row.get("stress_track") == spec["track"] and row.get("stress_fixture_manifest_sha256") == spec["raw_sha256"] and row.get("stress_fixture_canonical_sha256") == canonical, "stress fixture/track hash mismatch")
        require(row.get("trace_id") is None and row.get("trace_export_status") == "disabled_no_dsn" and row.get("trace_export_error") is None, "stress rows must be local-only without trace IDs or cloud export")
        require(strict_same(row["commit_rev"], case["commit_rev"]), "stress commit revision differs")
        require(row["scheduled_read_revs"] == case["read_revs"] and all(strict_int(v) for v in row["scheduled_read_revs"]), "stress read revisions are not exact frozen integers")
        history = {state["rev"]: state for state in case["states"]}
        # Validate every observed numeric/boolean value against its original state.
        # Failed attempts remain retained; any absent diagnostic steps are left for
        # the independent audit, rather than manufacturing values or coercions.
        for field in ("initial_reads", "reads"):
            for observation in row.get(field) or []:
                require_observation(observation, history, large)
        for event in row.get("sql_events") or []:
            if event.get("operation") == "writer_commit":
                revision = event["revision"]
                require(strict_int(revision) and revision in history, "invalid writer revision")
                require(strict_same(event["stock"], history[revision]["stock"]) and strict_same(event["approved"], history[revision]["approved"]), "writer event differs from exact frozen integer/boolean")
                if event["stock"] > DECIMAL_BOUNDARY: large["writer_values"] += 1
            elif event.get("operation") == "reader_select":
                require_observation(event, history, large)
            elif event.get("operation") == "proof_and_receipt_commit_and_readback":
                require_proof(event.get("proof"), history, large)
        require_proof(row.get("proof"), history, large)
        counts[policy] += 1
    require(all(counts[p] == len(cases) for p in policies), "stress policy denominator differs")
    require(large["writer_values"] > 0, "no large-integer writer values verified in stress evidence")
    return {"path":rel, "rows":len(rows), "model":model, "local_only":True,
            "null_trace_ids":len(rows), "counts":dict(counts), "exact_large_integer_values_checked":dict(large),
            "raw_sha256":base.digest(contents[rel])}


def verify_independent_audit(config, contents, run_path, status, canonical):
    model_spec = config["stress"]["models"][run_path]
    rel = model_spec["audit"]
    obj = json.loads(contents[rel]); model = model_spec["model"]
    require(obj.get("status") == "verified", "independent stress audit lacks verified status")
    require(obj.get("model") == model and obj.get("runs_sha256") == status["raw_sha256"], "independent stress audit model or raw evidence hash mismatch")
    require(obj.get("fixture_manifest_sha256") == config["stress"]["raw_sha256"] and obj.get("fixture_canonical_sha256") == canonical, "independent stress audit manifest mismatch")
    require(strict_same(obj.get("assigned_rows"),512) and strict_same(obj.get("verified_rows"),512), "independent stress audit denominator is incomplete")
    require(obj.get("remote_status") == "local_only_no_dsn_no_cloud_emission" and strict_same(obj.get("null_trace_ids"),512), "independent stress audit improperly claims cloud activity")
    require(obj.get("original_runs_sha256") == base.digest(contents["runs/full.jsonl"]), "independent stress audit prior log hash differs")
    require(obj.get("prior_independent_audit_sha256") == base.digest(contents["audit/audit_sqlite_model.py"]), "independent prior-audit source hash differs")
    require(obj.get("wrapper_sha256") == base.digest(contents["audit/audit_stress.py"]), "independent stress-audit source hash differs")
    verified = obj.get("verified_trials")
    require(type(verified) is list and len(verified) == 512, "independent stress audit entries incomplete")
    original = rows_from(contents[run_path])
    require({(r["case_id"],r["policy"]) for r in verified} == {(r["case_id"],r["policy"]) for r in original}, "independent stress audit covers different assigned case/policy set")
    return {"path":rel,"verified_rows":512,"raw_audit_sha256":base.digest(contents[rel]),"cloud_receipt_claim":False}


def verify_paired_analysis(config,contents,run_path,status,audit_status):
    rel=config["stress"]["paired_analysis"][run_path]
    obj=json.loads(contents[rel])
    require(strict_same(obj.get("rows"),512) and obj.get("model")==status["model"], "paired analysis assigned rows/model differs")
    require(obj.get("raw_sha256")==status["raw_sha256"] and obj.get("audit_sha256")==audit_status["raw_audit_sha256"], "paired analysis raw/audit digest mismatch")
    require(obj.get("prior_prompt_source_sha256")==base.digest(contents["runs/full.jsonl"]), "paired analysis original prompt log hash mismatch")
    return {"path":rel,"rows":512,"sha256":base.digest(contents[rel])}


def verify_scope_status(config,contents):
    status=json.loads(contents["audit/proof-status.json"])
    all_rows=status["all_model_records"]
    expected={"complete_rows":1552,"actual_model_calls":1552,"recorded_tool_calls":6064,
              "remote_aggregate_confirmed_original_model_records":144,
              "additional_sdk_ids_remote_receipt_unverified":192,"local_only_no_dsn_model_records":1216,
              "unique_sdk_ids_total":336,"null_ids_total":1216,"remote_confirmed_ui_agent_runs":144,
              "remote_confirmed_ui_tool_calls":432,"remote_confirmed_ui_spans":720,
              "all_remote_trace_ids_individually_reconciled":False,"separate_mechanics_records":81,
              "mechanics_model_calls":0,"mechanics_sentry_trace_ids":0}
    require(all(strict_same(all_rows.get(k),v) for k,v in expected.items()),"final evidence scope count or remote receipt boundary differs")
    for label,path in (("stress_qwen","runs/stress-qwen-local.jsonl"),("stress_smollm2","runs/stress-smollm2-local.jsonl")):
        obj=status[label]; audit=config["stress"]["models"][path]["audit"]
        require(obj.get("sha256")==base.digest(contents[path]) and obj.get("audit_sha256")==base.digest(contents[audit]),"final evidence scope stress hashes differ")
        require(strict_same(obj.get("null_trace_ids"),512) and strict_same(obj.get("trace_id_count"),0) and strict_same(obj.get("audit_verified_rows"),512),"final evidence scope improperly claims remote stress IDs or incomplete independent audit")
    paths=["runs/full.jsonl","runs/sqlite-full-qwen.jsonl","runs/sqlite-full-smollm2-local.jsonl","runs/stress-qwen-local.jsonl","runs/stress-smollm2-local.jsonl"]
    rows=[r for p in paths for r in rows_from(contents[p])]
    require(len(rows)==1552 and sum(r["model_calls"] for r in rows)==1552 and sum(r["tool_calls"] for r in rows)==6064 and sum(r.get("trace_id") is None for r in rows)==1216,"final scope totals do not match released raw actual records")
    return expected


def verify_semantic_lens(config,contents):
    rel="audit/stress-semantic-diagnostics.jsonl"
    diagnostics=rows_from(contents[rel])
    require(len(diagnostics)==1024, "stress semantic diagnostic denominator differs")
    originals={}
    for path,spec in config["stress"]["models"].items():
        for row in rows_from(contents[path]):
            key=(Path(path).name,row["case_id"],row["policy"])
            require(key not in originals,"duplicate original stress diagnostic key")
            originals[key]=row
    seen=set()
    for row in diagnostics:
        key=(row["source"],row["case_id"],row["policy"])
        require(key not in seen and key in originals,"semantic diagnostic duplicate or unknown key")
        seen.add(key); original=originals[key]
        require(row["model"]==original["model"] and row["raw_model_action"]==original["model_action"] and row["delivered_action"]==original["action"],"semantic diagnostic differs from raw/delivered decision")
        require(row.get("trace_id") is None and row.get("trace_export_status")=="disabled_no_dsn","semantic diagnostic incorrectly claims stress cloud evidence")
    require(seen==set(originals),"semantic lens does not cover all stress trials")
    combined=json.loads(contents["audit/semantic-summary-combined.json"])
    summary=json.loads(contents["audit/stress-semantic-summary.json"])
    require(strict_same(summary.get("record_count"),1024) and strict_same(combined.get("record_count"),1552),"semantic summaries counts differ")
    require(combined.get("previous_528_diagnostics_unchanged") is True and combined.get("stress_matches_independent_audits") is True and strict_same(combined.get("stress_trace_ids_present"),0),"combined semantic summary invalid evidence scope")
    return {"stress_diagnostic_rows":1024,"combined_diagnostic_rows":1552,"raw_and_delivered_decisions_match":True,"stress_trace_ids":0}


def js_exact(value):
    """Expected browser-safe encoding: large integer tokens become exact decimal strings."""
    if type(value) is int and abs(value) > 2**53 - 1:
        return str(value)
    if type(value) is list:
        return [js_exact(v) for v in value]
    if type(value) is dict:
        return {k:js_exact(v) for k,v in value.items()}
    return value


def canonical_bytes(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode()


def verify_explorer(config, contents):
    rel = "frankenstate-evidence-explorer.html"
    text = contents[rel].decode("utf-8")
    matches = re.findall(r'<script type="application/json" id="evidence-data">(.*?)</script>', text, re.S)
    require(len(matches)==1, "Explorer is missing a single embedded evidence payload")
    payload = json.loads(matches[0])
    require(payload.get("schema")=="frankenstate-explorer-v1", "Explorer schema mismatch")
    def visit(v):
        if type(v) is int:
            require(abs(v)<=2**53-1,"Explorer payload contains unsafe JavaScript integer literal")
        elif type(v) is list:
            for x in v: visit(x)
        elif type(v) is dict:
            for x in v.values(): visit(x)
    visit(payload)
    cases = json.loads(contents[config["stress"]["cases"]])
    require(canonical_bytes(payload["fixtures"]["stress"])==canonical_bytes(js_exact(cases)),
            "Explorer stress fixture values differ after expected decimal-string encoding")
    sources = payload["sources"]
    require(len({row["name"] for row in sources})==len(sources), "Explorer repeats a source identity")
    def source_entry(path):
        # The builder may record the unique basename when called with a relative
        # path; in either form require a unique entry and the exact byte digest.
        exact=[row for row in sources if row["name"]==path]
        matches=exact or [row for row in sources if row["name"]==Path(path).name]
        require(len(matches)==1, "Explorer source name absent or ambiguous")
        return matches[0]
    require(source_entry(config["stress"]["cases"])["sha256"]==config["stress"]["raw_sha256"], "Explorer frozen fixture source digest mismatch")
    require(source_entry("audit/proof-status.json")["sha256"]==base.digest(contents["audit/proof-status.json"]),"Explorer proof-status source digest stale")
    require(canonical_bytes(payload["sentry"])==canonical_bytes(js_exact(json.loads(contents["audit/proof-status.json"]))),"Explorer embedded remote/local scope metadata differs from final proof-status")
    stress = {row["model"]:row for row in payload["stress"]}
    require(len(stress)==len(payload["stress"])==2, "Explorer has not embedded both completed stress audits")
    require(len(payload["trials"])==1552 and len(payload["mechanics"])==81, "Explorer record counts incomplete or mixed")
    for raw_path, spec in config["stress"]["models"].items():
        meta = stress[spec["model"]]
        require(strict_same(meta["verified_rows"],512) and meta["raw_receipts_included"] is True, "Explorer stress audit/actual raw record coverage incomplete")
        require(meta["runs_sha256"]==base.digest(contents[raw_path]) and meta["fixture_manifest_sha256"]==config["stress"]["raw_sha256"], "Explorer stress raw or fixture hash differs")
        require(source_entry(raw_path)["sha256"]==base.digest(contents[raw_path]) and source_entry(spec["audit"])["sha256"]==base.digest(contents[spec["audit"]]), "Explorer audit/raw source digests differ")
        trials=[t for t in payload["trials"] if t["dataset"]==meta["dataset"]]
        require(len(trials)==512, "Explorer stress trial row count differs")
        by_key={(t["case"],t["policy"]):t for t in trials}
        require(len(by_key)==512, "Explorer duplicates a stress case/policy")
        for row in rows_from(contents[raw_path]):
            t=by_key[(row["case_id"],row["policy"])]
            require(t["trace_id"] is None and t["trace_export_status"]=="disabled_no_dsn", "Explorer incorrectly claims cloud evidence for local-only stress trial")
            require(canonical_bytes(t["raw_record"])==canonical_bytes(js_exact(row)), "Explorer raw-record payload differs from exact original values")
    return {"path":rel,"model_trial_rows":1552,"mechanics_rows":81,"stress_rows":1024,
            "all_stress_raw_records_exact_after_safe_encoding":True,"large_integer_literals_rejected":True,"local_only_stress":True}


def verify_final_evidence(config, contents, issues):
    rel = config["final_evidence_manifest"]
    if rel not in contents: return
    actual = {}
    for line in contents[rel].decode("utf-8").splitlines():
        if not line.strip() or line.startswith("#"): continue
        m = re.fullmatch(r"([0-9a-f]{64})  (.+)", line)
        if not m:
            issues.append("invalid finalized evidence hash manifest line")
            continue
        expected, name = m.groups()
        try: base.safe_relative(name)
        except ValueError:
            issues.append("invalid finalized evidence manifest path")
            continue
        if name in actual:
            issues.append(f"duplicate finalized evidence path: {name}")
        actual[name] = expected
    required = set(config["required_final_hashes"]) | {p for p in config.get("require_final_hash_if_selected",[]) if p in contents}
    if not required <= set(actual): issues.append("finalized evidence hash manifest lacks required raw run/audit/article/README hashes")
    optional = set(config["optional_reviewed_result_paths"] + config["reviewed_media_paths"])
    for name,wanted in actual.items():
        if name not in contents:
            if name not in optional: issues.append(f"finalized evidence path not selected: {name}")
        elif base.digest(contents[name]) != wanted:
            issues.append(f"finalized evidence digest mismatch: {name}")


def check_package(reviewed_media=False, reviewed_results=False, verify_extracted=False):
    config = json.loads(base.read_listed(CONFIG))
    require(config.get("format_version") == 2 and config.get("archive_root") == "FRANKENSTATE", "unexpected final release manifest")
    selected = list(config["required_paths"])
    if reviewed_media: selected += config["reviewed_media_paths"]
    if reviewed_results:
        for rel in config["optional_reviewed_result_paths"]:
            base.safe_relative(rel)
            if (ROOT / rel).exists(): selected.append(rel)
    issues, statuses, skipped = [], [], set()
    if len(set(selected)) != len(selected): issues.append("duplicate selected paths")
    if not verify_extracted: verify_checkpoint(config, issues)
    contents = {}
    for rel in sorted(set(selected)):
        try:
            data = base.read_listed(rel)
            base.check_secrets(rel+".txt" if rel.endswith(".js") else rel, data)
            contents[rel] = data
        except (OSError, ValueError, TypeError, UnicodeError) as exc:
            # Do not print raw error data, which could contain strings from records.
            issues.append(f"{rel}: unavailable/unsafe/malformed ({type(exc).__name__})")
    for rel,spec in config["complete_attempts"].items():
        if rel not in contents: continue
        try: base.check_attempts(rel,contents[rel],spec,issues,statuses)
        except (KeyError, TypeError, ValueError): issues.append(f"{rel}: malformed result schema")
    base.check_freezes(config, contents, issues, skipped)
    for rel,expected in config.get("evidence_sha256",{}).items():
        if rel not in contents or base.digest(contents[rel]) != expected:
            issues.append(f"{rel}: prior finalized evidence digest mismatch or absent")
    if reviewed_media:
        for rel,expected in config.get("reviewed_evidence_sha256",{}).items():
            if rel not in contents or base.digest(contents[rel]) != expected:
                issues.append(f"{rel}: reviewed media digest mismatch or absent")
        if "screenshots/SHA256SUMS.txt" in contents:
            for line in contents["screenshots/SHA256SUMS.txt"].decode().splitlines():
                m=re.fullmatch(r"([0-9a-f]{64})\s+(.+)",line)
                if m:
                    expected,filename=m.groups(); path=filename if filename.startswith("screenshots/") else "screenshots/"+filename
                    if path not in contents or base.digest(contents[path]) != expected:
                        issues.append("reviewed screenshot digest mismatch or absent")
    stress_proof = {"manifest":None,"rows":[],"independent_audits":[],"paired_analysis":[]}
    try:
        cases, canonical, large=verify_manifest(config,contents)
        stress_proof["manifest"]={"cases":len(cases),"large_stock_value_histogram_decimal_strings":large,"canonical_sha256":canonical}
        for rel, m in config["stress"]["models"].items():
            if rel not in contents: continue
            try:
                status=verify_stress_rows(config,contents,rel,cases,canonical)
                stress_proof["rows"].append(status)
                if m["audit"] in contents:
                    audit_status=verify_independent_audit(config,contents,rel,status,canonical)
                    stress_proof["independent_audits"].append(audit_status)
                    if config["stress"]["paired_analysis"][rel] in contents:
                        stress_proof["paired_analysis"].append(verify_paired_analysis(config,contents,rel,status,audit_status))
            except (KeyError,TypeError,ValueError) as exc:
                msg=str(exc) if type(exc) is ValueError and len(str(exc))<160 else type(exc).__name__
                issues.append(f"{rel}: stress evidence verification failed ({msg})")
    except (KeyError,TypeError,ValueError):
        issues.append("stress manifest failed exact integer/canonical SHA validation")
    try:
        stress_proof["final_scope"]=verify_scope_status(config,contents)
    except (KeyError,TypeError,ValueError) as exc:
        msg=str(exc) if type(exc) is ValueError and len(str(exc))<160 else type(exc).__name__
        issues.append(f"final evidence scope incomplete or mismatched ({msg})")
    try:
        stress_proof["semantic_lens"]=verify_semantic_lens(config,contents)
    except (KeyError,TypeError,ValueError) as exc:
        msg=str(exc) if type(exc) is ValueError and len(str(exc))<160 else type(exc).__name__
        issues.append(f"stress semantic diagnostics incomplete or mismatched ({msg})")
    if "frankenstate-evidence-explorer.html" in contents:
        try:
            stress_proof["explorer"]=verify_explorer(config,contents)
        except (KeyError,TypeError,ValueError) as exc:
            msg=str(exc) if type(exc) is ValueError and len(str(exc))<160 else type(exc).__name__
            issues.append(f"reviewed Explorer incomplete or mismatched ({msg})")
    verify_final_evidence(config,contents,issues)
    if verify_extracted:
        try:
            lines=(ROOT / "PACKAGE_SHA256SUMS.txt").read_text().splitlines()
            expected={line.split("  ",1)[1]:line.split("  ",1)[0] for line in lines}
            require(len(expected)==len(lines) and set(expected)==set(contents),"extracted payload manifest coverage differs")
            require(all(base.digest(contents[name])==wanted for name,wanted in expected.items()),"extracted payload SHA mismatch")
        except (OSError, KeyError, IndexError, ValueError):
            issues.append("extracted final ZIP payload manifest verification failed")
    report={"release_ready":not issues,"files_checked":len(contents),"files_requested":len(selected),
            "bytes_uncompressed":sum(map(len,contents.values())),"estimated_zip_bytes":sum(len(zlib.compress(v,9))+160+2*len(k) for k,v in contents.items()),
            "attempt_sets":statuses,"stress_verification":stress_proof,"checkpoint_sha256":config["checkpoint"]["sha256"],
            "external_weights_and_runtime_excluded":sorted(skipped),"reviewed_media_included":reviewed_media,"reviewed_optional_results_included":reviewed_results,
            "issues":issues,"note":"Stress evidence is strictly local-only, no verified cloud receipt. Original JSON/JSONL kept byte-for-byte; exact integers validated before packaging. Historical prefreeze draft manifest is provenance only."}
    return config,contents,report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check",action="store_true",help="read-only readiness check; never creates archive")
    mode.add_argument("--build",action="store_true",help="write new final ZIP only after all evidence checks pass")
    mode.add_argument("--verify-extracted",action="store_true",help="verify extracted final ZIP, not requiring original checkpoint file")
    p.add_argument("--output",type=Path)
    p.add_argument("--reviewed-media",action="store_true",help="include only explicitly allowed media that have been visually reviewed")
    p.add_argument("--reviewed-results",action="store_true",help="include explicitly allowed reviewed optional result/explorer files that exist")
    args=p.parse_args()
    if args.build != (args.output is not None): p.error("--output is required only for --build")
    config,contents,report=check_package(args.reviewed_media,args.reviewed_results,args.verify_extracted)
    print(json.dumps(report,indent=2,sort_keys=True))
    if not report["release_ready"]: return 2
    if args.build:
        print(json.dumps(base.build_archive(args.output,config["archive_root"],contents),indent=2))
    return 0


if __name__=="__main__":
    sys.exit(main())

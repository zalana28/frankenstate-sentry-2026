#!/usr/bin/env python3
"""Read-only Sentry reconciliation, initially a dry plan. Never reads secrets.

Uses the caller's authorized Sentry CLI environment. Exact recorded trace IDs
are batched in the official Explore API (100-row pages, <=16 traces per query).
The full trace sample is one deterministic trace per split and policy.

https://docs.sentry.io/api/explore/query-explore-events-in-table-format/
https://cli.sentry.dev/commands/api/
https://cli.sentry.dev/commands/trace/
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time
from urllib.parse import urlencode

TARGET = "zalana/frankenstate"
PROJECT = "frankenstate"
ENV = "frankenstate-lab"
OPS = {"gen_ai.invoke_agent", "gen_ai.chat", "gen_ai.execute_tool"}
TID = re.compile(r"[0-9a-f]{32}")
SID = re.compile(r"[0-9a-f]{16}")
TOKENS = ("gen_ai.usage.input_tokens", "gen_ai.usage.output_tokens", "gen_ai.usage.total_tokens")
CASE = "tag[frankenstate.case_id,string]"
POLICY = "tag[frankenstate.policy,string]"
PAGE, BATCH, MAX_REQUESTS = 100, 16, 38


class QueryError(RuntimeError):
    """Safe diagnostic category, never raw CLI output or authorization header."""


def integer(x):
    if isinstance(x, bool) or x is None:
        return None
    try:
        n = int(x)
        return n if n >= 0 and float(x) == n else None
    except (ValueError, TypeError, OverflowError):
        return None


def get(row, *keys):
    for key in keys:
        if key in row:
            v = row[key]
            return v.get("value") if isinstance(v, dict) and "value" in v else v
    return None


def read_runs(path):
    raw = path.read_bytes()
    rows = [json.loads(line) for line in raw.splitlines() if line.strip()]
    by_id, missing, identities = {}, [], set()
    for r in rows:
        if r.get("unit_test_only") is not False:
            raise ValueError("unit-test or unidentified row")
        c, p, trace = r.get("case_id"), r.get("policy"), r.get("trace_id")
        if not isinstance(c, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", c) or p not in ("v0", "v1", "v2"):
            raise ValueError("invalid case/policy")
        if (c,p) in identities:
            raise ValueError("duplicate trial")
        identities.add((c,p))
        if trace is None:
            missing.append({"case_id": c, "policy": p})
            continue
        if not isinstance(trace, str) or not TID.fullmatch(trace) or trace in by_id:
            raise ValueError("invalid or duplicate trace ID")
        by_id[trace] = r
    return rows, by_id, missing, hashlib.sha256(raw).hexdigest()


class CLI:
    def __init__(self, binary):
        self.binary = binary
        self.calls = 0

    def ask(self, args):
        for attempt in range(2):
            if self.calls >= MAX_REQUESTS:
                raise QueryError("request_budget_exhausted")
            self.calls += 1
            if self.calls > 1:
                time.sleep(0.4)
            try:
                cp = subprocess.run([self.binary, *args], capture_output=True,
                                    text=True, timeout=55, check=False)
            except subprocess.TimeoutExpired:
                if attempt == 0:
                    time.sleep(5)
                    continue
                raise QueryError("cli_timeout") from None
            except OSError:
                raise QueryError("cli_unavailable") from None
            if cp.returncode:
                contents = (cp.stderr + cp.stdout).lower()
                if "429" in contents or "rate limit" in contents:
                    if attempt == 0:
                        time.sleep(20)
                        continue
                    raise QueryError("rate_limited")
                if any(x in contents for x in ("401", "403", "unauthorized")):
                    raise QueryError("authorization_failed")
                if any(x in contents for x in ("400", "invalid", "unknown field", "unsupported field")):
                    raise QueryError("invalid_query_or_field")
                if attempt == 0 and any(x in contents for x in ("502", "503", "timeout")):
                    time.sleep(5)
                    continue
                raise QueryError("cli_query_failed")
            try:
                return json.loads(cp.stdout)
            except json.JSONDecodeError:
                raise QueryError("non_json_response") from None
        raise QueryError("request_failed")


def table_data(x):
    if isinstance(x, list) and all(isinstance(r, dict) for r in x):
        return x
    if isinstance(x, dict):
        for k in ("data", "result", "body"):
            if k in x:
                try:
                    return table_data(x[k])
                except QueryError:
                    pass
    raise QueryError("unrecognized_table_structure")


def endpoint(ids, start, end, span_id_field, custom):
    if not ids or len(ids) > BATCH or not all(TID.fullmatch(t) for t in ids):
        raise ValueError("unsafe query scope")
    fields = ["trace", span_id_field, "span.op", "gen_ai.tool.name",
              "gen_ai.request.model", *TOKENS]
    if custom:
        fields += [CASE, POLICY, "tag[frankenstate.observed_revision,number]",
                   "tag[frankenstate.tool_value,number]", "tag[frankenstate.mixed_revisions,boolean]"]
    params = [("project", PROJECT), ("dataset", "spans"), ("environment", ENV),
              ("start", start), ("end", end), ("per_page", str(PAGE)),
              ("query", "trace:[" + ",".join(ids) + "]")]
    params += [("field", f) for f in fields]
    return "organizations/zalana/events/?" + urlencode(params)


def normalized(row, span_field):
    trace = get(row, "trace", "trace_id", "traceId")
    ident = get(row, span_field, "span_id", "span.id", "id", "spanId")
    op = get(row, "span.op", "op")
    if not isinstance(trace, str) or not TID.fullmatch(trace):
        raise QueryError("invalid_remote_trace_id")
    if not isinstance(ident, str) or not SID.fullmatch(ident):
        raise QueryError("invalid_remote_span_id")
    if not isinstance(op, str):
        raise QueryError("missing_remote_op")
    return {"trace_id": trace, "span_id": ident, "op": op if op in OPS else "unexpected_operation",
            "case": get(row, CASE, "frankenstate.case_id"),
            "policy": get(row, POLICY, "frankenstate.policy"),
            "revision": get(row, "tag[frankenstate.observed_revision,number]"),
            "tool_value": get(row, "tag[frankenstate.tool_value,number]"),
            "mixed": get(row, "tag[frankenstate.mixed_revisions,boolean]"),
            "tool": get(row, "gen_ai.tool.name"), "model": get(row, "gen_ai.request.model"),
            "input": integer(get(row, TOKENS[0])), "output": integer(get(row, TOKENS[1])),
            "total": integer(get(row, TOKENS[2]))}


def fetch_batch(cli, ids, start, end, span_id_field, custom):
    data = table_data(cli.ask(["api", endpoint(ids, start, end, span_id_field, custom), "--json"]))
    if len(data) >= PAGE:
        # Do not confuse a saturated result page with a complete result.
        if len(ids) == 1:
            raise QueryError("single_trace_saturated_page")
        mid = len(ids)//2
        return (fetch_batch(cli, ids[:mid], start, end, span_id_field, custom)
                + fetch_batch(cli, ids[mid:], start, end, span_id_field, custom))
    result = [normalized(r, span_id_field) for r in data]
    if any(r["trace_id"] not in ids for r in result):
        raise QueryError("server_returned_unrequested_id")
    return result


def counts_for(local):
    return +Counter({"gen_ai.invoke_agent": 1, "gen_ai.chat": local["model_calls"],
                     "gen_ai.execute_tool": local["tool_calls"]})


def compare(by_id, fetched):
    by_trace = defaultdict(list)
    for span in fetched:
        by_trace[span["trace_id"]].append(span)
    results = []
    for trace, local in by_id.items():
        spans = by_trace.get(trace, [])
        op_counts = Counter(s["op"] for s in spans)
        duplicate = len({s["span_id"] for s in spans}) != len(spans)
        chats = [s for s in spans if s["op"] == "gen_ai.chat"]
        known_usage = type(local.get("input_tokens")) is int and type(local.get("output_tokens")) is int
        tokens = (len(chats) == 1 and chats[0]["input"] == local["input_tokens"]
                  and chats[0]["output"] == local["output_tokens"]
                  and chats[0]["total"] == local["input_tokens"]+local["output_tokens"]) if known_usage else None
        has_identity = bool(spans) and all(s["case"] is not None and s["policy"] is not None for s in spans)
        identity = all(s["case"] == local["case_id"] and s["policy"] == local["policy"] for s in spans) if has_identity else None
        model = all(s["model"] == local["model"] for s in chats) if chats else None
        expected_tools = ["warehouse.read_"+s for s in local.get("read_order", [])]
        if local.get("action") in ("recommend","defer"):
            expected_tools.append("warehouse.record_recommendation")
        actual_tools = Counter(s["tool"] for s in spans if s["op"] == "gen_ai.execute_tool")
        tool_match = actual_tools == Counter(expected_tools)
        expected_reads = {"warehouse.read_"+r["tool"]: r for r in local.get("reads", [])}
        read_rows = [s for s in spans if s["tool"] in expected_reads]
        revision_matches = sum(integer(s["revision"]) is not None
                               and integer(s["revision"]) == expected_reads[s["tool"]]["revision"]
                               for s in read_rows)
        stock_matches = sum(s["tool"]=="warehouse.read_stock"
                            and integer(s["tool_value"]) is not None
                            and integer(s["tool_value"]) == expected_reads[s["tool"]]["value"]
                            for s in read_rows)
        # Separate presence, operation structure, and reproducible token evidence.
        structure = op_counts == counts_for(local) and not duplicate
        status = ("missing" if not spans else
                  "matched" if structure and tokens is not False and identity is not False
                  and model is not False and tool_match else "mismatch")
        results.append({"trace_id": trace, "case_id": local["case_id"], "policy": local["policy"],
            "split": local.get("split"), "status": status, "remote_span_count": len(spans),
            "expected_span_count": sum(counts_for(local).values()), "ops_match": structure,
            "remote_op_counts": dict(op_counts), "tokens_match": tokens, "case_policy_match": identity,
            "tool_names_match": tool_match, "model_name_match": model,
            "remote_revision_present_count": sum(s["revision"] is not None for s in spans),
            "remote_tool_value_present_count": sum(s["tool_value"] is not None for s in spans),
            "remote_mixed_present_count": sum(s["mixed"] is not None for s in spans),
            "remote_revision_matches_expected_read_count": revision_matches,
            "remote_stock_matches_expected_read_count": stock_matches,
            "span_ids": sorted({s["span_id"] for s in spans})})
    return results


def sample_identifiers(by_id):
    selected = {}
    for t, r in sorted(by_id.items(), key=lambda item: (item[1]["case_id"], item[1]["policy"])):
        if r.get("split") in ("dev","holdout"):
            selected.setdefault((r["split"],r["policy"]), t)
    return list(selected.values())


def verify_full(response, trace, local, table_ids):
    """Verified current CLI schema: top-level spans[] tree, data dictionaries."""
    if not isinstance(response, dict) or response.get("traceId") != trace:
        raise QueryError("unexpected_full_trace_identity")
    nodes = []
    def visit(children):
        if not isinstance(children,list):
            raise QueryError("unexpected_full_trace_shape")
        for row in children:
            if not isinstance(row,dict) or row.get("project_slug") != PROJECT:
                raise QueryError("wrong_full_trace_project")
            nodes.append(row)
            visit(row.get("children", []))
    visit(response.get("spans"))
    roots = [s for s in nodes if s.get("op") == "gen_ai.invoke_agent" and not s.get("parent_span_id")]
    sibling = len(roots)==1 and all(s.get("parent_span_id")==roots[0].get("span_id")
                                  for s in nodes if s is not roots[0])
    unique = {s.get("span_id") for s in nodes}
    count_match = len(nodes)==len(unique) and Counter(s.get("op") for s in nodes)==counts_for(local)
    ids_match = unique==table_ids if table_ids is not None else None
    chats = [s.get("data",{}) for s in nodes if s.get("op")=="gen_ai.chat"]
    token_match = len(chats)==1 and all(integer(chats[0].get(k)) == v for k,v in zip(
        TOKENS,(local["input_tokens"],local["output_tokens"],local["input_tokens"]+local["output_tokens"])))
    identity = all(s.get("data",{}).get("frankenstate.case_id")==local["case_id"]
                   and s.get("data",{}).get("frankenstate.policy")==local["policy"] for s in nodes)
    read_tools = [s for s in nodes if s.get("data",{}).get("gen_ai.tool.name") in ("warehouse.read_stock","warehouse.read_approved")]
    return {"trace_id": trace, "case_id": local["case_id"], "policy": local["policy"], "split": local["split"],
            "span_count": len(nodes), "table_span_ids_match": ids_match, "root_and_siblings_match": sibling,
            "op_counts_match": count_match, "model_token_counts_match": token_match, "case_policy_match": identity,
            "numeric_revision_fields_visible": sum("frankenstate.observed_revision" in s.get("data",{}) for s in read_tools),
            "numeric_tool_value_fields_visible": sum("frankenstate.tool_value" in s.get("data",{}) for s in read_tools),
            "status": "matched" if sibling and count_match and ids_match is not False and token_match and identity else "mismatch"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, default=Path("runs/full.jsonl"))
    parser.add_argument("--out", type=Path, default=Path("runs/sentry-reconciliation.json"))
    parser.add_argument("--expected", type=int, default=144)
    parser.add_argument("--sentry", default=os.getenv("SENTRY_CLI","sentry"))
    parser.add_argument("--fetch", action="store_true", help="execute authorized GET queries")
    args = parser.parse_args()
    rows, by_id, missing, digest = read_runs(args.runs)
    if len(rows)!=args.expected or not by_id:
        parser.error("input has not reached the requested benchmark row count, or lacks trace IDs")
    times = [datetime.fromisoformat(r["started_at"]) for r in rows]
    if not all(t.tzinfo is not None for t in times):
        parser.error("timestamps must be timezone-aware")
    start = (min(times)-timedelta(minutes=10)).astimezone(timezone.utc).isoformat()
    end = min(max(times)+timedelta(minutes=20), datetime.now(timezone.utc)).astimezone(timezone.utc).isoformat()
    ids, sample = list(by_id), sample_identifiers(by_id)
    plan = {"target": TARGET, "environment": ENV, "local_rows": len(rows),
            "local_sdk_trace_ids": len(ids), "missing_local_trace_ids": missing,
            "input_sha256": digest, "start":start,"end":end,
            "planned_batches": (len(ids)+BATCH-1)//BATCH, "planned_full_sample": len(sample)}
    if not args.fetch:
        print(json.dumps({"mode":"dry_plan_no_remote_queries",**plan},indent=2)); return 0
    cli = CLI(args.sentry)
    spans, errors = [], []
    query_shape = None
    for offset in range(0,len(ids),BATCH):
        batch = ids[offset:offset+BATCH]
        # Only the first batch discovers supported column spellings; if the
        # richer custom fields are unsupported, narrow to core fields.
        options = [query_shape] if query_shape else [(f,c) for c in (True,False) for f in ("span_id","id","span.id")]
        for field, custom in options:
            try:
                spans.extend(fetch_batch(cli,batch,start,end,field,custom))
                query_shape=(field,custom)
                break
            except QueryError as exc:
                if query_shape or str(exc) not in ("invalid_query_or_field","invalid_remote_span_id"):
                    errors.append({"offset":offset,"error":str(exc)})
                    break
        else:
            errors.append({"offset":offset,"error":"no_supported_table_field_shape"})
        if errors:
            break
    results = compare(by_id,spans)
    lookup = {r["trace_id"]:r for r in results}
    samples=[]
    # Even if the Explore schema differs, the small full-trace sample can
    # independently prove structure and token counts. Do not retry on a
    # genuine permissions or quota failure.
    if not any(e["error"] in ("authorization_failed","rate_limited","request_budget_exhausted") for e in errors):
        for t in sample:
            try:
                raw=cli.ask(["trace","view",TARGET+"/"+t,"--fresh","--json","--full"])
                covered_ids=set(lookup[t]["span_ids"]) if lookup[t]["status"]=="matched" else None
                samples.append(verify_full(raw,t,by_id[t],covered_ids))
            except QueryError as exc:
                samples.append({"trace_id":t,"status":"full_query_error","error":str(exc)})
    counts=Counter(r["status"] for r in results)
    sampled=Counter(r["status"] for r in samples)
    table_ok=not errors and not missing and counts["matched"]==len(ids)
    sample_ok=bool(sample) and len(samples)==len(sample) and sampled["matched"]==len(sample)
    report={**plan,"mode":"authorized_read_only","checked_at":datetime.now(timezone.utc).isoformat(),
            "request_count":cli.calls,"query_shape":query_shape,"remote_span_rows":len(spans),
            "trace_status_counts":dict(counts),"full_sample_status_counts":dict(sampled),
            "all_table_matched":table_ok,"all_full_sample_matched":sample_ok,
            "remote_revision_field_non_null_table_rows":sum(r["remote_revision_present_count"] for r in results),
            "remote_tool_value_field_non_null_table_rows":sum(r["remote_tool_value_present_count"] for r in results),
            "remote_mixed_revision_field_non_null_table_rows":sum(r["remote_mixed_present_count"] for r in results),
            "remote_revision_matches_expected_read_count":sum(r["remote_revision_matches_expected_read_count"] for r in results),
            "remote_stock_matches_expected_read_count":sum(r["remote_stock_matches_expected_read_count"] for r in results),
            "query_errors":errors,"trace_results":results,"full_trace_samples":samples}
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({k:v for k,v in report.items() if k not in ("trace_results","full_trace_samples")},indent=2))
    return 0 if table_ok and sample_ok else 2


if __name__ == "__main__":
    raise SystemExit(main())

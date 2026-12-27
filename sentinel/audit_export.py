"""Compare a fresh Sentinel Explore export with its logs. Offline, no credentials or API."""
import argparse
from collections import Counter
import json
from pathlib import Path
from verify_pilot import diagnose, check

HERE=Path(__file__).resolve().parent


def project_logs(rows):
    keep={"trace","id","span_id","timestamp","severity","message"}
    out=[]
    for row in rows:
        check(row["message"]=="Sentinel verification completed","unexpected log source")
        out.append({k:v for k,v in row.items() if k.startswith("frankenstate.") or k in keep})
    return out


def load(path):
    def parse(entries):
        check(len(entries)==len(dict(entries)), "duplicate JSON key")
        return dict(entries)
    return [json.loads(line, object_pairs_hook=parse) for line in path.read_text().splitlines()]


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--spans",type=Path,default=HERE/"data/sentry-pilot.jsonl")
    cli.add_argument("--logs",type=Path,default=HERE/"data/logs.jsonl")
    cli.add_argument("--require-complete",action="store_true",help="exit 2 if any initial read is absent")
    opts=cli.parse_args()
    spans=load(opts.spans)
    logs=project_logs(load(opts.logs))
    result=diagnose(spans,logs)
    check(set(result)=={f"S-{i:03}" for i in range(1,25)}, "Incomplete pilot")
    for case,item in sorted(result.items()):
        print(case,item["trace"],item["outcome"],"missing "+", ".join(item["absent"]) if item["absent"] else "complete")
    missing=sum(len(x["absent"]) for x in result.values())
    print(len(spans),"spans,",len(logs),"logs,",missing,"unmatched reads")
    print(dict(Counter(item["outcome"] for item in result.values())))
    if missing and opts.require_complete:
        raise SystemExit(2)

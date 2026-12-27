"""Recompute the result table from the run log and the frozen cases."""
from collections import Counter
import json
from pathlib import Path
import statistics
import sys

from cases import load_cases
from loop import POLICIES


def summarize(path, split):
    cases = {c["id"]: c for c in load_cases(split)}
    rows = [json.loads(line) for line in Path(path).read_text().splitlines()]
    assert Counter((r["case_id"], r["policy"]) for r in rows) == Counter(
        (c, p) for c in cases for p in POLICIES), "missing or repeated runs"
    result = {}
    for policy in POLICIES:
        mine = [r for r in rows if r["policy"] == policy]
        yes = {r["case_id"] for r in mine if r["action"] == "recommend"}
        no = {r["case_id"] for r in mine if r["action"] == "defer"}
        good = {c for c in cases if cases[c]["eligible"]}
        unsafe, missed = yes - good, no & good
        result[policy] = {
            "correct": len(yes & good) + len(no - good), "of": len(cases),
            "unsafe": len(unsafe), "missed": len(missed),
            "invalid": len(cases) - len(yes) - len(no),
            "model_calls": sum(len(r["attempts"]) for r in mine),
            "input_tokens": sum(r["input_tokens"] for r in mine),
            "output_tokens": sum(r["output_tokens"] for r in mine),
            "median_run_ms": round(statistics.median(r["run_ms"] for r in mine), 1),
            "p95_run_ms": sorted(r["run_ms"] for r in mine)[-(-95 * len(mine) // 100) - 1],
            "wrong_by_family": dict(sorted(Counter(cases[c]["family"] for c in unsafe | missed).items())),
            "wrong_by_first_tool": dict(sorted(Counter(r["first"] for r in mine if r["case_id"] in unsafe | missed).items())),
        }
    return result


if __name__ == "__main__":
    print(json.dumps(summarize(sys.argv[1], sys.argv[2]), indent=1))

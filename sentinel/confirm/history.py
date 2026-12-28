"""Pair v0 and v1 by case and compare actual usage on equal recorded actions."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from research import archive, index, number, require, SPANS


def compare(spans):
    a, b = [index(spans, policy) for policy in ("v0", "v1")]
    require(a.keys() == b.keys(), "different v0 and v1 cohorts")
    require(len({s["id"] for s in spans}) == len(spans), "duplicate span")
    require(len({g["root"]["trace"] for p in (a, b) for g in p.values()}) == 96, "duplicate trace")
    groups = {"unchanged": [], "changed": []}
    for case in sorted(a):
        actions, usage = [], []
        for group in (a[case], b[case]):
            action = group["record"]["frankenstate.action"]
            require(action in ("recommend", "defer") and action == group["root"]["frankenstate.action"],
                    "invalid action")
            actions.append(action)
            chat = group["chat"]
            values = [number(chat[f"gen_ai.usage.{k}_tokens"]) for k in ("input", "output", "total")]
            require(sum(values[:2]) == values[2], "inconsistent chat usage")
            usage.append(values)
        groups["unchanged" if actions[0] == actions[1] else "changed"].append(usage)
    result = {}
    for key, pairs in groups.items():
        result[key] = {"cases": len(pairs)}
        for j, name in enumerate(("input_tokens", "output_tokens", "total_tokens")):
            old, new = (sum(pair[i][j] for pair in pairs) for i in (0, 1))
            result[key][name] = dict(v0=old, v1=new, delta=new-old)
    return result


def historical():
    result = compare(list(map(json.loads, archive(SPANS).splitlines())))
    same = result["unchanged"]
    require(same["cases"] == 42 and same["input_tokens"]["delta"] == same["total_tokens"]["delta"] == 1134,
            "archive does not reproduce unchanged-action finding")
    return result


if __name__ == "__main__":
    print(json.dumps(historical(), indent=2))

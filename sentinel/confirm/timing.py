"""Pair the live trials using the same frozen schedules. No SDK or network."""
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from check import F, read, require, same
from evaluate import analyze, alerts


def compare_timing(before=HERE/"verified", after=HERE/"current"):
    old, new = analyze(before), analyze(after)
    a, b = old["summary"], new["summary"]
    for k in ("cases", "calls", "reads", "receipts", "races", "local", "exported", "logs",
              "input_tokens", "output_tokens"):
        same(a[k], b[k], "unmatched budget " + k)
    require((a["final"]["correct"], a["final"]["unsafe"]) == (22, 0), "baseline changed")
    require(b["final"] == dict(correct=24, kept=8, unsafe=0, missed=0) and not list(alerts(new)),
            "release check failed")
    def ids(group, key):
        return {s[key] for case in group["cases"] for s in case["spans"]}
    for key in ("trace", "id"):
        require(not ids(old, key) & ids(new, key), "reused " + key)
    moves = []
    for prev, curr, left, right in zip(read(before/"pilot.json"), read(after/"pilot.json"),
                                        old["cases"], new["cases"]):
        for k in ("case", "observations", "domain", "scenario", "expected", "retry", "snapshot"):
            same(prev[k], curr[k], "unpaired " + k)
        for k in ("model", "input_tokens", "output_tokens"):
            same(prev["model"][k], curr["model"][k], "changed inference budget " + k)
        same(prev["refreshed"], curr["preflight"] + curr["refreshed"], "different refresh evidence")
        if not curr["preflight"]:
            for k in ("prompt_sha256", "raw", "receipt", "final"):
                same(prev[k], curr[k], "unexpected change in " + k)
            continue
        require(prev["raw"] == prev["final"] == "defer" and
                curr["raw"] == curr["final"] == curr["expected"] == "recommend" and
                curr["receipt"]["reason"] == "verified", "unconfirmed recovery")
        change = dict(case=curr["case"], domain=curr["domain"])
        for key, trial, case, tag in (("before", prev, left, ".refresh_"),
                                      ("after", curr, right, ".preflight_")):
            spans = case["spans"]
            [tool] = [s for s in spans if tag in s["span.description"]]
            [chat] = [s for s in spans if s["span.op"] == "gen_ai.chat"]
            [root] = [s for s in spans if s["span.op"] == "gen_ai.invoke_agent"]
            # Sentry timestamps can tie at second precision. The SDK records completion order.
            require((spans.index(tool) < spans.index(chat)) == (key == "after"), "wrong read order")
            if key == "after":
                require(root[F+"preflight"] is True and tool["parent_span"] == chat["parent_span"] == root["id"],
                        "wrong preflight parent")
            change[key] = dict(trace=case["trace"], read=tool["id"], chat=chat["id"],
                               inputs=trial.get("inputs", trial["observations"]),
                               prompt=trial["prompt_sha256"], proposal=case["raw"], final=case["final"])
        moves.append(change)
    require(len(moves) == 2 and len(new["cases"]) == 24, "unexpected number of changed decisions")
    return dict(changes=moves, unchanged=24-len(moves), pre=sum(len(x["preflight"]) for x in read(after/"pilot.json")),
                post=sum(len(x["refreshed"]) for x in read(after/"pilot.json")),
                baseline=a["final"], current=b["final"], reads=b["reads"], calls=b["calls"],
                input_tokens=b["input_tokens"], output_tokens=b["output_tokens"])


if __name__ == "__main__":
    print(json.dumps(compare_timing(), indent=2))

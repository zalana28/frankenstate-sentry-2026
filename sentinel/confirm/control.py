"""Two-by-two prompt control. Default verifies the four extra local observations offline."""
from hashlib import sha256
import argparse
import json
import os
from pathlib import Path
import sys

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from check import action, prompt_for, read, require, same
from timing import compare_timing
from pilot import model

MODEL_SHA = "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e"


def inputs():
    for pair in compare_timing()["changes"]:
        for side in ("before", "after"):
            x = pair[side]
            domain = pair["domain"]
            prompt = prompt_for(x["inputs"], domain)
            require(sha256(prompt.encode()).hexdigest() == x["prompt"], "unexpected reference input")
            alternate = prompt_for(x["inputs"][::-1], domain)
            require(alternate != prompt, "order did not change")
            yield dict(case=pair["case"], domain=domain, side=side, paired_trace=x["trace"],
                       prompt_sha256=sha256(alternate.encode()).hexdigest(),
                       recorded=x["proposal"]), alternate


def measure(path):
    require(not path.exists(), "use a new output file")
    source = Path(os.environ.get("FRANKENSTATE_MODEL_PATH", model.DEFAULT_MODEL))
    digest = sha256()
    with source.open("rb") as f:
        for chunk in iter(lambda: f.read(1024*1024), b""):
            digest.update(chunk)
    require(digest.hexdigest() == MODEL_SHA, "wrong model")
    require(not os.environ.get("FRANKENSTATE_LLAMA_URL"), "use the pinned local process")
    os.environ.update(FRANKENSTATE_MODEL_SEED="42", FRANKENSTATE_MODEL_THREADS="4",
                      FRANKENSTATE_MODEL_MAX_TOKENS="12")
    model.LOCAL.mkdir(exist_ok=True)
    with model.Model() as m:
        rows = [{**meta, "response": m.complete(prompt)} for meta, prompt in inputs()]
    with path.open("x") as f:
        json.dump(dict(source="local llama.cpp, no Sentry export", sha256=MODEL_SHA, seed=42, max_tokens=12,
                       rows=rows), f, indent=2)
        f.write("\n")


def verify(path=BASE/"current/control.json"):
    d = read(path)
    require(d["sha256"] == MODEL_SHA and d["seed"] == 42 and d["max_tokens"] == 12, "settings differ")
    require(len(d["rows"]) == 4, "expected exactly four local calls")
    matrix = []
    for (meta, _), row in zip(inputs(), d["rows"]):
        same({k:v for k,v in row.items() if k!="response"}, meta, "mismatched control")
        m = row["response"]
        require(m["model"] == model.DEFAULT_NAME and m["latency_ms"] > 0 and
                all(type(m[k]) is int and m[k] > 0 for k in ("input_tokens","output_tokens")),
                "invalid response metadata")
        opposite = action(m["text"])
        require(opposite in {"recommend","defer"}, "unparsable control")
        first, second = meta["recorded"], opposite
        if meta["side"] == "after":
            first, second = second, first
        matrix.append(dict(case=meta["case"], side=meta["side"], availability_first=first,
                           permission_first=second, reversed_call_tokens=m["input_tokens"] + m["output_tokens"]))
    return matrix


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--measure", type=Path, help="run four local calls, save separately")
    args = parser.parse_args()
    if args.measure:
        measure(args.measure)
    print(json.dumps(verify(args.measure or BASE/"current/control.json"), indent=2))

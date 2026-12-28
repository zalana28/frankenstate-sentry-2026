"""Bundle Try.html from local files only. Run from the repository checkout."""
from pathlib import Path
from base64 import b64encode
from hashlib import sha256
import json

HERE = Path(__file__).resolve().parent
FONT = HERE.parents[1] / "submission/src/font"


def render():
    def read(path):
        return (HERE/path).read_text(encoding="utf-8")

    sample = json.dumps(read("sample.jsonl"), ensure_ascii=True).replace("<", r"\u003c")
    cases = []
    for raw in read("../confirm/current/spans.jsonl").splitlines():
        span = json.loads(raw)
        keep = {"trace","id","parent_span","span.op","span.description","gen_ai.usage.input_tokens",
                "gen_ai.usage.output_tokens","frankenstate.proposal","frankenstate.final","frankenstate.guard_reason",
                "frankenstate.first_action","frankenstate.case_id","frankenstate.run_id","frankenstate.retry_reason",
                "frankenstate.preflight","frankenstate.expected","frankenstate.receipt_ok","frankenstate.observed_revision",
                "frankenstate.verified_revision","frankenstate.commit_revision","gen_ai.usage.total_tokens"}
        cases.append(json.dumps({k:v for k,v in span.items() if k in keep and v is not None},separators=(",",":")))
    measured = json.dumps("\n".join(cases)).replace("<", r"\u003c")
    script = '"use strict";\nconst SAMPLE = ' + sample + ";\nconst MEASURED = " + measured + ";\n" + read("inspect.js") + read("app.js")
    assert "</script" not in script.lower()
    page = read("page.html")
    for key, text in {
        "FONT": read(FONT / "font.css"), "OFL": read(FONT / "OFL.txt"),
        "CSS": read("style.css"), "SCRIPT": script,
        "HASH": b64encode(sha256(script.encode()).digest()).decode(),
    }.items():
        page = page.replace("@@" + key + "@@", text)
    assert "@@" not in page
    return page


if __name__ == "__main__":
    (HERE/"Try.html").write_text(render(), encoding="utf-8")
    print("Built Try.html")

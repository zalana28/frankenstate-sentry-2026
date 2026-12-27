"""Build the private, offline replay. No model, network or third-party packages."""
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent))
import research


def payload():
    report = json.loads(research.OUTPUT.read_text(encoding="utf8"))
    if report != research.build():
        raise ValueError("Rebuild research.json from the pinned Sentry export first")
    spans = list(map(json.loads, research.archive(research.SPANS).splitlines()))
    paired = research.index(spans, "v2")
    ask = research.oracle(paired)
    original = research.index(spans, "v0")
    orders = []
    for row in report["orders"]:
        case = row["case_id"]
        order = {key: row[key] for key in ("case_id", "trace", "commit", "actual", *research.FIELDS)}
        order["record"] = original[case]["record"]["id"]
        # The second choice can differ from the research policy. Include *both*
        # source spans, but expose only the user's requested field in the UI.
        order["v2"] = {f: ask(case, row["commit"], f) for f in research.FIELDS}
        orders.append(order)
    return dict(orders=orders, metrics=report["metrics"], hashes=report["sha256"])


def main():
    font = HERE.parents[1] / "submission/src/font"
    page = (HERE / "page.html").read_text(encoding="utf8")
    for name, source in (("FONT", font / "font.css"), ("OFL", font / "OFL.txt"),
                         ("CSS", HERE / "style.css"), ("JS", HERE / "app.js")):
        page = page.replace(f"@@{name}@@", source.read_text(encoding="utf8"))
    data = json.dumps(payload(), separators=(",", ":"), ensure_ascii=True).replace("<", r"\u003c")
    page = page.replace("@@DATA@@", data)
    if "@@" in page:
        raise ValueError("Unfilled template slot")
    target = HERE / "Sentinel.html"
    target.write_text(page, encoding="utf8")
    print(target, target.stat().st_size, "bytes")


if __name__ == "__main__":
    main()

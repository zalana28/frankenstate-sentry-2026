"""Browser checks for the repository copy of Try.html. Needs Python Playwright."""
from pathlib import Path
import json
import os
from playwright.sync_api import sync_playwright, expect
from build import HERE, render

ROOT = HERE.parents[1]
SAMPLE = HERE / "sample.jsonl"
PAGE = HERE / "Try.html"
CAPTURES = HERE / ".taste-skill" / "checked"


def fixtures():
    yield ROOT / "submission/evidence/sentry-720.jsonl", 144, 720, "72 traces with stale evidence"
    yield HERE.parent / "data/sentry-pilot.jsonl", 24, 198, "6 traces with stale evidence · 14 traces with a block"
    yield HERE.parent / "confirm/current/spans.jsonl", 24, 218, "2 traces recovered"
    yield HERE.parent / "confirm/verified/spans.jsonl", 24, 218, "2 traces recovered"
    yield HERE.parent / "confirm/measured/spans.jsonl", 24, 204, "2 traces recovered · 7 traces with incomplete initial reads"
    yield HERE.parent / "integration/replay.jsonl", 2, 8, "2 traces with stale evidence · 2 traces with a block"
    for path in sorted((ROOT / "submission/Sentry-720-Privat/exports").glob("Explore_*.jsonl")):
        yield path, 144, 720, "720 spans"


def check(p, engine):
    issues = []
    browser = getattr(p, engine).launch(executable_path=os.getenv("FRANKENSTATE_" + engine.upper()), timeout=90000)
    page = browser.new_page(offline=True, accept_downloads=True, reduced_motion="reduce")
    page.set_default_timeout(9000)
    page.on("pageerror", lambda e: issues.append(str(e)))
    page.on("console", lambda e: issues.append(e.text) if e.type == "error" else None)
    page.on("request", lambda r: issues.append(r.url) if r.url.startswith(("http:", "https:")) else None)
    get = page.locator
    page.goto(PAGE.as_uri())
    page.evaluate("document.fonts.ready")
    expect(get("#source")).to_have_text("Synthetic sample · 3 traces")
    expect(get("#counts")).to_contain_text("9 spans")
    expect(get("#finding")).to_contain_text("a237000000000004")
    expect(get("#finding")).to_contain_text("Recommendation blocked")
    assert set(get("a[href]").evaluate_all("nodes => nodes.map(a=>a.getAttribute('href'))")) == {
        "Preview.html", "Sentinel.html", "Pilot.html", "Toolkit.zip", "#main"}
    for width, height in [(1440, 960), (1024, 768), (844, 390), (768, 1024), (390, 844), (375, 740), (320, 640)]:
        page.set_viewport_size(dict(width=width, height=height))
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (engine, width)
        assert get("#traces").bounding_box()["height"] >= 44
        if width in (1440, 390):
            page.screenshot(full_page=True, path=CAPTURES / f"{engine}-{width}.png")
    get("#more summary").first.click()
    expect(get("#more")).to_contain_text("a237000000000002")
    get("#traces").select_option(index=1)
    expect(get("#finding")).to_contain_text("111 tokens")
    expect(get("#coverage")).to_contain_text("No paired revisions")
    get("#traces").select_option(index=2)
    expect(get("#finding")).to_contain_text("Parent outside export")
    expect(get("#more")).to_contain_text("Usage unavailable")
    get("#format summary").click()
    with page.expect_download() as saved:
        get("#download").click()
    assert Path(saved.value.path()).read_bytes() == SAMPLE.read_bytes()
    get("#format summary").click()
    with page.expect_file_chooser() as chooser:
        get("#choose").click()
    chooser.value.set_files(SAMPLE)
    expect(get("#source")).to_have_text("Local export · 3 traces")
    for path, total, spans, expected in fixtures():
        get("#file").set_input_files(path)
        expect(get("#source")).to_have_text(f"Local export · {total} traces")
        expect(get("#counts")).to_contain_text(expected)
        expect(get("#counts")).to_contain_text(f"{spans} spans")
        expect(get("#traces option")).to_have_count(total)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (engine, path.name)
        if path.name == "replay.jsonl":
            for i in (0, 1):
                get("#traces").select_option(index=i)
                expect(get("#finding")).to_contain_text("Recommendation blocked")
                expect(get("#rows")).to_contain_text("Verified 1")
                expect(get("#rows")).to_contain_text(("Commit 2", "Commit 3")[i])

    def feed(raw):
        get("#file").set_input_files(dict(name="local.jsonl", mimeType="application/x-ndjson",
                                           buffer=raw.encode() if isinstance(raw, str) else raw))

    row = dict(trace="a" * 32, id="a" * 16)
    row["span.op"] = "gen_ai.chat"
    def encoded(**attrs):
        return json.dumps({**row, **attrs})
    invalid = [
        ("", "no span rows"), ("[]", "Arrays"), ("{", "Invalid JSON"), ("{}", "Expected trace"),
        (encoded(**{"span.op": "http.client"}), "No gen_ai"),
        (encoded(parent_span="123"), "parent_span"),
        (encoded(parent_span=row["id"]), "Circular"),
        (encoded() + "\n" + encoded(), "Repeated span"),
        (encoded(**{"gen_ai.usage.input_tokens": -1}), "Invalid or conflicting"),
        (encoded(**{"frankenstate.receipt_ok": "false"}), "Invalid or conflicting"),
        (encoded(**{"frankenstate.commit_revision": 1, "tags[frankenstate.commit_revision,number]": 2}), "conflicting"),
        (b"\xff", "UTF-8"), (b" " * (4*1024*1024 + 1), "4 MiB"),
        ("\n".join(encoded(id=f"{n:016x}") for n in range(1, 5002)), "5,000 spans")]
    for raw, reason in invalid:
        feed(raw)
        expect(get("#message")).to_contain_text(reason)
        expect(get("#report")).to_be_hidden()
        expect(get("#rows")).to_be_empty()
    feed(encoded(**{"span.description": "<b>PRIVATE PAYLOAD</b>", "gen_ai.usage.total_tokens":0}))
    expect(get("#finding")).to_contain_text("0 tokens")
    assert "PRIVATE PAYLOAD" not in page.content()
    feed(encoded(**{"gen_ai.usage.total_tokens":3, "gen_ai.usage.input_tokens":3, "gen_ai.usage.output_tokens":1}))
    expect(get("#finding")).to_contain_text("Check token counts")
    feed(encoded(**{"frankenstate.receipt_ok": False}))
    expect(get("#finding")).to_contain_text("Receipt check failed")
    feed(encoded(**{"frankenstate.observed_revision":1}) + "\n" +
         encoded(id="b"*16, **{"frankenstate.commit_revision":2}))
    expect(get("#coverage")).to_contain_text("No paired revisions")
    expect(get("#counts")).not_to_contain_text("stale")
    feed("\n".join(encoded(id=f"{n:016x}") for n in range(1, 28)))
    expect(get(".row")).to_have_count(25)
    get("#expand").click()
    expect(get(".row")).to_have_count(27)
    get("#clear").click()
    expect(get("#choose")).to_be_focused()
    expect(get("#traceId")).to_be_empty()
    get("#sample").focus()
    page.keyboard.press("Enter")
    expect(get("#source")).to_have_text("Synthetic sample · 3 traces")
    browser.close()
    assert not issues, issues
    print(engine, "passed · 7 viewport sizes, sample download and import,", len(list(fixtures())),
          "repository exports,", len(invalid), "rejection cases, recovery, privacy and keyboard checks")


if __name__ == "__main__":
    assert PAGE.read_text(encoding="utf-8") == render(), "Rebuild Try.html"
    CAPTURES.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        for name in ("chromium", "webkit"):
            check(playwright, name)

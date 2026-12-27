"""Offline integration checks for a generated Sentinel.html, with Playwright."""
import json
import os
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
PAGE = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else HERE / "Sentinel.html"
REPORT = json.loads((HERE.parent / "data/research.json").read_text(encoding="utf8"))
SHOTS = HERE / ".taste-skill" / "qa"
SHOTS.mkdir(exist_ok=True, parents=True)
errors = []


def check_layout(page):
    assert page.evaluate("""() => document.documentElement.scrollWidth <= innerWidth &&
      [...document.querySelectorAll('button,a,select,summary,input')].every(e =>
        !e.offsetWidth || e.getBoundingClientRect().right <= innerWidth+1)"""), page.viewport_size


def view(browser, engine, w, h):
    page = browser.new_page(viewport=dict(width=w, height=h), offline=True,
                            reduced_motion="reduce")
    page.set_default_timeout(8000)
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.on("console", lambda e: errors.append(e.text) if e.type == "error" else None)
    page.on("request", lambda req: errors.append(req.url) if req.url.startswith(("http:", "https:")) else None)
    page.goto(PAGE.as_uri())
    page.evaluate("document.fonts.ready")
    assert page.locator("#cases").input_value() == "D-01-B"
    assert page.locator("#cases option").count() == 48
    assert page.locator("#cases").bounding_box()["height"] >= 44
    assert "Old · r1004" in page.inner_text("#facts")
    assert "Current · r1005" in page.inner_text("#facts")
    assert "9b23e93527c92845" not in page.text_content("#records")
    check_layout(page)

    def shot(name, full=False):
        if w in (390, 1440):
            page.screenshot(path=str(SHOTS / f"{engine}-{w}-{name}.png"), full_page=full)

    shot("opening", True)
    page.locator("#stock").press("Enter")
    assert "5 units → 0 units (v2)" in page.inner_text("#result")
    assert page.inner_text("#result h2") == "Defer"
    assert page.is_disabled("#approved")
    shot("stock")
    page.click("#evidence summary")
    assert "9b23e93527c92845" in page.inner_text("#records")
    assert "9cd28cf5af9e3a54" not in page.inner_text("#records")
    check_layout(page)
    page.click("#reset")
    page.click("#approved")
    assert page.inner_text("#result h2") == "Unresolved"
    assert "9cd28cf5af9e3a54" in page.text_content("#records")
    assert "9b23e93527c92845" not in page.text_content("#records")
    page.click("#stock")
    assert "2 extra reads" in page.inner_text("#count")
    assert page.inner_text("#result").count("(v2)") == 2
    page.select_option("#cases", "H-12-A")
    page.click("#stock")
    assert page.inner_text("#result h2") == "Unresolved"
    page.click("#approved")
    assert page.inner_text("#result h2") == "Recommend"
    page.locator("#limit").press("Home")
    assert "14 of 48 settled" in page.inner_text("#totals")
    page.click("#review")
    assert page.locator("#cases").input_value() == "D-01-B"
    page.locator("#limit").press("ArrowRight")
    assert "15 of 48 settled" in page.inner_text("#totals")
    page.locator("#limit").press("End")
    assert "48 of 48 settled" in page.inner_text("#totals")
    page.click("#risk summary")
    page.click("#budget details:last-child summary")
    check_layout(page)
    page.click('[data-case="D-10-A"]')
    assert page.inner_text("#result h2") == "Defer" and page.is_disabled("#stock")
    check_layout(page)
    if w == 1440:
        exhaustive(page)
    page.close()


def exhaustive(page):
    # Run the same real UI controls for every order, in both query orders.
    result = page.evaluate("""() => {
      const outcomes = [];
      for (const option of document.querySelector('#cases').options) {
        for (const first of ['stock','approved']) {
          const o = document.querySelector('#cases');
          o.value = option.value;
          o.dispatchEvent(new Event('change'));
          const other = first === 'stock' ? 'approved' : 'stock';
          const seq = [];
          for (const f of [first,other]) {
            const button = document.getElementById(f);
            if (!button.disabled) {button.click();seq.push(f)}
          }
          outcomes.push([option.value,document.querySelector('#result h2').innerText.toLowerCase(),seq]);
        }
      }
      return [outcomes,Array.from({length:37},(_,n) => simulate(n))];
    }""")
    outcomes, schedules = result
    assert len(outcomes) == 96
    for case, answer, seq in outcomes:
        row = next(o for o in REPORT["orders"] if o["case_id"] == case)
        assert answer == row["evaluator"]["expected"], (case, answer, seq)
    for i, row in enumerate(REPORT["orders"]):
        assert schedules[0][i] == row["initial"]
        assert schedules[-1][i] == row["evaluator"]["expected"]
        for run in schedules:
            assert run[i] in ("unknown", row["decision"])
    assert all(a.count("unknown") >= b.count("unknown") for a,b in zip(schedules,schedules[1:]))
    print("96 choice paths and 37 budget settings match the archive")


with sync_playwright() as pw:
    engines = ["chromium"]
    if os.environ.get("FRANKENSTATE_WEBKIT"):
        engines.append("webkit")
    for engine in engines:
        browser = getattr(pw, engine).launch(executable_path=os.environ.get("FRANKENSTATE_" + engine.upper()))
        for width,height in [(1440, 900), (1024, 768), (844, 390), (768, 1024), (390, 844), (375, 812), (320, 680)]:
            view(browser, engine, width, height)
            print(engine, width, "OK", flush=True)
        browser.close()
assert not errors, errors
print("Clean console. No HTTP(S) requests.")

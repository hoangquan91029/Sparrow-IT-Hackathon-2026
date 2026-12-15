"""Check exported report links and browser behaviour offline."""

from playwright.sync_api import sync_playwright
from pathlib import Path
import sys, os, json

p = Path(sys.argv[1]).resolve()
with sync_playwright() as pw:
    b = pw.chromium.launch(
        executable_path=os.environ.get("CHROME", "/usr/bin/google-chrome"),
        headless=True,
        args=["--disable-gpu"],
    )
    page = b.new_page(viewport=dict(width=1366, height=860))
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.set_default_timeout(6000)
    page.goto((p / "benchmark.html").as_uri())
    page.wait_for_selector("#title")
    assert not errors, errors
    page.screenshot(path="/tmp/anytime-output.png")
    count = page.locator("#file option").count()
    assert (
        count == json.loads((p / "summary.json").read_text())["summary"]["D"]["files"]
    )
    assert page.locator("#files tr").count() == count
    for link in page.locator("a").all():
        assert (p / link.get_attribute("href")).is_file(), link.get_attribute("href")
    for f in page.locator("#file option").all_text_contents():
        page.select_option("#file", f)
        for i, m in enumerate("ABCD"):
            page.locator(".tile").nth(i).click()
            assert (
                page.locator("#download").get_attribute("href")
                == "output/" + m + "/" + f
            )
            assert (p / "output" / m / f).is_file()
            assert page.inner_text("#title").startswith(m + " · ")
    page.locator("#marks button").first.click()
    assert page.inner_text("#clock") == "1,0 s"
    page.select_option("#reference", "C")
    page.locator("#files button").first.click()
    assert page.input_value("#file") == page.locator("#files button").first.inner_text()
    for w in (360, 390, 768, 1280):
        page.set_viewport_size(dict(width=w, height=850))
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), w
    assert not errors, errors
    print(
        "PASS",
        4 * count,
        "output links and diagrams, chart, reference comparison, mobile and desktop",
    )
    b.close()

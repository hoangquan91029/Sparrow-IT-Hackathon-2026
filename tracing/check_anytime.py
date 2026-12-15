"""Offline replay acceptance checks using a local Chromium executable."""

from pathlib import Path
from playwright.sync_api import sync_playwright
import os

root = Path(__file__).resolve().parents[1]
with sync_playwright() as pw:
    browser = pw.chromium.launch(
        executable_path=os.getenv("CHROME", "/usr/bin/google-chrome"),
        headless=True,
        args=["--disable-gpu"],
    )
    page = browser.new_page(viewport=dict(width=1366, height=880))
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.set_default_timeout(6000)
    page.goto((root / "web-trace/index.html").as_uri())
    page.click("a.adaptive")
    page.wait_for_selector("#view")
    assert page.evaluate(
        "events[cursor].gain && data.frames[events[cursor].n].length>0"
    )
    page.screenshot(path=str(root / "tracing/anytime-preview.png"), full_page=True)
    page.click("#first")
    page.click("#next")
    assert page.evaluate("cursor===1")
    page.click("#prev")
    page.select_option("#speed", label="30×")
    page.click("#play")
    page.wait_for_function("cursor>5")
    page.click("#play")
    assert page.evaluate("!playing")
    page.click("#end")
    page.select_option("#filter", "restart")
    page.locator("#log button").first.click()
    assert page.evaluate("events[cursor].action==='restart'")
    page.locator("#history button").first.click()
    assert page.evaluate("events[cursor].gain")
    for w in (360, 390, 768, 1024, 1440):
        page.set_viewport_size(dict(width=w, height=800))
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), w
    keys = page.evaluate("window.files")
    for key in keys:
        page.select_option("#file", key)
        page.wait_for_selector("#view")
        for m in "CD":
            page.click("#" + m)
            page.wait_for_function(
                "([k,m])=>data===window.runs[k+'-'+m] && !document.getElementById('view').hidden",
                arg=[key, m],
            )
            page.click("#end")
            assert page.evaluate(
                "events[cursor].action==='finish' && events[cursor].best===Math.max(...data.frames.final.map(p=>p[1]))"
            )
            assert page.evaluate("document.getElementById('workers').children.length>0")
    assert not errors, errors
    print(
        "PASS", len(keys) * 2, "replays, restart, history, playback and viewport checks"
    )
    browser.close()

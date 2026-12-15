import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

root = Path(sys.argv[1])
Path("work").mkdir(exist_ok=True)
with sync_playwright() as pw:
    browser = pw.chromium.launch(
        executable_path="/usr/bin/google-chrome",
        headless=True,
        args=["--disable-gpu", "--no-sandbox"],
    )
    p = browser.new_page(viewport={"width": 1280, "height": 920})
    errors = []
    p.on("pageerror", lambda ex: errors.append(str(ex)))
    p.goto((root / "benchmark.html").resolve().as_uri())
    assert p.locator("#case option").count() == 12, errors
    p.screenshot(path="work/schedule-web.png")
    for i, name in enumerate(json.loads((root / "manifest.json").read_text())["files"]):
        p.select_option("#case", str(i))
        for folder, m in [(Path("results/rust-adaptive"), "E"), (root, "F")]:
            n = json.loads((folder / Path(name).stem / m / "metrics.json").read_text())[
                "n"
            ]
            assert f"{n} bộ" in p.inner_text("#d" if m == "E" else "#e")
        assert p.evaluate(
            """()=> ['emap','dmap'].every(id=>{let c=document.getElementById(id);return c.getContext("2d").getImageData(0,0,c.width,c.height).data.filter((v,i)=>i%4===3&&v).length>c.width*c.height*.6})"""
        )
    assert p.locator(".jobTrack").count() >= 2
    p.locator(".jobTrack").first.click()
    assert 56 < float(p.inner_text("#stamp").split()[0].replace(",", ".")) < 64
    p.click("#end")
    p.click("#prev")
    assert p.inner_text("#stamp") != "120,00 s"
    p.click("#next")
    p.locator("#jobs").screenshot(path="work/schedule-timeline.png")
    p.click("#bytime")
    assert "giây thứ 5" in p.inner_text("#title")
    assert len(p.locator("#chart path").all()) >= 8
    p.click("#byfile")
    p.click("#end")
    p.click("#play")
    p.wait_for_timeout(450)
    p.click("#play")
    assert p.inner_text("#play") == "Phát"
    p.set_viewport_size({"width": 390, "height": 850})
    p.click("#end")
    p.screenshot(path="work/schedule-mobile.png")
    assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
    assert not errors, errors
    browser.close()
print(
    "PASS • desktop / 390px • 12 pairs • canvas coverage • navigation • playback • no JS errors"
)

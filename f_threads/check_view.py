"""Exercise the local offline benchmark in headless Chrome."""

import csv
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

folder = Path(sys.argv[1]).resolve()
with (folder / "comparison.csv").open() as f:
    rows = list(csv.DictReader(f))
with sync_playwright() as pw:
    b = pw.chromium.launch(
        executable_path="/usr/bin/google-chrome",
        headless=True,
        args=["--disable-gpu", "--no-sandbox"],
    )
    p = b.new_page(viewport={"width": 1300, "height": 980}, offline=True)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.goto((folder / "benchmark.html").as_uri())
    assert p.locator("#cases button").count() == len(rows) == 12, errors
    assert p.locator("#all tr").count() == 12
    for width in [1300, 390]:
        p.set_viewport_size({"width": width, "height": 980})
        for r in rows:
            k = r["sample"][-3:]
            p.get_by_role("button", name=k, exact=True).click()
            assert k in p.locator("#heading").inner_text()
            assert p.locator("#threads tr").count() == 3
            assert p.locator(".track").count() == 3
            assert p.locator(".bar").count() >= 3
            assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
            for tag in ("F", "FT", "K123"):
                canvas = p.locator("#" + tag)
                assert canvas.evaluate("""c=>{let a=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
                    let count=0;for(let i=3;i<a.length;i+=400)count+=a[i]>0;
                    return count>a.length/400*.45 && Math.abs(c.clientWidth/c.clientHeight-4)<.05}""")
            for t in (0, 60, 120):
                p.locator("#clock").fill(str(t))
                if t != 60:
                    for tag, sel in [("F", "#nF"), ("FT", "#nFT"), ("K123", "#nK123")]:
                        assert (
                            p.locator(sel).inner_text()
                            == f"{tag} · {r[tag] if t else 0} bộ"
                        )
            if k == "359":
                p.evaluate("window.scrollTo(0,0)")
                p.screenshot(path=folder / f"view-{width}.png", full_page=True)
        print(width, "px", len(rows), "cases OK", flush=True)
    assert not errors, errors
    b.close()

from playwright.sync_api import sync_playwright
from pathlib import Path
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path='/usr/bin/google-chrome',headless=True,args=['--disable-gpu'])
    p=browser.new_page(viewport={'width':1200,'height':1040})
    errors=[]
    p.on("pageerror",lambda ex:errors.append(str(ex)))
    p.goto(Path('results/compare.html').resolve().as_uri())
    p.select_option('#file',label='set_000794.json')
    assert '13 bộ' in p.inner_text('#detail') and '14 bộ' in p.inner_text('#detail')
    p.screenshot(path='.tools/desktop.png',full_page=True)
    p.click('#time')
    p.click('#next')
    assert '000831' in p.inner_text('#code')
    p.click('#waste')
    for ix in range(p.locator('#run option').count()):
        p.select_option('#run',value=str(ix))
        p.click('#next')
        assert p.locator('polyline').count()==2
        if p.locator('#file option').count()==1000:
            p.select_option('#file',value='999')
            assert '1000 / 1000' in p.inner_text('#unit')
            p.locator('#range').press('Home')
            assert p.input_value('#file')=='0'
    p.select_option('#run',value='0')
    p.set_viewport_size({'width':390,'height':860})
    p.click('#sets')
    p.wait_for_timeout(100)
    p.screenshot(path='.tools/mobile.png',full_page=True)
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')
    assert not errors,errors
    print('PASS',p.locator('#run option').count(),'runs')
    browser.close()

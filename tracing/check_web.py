from pathlib import Path
from playwright.sync_api import sync_playwright

root=Path(__file__).resolve().parents[1]
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path='/usr/bin/google-chrome',headless=True,args=['--disable-gpu'])
    page=browser.new_page(viewport=dict(width=1366,height=768))
    errors=[]
    page.on('pageerror',lambda err:errors.append(str(err)))
    page.set_default_timeout(5000)
    page.goto((root/'web-trace/index.html').as_uri())
    page.wait_for_selector('#app')
    page.screenshot(path=str(root/'tracing/preview.png'),full_page=True)
    page.select_option('#speed','8')
    page.click('#play')
    page.wait_for_function('cursor>=3')
    page.click('#play')
    assert page.evaluate('!playing')
    page.click('#prev')
    page.click('#next')
    page.click('#details')
    page.click('[data-jump="14"]')
    assert page.evaluate('cursor===14 && hits.length>0')
    coords=page.evaluate('''()=>{const el=$('canvas'),ctx=el.getContext('2d');for(let y=0;y<el.clientHeight;y+=3)for(let x=0;x<el.clientWidth;x+=3)if(ctx.isPointInPath(hits[0].path,x*2,y*2))return {x,y}}''')
    page.locator('#canvas').click(position=coords)
    assert 'Chi tiết' in page.inner_text('#title')
    page.click('#unpin')
    page.click('#plus')
    assert page.inner_text('#fit')=='140%'
    page.click('#fit');page.click('#expand');page.keyboard.press('Escape')
    page.click('#fine');page.click('#last')
    assert page.evaluate('current().phase===4 && hits.length===304')
    page.click('#color')
    with page.expect_download() as dl:page.click('#download')
    assert dl.value.suggested_filename.endswith('.png')
    page.click('#A')
    for i in (1,2,3):
        page.locator('#blocks button').nth(i-1).click()
        assert page.evaluate('k')==i
        page.click('[data-step="2"]')
        assert page.evaluate('hits.length===unit*k')
    page.click('#D');page.click('#fine')
    page.select_option('#group','standard')
    page.wait_for_function("data.group==='standard'")
    page.fill('#key','794');page.press('#key','Enter')
    page.wait_for_function("data.key==='000794'")
    assert page.input_value('#key')=='set_000794.json'
    assert page.evaluate('run.n===14')
    page.click('#A');assert page.evaluate('run.n===13')
    page.select_option('#group','train1000')
    page.wait_for_function("data.group==='train1000'")
    for key in ('000000','000231','000999'):
        page.fill('#key',key);page.press('#key','Enter')
        page.wait_for_function("data.key==='"+key+"'")
        page.click('#last')
        assert page.evaluate('hits.length===run.poses.length')
    page.select_option('#group','recorded');page.wait_for_function("data.group==='recorded'")
    for w in (360,390,768,1024,1280,1440):
        page.set_viewport_size(dict(width=w,height=800));page.wait_for_timeout(60)
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),w
    page.click('#help');page.click('#close')
    page.click('#play');page.wait_for_function('current().phase===4 && !playing',timeout=15000)
    assert not errors,errors
    print('PASS • playback, picking, step log, download, zoom, 3 blocks, A/D, all data sources, mobile and desktop')
    browser.close()

from playwright.sync_api import sync_playwright
from pathlib import Path
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path='/usr/bin/google-chrome',headless=True,args=['--disable-gpu'])
 p=b.new_page(viewport={'width':1440,'height':960});p.on('pageerror',lambda x:print('ERROR',x))
 p.goto(Path('web-trace/index.html').resolve().as_uri())
 p.wait_for_selector('#app',timeout=4000)
 def snap(n):
    p.wait_for_timeout(120);p.screenshot(path='.tools/trace-'+n+'.png',full_page=True)
 snap('main')
 p.click('#first');snap('gallery')
 p.evaluate('go(22)');snap('mid')
 p.click('#last');snap('last')
 p.set_viewport_size({'width':390,'height':844});p.reload();p.wait_for_selector('#app');snap('mobile')
 print(p.evaluate('[innerWidth,document.documentElement.scrollWidth]'))
 b.close()

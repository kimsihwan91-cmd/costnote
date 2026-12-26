import os
os.environ['LD_LIBRARY_PATH'] = '/workspace/work/chromedeps/sys/usr/lib/x86_64-linux-gnu:' + os.environ.get('LD_LIBRARY_PATH', '')
from playwright.sync_api import sync_playwright
CH = '/workspace/work/chrome/chrome-headless-shell-linux64/chrome-headless-shell'
DL = '/workspace/downloads'
base = 'https://costnote-theta.vercel.app'
with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path=CH, args=['--no-sandbox','--disable-dev-shm-usage','--disable-gpu'])
    ctx = b.new_context(viewport={'width':390,'height':844}, locale='ko-KR', is_mobile=True, has_touch=True, device_scale_factor=2)
    pg = ctx.new_page()
    pg.goto(base + '/', wait_until='networkidle'); pg.wait_for_timeout(900)
    pg.screenshot(path=f'{DL}/costnote-1226-fixed.png')
    pg.evaluate("document.getElementById('btn-example-empty').click()"); pg.wait_for_timeout(500)
    pg.evaluate("const o=document.getElementById('modal-ok'); if(o && !document.getElementById('modal').hidden) o.click();"); pg.wait_for_timeout(500)
    pg.evaluate("document.querySelector('.tab[data-tab=\"4\"]').click()"); pg.wait_for_timeout(400)
    pg.evaluate("document.getElementById('toast').hidden = true")
    pg.screenshot(path=f'{DL}/costnote-1226-tab4-mobile.png')
    pg.evaluate("window.scrollTo(0, 430)"); pg.wait_for_timeout(300)
    pg.evaluate("document.getElementById('toast').hidden = true")
    pg.screenshot(path=f'{DL}/costnote-1226-backup-mobile.png')
    ctx.close(); b.close()
    print('ok')

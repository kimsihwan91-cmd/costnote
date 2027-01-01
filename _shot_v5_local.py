# -*- coding: utf-8 -*-
"""Quick local screenshots for CostNote v5 tax toggle + result card."""
import os, sys, time, threading, functools, http.server, socketserver
os.environ['LD_LIBRARY_PATH'] = '/workspace/work/chromedeps/sys/usr/lib/x86_64-linux-gnu:' + os.environ.get('LD_LIBRARY_PATH', '')
from playwright.sync_api import sync_playwright
CH = '/workspace/work/chrome/chrome-headless-shell-linux64/chrome-headless-shell'
ROOT = '/workspace/work/costnote-web'
PORT = 8251

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass

def serve():
    handler = functools.partial(Quiet, directory=ROOT)
    socketserver.TCPServer.allow_reuse_address = True
    socketserver.TCPServer(('127.0.0.1', PORT), handler).serve_forever()
threading.Thread(target=serve, daemon=True).start()
time.sleep(0.4)

with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path=CH, args=['--no-sandbox', '--disable-dev-shm-usage', '--disable-gpu'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, locale='ko-KR', is_mobile=True, has_touch=True, device_scale_factor=2)
    pg = ctx.new_page()
    pg.goto(f'http://127.0.0.1:{PORT}/', wait_until='networkidle'); pg.wait_for_timeout(500)
    pg.evaluate("localStorage.clear()"); pg.reload(wait_until='networkidle'); pg.wait_for_timeout(500)
    pg.evaluate("document.getElementById('btn-example-empty').click()"); pg.wait_for_timeout(600)
    pg.evaluate("const o=document.getElementById('modal-ok'); if(o && !document.getElementById('modal').hidden) o.click();"); pg.wait_for_timeout(500)
    # toggle milk taxable
    mid = pg.evaluate("() => { const s = window.__costnote.getState(); return s.orders.find(x => x.name.indexOf('우유')>=0).id; }")
    pg.evaluate("(id) => { const it = document.querySelector('#order-list .acc-item[data-id=\"'+id+'\"]'); const grp = it.closest('.cat-group'); if(grp && !grp.classList.contains('open')) grp.querySelector('.cat-head').click(); }", mid); pg.wait_for_timeout(350)
    pg.evaluate("(id) => { const it = document.querySelector('#order-list .acc-item[data-id=\"'+id+'\"]'); it.querySelector('.acc-row').click(); }", mid); pg.wait_for_timeout(350)
    pg.evaluate("(id) => { document.querySelector('#order-list .acc-item[data-id=\"'+id+'\"] .tax-btn.tax-on').click(); }", mid); pg.wait_for_timeout(500)
    pg.evaluate("document.getElementById('toast').hidden = true;")
    pg.evaluate("(id) => { document.querySelector('#order-list .acc-item[data-id=\"'+id+'\"]').scrollIntoView({block:'center'}); }", mid); pg.wait_for_timeout(300)
    pg.screenshot(path='/workspace/downloads/_cn_v5_order_row_tax.png')
    # section shot of order list header + row
    pg.evaluate("() => { const it = document.querySelector('#order-list .acc-item.open'); if(it) it.scrollIntoView({block:'start'}); }"); pg.wait_for_timeout(250)
    pg.screenshot(path='/workspace/downloads/_cn_v5_order_row_only.png')

    pg.evaluate("document.querySelector('.tab[data-tab=\"3\"]').click()"); pg.wait_for_timeout(600)
    pg.evaluate("""() => { const c = [...document.querySelectorAll('#result-list .card.res')].find(x => x.querySelector('.res-name').textContent === '카페라떼');
        const grp = c.closest('.cat-group'); if(grp && !grp.classList.contains('open')) grp.querySelector('.cat-head').click();
         }"""); pg.wait_for_timeout(400)
    pg.evaluate("""() => { const c = [...document.querySelectorAll('#result-list .card.res')].find(x => x.querySelector('.res-name').textContent === '카페라떼');
        if(!c.classList.contains('open')) c.querySelector('[data-act=\"toggle-res\"]').click(); }"""); pg.wait_for_timeout(500)
    pg.evaluate("document.getElementById('toast').hidden = true;")
    pg.evaluate("""() => { const c = [...document.querySelectorAll('#result-list .card.res')].find(x => x.querySelector('.res-name').textContent === '카페라떼'); c.scrollIntoView({block:'center'}); }"""); pg.wait_for_timeout(300)
    pg.screenshot(path='/workspace/downloads/_cn_v5_result_card_tax.png')
    b.close()
print('shots done')

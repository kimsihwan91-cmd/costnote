# -*- coding: utf-8 -*-
"""og.html → og.png (1200x630) via Playwright"""
import os
os.environ['LD_LIBRARY_PATH'] = '/workspace/work/chromedeps/sys/usr/lib/x86_64-linux-gnu:' + os.environ.get('LD_LIBRARY_PATH', '')
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.abspath(__file__))
CH = '/workspace/work/chrome/chrome-headless-shell-linux64/chrome-headless-shell'

with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path=CH, args=['--no-sandbox', '--disable-dev-shm-usage', '--disable-gpu', '--allow-file-access-from-files'])
    pg = b.new_page(viewport={'width': 1200, 'height': 630}, device_scale_factor=1)
    pg.goto('file://' + os.path.join(ROOT, 'og.html'), wait_until='load')
    pg.evaluate("document.fonts.ready")
    pg.wait_for_timeout(400)
    out = os.path.join(ROOT, 'og.png')
    pg.screenshot(path=out, clip={'x': 0, 'y': 0, 'width': 1200, 'height': 630})
    print('og.png', os.path.getsize(out))
    b.close()

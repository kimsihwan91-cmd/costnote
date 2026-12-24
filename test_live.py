# -*- coding: utf-8 -*-
"""원가노트(CostNote) PWA · 라이브(또는 로컬) E2E 검증
   사용: python3 test_live.py --base https://costnote-theta.vercel.app [--shots /workspace/downloads]
   - HTTP 자산 확인은 별도 curl 로, 여기서는 브라우저 동작·콘솔·오버플로·다운로드·업로드·PWA
"""
import os, sys, json, time, argparse, threading, functools, http.server, socketserver

os.environ['LD_LIBRARY_PATH'] = '/workspace/work/chromedeps/sys/usr/lib/x86_64-linux-gnu:' + os.environ.get('LD_LIBRARY_PATH', '')
from playwright.sync_api import sync_playwright

ROOT = '/workspace/work/costnote-web'
CH = '/workspace/work/chrome/chrome-headless-shell-linux64/chrome-headless-shell'
TMP = os.path.join(ROOT, '_tmp')
os.makedirs(TMP, exist_ok=True)

RESULTS = []
def check(group, name, ok, detail=''):
    RESULTS.append((group, name, bool(ok), str(detail)))
    print(('  PASS [%s] %s' if ok else '  FAIL [%s] %s  -> %s') % ((group, name) if ok else (group, name, detail)))


def serve_local(port=8199):
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    handler = functools.partial(Quiet, directory=ROOT)
    socketserver.TCPServer.allow_reuse_address = True
    socketserver.TCPServer(('127.0.0.1', port), handler).serve_forever()

CONSOLE_ERRORS, PAGE_ERRORS, FAILED_REQS = [], [], []

def new_ctx(browser, base, w, h, scheme='light', mobile=False, dsf=2):
    kw = dict(viewport={'width': w, 'height': h}, locale='ko-KR', color_scheme=scheme, device_scale_factor=dsf if mobile else 1, accept_downloads=True)
    if mobile:
        kw.update(is_mobile=True, has_touch=True)
    ctx = browser.new_context(**kw)
    try:
        ctx.grant_permissions(['clipboard-read', 'clipboard-write'], origin=base)
    except Exception:
        pass
    return ctx

def open_page(browser, base, w=390, h=844, scheme='light', mobile=True):
    ctx = new_ctx(browser, base, w, h, scheme, mobile)
    pg = ctx.new_page()
    pg.on('console', lambda m: CONSOLE_ERRORS.append(m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: PAGE_ERRORS.append(str(e)))
    pg.on('response', lambda r: FAILED_REQS.append('%d %s' % (r.status, r.url)) if r.status >= 400 else None)
    pg.goto(base + '/', wait_until='networkidle', timeout=60000)
    pg.wait_for_timeout(500)
    return ctx, pg

def overflow_x(pg):
    return pg.evaluate("""() => {
      const d = document.documentElement;
      const over = Math.max(0, d.scrollWidth - d.clientWidth);
      let worst = [];
      document.querySelectorAll('*').forEach(el => {
        const r = el.getBoundingClientRect();
        if(r.width > 0 && r.right > d.clientWidth + 1) worst.push(el.tagName + '.' + (el.className && el.className.baseVal === undefined ? String(el.className).slice(0,30) : ''));
      });
      return {over, worst: worst.slice(0,5)};
    }""")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--base', default='')
    ap.add_argument('--shots', default='')
    ap.add_argument('--local-port', type=int, default=0)
    args = ap.parse_args()

    base = args.base
    if not base and args.local_port:
        threading.Thread(target=serve_local, args=(args.local_port,), daemon=True).start()
        time.sleep(0.4)
        base = 'http://127.0.0.1:%d' % args.local_port
    if not base:
        sys.exit('need --base or --local-port')

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=CH, args=['--no-sandbox', '--disable-dev-shm-usage', '--disable-gpu'])

        # ---------- Mobile 390x844 ----------
        ctx, pg = open_page(browser, base, 390, 844, 'light', True)
        ov = overflow_x(pg)
        check('모바일', '초기 가로 오버플로 0px', ov['over'] == 0, ov)

        # PWA manifest link + fetch ok
        mf = pg.evaluate("async () => { const r = await fetch('/manifest.json'); const j = await r.json(); return {ok:r.ok, name:j.name, short:j.short_name, display:j.display, theme:j.theme_color, bg:j.background_color, icons:(j.icons||[]).length, start:j.start_url}; }")
        check('PWA', 'manifest 로드', mf['ok'] and mf['name'] == '원가노트 (CostNote)', mf)
        check('PWA', 'manifest 필드(standalone/#1C1917/#F8F6F1/아이콘3개)', mf['display'] == 'standalone' and mf['theme'] == '#1C1917' and mf['bg'] == '#F8F6F1' and mf['icons'] >= 3, mf)

        # meta tags
        meta = pg.evaluate("""() => ({
          manifest: (document.querySelector('link[rel=manifest]')||{}).href || '',
          apple: (document.querySelector('link[rel=apple-touch-icon]')||{}).href || '',
          icon: (document.querySelector('link[rel=icon]')||{}).href || '',
          canonical: (document.querySelector('link[rel=canonical]')||{}).href || '',
          ogImg: (document.querySelector('meta[property=\"og:image\"]')||{}).content || '',
          ogTitle: (document.querySelector('meta[property=\"og:title\"]')||{}).content || '',
          tw: (document.querySelector('meta[name=\"twitter:card\"]')||{}).content || '',
          title: document.title,
          appleCapable: (document.querySelector('meta[name=\"apple-mobile-web-app-capable\"]')||{}).content || ''
        })""")
        check('PWA', 'head 메타(manifest/apple-touch-icon/favicon/canonical/og/twitter)', meta['manifest'].endswith('/manifest.json') and meta['apple'].endswith('/icons/apple-touch-icon.png') and meta['icon'].endswith('/favicon.svg') and meta['ogImg'].endswith('/og.png') and meta['tw'] == 'summary_large_image' and '원가노트' in meta['title'] and meta['appleCapable'] == 'yes', meta)

        # SW registered & activated
        sw = pg.evaluate("""async () => {
          if(!('serviceWorker' in navigator)) return {supported:false};
          const reg = await navigator.serviceWorker.ready;
          const keys = await caches.keys();
          let cached = 0;
          for(const k of keys){ const c = await caches.open(k); cached += (await c.keys()).length; }
          return {supported:true, scope: reg.scope, active: !!reg.active, state: reg.active && reg.active.state, keys, cached};
        }""")
        check('PWA', 'Service Worker active', sw.get('supported') and sw.get('active'), sw)
        check('PWA', 'SW 프리캐시 10+ 파일', sw.get('cached', 0) >= 10, sw)

        # ---- tab1: 예시 데이터 불러오기 ----
        pg.evaluate("document.getElementById('btn-example-empty').click()")
        pg.wait_for_timeout(500)
        pg.evaluate("const o=document.getElementById('modal-ok'); if(o && !document.getElementById('modal').hidden) o.click();")
        pg.wait_for_timeout(500)
        n_orders = pg.evaluate("window.__costnote.getState().orders.length")
        check('모바일', '예시 데이터 불러오기', n_orders >= 5, n_orders)
        ov = overflow_x(pg)
        check('모바일', '데이터 후 가로 오버플로 0px', ov['over'] == 0, ov)

        # accordion toggle
        acc_state = pg.evaluate("""() => {
          const item = document.querySelector('#order-list .acc-item');
          if(!item) return null;
          const body = item.querySelector('.acc-body');
          if(!body) return null;
          const before = body.hidden;
          const btn = item.querySelector('[data-act=\"toggle-order\"]');
          if(btn) btn.click();
          return {before};
        }""")
        pg.wait_for_timeout(300)
        acc_after = pg.evaluate("""() => { const item = document.querySelector('#order-list .acc-item'); if(!item) return null; const b = item.querySelector('.acc-body'); return b ? b.hidden : null; }""")
        check('모바일', '발주 아코디언 토글', acc_state is not None and acc_after is not None and acc_state['before'] != acc_after, (acc_state, acc_after))

        # ---- template modal from tab1 ----
        pg.evaluate("document.querySelector('#btn-tpl-order').click()")
        pg.wait_for_timeout(250)
        tpl = pg.evaluate("""() => ({
          open: !document.getElementById('tpl-modal').hidden,
          title: document.getElementById('tpl-title').textContent,
          xlsx: document.getElementById('tpl-xlsx').getAttribute('href'),
          csv: document.getElementById('tpl-csv-link').getAttribute('href'),
          xlsxAbs: document.getElementById('tpl-xlsx').href,
          copy: !!document.getElementById('tpl-copy'),
          dl: !!document.getElementById('tpl-download')
        })""")
        check('양식', '발주 양식 모달 열림 + 정적 링크', tpl['open'] and tpl['xlsx'] == '/templates/order-template.xlsx' and tpl['csv'] == '/templates/order-template.csv' and tpl['copy'] and tpl['dl'], tpl)
        ov = overflow_x(pg)
        check('모바일', '양식 모달 가로 오버플로 0px', ov['over'] == 0, ov)
        if args.shots:
            pg.screenshot(path=os.path.join(args.shots, '_tmp_tpl_modal.png'))
        pg.evaluate("document.getElementById('tpl-close').click()")
        pg.wait_for_timeout(200)

        # static template download via link (real URL)
        try:
            with pg.expect_download(timeout=15000) as d:
                pg.evaluate("document.getElementById('btn-tpl-order').click()")
                pg.wait_for_timeout(150)
                pg.evaluate("document.getElementById('tpl-xlsx').click()")
            dl = d.value
            path = os.path.join(TMP, 'dl_order.xlsx')
            dl.save_as(path)
            ok = os.path.getsize(path) == os.path.getsize(os.path.join(ROOT, 'templates/order-template.xlsx'))
            check('양식', '발주 xlsx 정적 URL 다운로드', ok, (dl.suggested_filename, os.path.getsize(path)))
            pg.wait_for_timeout(200)
        except Exception as e:
            check('양식', '발주 xlsx 정적 URL 다운로드', False, str(e))
        pg.evaluate("const m=document.getElementById('tpl-modal'); if(m && !m.hidden) document.getElementById('tpl-close').click()")

        # copy TSV fallback
        pg.evaluate("document.getElementById('btn-tpl-order').click()")
        pg.wait_for_timeout(150)
        clip_ok = pg.evaluate("""async () => {
          const b = document.getElementById('tpl-copy');
          b.click();
          await new Promise(r=>setTimeout(r,300));
          let t=''; try{ t = await navigator.clipboard.readText(); }catch(e){ return {err:String(e)}; }
          return {text:t.slice(0,60), toast: document.getElementById('toast').textContent};
        }""")
        check('양식', 'TSV 복사 fallback', ('품목명' in (clip_ok.get('text') or '')), clip_ok)
        pg.evaluate("const m=document.getElementById('tpl-modal'); if(m && !m.hidden) document.getElementById('tpl-close').click()")
        pg.wait_for_timeout(150)

        # ---- upload xlsx via file input (real template) ----
        pg.evaluate("window.__costnote.getState().orders = []; window.__costnote.renderAll();")
        pg.set_input_files('#file-order-tpl', os.path.join(ROOT, 'templates/order-template.xlsx'))
        pg.wait_for_timeout(1200)
        up = pg.evaluate("({orders: window.__costnote.getState().orders.length, toast: document.getElementById('toast').textContent})")
        check('업로드', '발주 xlsx 업로드 파싱', up['orders'] >= 3, up)

        # ---- tab2 recipe upload ----
        pg.evaluate("document.querySelector('.tab[data-tab=\"2\"]').click()")
        pg.wait_for_timeout(350)
        pg.set_input_files('#file-recipe-tpl', os.path.join(ROOT, 'templates/recipe-template.xlsx'))
        pg.wait_for_timeout(1500)
        up2 = pg.evaluate("({menus: window.__costnote.getState().menus.length, names: window.__costnote.getState().menus.map(m=>m.name)})")
        check('업로드', '레시피 xlsx 업로드 파싱', up2['menus'] >= 2, up2)
        ov = overflow_x(pg)
        check('모바일', '레시피 탭 오버플로 0px', ov['over'] == 0, ov)

        # ---- preset switch (식당) ----
        pg.evaluate("document.querySelector('#preset-bar .preset-btn[data-preset=\"restaurant\"]').click()")
        pg.wait_for_timeout(400)
        okbtn = pg.evaluate("() => { const m=document.getElementById('modal'); if(m && !m.hidden){ document.getElementById('modal-ok').click(); return true; } return false; }")
        pg.wait_for_timeout(700)
        ps = pg.evaluate("({preset: window.__costnote.getState().preset, orders: window.__costnote.getState().orders.length, menus: window.__costnote.getState().menus.length, banner: !document.getElementById('ex-banner').hidden})")
        check('모바일', '업종 전환(식당) + 예시 배너', ps['preset'] == 'restaurant' and ps['menus'] >= 5 and ps['banner'], ps)
        ov = overflow_x(pg)
        check('모바일', '업종 전환 후 오버플로 0px', ov['over'] == 0, ov)

        # ---- tab3 dashboard ----
        pg.evaluate("document.querySelector('.tab[data-tab=\"3\"]').click()")
        pg.wait_for_timeout(500)
        avg = pg.evaluate("document.getElementById('kpi-avg').textContent")
        check('모바일', '원가·진단 평균 원가율 표시', '%' in avg, avg)
        ov = overflow_x(pg)
        check('모바일', '원가 탭 오버플로 0px', ov['over'] == 0, ov)

        # ---- tab4 export + direct template links ----
        pg.evaluate("document.querySelector('.tab[data-tab=\"4\"]').click()")
        pg.wait_for_timeout(400)
        links = pg.evaluate("""() => ['#lnk-order-xlsx','#lnk-order-csv','#lnk-recipe-xlsx','#lnk-recipe-csv'].map(s => { const a=document.querySelector(s); return a ? a.getAttribute('href') : null; })""")
        check('양식', '내보내기 탭 정적 양식 링크 4종', links == ['/templates/order-template.xlsx', '/templates/order-template.csv', '/templates/recipe-template.xlsx', '/templates/recipe-template.csv'], links)
        ov = overflow_x(pg)
        check('모바일', '내보내기 탭 오버플로 0px', ov['over'] == 0, ov)

        if args.shots:
            pg.evaluate("document.querySelector('.tab[data-tab=\"1\"]').click()")
            pg.wait_for_timeout(300)
            pg.evaluate("document.getElementById('toast').hidden = true")
            pg.screenshot(path=os.path.join(args.shots, 'costnote-live-mobile.png'), full_page=False)
        ctx.close()

        # ---------- Mobile dark quick ----------
        ctx, pg = open_page(browser, base, 390, 844, 'dark', True)
        pg.evaluate("document.getElementById('btn-example-empty').click()")
        pg.wait_for_timeout(600)
        ov = overflow_x(pg)
        check('모바일', '다크 가로 오버플로 0px', ov['over'] == 0, ov)
        ctx.close()

        # ---------- PC 1280x800 ----------
        ctx, pg = open_page(browser, base, 1280, 800, 'light', False)
        ov = overflow_x(pg)
        check('PC', '초기 가로 오버플로 0px', ov['over'] == 0, ov)
        sb = pg.evaluate("getComputedStyle(document.querySelector('.sidebar')).display")
        check('PC', '사이드바 표시', sb != 'none', sb)
        pg.evaluate("document.querySelector('#sb-presets .preset-btn[data-preset=\"cafe\"]').click()")
        pg.wait_for_timeout(400)
        pg.evaluate("const m=document.getElementById('modal'); if(m && !m.hidden) document.getElementById('modal-ok').click();")
        pg.wait_for_timeout(600)
        pg.evaluate("document.querySelector('.snav[data-tab=\"3\"]').click()")
        pg.wait_for_timeout(500)
        avg = pg.evaluate("document.getElementById('kpi-avg').textContent")
        check('PC', '원가·진단 평균 원가율 표시', '%' in avg, avg)
        ov = overflow_x(pg)
        check('PC', '원가 탭 오버플로 0px', ov['over'] == 0, ov)
        # template modal on PC
        pg.evaluate("document.querySelector('.snav[data-tab=\"1\"]').click()")
        pg.wait_for_timeout(300)
        pg.evaluate("document.querySelector('#btn-tpl-order').click()")
        pg.wait_for_timeout(250)
        tpl = pg.evaluate("({open: !document.getElementById('tpl-modal').hidden, xlsx: document.getElementById('tpl-xlsx').getAttribute('href')})")
        check('PC', '양식 모달(PC)', tpl['open'] and tpl['xlsx'] == '/templates/order-template.xlsx', tpl)
        pg.evaluate("document.getElementById('tpl-close').click()")
        pg.wait_for_timeout(200)
        if args.shots:
            pg.evaluate("document.getElementById('toast').hidden = true")
            pg.screenshot(path=os.path.join(args.shots, 'costnote-live-pc.png'), full_page=False)
        ov = overflow_x(pg)
        check('PC', '최종 오버플로 0px', ov['over'] == 0, ov)
        ctx.close()

        # ---------- PC 1440 quick ----------
        ctx, pg = open_page(browser, base, 1440, 900, 'light', False)
        ov = overflow_x(pg)
        check('PC', '1440 가로 오버플로 0px', ov['over'] == 0, ov)
        ctx.close()

        browser.close()

    print('\n=== SUMMARY ===')
    fails = [r for r in RESULTS if not r[2]]
    print('total %d · pass %d · fail %d' % (len(RESULTS), len(RESULTS) - len(fails), len(fails)))
    print('console errors:', len(CONSOLE_ERRORS), CONSOLE_ERRORS[:5])
    print('page errors:', len(PAGE_ERRORS), PAGE_ERRORS[:5])
    print('http >=400:', len(FAILED_REQS), FAILED_REQS[:8])
    print('RESULT_JSON ' + json.dumps({'total': len(RESULTS), 'pass': len(RESULTS) - len(fails), 'fail': len(fails),
          'console_errors': len(CONSOLE_ERRORS), 'page_errors': len(PAGE_ERRORS), 'failed_reqs': FAILED_REQS[:8],
          'fails': [(r[0], r[1], r[3]) for r in fails]}))
    sys.exit(1 if fails else 0)

if __name__ == '__main__':
    main()

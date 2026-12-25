# -*- coding: utf-8 -*-
"""원가노트(CostNote) 2026-12-26 수정 검증 — Gumroad $4.99 CTA · JSON 백업/복원 · 390px/PC 회귀
   사용: python3 test_1226.py --base https://costnote-theta.vercel.app [--shots /workspace/downloads]
         python3 test_1226.py --local-port 8199
"""
import os, sys, json, time, argparse, threading, functools, http.server, socketserver

os.environ['LD_LIBRARY_PATH'] = '/workspace/work/chromedeps/sys/usr/lib/x86_64-linux-gnu:' + os.environ.get('LD_LIBRARY_PATH', '')
from playwright.sync_api import sync_playwright

ROOT = '/workspace/work/costnote-web'
CH = '/workspace/work/chrome/chrome-headless-shell-linux64/chrome-headless-shell'
GUM = 'https://kimsihwan.gumroad.com/l/costnote'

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
    return browser.new_context(**kw)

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

    os.makedirs('/workspace/work/costnote-web/_tmp', exist_ok=True)

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=CH, args=['--no-sandbox', '--disable-dev-shm-usage', '--disable-gpu'])

        # ---------- Mobile 390x844 ----------
        ctx, pg = open_page(browser, base, 390, 844, 'light', True)
        ov = overflow_x(pg)
        check('모바일', '초기 가로 오버플로 0px', ov['over'] == 0, ov)

        # top CTA
        top = pg.evaluate("""() => { const a=document.getElementById('buy-strip'); if(!a) return null; const r=a.getBoundingClientRect(); const cs=getComputedStyle(a); return {href:a.href, target:a.target, rel:a.rel, text:a.innerText.replace(/\\s+/g,' ').trim(), vis: r.width>0 && r.height>0 && cs.display!=='none', top: Math.round(r.top)}; }""")
        check('CTA', '상단 Gumroad CTA 존재·표시', bool(top and top['vis']), top)
        check('CTA', '상단 CTA href=Gumroad costnote · target=_blank · noopener', bool(top and top['href'] == GUM and top['target'] == '_blank' and 'noopener' in top['rel']), top)
        check('CTA', '상단 CTA 문구에 $4.99 포함', bool(top and '$4.99' in top['text']), top['text'] if top else '')
        check('CTA', '상단 CTA가 첫 화면 상단(<=160px)에 보임', bool(top and top['top'] <= 160), top['top'] if top else None)

        # example data
        pg.evaluate("document.getElementById('btn-example-empty').click()")
        pg.wait_for_timeout(500)
        pg.evaluate("const o=document.getElementById('modal-ok'); if(o && !document.getElementById('modal').hidden) o.click();")
        pg.wait_for_timeout(500)
        st0 = pg.evaluate("(() => { const s=window.__costnote.getState(); return {o:s.orders.length, m:s.menus.length}; })()")
        check('모바일', '예시 데이터 불러오기', st0['o'] >= 5 and st0['m'] >= 3, st0)
        ov = overflow_x(pg)
        check('모바일', '데이터 후 가로 오버플로 0px', ov['over'] == 0, ov)

        # export tab
        pg.evaluate("document.querySelector('.tab[data-tab=\"4\"]').click()")
        pg.wait_for_timeout(400)
        ov = overflow_x(pg)
        check('모바일', '내보내기 탭 가로 오버플로 0px', ov['over'] == 0, ov)
        buy = pg.evaluate("""() => { const c=document.getElementById('buy-card'), a=document.getElementById('btn-gumroad'); if(!c||!a) return null; return {href:a.href, target:a.target, rel:a.rel, text:c.innerText.replace(/\\s+/g,' ').trim(), vis: c.getBoundingClientRect().width>0}; }""")
        check('CTA', '내보내기 탭 평생 소장 카드 · Gumroad 링크 정합', bool(buy and buy['vis'] and buy['href'] == GUM and buy['target'] == '_blank' and 'noopener' in buy['rel'] and '$4.99' in buy['text'] and '오프라인 HTML' in buy['text']), buy)
        check('CTA', 'Gumroad 상품 문구와 정합(오프라인 HTML·양식 4종·PDF, 거짓 PRO 잠금 없음)', bool(buy and all(k in buy['text'] for k in ['오프라인 HTML', '양식 4종', 'PDF']) and 'PRO' not in buy['text']), buy['text'] if buy else '')

        bk = pg.evaluate("""() => { const c=document.getElementById('backup-card'); if(!c) return null; const t=c.innerText.replace(/\\s+/g,' ').trim(); const b=document.getElementById('btn-backup'); const f=document.getElementById('file-backup'); return {text:t, btn: !!b, file: !!f, accept: f && f.accept, hint: t.includes('지우기 전에 백업하세요')}; }""")
        check('백업', '백업 카드 · 버튼·파일입력 존재 · 캐시 안내 문구', bool(bk and bk['btn'] and bk['file'] and bk['hint'] and '.json' in bk['accept']), bk)

        # backup download
        with pg.expect_download(timeout=15000) as dl_info:
            pg.click('#btn-backup')
        dl = dl_info.value
        bpath = '/workspace/work/costnote-web/_tmp/backup_test.json'
        dl.save_as(bpath)
        bdata = json.load(open(bpath, encoding='utf-8'))
        check('백업', '백업 저장(.json) 다운로드 파일명', dl.suggested_filename.startswith('원가노트_백업_') and dl.suggested_filename.endswith('.json'), dl.suggested_filename)
        check('백업', '백업 JSON 구조(app=costnote · schema=1 · orders/menus 포함)', bdata.get('app') == 'costnote' and bdata.get('schema') == 1 and len(bdata.get('data', {}).get('orders', [])) == st0['o'] and len(bdata.get('data', {}).get('menus', [])) == st0['m'], list(bdata.keys()))
        check('백업', '백업 JSON에 민감정보 없음(이메일/전화/토큰 키 없음)', not any(k in json.dumps(bdata) for k in ['@gmail.com', 'password', 'token']), '')

        # reset all -> confirm -> empty
        pg.evaluate("document.getElementById('btn-reset').click()")
        pg.wait_for_timeout(300)
        desc = pg.evaluate("document.getElementById('modal-desc').textContent")
        check('백업', '초기화 확인창에 백업 안내 포함', '백업(.json)' in desc, desc)
        pg.evaluate("document.getElementById('modal-ok').click()")
        pg.wait_for_timeout(400)
        st_reset = pg.evaluate("(() => { const s=window.__costnote.getState(); return {o:s.orders.length, m:s.menus.length}; })()")
        check('백업', '전체 초기화 후 빈 상태', st_reset['o'] == 0 and st_reset['m'] == 0, st_reset)

        # restore from downloaded backup via file input
        pg.set_input_files('#file-backup', bpath)
        pg.wait_for_timeout(500)
        conf = pg.evaluate("({open: !document.getElementById('modal').hidden, desc: document.getElementById('modal-desc').textContent})")
        check('백업', '백업 복원 시 덮어쓰기 확인 모달', conf['open'] and '백업' in conf['desc'], conf)
        pg.evaluate("document.getElementById('modal-ok').click()")
        pg.wait_for_timeout(600)
        st_restored = pg.evaluate("(() => { const s=window.__costnote.getState(); return {o:s.orders.length, m:s.menus.length, ls: !!localStorage.getItem('costnote-v1')}; })()")
        check('백업', '백업 복원 후 발주·메뉴·localStorage 복구', st_restored['o'] == st0['o'] and st_restored['m'] == st0['m'] and st_restored['ls'], st_restored)
        msg = pg.evaluate("document.getElementById('backup-msg').textContent")
        check('백업', '복원 성공 메시지 표시', '복원' in msg, msg)

        # persistence after reload
        pg.reload(wait_until='networkidle')
        pg.wait_for_timeout(500)
        st_reload = pg.evaluate("(() => { const s=window.__costnote.getState(); return {o:s.orders.length, m:s.menus.length}; })()")
        check('백업', '새로고침 후 복원 데이터 유지(localStorage)', st_reload['o'] == st0['o'] and st_reload['m'] == st0['m'], st_reload)

        # invalid json -> error hint, data untouched
        badp = '/workspace/work/costnote-web/_tmp/not_a_backup.json'
        open(badp, 'w', encoding='utf-8').write('{"foo": 1}')
        pg.evaluate("document.querySelector('.tab[data-tab=\"4\"]').click()")
        pg.wait_for_timeout(300)
        pg.set_input_files('#file-backup', badp)
        pg.wait_for_timeout(400)
        badmsg = pg.evaluate("({txt: document.getElementById('backup-msg').textContent, cls: document.getElementById('backup-msg').className, st: window.__costnote.getState().orders.length})")
        check('백업', '잘못된 JSON은 에러 안내 · 데이터 유지', ('백업' in badmsg['txt']) and badmsg['st'] == st0['o'], badmsg)

        # screenshot mobile top
        if args.shots:
            pg.evaluate("document.querySelector('.tab[data-tab=\"1\"]').click()")
            pg.wait_for_timeout(300)
            pg.evaluate("window.scrollTo(0,0); document.getElementById('toast').hidden = true;")
            pg.wait_for_timeout(200)
            pg.screenshot(path=os.path.join(args.shots, 'costnote-1226-fixed.png'), full_page=False)
            pg.evaluate("document.querySelector('.tab[data-tab=\"4\"]').click()")
            pg.wait_for_timeout(300)
            pg.evaluate("document.getElementById('toast').hidden = true;")
            pg.screenshot(path=os.path.join(args.shots, 'costnote-1226-tab4-mobile.png'), full_page=False)
            pg.evaluate("window.scrollTo(0, 400)")
            pg.wait_for_timeout(200)
            pg.screenshot(path=os.path.join(args.shots, 'costnote-1226-backup-mobile.png'), full_page=False)

        ctx.close()

        # ---------- Mobile dark ----------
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
        sb = pg.evaluate("""() => { const a=document.querySelector('.sb-buy'); if(!a) return null; const r=a.getBoundingClientRect(); return {href:a.href, target:a.target, vis: r.width>0 && getComputedStyle(document.querySelector('.sidebar')).display!=='none'}; }""")
        check('PC', '사이드바 소장 CTA 표시 · Gumroad 링크', bool(sb and sb['vis'] and sb['href'] == GUM and sb['target'] == '_blank'), sb)
        pg.evaluate("document.querySelector('.snav[data-tab=\"4\"]').click()")
        pg.wait_for_timeout(400)
        ov = overflow_x(pg)
        check('PC', '내보내기 탭 가로 오버플로 0px', ov['over'] == 0, ov)
        if args.shots:
            pg.evaluate("document.getElementById('toast').hidden = true;")
            pg.screenshot(path=os.path.join(args.shots, 'costnote-1226-pc.png'), full_page=False)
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
          'fails': [(r[0], r[1], r[3]) for r in fails]}, ensure_ascii=False))
    sys.exit(0 if not fails and not PAGE_ERRORS else 1)

if __name__ == '__main__':
    main()

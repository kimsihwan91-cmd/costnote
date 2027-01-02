# -*- coding: utf-8 -*-
"""원가노트(CostNote) v7 검증 — T05 Muse 크로스 검수 지적 4건
  ① 가격 추천 현실성: 현재가의 1.5배 초과 권장가(딸기라떼 10,400·배달 42,100) 미노출 → 현실 상한 경고 + 목표 원가 절감액
  ② localStorage 저장·백업 경고+원탭 JSON 백업 칩을 상단 배너로 배치
  ③ 첫 화면은 1단계(발주)부터(저장된 탭 값 무시) · 모바일 입력칸 높이 ≥40px · 글자 16px
  ④ 유료 전환 이유 1줄(상단 스트립 + 내보내기 카드) · sw costnote-v7
  사용: python3 test_v7_upgrade.py --local-port 8263 [--shots /workspace/downloads]
"""
import os, sys, json, argparse, threading, functools, http.server, socketserver, time

os.environ['LD_LIBRARY_PATH'] = '/workspace/work/chromedeps/sys/usr/lib/x86_64-linux-gnu:' + os.environ.get('LD_LIBRARY_PATH', '')
from playwright.sync_api import sync_playwright

ROOT = '/workspace/work/costnote-web'
CH = '/workspace/work/chrome/chrome-headless-shell-linux64/chrome-headless-shell'

RESULTS = []
def check(group, name, ok, detail=''):
    RESULTS.append((group, name, bool(ok), str(detail)))
    print(('  PASS [%s] %s' if ok else '  FAIL [%s] %s  -> %s') % ((group, name) if ok else (group, name, detail)))

CONSOLE_ERRORS, PAGE_ERRORS, FAILED_REQS, ALL_REQS = [], [], [], []

def serve_local(port):
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    handler = functools.partial(Quiet, directory=ROOT)
    socketserver.TCPServer.allow_reuse_address = True
    socketserver.TCPServer(('127.0.0.1', port), handler).serve_forever()

def open_page(browser, base, w=390, h=844, scheme='light', mobile=True):
    kw = dict(viewport={'width': w, 'height': h}, locale='ko-KR', color_scheme=scheme, device_scale_factor=2 if mobile else 1)
    if mobile: kw.update(is_mobile=True, has_touch=True)
    ctx = browser.new_context(**kw)
    pg = ctx.new_page()
    pg.on('console', lambda m: CONSOLE_ERRORS.append(m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: PAGE_ERRORS.append(str(e)))
    pg.on('response', lambda r: FAILED_REQS.append('%d %s' % (r.status, r.url)) if r.status >= 400 else None)
    pg.on('request', lambda r: ALL_REQS.append(r.url))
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

def goto_tab(pg, n):
    pg.evaluate("(n) => document.querySelector('.tab[data-tab=\"' + n + '\"]').click()", n)
    pg.wait_for_timeout(450)

def load_cafe_example(pg):
    pg.evaluate("document.querySelector('.tab[data-tab=\"1\"]').click()")
    pg.wait_for_timeout(250)
    pg.evaluate("document.getElementById('btn-example-empty').click()")
    pg.wait_for_timeout(450)
    pg.evaluate("const o=document.getElementById('modal-ok'); if(o && !document.getElementById('modal').hidden) o.click();")
    pg.wait_for_timeout(500)

INPUT_JS = """(sel) => {
  const out = [];
  document.querySelectorAll(sel).forEach(el => {
    const r = el.getBoundingClientRect(); const cs = getComputedStyle(el);
    if(r.width <= 0 || r.height <= 0 || cs.visibility === 'hidden' || cs.display === 'none') return;
    out.push({tag: el.tagName, id: el.id || '', cls: String(el.className || '').slice(0, 28),
      h: Math.round(r.height * 10) / 10, fs: parseFloat(cs.fontSize)});
  });
  return out;
}"""
INPUT_SEL = ', '.join('#panel-%d %s' % (n, x) for n in (1, 3, 4) for x in ['input:not([type=file]):not([type=checkbox]):not([type=range])', 'select', 'textarea'])

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--local-port', type=int, default=0)
    ap.add_argument('--base', default='')
    ap.add_argument('--shots', default='')
    args = ap.parse_args()
    if args.base:
        base = args.base.rstrip('/')
    else:
        port = args.local_port or 8263
        threading.Thread(target=serve_local, args=(port,), daemon=True).start()
        time.sleep(0.4)
        base = 'http://127.0.0.1:%d' % port

    # ---------------- static ----------------
    html = open(ROOT + '/index.html', encoding='utf-8').read()
    sw = open(ROOT + '/sw.js', encoding='utf-8').read()
    check('정적', "sw.js VERSION 'costnote-v7' · 이전 v6 문자열 없음", "var VERSION = 'costnote-v7';" in sw and 'costnote-v6' not in sw)
    check('정적', 'v7 DOM: #save-banner(#btn-backup-top)가 상단(buy-strip 뒤·preset-bar 앞) · #panel-1이 첫 화면 기본',
          all(x in html for x in ['id="save-banner"', 'id="btn-backup-top"', '이 기기 브라우저에만 저장 · 캐시 삭제 시 유실', 'JSON 백업'])
          and html.index('id="buy-strip"') < html.index('id="save-banner"') < html.index('id="preset-bar"'))
    check('정적', 'v7 현실성 가드: PRICE_CAP_MULT 1.5 · isUnrealRec · costCutFor · delivCutFor · 경고 문구 "가격만 올리면 비현실적 — 레시피·배달 구성/옵션 조정 권장"',
          all(x in html for x in ['var PRICE_CAP_MULT = 1.5;', 'function isUnrealRec', 'function costCutFor', 'function delivCutFor', '가격만 올리면 비현실적 — 레시피·배달 구성/옵션 조정 권장']))
    check('정적', 'v7 CSS: .save-banner · .rev-item.unreal · .dd-rec.warn · .am-unreal · 입력칸 16px/44px 오버라이드',
          all(x in html for x in ['.save-banner{', '.rev-item.unreal{', '.dd-rec.warn{', '.am-unreal{', '.ing-adder .add-sel{height:44px;font-size:16px}', '.ing-adder .add-qty{height:44px;font-size:16px}', '.ds-row .ds-inp{height:44px;font-size:16px}']))
    check('정적', 'v7 유료 이유 1줄: 상단 "웹은 무료 · $4.99 평생 패키지" + "엑셀·CSV·오프라인 HTML + 업데이트 포함" · 내보내기 카드에도 같은 1줄',
          '웹은 무료 · $4.99 평생 패키지' in html and '엑셀·CSV·오프라인 HTML + 업데이트 포함' in html and '$4.99는 엑셀/CSV·오프라인 HTML 평생 패키지 + 업데이트 포함' in html)

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=CH, args=['--no-sandbox', '--disable-dev-shm-usage', '--disable-gpu'])

        # ============ 1) 390 — 첫 화면 = 1단계 + 상단 저장·백업 배너 ============
        ctx, pg = open_page(browser, base, 390, 844, 'light', True)
        pg.evaluate("localStorage.clear()")
        pg.reload(wait_until='networkidle'); pg.wait_for_timeout(500)
        first = pg.evaluate("""() => {
          const sb = document.getElementById('save-banner'); const r = sb.getBoundingClientRect();
          const p1 = document.getElementById('panel-1').getBoundingClientRect();
          const p2 = document.getElementById('panel-2');
          const chip = document.getElementById('btn-backup-top'); const cr = chip.getBoundingClientRect();
          const active = [...document.querySelectorAll('.tab.on')].map(b => b.dataset.tab);
          return {tab: window.__costnote.getState().tab, panel1: !document.getElementById('panel-1').hidden, panel2Hidden: p2.hidden,
            active, sbText: sb.innerText.replace(/\\s+/g,' ').trim(), sbTop: Math.round(r.top), sbBottom: Math.round(r.bottom), sbH: Math.round(r.height),
            p1Top: Math.round(p1.top), chip: chip.innerText.trim(), chipH: Math.round(cr.height), vh: innerHeight};
        }""")
        check('첫화면', '새로 열면 1단계(발주)부터 — panel-1 표시 · panel-2 숨김 · 하단 탭 1 활성',
              first['tab'] == 1 and first['panel1'] and first['panel2Hidden'] and first['active'] == ['1'], first)
        check('저장배너', '상단 1줄 배너: "이 기기 브라우저에만 저장 · 캐시 삭제 시 유실" + 원탭 "JSON 백업" 칩 · 패널 시작 전(첫 화면 안)',
              '이 기기 브라우저에만 저장' in first['sbText'] and '캐시 삭제 시 유실' in first['sbText'] and first['chip'] == 'JSON 백업'
              and first['sbBottom'] <= first['p1Top'] and first['sbBottom'] <= first['vh'] and first['sbH'] <= 48 and first['chipH'] >= 30, first)
        ov0 = overflow_x(pg)
        check('모바일', '390 첫 화면 가로 오버플로 0px', ov0['over'] == 0, ov0)
        if args.shots:
            pg.screenshot(path=os.path.join(args.shots, '_cn_v7_first.png'))

        # 저장된 탭이 2여도 첫 화면은 1단계
        pg.evaluate("() => { const s = window.__costnote.getState(); s.tab = 2; localStorage.setItem('costnote-v1', JSON.stringify(s)); }")
        pg.reload(wait_until='networkidle'); pg.wait_for_timeout(500)
        again = pg.evaluate("({tab: window.__costnote.getState().tab, p1: !document.getElementById('panel-1').hidden, p2: document.getElementById('panel-2').hidden})")
        check('첫화면', '저장된 탭 값이 2단계여도 새로 열면 1단계(발주)부터', again['tab'] == 1 and again['p1'] and again['p2'], again)

        # 상단 JSON 백업 칩 → 다운로드
        with pg.expect_download(timeout=8000) as dl:
            pg.click('#btn-backup-top')
        d = dl.value
        fname = d.suggested_filename
        fpath = d.path()
        payload = json.load(open(fpath, encoding='utf-8')) if fpath else {}
        check('저장배너', '상단 "JSON 백업" 원탭 → 원가노트_백업_YYYYMMDD.json 다운로드 · {app:costnote, schema:1, data} 구조',
              fname.startswith('원가노트_백업_') and fname.endswith('.json') and payload.get('app') == 'costnote' and payload.get('schema') == 1 and 'data' in payload, fname)

        # ============ 2) 예시 데이터 → 가격 추천 현실성 ============
        load_cafe_example(pg)
        goto_tab(pg, 3)
        pg.wait_for_timeout(400)
        t3 = pg.evaluate("document.getElementById('panel-3').innerText")
        check('현실성', '예시 데이터 — 비현실 권장가 10,400 / 42,100 미노출', ('10,400' not in t3) and ('42,100' not in t3), {'10,400': '10,400' in t3, '42,100': '42,100' in t3})
        adv = pg.evaluate("""() => { const c=[...document.querySelectorAll('#result-list .card.res')].find(x => x.querySelector('.res-name').textContent === '딸기라떼'); return {open: c.classList.contains('open'), adv: (c.querySelector('.advice') || {}).innerText || '', cls: (c.querySelector('.advice') || {}).className || ''}; }""")
        check('현실성', '딸기라떼 결과 카드: "⚠ 가격만 올리면 비현실적 — 레시피·배달 구성/옵션 조정 권장" + 현재가의 1.9배 + 재료비 −₩1,202 (₩2,577 → ₩1,375)',
              ('가격만 올리면 비현실적' in adv['adv']) and ('1.9배' in adv['adv']) and ('−₩1,202' in adv['adv']) and ('₩2,577' in adv['adv']) and ('₩1,375' in adv['adv']) and 'coral' in adv['cls'], adv)
        rl = pg.evaluate("""() => [...document.querySelectorAll('#rev-list .rev-item')].map(r => ({name: r.querySelector('.ri-name').innerText, unreal: r.classList.contains('unreal'), hasPrice: !!r.querySelector('.ri-price'), btn: !!r.querySelector('.ri-apply'), warn: (r.querySelector('.ri-warn') || {}).innerText || '', fix: (r.querySelector('.ri-fix') || {}).innerText || '', badge: r.querySelector('.ri-badge') ? r.querySelector('.ri-badge').innerText : '', price: r.querySelector('.ri-price') ? r.querySelector('.ri-price').innerText : ''}))""")
        byname = {r['name']: r for r in rl}
        check('현실성', '역산 카드 목록: 딸기라떼는 .rev-item.unreal — 권장가·적용 버튼 없음 · 경고+절감액 / 나머지 4개는 기존 권장가·여유 표시 유지',
              byname['딸기라떼']['unreal'] and not byname['딸기라떼']['hasPrice'] and not byname['딸기라떼']['btn'] and '비현실적' in byname['딸기라떼']['warn'] and '−₩1,202' in byname['딸기라떼']['fix']
              and byname['카페라떼']['price'] == '₩4,500' and not byname['카페라떼']['unreal'] and '여유' in byname['카페라떼']['badge'] and '여유' in byname['아메리카노']['badge'], byname)

        # 배달 박스 — 딸기라떼 배민: 경고 + 배달 전용 가격 조정 안내, 권장 배달가 미노출
        pg.evaluate("""() => { const c=[...document.querySelectorAll('#result-list .card.res')].find(x => x.querySelector('.res-name').textContent === '딸기라떼'); if(!c.classList.contains('open')) c.querySelector('[data-act=\"toggle-res\"]').click(); }""")
        pg.wait_for_timeout(350)
        pg.evaluate("""() => { const c=[...document.querySelectorAll('#result-list .card.res')].find(x => x.querySelector('.res-name').textContent === '딸기라떼'); c.querySelector('.dt-btn[data-ch=\"baemin\"]').click(); }""")
        pg.wait_for_timeout(350)
        db = pg.evaluate("""() => { const c=[...document.querySelectorAll('#result-list .card.res')].find(x => x.querySelector('.res-name').textContent === '딸기라떼'); const b=c.querySelector('.deliv-box');
          return {text: b.innerText.replace(/\\s+/g,' '), warn: !!b.querySelector('.dd-rec.warn'), rows: [...b.querySelectorAll('.dc-row:not(.dc-head)')].map(r => r.innerText.replace(/\\s+/g,' ').trim())}; }""")
        check('현실성', '배달 박스(배민): 경고 "⚠ 가격만 올리면 비현실적" + 절감액/구성 조정 안내 · ₩42,100 미노출 · 비교표 권장가 칸 "⚠ 비현실"',
              db['warn'] and '가격만 올리면 비현실적' in db['text'] and '₩42,100' not in db['text'] and ('재료비 −₩' in db['text'] or '배달 전용 가격' in db['text']) and any('배민' in r and '⚠ 비현실' in r for r in db['rows']), db)
        ov3 = overflow_x(pg)
        check('모바일', '390 원가·진단(경고 카드 포함) 가로 오버플로 0px', ov3['over'] == 0, ov3)

        # 단가 인상 감지 샘플 — 딸기라떼는 경고·적용 버튼 없음, 카페라떼는 현실 권장가+적용 버튼
        pg.evaluate("document.getElementById('btn-alert-sample').click()"); pg.wait_for_timeout(600)
        al = pg.evaluate("""() => { const box=document.getElementById('alert-result'); const txt=box.innerText;
          const m = {}; box.querySelectorAll('.alert-menu').forEach(el => { m[el.querySelector('.am-name').innerText] = {unreal: el.classList.contains('is-unreal'), btn: !!el.querySelector('[data-act=\"alert-apply-price\"]'), txt: el.innerText.replace(/\\s+/g,' ')}; });
          return {txt, m}; }""")
        check('현실성', '단가 인상 감지(샘플): 딸기라떼는 비현실 경고·권장가 적용 버튼 없음 · 카페라떼는 "권장 판매가 ₩5,100"+"권장가 적용" 유지',
              al['m']['딸기라떼']['unreal'] and not al['m']['딸기라떼']['btn'] and '가격만 올리면 비현실적' in al['m']['딸기라떼']['txt']
              and al['m']['카페라떼']['btn'] and '₩5,100' in al['m']['카페라떼']['txt'], al['m'])

        # 직접 원가 입력(현재가 문맥 없음)은 기존 계산 그대로
        pg.fill('#rev-cost', '1120'); pg.wait_for_timeout(300)
        ro = pg.evaluate("document.getElementById('rev-out').innerText")
        check('현실성', '직접 원가 입력 1,120원 → 권장 판매가 ₩4,500 그대로(현재가 없는 단순 역산 보존)', '₩4,500' in ro and '4,480' in ro, ro)
        pg.fill('#rev-cost', ''); pg.wait_for_timeout(200)

        # ============ 3) 입력칸 크기 (390) ============
        sizes = []
        for tab_n in (1, 3, 4):
            goto_tab(pg, tab_n)
            pg.wait_for_timeout(300)
            sizes += pg.evaluate(INPUT_JS, INPUT_SEL)
        small_h = [x for x in sizes if x['h'] < 40]
        small_fs = [x for x in sizes if x['fs'] < 16]
        check('입력UX', '390 입력칸 전수: 높이 ≥40px (실측 최소 %.0fpx · %d개)' % (min([x['h'] for x in sizes] or [0]), len(sizes)), len(sizes) >= 15 and len(small_h) == 0, small_h[:5])
        check('입력UX', '390 입력칸 글자 크기 ≥16px (iOS 자동 확대 방지 · 실측 최소 %.0fpx)' % min([x['fs'] for x in sizes] or [0]), len(small_fs) == 0, small_fs[:5])

        # ============ 4) 유료 전환 이유 1줄 (상단·내보내기) ============
        pg.evaluate("window.scrollTo(0,0)"); pg.wait_for_timeout(200)
        strip = pg.evaluate("() => { const a=document.getElementById('buy-strip'); const r=a.getBoundingClientRect(); return {txt: a.innerText.replace(/\\s+/g,' ').trim(), href: a.getAttribute('href'), top: Math.round(r.top), bottom: Math.round(r.bottom), h: Math.round(r.height)}; }")
        check('유료이유', '상단 Gumroad 스트립: "웹은 무료 · $4.99 평생 패키지 / 엑셀·CSV·오프라인 HTML + 업데이트 포함" · Gumroad 링크 · 첫 화면 안',
              '웹은 무료' in strip['txt'] and '$4.99' in strip['txt'] and '업데이트 포함' in strip['txt'] and 'gumroad.com/l/costnote' in strip['href'] and strip['bottom'] <= 844, strip)
        goto_tab(pg, 4)
        bc = pg.evaluate("() => { const el=document.getElementById('buy-card'); el.scrollIntoView(); const hint=el.querySelector('.hint').innerText; const btn=document.getElementById('btn-gumroad'); return {hint, btn: btn.innerText.trim(), href: btn.getAttribute('href')}; }")
        check('유료이유', '내보내기 $4.99 카드: "웹은 무료 · $4.99는 엑셀/CSV·오프라인 HTML 평생 패키지 + 업데이트 포함" + Gumroad 버튼 유지',
              '웹은 무료' in bc['hint'] and '$4.99는 엑셀/CSV·오프라인 HTML 평생 패키지 + 업데이트 포함' in bc['hint'] and 'Gumroad' in bc['btn'] and 'gumroad.com/l/costnote' in bc['href'], bc)
        if args.shots:
            pg.screenshot(path=os.path.join(args.shots, '_cn_v7_tab4.png'))
        ctx.close()

        # ============ 5) 다크 390 ============
        ctx, pg = open_page(browser, base, 390, 844, 'dark', True)
        load_cafe_example(pg)
        goto_tab(pg, 3)
        pg.wait_for_timeout(400)
        dk = pg.evaluate("""() => { const sb=document.getElementById('save-banner'); const rl=document.querySelector('#rev-list .rev-item.unreal');
          return {sb: getComputedStyle(sb).backgroundColor, unreal: rl ? getComputedStyle(rl).backgroundColor : null, ov: document.documentElement.scrollWidth - document.documentElement.clientWidth}; }""")
        check('다크', '390 다크 — 상단 배너·비현실 경고 카드 표시 · 가로 오버플로 0px', dk['ov'] == 0 and dk['unreal'] is not None, dk)
        ctx.close()

        # ============ 6) PC 1280 ============
        ctx, pg = open_page(browser, base, 1280, 900, 'light', False)
        load_cafe_example(pg)
        pc = pg.evaluate("""() => { const d=document.documentElement; const sb=document.getElementById('save-banner').getBoundingClientRect(); const bs=document.getElementById('buy-strip').getBoundingClientRect();
          return {ov: d.scrollWidth - d.clientWidth, sbW: Math.round(sb.width), bsW: Math.round(bs.width), sbLeft: Math.round(sb.left), bsLeft: Math.round(bs.left)}; }""")
        check('PC', '1280 — 상단 배너가 스트립과 같은 폭·정렬 · 가로 넘침 0', pc['ov'] == 0 and abs(pc['sbW'] - pc['bsW']) <= 2 and abs(pc['sbLeft'] - pc['bsLeft']) <= 2, pc)
        ctx.close()

        browser.close()

    ext = [u for u in ALL_REQS if not (u.startswith(base) or u.startswith('data:') or u.startswith('blob:') or u.startswith('https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/'))]
    check('프라이버시', '검증 중 외부 서버 요청 0건', len(ext) == 0, ext[:5])

    print('\n=== SUMMARY ===')
    fails = [r for r in RESULTS if not r[2]]
    print('total %d · pass %d · fail %d' % (len(RESULTS), len(RESULTS) - len(fails), len(fails)))
    print('console errors:', len(CONSOLE_ERRORS), CONSOLE_ERRORS[:5])
    print('page errors:', len(PAGE_ERRORS), PAGE_ERRORS[:5])
    print('http >=400:', len(FAILED_REQS), FAILED_REQS[:8])
    print('RESULT_JSON ' + json.dumps({'total': len(RESULTS), 'pass': len(RESULTS) - len(fails), 'fail': len(fails),
        'console_errors': len(CONSOLE_ERRORS), 'page_errors': len(PAGE_ERRORS), 'failed_reqs': FAILED_REQS[:8], 'fails': [r[1] for r in fails]}, ensure_ascii=False))
    sys.exit(0 if not fails and not PAGE_ERRORS and not CONSOLE_ERRORS else 1)

if __name__ == '__main__':
    main()

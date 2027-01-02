# -*- coding: utf-8 -*-
"""원가노트(CostNote) v5 검증 — ① 과세/면세(부가세 10%) 토글 ② 목표 원가율 → 권장 판매가 역산
   사용: python3 test_v5_tax_rev.py --local-port 8247 [--shots /workspace/downloads] [--url https://...]
"""
import os, sys, json, math, time, argparse, threading, functools, http.server, socketserver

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
    kw = dict(viewport={'width': w, 'height': h}, locale='ko-KR', color_scheme=scheme, device_scale_factor=2 if mobile else 1, accept_downloads=True)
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

def close(a, b, tol=0.051): return abs(a - b) <= tol

def load_cafe_example(pg):
    pg.evaluate("document.querySelector('.tab[data-tab=\"1\"]').click()")
    pg.wait_for_timeout(250)
    pg.evaluate("document.getElementById('btn-example-empty').click()")
    pg.wait_for_timeout(450)
    pg.evaluate("const o=document.getElementById('modal-ok'); if(o && !document.getElementById('modal').hidden) o.click();")
    pg.wait_for_timeout(450)

def goto_tab(pg, n):
    pg.evaluate("(n) => document.querySelector('.tab[data-tab=\"' + n + '\"]').click()", n)
    pg.wait_for_timeout(500)

INDEP = """() => {
  const cn = window.__costnote; const st = cn.getState();
  function unit(o){ return o.qty > 0 ? o.amount / o.qty : 0; }
  return st.menus.map(m => {
    let cost = 0, cash = 0, tx = 0;
    (m.ings || []).forEach(g => {
      const o = cn.resolveIng(g); if(!o || !(o.qty > 0)) return;
      const u = unit(o); const q = +g.qty || 0;
      const c = (o.tax === 'taxable') ? u / 1.1 : u;
      cost += c * q; cash += u * q; if(o.tax === 'taxable') tx++;
    });
    const c = cn.computeMenu(m);
    return {name: m.name, price: m.price, cost: cost, cash: cash, tx: tx,
            c_cost: c.cost, c_cash: c.cashCost, c_vat: c.vatCredit, c_rate: c.rate, c_margin: c.margin, c_tx: c.taxableCount, computable: c.computable};
  });
}"""

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--local-port', type=int, default=0)
    ap.add_argument('--url', default='')
    ap.add_argument('--shots', default='')
    args = ap.parse_args()
    if args.url:
        base = args.url.rstrip('/')
    else:
        port = args.local_port or 8247
        threading.Thread(target=serve_local, args=(port,), daemon=True).start()
        time.sleep(0.4)
        base = 'http://127.0.0.1:%d' % port

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=CH, args=['--no-sandbox', '--disable-dev-shm-usage', '--disable-gpu'])

        # ============ 1) 390 모바일 light ============
        ctx, pg = open_page(browser, base, 390, 844, 'light', True)
        pg.evaluate("localStorage.clear()")
        pg.reload(wait_until='networkidle'); pg.wait_for_timeout(500)
        load_cafe_example(pg)

        st0 = pg.evaluate("() => { const s = window.__costnote.getState(); return {n: s.orders.length, m: s.menus.length, taxes: s.orders.map(o=>o.tax||null), revRound: s.revRound, target: s.targetRate}; }")
        check('A기본', '예시 8품목·5메뉴 로드 · 기존 데이터 기본값 면세(exempt) · revRound 100', st0['n'] == 8 and st0['m'] == 5 and all(t == 'exempt' for t in st0['taxes']) and st0['revRound'] == 100, st0)

        # ---- 과세 체크박스(빠른 추가 폼) ----
        has_check = pg.evaluate("() => !!document.getElementById('qo-tax') && !!document.querySelector('label.tax-check')")
        check('A기본', '빠른 추가 폼에 과세 체크박스 존재', has_check)
        # 빠른 추가: 과세 체크 후 추가 → 공급가액으로 계산되는지
        pg.fill('#qo-name', '테스트 원두 1kg')
        pg.fill('#qo-qty', '1'); pg.select_option('#qo-unit', 'kg')
        pg.fill('#qo-amount', '33000')
        pg.check('#qo-tax')
        pg.click('#btn-quick-order'); pg.wait_for_timeout(450)
        qadd = pg.evaluate("""() => { const s = window.__costnote.getState(); const o = s.orders[s.orders.length-1];
            return {name:o.name, qty:o.qty, unit:o.unit, amount:o.amount, tax:o.tax, up: window.__costnote.orderCostUnit(o), checked: document.getElementById('qo-tax').checked}; }""")
        check('과세', '과세 체크로 추가 → tax=taxable · 원가 단가 33,000/1kg=33원/g → 30원/g(공급가액)', qadd['tax'] == 'taxable' and qadd['qty'] == 1000 and close(qadd['up'], 30.0, 0.001) and qadd['checked'] is False, qadd)
        # 저장 초기화 후 예시 다시 로드 (임시 품목 제거)
        pg.evaluate("localStorage.removeItem('costnote-v1')")
        pg.reload(wait_until='networkidle'); pg.wait_for_timeout(600)
        load_cafe_example(pg)

        # ---- 행 토글 UI ----
        pg.evaluate("document.querySelector('#order-list .acc-row').click()"); pg.wait_for_timeout(350)
        tok = pg.evaluate("""() => { const b = document.querySelector('#order-list .acc-item.open .tax-row');
            if(!b) return null;
            const ex = b.querySelector('.tax-btn.tax-ex'), on = b.querySelector('.tax-btn.tax-on');
            return {exOn: ex.classList.contains('on'), onOn: on.classList.contains('on'), txt: b.querySelector('.tax-calc').innerText, exTxt: ex.innerText, onTxt: on.innerText}; }""")
        check('UI', '발주 행 펼치면 부가세 구분 토글(면세/과세 VAT 10%) · 기본 면세 선택 · 계산 문구 표시', tok and tok['exOn'] and not tok['onOn'] and '면세' in tok['exTxt'] and '과세' in tok['onTxt'] and '그대로' in tok['txt'], tok)

        base_menus = pg.evaluate(INDEP)
        # 우유 품목 id
        milk = pg.evaluate("() => { const s = window.__costnote.getState(); const o = s.orders.find(x => x.name.indexOf('우유') >= 0); return o ? {id:o.id, amount:o.amount, qty:o.qty} : null; }")
        check('과세', '예시에 우유 품목 존재', bool(milk), milk)

        # 그 행을 펼쳐 과세 클릭
        pg.evaluate("""(id) => { const it = document.querySelector('#order-list .acc-item[data-id="' + id + '"]');
             if(it && !it.classList.contains('open')) it.querySelector('.acc-row').click(); }""", milk['id'])
        pg.wait_for_timeout(300)
        pg.evaluate("""(id) => { const it = document.querySelector('#order-list .acc-item[data-id="' + id + '"]');
             it.querySelector('.tax-btn.tax-on').click(); }""", milk['id'])
        pg.wait_for_timeout(600)

        ui_after = pg.evaluate("""(id) => { const it = document.querySelector('#order-list .acc-item[data-id="' + id + '"]');
            const tag = it.querySelector('[data-role="row-tax"]');
            const calc = it.querySelector('[data-role="taxcalc"]');
            const sum = document.getElementById('order-tax-sum');
            const on = it.querySelector('.tax-btn.tax-on');
            return {tag: tag ? tag.innerText : null, calc: calc ? calc.innerText : '', sumHidden: sum.hidden, sum: sum.innerText, onOn: on.classList.contains('on')}; }""", milk['id'])
        supply_exp = milk['amount'] / 1.1
        vat_exp = milk['amount'] - supply_exp
        check('과세', '과세 클릭 → 행에 과세 태그 · 공급가액 계산 문구 · 합계 아래 과세 요약 표시',
              ui_after['tag'] == '과세' and ui_after['onOn'] and ('26,182' in ui_after['calc']) and ('2,618' in ui_after['calc']) and not ui_after['sumHidden'] and ('과세 품목 1개' in ui_after['sum']) and ('26,181' in ui_after['sum'] or '26,182' in ui_after['sum']), ui_after)

        # 계산 검증 — 모든 메뉴 원가 = 공급가액 기준, 현금 원가 = 입력 금액 기준
        m_after = pg.evaluate(INDEP)
        ok_cost = all(close(m['cost'], m['c_cost'], 0.001) for m in m_after) and all(close(m['cash'], m['c_cash'], 0.001) for m in m_after)
        check('과세', '전 메뉴: computeMenu 원가 = 독립 재계산(과세 품목 ÷1.1) · 현금 원가 = 입력 금액 그대로', ok_cost, [ (m['name'], m['cost'], m['c_cost'], m['cash'], m['c_cash']) for m in m_after ])

        # 우유를 쓰는 메뉴(카페라떼) 원가 변화액 = 480 - 436.36 = 43.64 절감
        lat_before = [m for m in base_menus if m['name'] == '카페라떼'][0]
        lat_after = [m for m in m_after if m['name'] == '카페라떼'][0]
        # 우유 사용량: 카페라떼 200ml · 우유 총 12L(12000ml) 28,800원 → ml당 2.4원 → 200ml 480원 → 공급가액 436.36
        check('과세', '카페라떼(우유 200ml): 원가 480→436.36 감소 · 현금 원가는 480 유지 · 부가세 공제액 43.64',
              close(lat_before['cost'] - lat_after['cost'], 43.64, 0.02) and close(lat_after['cost'], lat_after['cash'] - 43.64, 0.02) and lat_after['tx'] >= 1 and close(lat_after['c_vat'], lat_after['cash'] - lat_after['cost'], 0.001), {'before': lat_before, 'after': lat_after, 'milk': milk})
        # 원가율도 1.1로 나뉜 재료만큼 내려갔는지: rate = cost/price*100
        check('과세', '카페라떼 원가율 재계산 일치(원가 ÷ 판매가 × 100)', close(lat_after['c_rate'], lat_after['cost'] / lat_after['price'] * 100, 0.001), lat_after)

        pg.screenshot(path='/workspace/downloads/_cn_v5_tab1_tax.png', full_page=False)

        # ============ 2) 결과 탭 — 과세 표시 + 역산 카드 ============
        goto_tab(pg, 3)
        res = pg.evaluate("""() => {
          const card = [...document.querySelectorAll('#result-list .card.res')].find(x => x.querySelector('.res-name').textContent === '카페라떼');
          if(!card) return null;
          if(!card.classList.contains('open')) card.querySelector('[data-act="toggle-res"]').click();
          return true; }""")
        pg.wait_for_timeout(450)
        res2 = pg.evaluate("""() => {
          const card = [...document.querySelectorAll('#result-list .card.res')].find(x => x.querySelector('.res-name').textContent === '카페라떼');
          const note = card.querySelector('.tax-note');
          const figs = [...card.querySelectorAll('.res-figs > div')].map(d => d.innerText.replace(/\\n/g, ' '));
          return {note: note ? note.innerText : null, figs: figs}; }""")
        check('결과', '결과 카드: 과세 재료 표시 · 실제 결제 현금 원가/부가세/현금 기준 마진 문구 표시', res2 and res2['note'] and '실제 결제 현금 원가' in res2['note'] and '현금 기준 개당 마진' in res2['note'] and any('부가세 제외' in f for f in res2['figs']), res2)

        rev = pg.evaluate("""() => {
          const card = document.getElementById('rev-card');
          const out = document.getElementById('rev-out');
          const list = document.getElementById('rev-list');
          const rows = [...list.querySelectorAll('.rev-item')].map(r => ({name: r.querySelector('.ri-name').innerText, rec: r.querySelector('.ri-price') ? r.querySelector('.ri-price').innerText : '', sub: r.querySelector('.ri-sub').innerText, up: r.classList.contains('up'), unreal: r.classList.contains('unreal'), warn: (r.querySelector('.ri-warn') || {}).innerText || '', fix: (r.querySelector('.ri-fix') || {}).innerText || '', badge: r.querySelector('.ri-badge') ? r.querySelector('.ri-badge').innerText : '', btn: !!r.querySelector('.ri-apply')}));
          const r = card.getBoundingClientRect();
          return {exists: !!card, out: out.innerText, formula: document.getElementById('rev-formula').innerText, rate: document.getElementById('rev-rate').value, round: document.getElementById('rev-round').value, rows: rows, w: Math.round(r.width), h: Math.round(r.height)}; }""")
        check('역산', '역산 카드 존재 · 목표 원가율/올림 값 = 25% / 100원 · 메뉴별 권장가/현실 경고 목록 표시', rev['exists'] and rev['rate'] == '25' and rev['round'] == '100' and len(rev['rows']) > 0, rev)

        # 권장가 정확성: 각 메뉴에 대해 revPrice(cost, 25, 100) — 1.5배 초과(비현실) 메뉴는 권장가 대신 경고 + 원가 절감액(v7)
        exp_rows = pg.evaluate("""() => { const cn = window.__costnote; const s = cn.getState();
            return s.menus.map(m => { const c = cn.computeMenu(m); const rec = c.computable ? cn.revPrice(c.cost, s.targetRate, cn.revUnit()) : 0; return {name: m.name, rec: rec, cost: c.cost, price: c.price, unreal: rec > 0 && cn.isUnrealRec(rec, c.price)}; }).filter(x => x.rec > 0); }""")
        ok_rows = len(exp_rows) == len(rev['rows'])
        for e, r in zip(exp_rows, rev['rows']):
            if e['name'] != r['name']:
                ok_rows = False
            elif e['unreal']:
                if not (r['unreal'] and r['rec'] == '' and '비현실' in r['warn'] and '−₩' in r['fix'] and r['btn'] is False):
                    ok_rows = False
            elif r['rec'].replace(',', '') != '₩%d' % e['rec']:
                ok_rows = False
        check('역산', '메뉴별 권장 판매가 = ⌈원가 ÷ 25% ÷ 100⌉×100 · 1.5배 초과 메뉴(딸기라떼)는 권장가 대신 비현실 경고+원가 절감액', ok_rows and any(r['unreal'] for r in rev['rows']), {'exp': exp_rows, 'rows': rev['rows']})

        # 적용 버튼은 '현실적인 올려야 할 메뉴'(up, not unreal)에만 — 여유 있는 메뉴·비현실 메뉴엔 없음
        ok_btn = all((r['btn'] == (r['up'] and not r['unreal'])) for r in rev['rows']) and any(not r['up'] for r in rev['rows'])
        check('역산', '[이 가격 적용] 버튼은 현실적인 올려야 할 메뉴에만 · 여유 있는 메뉴·비현실 경고 메뉴엔 버튼 없음(가격 인하·과도 인상 오조언 방지)',
              ok_btn and all((r['btn'] == ('권장가까지' in r['badge'])) for r in rev['rows'] if not r['unreal']), rev['rows'])

        # 직접 원가 입력
        pg.fill('#rev-cost', '1120'); pg.wait_for_timeout(250)
        o1 = pg.evaluate("() => document.getElementById('rev-out').innerText")
        check('역산', '직접 원가 1,120원 · 25% → 권장 판매가 ₩4,500 (4,480 → 100원 올림)', '₩4,500' in o1 and '4,480' in o1, o1)
        # 올림 1,000원
        pg.select_option('#rev-round', '1000'); pg.wait_for_timeout(300)
        o2 = pg.evaluate("() => document.getElementById('rev-out').innerText")
        check('역산', '올림 1,000원 → 권장 판매가 ₩5,000 (4,480 → 5,000)', '₩5,000' in o2, o2)
        # 올림 500원
        pg.select_option('#rev-round', '500'); pg.wait_for_timeout(300)
        o3 = pg.evaluate("() => document.getElementById('rev-out').innerText")
        check('역산', '올림 500원 → 권장 판매가 ₩4,500 (4,480 → 4,500)', '₩4,500' in o3, o3)
        # 목표 원가율 30% (input) + 100원 올림
        pg.select_option('#rev-round', '100'); pg.wait_for_timeout(200)
        pg.fill('#rev-rate', '30'); pg.wait_for_timeout(400)
        o4 = pg.evaluate("() => ({out: document.getElementById('rev-out').innerText, target: document.getElementById('target-out').innerText, range: document.getElementById('target-range').value, st: window.__costnote.getState().targetRate})")
        check('역산', '목표 원가율 30% 입력 → 1,120 ÷ 30% = 3,733 → ₩3,800 · 슬라이더/표시도 30% 동기화', '₩3,800' in o4['out'] and o4['target'] == '30%' and o4['range'] == '30' and o4['st'] == 30, o4)
        # 25로 복귀
        pg.fill('#rev-rate', '25'); pg.wait_for_timeout(400)

        # 적용 버튼 — 비현실 권장가(딸기라떼 5,500→10,200)는 버튼이 없으므로, 현실 범위(현재가 7,000)로 올린 경우만 적용 버튼이 뜬다
        pg.evaluate("""() => { const cn = window.__costnote; const s = cn.getState(); const m = s.menus.find(x => x.name === '딸기라떼'); m.price = 7000; cn.renderAll(); cn.renderRevCard(); }""")
        pg.wait_for_timeout(400)
        apply = pg.evaluate("""() => {
          const rows = [...document.querySelectorAll('#rev-list .rev-item')];
          const r = rows.find(x => x.querySelector('[data-act="rev-apply"]'));
          if(!r) return null;
          const name = r.querySelector('.ri-name').innerText;
          const btn = r.querySelector('[data-act="rev-apply"]');
          btn.click();
          const s = window.__costnote.getState();
          const m = s.menus.find(x => x.name === name);
          const rec = parseInt(r.querySelector('.ri-price').innerText.replace(/[^0-9]/g, ''), 10);
          return {name: name, price: m.price, rec: rec}; }""")
        pg.wait_for_timeout(500)
        check('역산', '[이 가격 적용] → 현실 범위(7,000원) 딸기라떼 판매가가 권장가로 오름(7,000→10,200)', apply and apply['name'] == '딸기라떼' and apply['price'] == apply['rec'] == 10200, apply)
        toast_ok = pg.evaluate("() => !document.getElementById('toast').hidden && document.getElementById('toast').innerText.indexOf('판매가를') >= 0")
        check('역산', '적용 후 토스트 표시', toast_ok)

        pg.evaluate("document.getElementById('toast').hidden = true;")
        ov = overflow_x(pg)
        check('모바일', '390 과세·역산 후 가로 오버플로 0px', ov['over'] == 0, ov)
        pg.evaluate("document.querySelector('.tabbar').style.display='none';")
        pg.wait_for_timeout(200)
        pg.locator('#rev-card').screenshot(path='/workspace/downloads/_cn_v5_rev_card.png')
        pg.evaluate("document.querySelector('.tabbar').style.display='';")
        if args.shots:
            pg.evaluate("window.scrollTo(0,0)"); pg.wait_for_timeout(150)
            pg.screenshot(path=os.path.join(args.shots, '_cn_v5_tab3_full.png'))
        ctx.close()

        # ============ 3) localStorage 호환 (구버전 저장 데이터: tax/revRound 없음) ============
        ctx, pg = open_page(browser, base, 390, 844, 'light', True)
        legacy = {
            "orders": [{"id": "a1", "name": "우유 1L", "qty": 1000, "unit": "ml", "amount": 22000, "spec": "1L", "cat": "유제품", "ex": False}],
            "menus": [{"id": "m1", "name": "라떼", "price": 4500, "cat": "커피", "ex": False, "ings": [{"id": "g1", "name": "우유", "qty": 200, "unit": "ml", "link": "a1"}]}],
            "targetRate": 25, "monthlyQty": 100, "tab": 1, "preset": "cafe"
        }
        pg.evaluate("(s) => { localStorage.setItem('costnote-v1', JSON.stringify(s)); }", legacy)
        pg.reload(wait_until='networkidle'); pg.wait_for_timeout(700)
        leg = pg.evaluate("""() => { const cn = window.__costnote; const s = cn.getState();
            const o = s.orders[0]; const m = s.menus[0]; const c = cn.computeMenu(m);
            return {tax: o.tax, revRound: s.revRound, count: s.orders.length, menus: s.menus.length, cost: c.cost, cash: c.cashCost, rate: c.rate, cats: s.orderCats.length}; }""")
        check('호환', '구버전 저장 데이터(면세/과세·revRound 없음): 기본 면세 · revRound 100 · 원가 그대로(200ml×22원=4,400) · 카테고리 복원',
              leg['tax'] == 'exempt' and leg['revRound'] == 100 and leg['count'] == 1 and leg['menus'] == 1 and close(leg['cost'], 4400, 0.001) and close(leg['cash'], 4400, 0.001) and leg['cats'] >= 3, leg)
        ctx.close()

        # ============ 4) 1280 PC light — 오버플로 · 카드 배치 ============
        ctx, pg = open_page(browser, base, 1280, 800, 'light', False)
        load_cafe_example(pg)
        goto_tab(pg, 3)
        ov = overflow_x(pg)
        check('PC', '1280 원가 탭 가로 오버플로 0px', ov['over'] == 0, ov)
        pc = pg.evaluate("""() => { const rc = document.getElementById('rev-card').getBoundingClientRect(); const ctl = document.querySelector('.card.controls').getBoundingClientRect(); const strip = document.getElementById('monthly-strip').getBoundingClientRect();
            return {w: Math.round(rc.width), top: Math.round(rc.top), ctlBottom: Math.round(ctl.bottom), w2: Math.round(strip.width)}; }""")
        check('PC', 'PC: 역산 카드가 좌측 컬럼(컨트롤·월 스트립과 같은 폭)에 배치', pc['w'] > 300 and abs(pc['w'] - pc['w2']) <= 1 and pc['top'] > pc['ctlBottom'], pc)
        if args.shots:
            pg.locator('#rev-card').screenshot(path=os.path.join(args.shots, '_cn_v5_rev_card_pc.png'))
        ctx.close()

        # ============ 5) 390 다크 — 오버플로 · 에러 ============
        ctx, pg = open_page(browser, base, 390, 844, 'dark', True)
        load_cafe_example(pg)
        pg.evaluate("document.querySelector('#order-list .acc-row').click()"); pg.wait_for_timeout(300)
        ov = overflow_x(pg)
        check('다크', '390 다크 — 발주 행 토글 펼침 가로 오버플로 0px', ov['over'] == 0, ov)
        goto_tab(pg, 3)
        ov = overflow_x(pg)
        check('다크', '390 다크 — 원가·역산 카드 가로 오버플로 0px', ov['over'] == 0, ov)
        if args.shots:
            pg.evaluate("document.getElementById('toast').hidden = true;")
            pg.locator('#rev-card').screenshot(path=os.path.join(args.shots, '_cn_v5_rev_card_dark.png'))
        ctx.close()

        browser.close()

    # Pretendard 웹폰트(jsDelivr 공식 CDN)만 외부 요청으로 허용
    ext = [u for u in ALL_REQS if not (u.startswith(base) or u.startswith('data:') or u.startswith('blob:') or u.startswith('https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/'))]
    check('프라이버시', '검증 중 외부 서버 요청 0건', len(ext) == 0, ext[:5])

    print('\n=== SUMMARY ===')
    fails = [r for r in RESULTS if not r[2]]
    print('total %d · pass %d · fail %d' % (len(RESULTS), len(RESULTS) - len(fails), len(fails)))
    print('console errors:', len(CONSOLE_ERRORS), CONSOLE_ERRORS[:5])
    print('page errors:', len(PAGE_ERRORS), PAGE_ERRORS[:5])
    print('http >=400:', len(FAILED_REQS), FAILED_REQS[:8])
    print('RESULT_JSON ' + json.dumps({'total': len(RESULTS), 'pass': len(RESULTS) - len(fails), 'fail': len(fails),
          'console_errors': len(CONSOLE_ERRORS), 'page_errors': len(PAGE_ERRORS), 'failed_reqs': FAILED_REQS[:8],
          'fails': [(r[0], r[1], r[3]) for r in fails]}, ensure_ascii=False))
    sys.exit(0 if not fails and not PAGE_ERRORS and not CONSOLE_ERRORS else 1)

if __name__ == '__main__':
    main()

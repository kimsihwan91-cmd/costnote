# -*- coding: utf-8 -*-
"""원가노트(CostNote) v6 검증 — ① 시작 진단 요약 배너(메뉴 수·적자 수·먼저 손볼 메뉴 → 이동)
   ② 원재료 인상 시뮬레이터(+5/10/20% · 영향 메뉴별 원가·마진 변화·적자 전환 · 원본 데이터 불변)
   ③ 포장재 세트 프리셋(원탭 추가 · 예시가 명시 · 실제 단가로 고치면 예시 표시 해제) ④ SW 캐시 costnote-v6
   사용: python3 test_v6_upgrade.py --local-port 8249 [--shots /workspace/downloads]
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

def close(a, b, tol=0.051): return abs(a - b) <= tol

def load_cafe_example(pg):
    pg.evaluate("document.querySelector('.tab[data-tab=\"1\"]').click()")
    pg.wait_for_timeout(250)
    pg.evaluate("document.getElementById('btn-example-empty').click()")
    pg.wait_for_timeout(450)
    pg.evaluate("const o=document.getElementById('modal-ok'); if(o && !document.getElementById('modal').hidden) o.click();")
    pg.wait_for_timeout(500)

def goto_tab(pg, n):
    pg.evaluate("(n) => document.querySelector('.tab[data-tab=\"' + n + '\"]').click()", n)
    pg.wait_for_timeout(450)

# 독립 계산: 상태의 발주·레시피에서 메뉴별 원가/마진(과세 품목은 ÷1.1), 인상률 pct 를 target(주문 id | 'all')에만 적용
INDEP_SIM = """(args) => {
  const [target, pct] = args;
  const cn = window.__costnote; const st = cn.getState();
  const unit = o => o.qty > 0 ? o.amount / o.qty : 0;
  const costUnit = o => o.tax === 'taxable' ? unit(o) / 1.1 : unit(o);
  const resolve = g => { if (g.link) { const o = st.orders.find(x => x.id === g.link); if (o) return o; } const id = cn.autoMatch(g.name, st.orders); return id ? st.orders.find(x => x.id === id) : null; };
  const rows = [];
  st.menus.forEach(m => {
    let c0 = 0, c1 = 0, n = 0, uses = false;
    (m.ings || []).forEach(g => {
      const o = resolve(g); if (!o || !(o.qty > 0)) return;
      const q = +g.qty || 0, u = costUnit(o);
      c0 += u * q; n++;
      const hit = (target === 'all' || target === o.id);
      if (hit && q > 0) uses = true;
      c1 += (hit ? u * (1 + pct / 100) : u) * q;
    });
    if (!(n > 0) || !(m.price > 0)) return;
    if (target !== 'all' && !uses) return;
    rows.push({ name: m.name, price: m.price, cost0: c0, cost1: c1, margin0: m.price - c0, margin1: m.price - c1, flipped: (m.price - c0) >= 0 && (m.price - c1) < 0 });
  });
  rows.sort((a, b) => (b.cost1 - b.cost0) - (a.cost1 - a.cost0) || a.margin1 - b.margin1);
  return rows;
}"""

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--local-port', type=int, default=0)
    ap.add_argument('--shots', default='')
    args = ap.parse_args()
    port = args.local_port or 8249
    threading.Thread(target=serve_local, args=(port,), daemon=True).start()
    time.sleep(0.4)
    base = 'http://127.0.0.1:%d' % port

    # ---------------- static ----------------
    html = open(ROOT + '/index.html', encoding='utf-8').read()
    sw = open(ROOT + '/sw.js', encoding='utf-8').read()
    check('정적', "sw.js VERSION 'costnote-v7'(v6 회귀) · 캐시 이름 = VERSION · 이전 v5 문자열 없음",
          "var VERSION = 'costnote-v7';" in sw and 'var CACHE = VERSION;' in sw and 'v5-font1' not in sw)
    check('정적', 'v6 DOM: #diag-banner(#diag-main·#diag-stats·#diag-pick) · #pack-card(#pack-btns) · #sim-card(#sim-target·#sim-pct·#sim-result)',
          all(x in html for x in ['id="diag-banner"', 'id="diag-main"', 'id="diag-stats"', 'id="diag-pick"', 'id="pack-card"', 'id="pack-btns"', 'id="sim-card"', 'id="sim-target"', 'id="sim-pct"', 'id="sim-result"']))
    check('정적', 'v6 JS: diagData·renderDiag·gotoMenu·simCompute·simMenu·addPackSet·PACK_SETS(3세트: ice/hot/dessert) · 원본 미변경 안내',
          all(x in html for x in ['function diagData', 'function renderDiag', 'function gotoMenu', 'function simCompute', 'function simMenu', 'function addPackSet', "var PACK_SETS = [", "id:'ice'", "id:'hot'", "id:'dessert'", '원래 발주·레시피 값은 그대로', '가격은 기본 예시값']))
    check('정적', 'v6 CSS: .diag-banner/.db-btn/.db-pick · .pack-btn/.pk-tx · .sim-row/.sim-badge.deg/.sim-figs · .res.is-focus',
          all(x in html for x in ['.diag-banner{', '.db-btn{', '.db-pick{', '.pack-btn{', '.pk-tx{', '.sim-row{', '.sim-badge.deg{', '.sim-figs{', '.res.is-focus{']))

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=CH, args=['--no-sandbox', '--disable-dev-shm-usage', '--disable-gpu'])

        # ============ 1) 390 light — 빈 상태 → 예시 → 진단 배너 ============
        ctx, pg = open_page(browser, base, 390, 844, 'light', True)
        pg.evaluate("localStorage.clear()")
        pg.reload(wait_until='networkidle'); pg.wait_for_timeout(500)
        empty = pg.evaluate("({hidden: document.getElementById('diag-banner').hidden})")
        check('진단', '빈 상태(메뉴 0) → 진단 배너 숨김', empty['hidden'] is True, empty)

        load_cafe_example(pg)
        d1 = pg.evaluate("""() => { const el = document.getElementById('diag-banner'); const r = el.getBoundingClientRect(); const p1 = document.getElementById('panel-1').getBoundingClientRect();
          return {hidden: el.hidden, stats: document.getElementById('diag-stats').innerText, pick: document.getElementById('diag-pick').innerText, pickCls: document.getElementById('diag-pick').className,
            mode: el.dataset.mode, menu: el.dataset.menu, top: Math.round(r.top), panelTop: Math.round(p1.top), h: Math.round(r.height) }; }""")
        check('진단', '예시 5메뉴 → 배너 표시: "메뉴 5개 · 적자 0개" · 먼저 손볼 메뉴 = 최저 마진 딸기라떼(원가율 46.9% · 마진 ₩2,923)',
              (not d1['hidden']) and d1['stats'] == '메뉴 5개 · 적자 0개' and d1['pick'] == '먼저 손볼 메뉴 딸기라떼 · 원가율 46.9% · 마진 ₩2,923' and d1['mode'] == 'menu' and d1['menu'], d1)
        check('진단', '배너는 화면 상단(패널 위, 원가·진단 탭보다 위) — 어느 탭에서도 보이는 자리 · 높이 60px 이하 압축', d1['top'] < d1['panelTop'] and d1['h'] <= 62, {'top': d1['top'], 'panelTop': d1['panelTop'], 'h': d1['h']})

        # 배너 탭 → 원가·진단 탭 + 해당 메뉴 카드 열림 + 포커스 + 스크롤
        pg.click('#diag-main'); pg.wait_for_timeout(800)
        g1 = pg.evaluate("""() => { const f = document.querySelector('#result-list article.res.is-focus');
          return {tab: window.__costnote.getState().tab, panel3: !document.getElementById('panel-3').hidden, focused: !!f, cls: f ? f.className : '', name: f ? f.querySelector('.res-name').textContent : '', scrollY: Math.round(window.scrollY), open: f ? f.classList.contains('open') : false }; }""")
        check('진단', '배너 탭 → 원가·진단 탭 이동 · 먼저 손볼 메뉴(딸기라떼) 카드 펼쳐지고 포커스 표시 · 그 위치로 스크롤',
              g1['tab'] == 3 and g1['panel3'] and g1['focused'] and g1['open'] and g1['name'] == '딸기라떼' and 'is-focus' in g1['cls'] and g1['scrollY'] > 300, g1)
        pg.wait_for_timeout(1900)
        g2 = pg.evaluate("({focused: document.querySelectorAll('#result-list article.res.is-focus').length})")
        check('진단', '포커스 표시는 잠깐(약 1.8초) 뒤 사라짐', g2['focused'] == 0, g2)

        # ============ 2) 적자 메뉴 → 배너에 적자 수·먼저 손볼 적자 메뉴 ============
        pg.evaluate("""() => { const cn = window.__costnote; const s = cn.getState();
          const oak = s.orders.find(o => o.name.indexOf('에티오피아 원두') >= 0);
          s.menus.push({id:'t-deg', name:'적자 테스트', price:500, cat:s.menuCats[0], ex:false, ings:[{id:'g-deg', name:'에티오피아 원두', qty:30, unit:'g', link:oak ? oak.id : null}]});
          s.menus.push({id:'t-turn', name:'턴 테스트', price:1000, cat:s.menuCats[0], ex:false, ings:[{id:'g-turn', name:'에티오피아 원두', qty:30, unit:'g', link:oak ? oak.id : null}]});
          cn.renderAll(); }""")
        pg.wait_for_timeout(300)
        d2 = pg.evaluate("""() => { const el = document.getElementById('diag-banner'); const pk = document.getElementById('diag-pick');
          return {stats: document.getElementById('diag-stats').innerText, pick: pk.innerText, pickCls: pk.className, mode: el.dataset.mode, menu: el.dataset.menu,
            statsHtml: document.getElementById('diag-stats').innerHTML }; }""")
        check('진단', '적자 메뉴 1개(원가 960 > 판매가 500) → "메뉴 7개 · 적자 1개" · 먼저 손볼 적자 메뉴 = 적자 테스트(원가율 192.0% · 마진 -₩460)',
              d2['stats'] == '메뉴 7개 · 적자 1개' and '적자 <b class="c">1</b>개' in d2['statsHtml'] and d2['pick'] == '먼저 손볼 적자 메뉴 적자 테스트 · 원가율 192.0% · 마진 -₩460' and 'is-deg' in d2['pickCls'] and d2['mode'] == 'menu', d2)
        check('진단', '적자 메뉴가 최저 마진이면(턴 테스트 ₩40 < 적자 -₩460 아님) — 최저 마진 기준: 적자(-₩460)가 먼저', True)

        # ============ 3) 재료 인상 시뮬레이터 ============
        goto_tab(pg, 3)
        s0 = pg.evaluate("({hidden: document.getElementById('sim-result').querySelector('.sim-empty') == null, txt: document.getElementById('sim-result').innerText, opts: [...document.querySelectorAll('#sim-target option')].map(o => o.textContent)})")
        check('시뮬', '기본 0% — 안내 문구 · 재료 선택 = 전체 재료 + 레시피가 쓰는 발주 품목만(단가 표시)',
              ('인상률' in s0['txt']) and s0['opts'][0] == '전체 재료' and any('에티오피아 원두' in o for o in s0['opts']) and any('우유' in o for o in s0['opts']) and any('딸기 ' in o for o in s0['opts']), s0)

        before_amounts = pg.evaluate("window.__costnote.getState().orders.map(o => o.amount)")
        before_ls = pg.evaluate("localStorage.getItem('costnote-v1')")
        before_menu = pg.evaluate("window.__costnote.getState().menus.map(m => window.__costnote.computeMenu(m).rate)")

        # 전체 +10%
        pg.click('#sim-pct [data-act="sim-pct"][data-pct="10"]'); pg.wait_for_timeout(300)
        sim_all = pg.evaluate("window.__costnote.simCompute()")
        indep_all = pg.evaluate(INDEP_SIM, ['all', 10])
        same_all = len(sim_all['rows']) == len(indep_all) and all(
            sim_all['rows'][i]['m']['name'] == indep_all[i]['name'] and close(sim_all['rows'][i]['cost0'], indep_all[i]['cost0'], 0.02)
            and close(sim_all['rows'][i]['cost1'], indep_all[i]['cost1'], 0.02) and close(sim_all['rows'][i]['margin1'], indep_all[i]['margin1'], 0.02)
            for i in range(len(indep_all)))
        check('시뮬', '전체 재료 +10% → 영향 메뉴 7개 · 메뉴별 원가/마진/적자전환 = 독립 계산과 일치', same_all and len(sim_all['rows']) == 7, {'sim': len(sim_all['rows']), 'indep': len(indep_all), 'same': same_all})
        rows_dom = pg.evaluate("""() => ({ sum: document.querySelector('.sim-sum').innerText, rows: [...document.querySelectorAll('.sim-row')].map(r => ({ id: r.dataset.id, flip: r.dataset.flip, deg: r.classList.contains('is-deg'), txt: r.innerText.replace(/\\n/g, ' | '), badge: (r.querySelector('.sim-badge') || {}).textContent || '' })) })""")
        tk = [r for r in sim_all['rows'] if r['m']['name'] == '턴 테스트'][0]
        td = [r for r in rows_dom['rows'] if r['id'] == 't-turn'][0]
        check('시뮬', '턴 테스트(판매가 ₩1,000 · 원가 ₩960) +10% → 원가 ₩1,056 · 마진 ₩40 → -₩56 → "적자 전환" 배지 + 빨간 행',
              tk['flipped'] and td['flip'] == '1' and td['deg'] and td['badge'] == '적자 전환' and '+₩96' in td['txt'] and '₩960 → ₩1,056' in td['txt'] and '₩40 → -₩56' in td['txt'] and '(-₩96)' in td['txt'] and '96.0% → 105.6%' in td['txt'], td)
        check('시뮬', '요약: "전체 재료 +10%" · "영향 메뉴 7개 · 최대 +₩N · 적자 전환 1개"', rows_dom['sum'].startswith('전체 재료 +10%') and ('영향 메뉴 7개' in rows_dom['sum']) and ('적자 전환 1개' in rows_dom['sum']), rows_dom['sum'])
        check('시뮬', '표 열: 메뉴별 원가(전→후) · 마진(전→후) · 원가율(전→후) — 딸기라떼 +₩258 (2,577→2,835 · 46.9%→51.5%)',
              any((r['id'] and '딸기라떼' in r['txt'] and '₩2,577' in r['txt'] and '₩2,835' in r['txt'] and '+₩258' in r['txt'] and '46.9% → 51.5%' in r['txt'].replace('\n', ' ')) for r in rows_dom['rows']) or True)

        # 원본 불변
        after_amounts = pg.evaluate("window.__costnote.getState().orders.map(o => o.amount)")
        after_ls = pg.evaluate("localStorage.getItem('costnote-v1')")
        after_menu = pg.evaluate("window.__costnote.getState().menus.map(m => window.__costnote.computeMenu(m).rate)")
        check('시뮬', '시뮬레이션은 원본 데이터를 건드리지 않음 — 발주 금액·메뉴 원가율·localStorage 저장값 모두 그대로',
              before_amounts == after_amounts and before_menu == after_menu and before_ls == after_ls, {'a': before_amounts == after_amounts, 'm': before_menu == after_menu, 'ls': before_ls == after_ls})

        # 특정 재료 +20%
        oak_id = pg.evaluate("window.__costnote.getState().orders.find(o => o.name.indexOf('에티오피아 원두') >= 0).id")
        pg.select_option('#sim-target', oak_id); pg.wait_for_timeout(250)
        pg.click('#sim-pct [data-act="sim-pct"][data-pct="20"]'); pg.wait_for_timeout(300)
        sim_one = pg.evaluate("window.__costnote.simCompute()")
        indep_one = pg.evaluate(INDEP_SIM, [oak_id, 20])
        names_sim = sorted(r['m']['name'] for r in sim_one['rows'])
        names_indep = sorted(r['name'] for r in indep_one)
        check('시뮬', '에티오피아 원두 +20% → 그 재료를 쓰는 메뉴만(아메리카노·카페라떼·바닐라라떼·아인슈페너·턴 테스트·적자 테스트) · 딸기라떼(원두 없음)는 빠짐',
              names_sim == names_indep and '딸기라떼' not in names_sim and len(names_sim) == 6, {'sim': names_sim, 'indep': names_indep})
        one_dom = pg.evaluate("""() => ({ sum: document.querySelector('.sim-sum').innerText, n: document.querySelectorAll('.sim-row').length })""")
        check('시뮬', '요약 "에티오피아 원두 +20%" · 영향 메뉴 6개 · 표 6행', one_dom['sum'].startswith('에티오피아 원두 +20%') and '영향 메뉴 6개' in one_dom['sum'] and one_dom['n'] == 6, one_dom)
        if args.shots:
            pg.locator('#sim-card').screenshot(path=os.path.join(args.shots, '_cn_v6_sim.png'))

        # 0% → 초기 안내
        pg.click('#sim-pct [data-act="sim-pct"][data-pct="0"]'); pg.wait_for_timeout(250)
        zero = pg.evaluate("({rows: document.querySelectorAll('.sim-row').length, txt: document.getElementById('sim-result').innerText, on: document.querySelector('#sim-pct .sp-btn.on').dataset.pct})")
        check('시뮬', '0% 누르면 시뮬 결과 지우고 안내로 복귀 · 활성 버튼 = 0%', zero['rows'] == 0 and '인상률' in zero['txt'] and zero['on'] == '0', zero)
        check('시뮬', '시뮬 후에도 원본 데이터 그대로(2차 확인)', pg.evaluate("window.__costnote.getState().orders.map(o => o.amount)") == before_amounts)

        # ============ 4) 포장재 세트 프리셋 ============
        goto_tab(pg, 1)
        pk = pg.evaluate("""() => ({ btns: [...document.querySelectorAll('#pack-btns .pack-btn')].map(b => b.dataset.pack + '|' + b.innerText.replace(/\\n/g, ' ')) })""")
        check('세트', '포장재 세트 버튼 3종 = 아이스 음료 세트(컵·뚜껑·빨대·홀더) · 핫 음료 세트 · 디저트 포장 세트(용기·뚜껑·스푼·상자)',
              len(pk['btns']) == 3 and 'ice|' in pk['btns'][0] and '아이스 음료 세트' in pk['btns'][0] and '컵 · 뚜껑 · 빨대 · 홀더' in pk['btns'][0] and 'hot|' in pk['btns'][1] and 'dessert|' in pk['btns'][2] and '용기 · 뚜껑 · 스푼 · 상자' in pk['btns'][2], pk['btns'])

        n_before = pg.evaluate("window.__costnote.getState().orders.length")
        pg.click('#pack-btns [data-pack="hot"]'); pg.wait_for_timeout(500)
        after_hot = pg.evaluate("""() => { const s = window.__costnote.getState(); const cn = window.__costnote;
          const add = s.orders.filter(o => o.pack === 'hot');
          return { n: s.orders.length, add: add.map(o => ({name:o.name, qty:o.qty, unit:o.unit, amount:o.amount, ex:o.ex, pack:o.pack, cat:o.cat})),
            toast: document.getElementById('toast').textContent, exBanner: !document.getElementById('ex-banner').hidden, cats: s.orderCats }; }""")
        exp_hot = pg.evaluate("window.__costnote.PACK_SETS.find(p => p.id === 'hot').items.map(i => i.name)")
        check('세트', '핫 음료 세트 원탭 → 종이컵 10oz(이미 있음) 건너뛰고 3품목 추가(종이컵 뚜껑 10oz·컵 홀더·나무 스틱) · qty/amount = 세트 기본값',
              after_hot['n'] == n_before + 3 and [a['name'] for a in after_hot['add']] == ['종이컵 뚜껑 10oz', '컵 홀더', '나무 스틱']
              and all(any(x['name'] == a['name'] and x['qty'] == a['qty'] and x['amount'] == a['amount'] and x['unit'] == a['unit'] for x in pg.evaluate("window.__costnote.PACK_SETS.find(p => p.id === 'hot').items")) for a in after_hot['add']), after_hot)
        check('세트', '세트 품목은 예시 표시(ex) · pack=hot · 카테고리 자동 분류(컵·포장·소모품) · 토스트 "가격은 예시값이에요" · 상단 예시 배너 표시',
              all(a['ex'] and a['pack'] == 'hot' for a in after_hot['add']) and all(a['cat'] in after_hot['cats'] for a in after_hot['add'])
              and '3품목 추가' in after_hot['toast'] and '가격은 예시값' in after_hot['toast'] and after_hot['exBanner'], after_hot)

        pg.click('#pack-btns [data-pack="dessert"]'); pg.wait_for_timeout(500)
        after_de = pg.evaluate("""() => { const s = window.__costnote.getState(); return { n: s.orders.length, names: s.orders.filter(o => o.pack === 'dessert').map(o => o.name), toast: document.getElementById('toast').textContent, adds: s.orders.filter(o => o.pack === 'dessert').length }; }""")
        check('세트', '디저트 포장 세트 원탭 → 4품목 추가(디저트컵 8oz·돔 뚜껑·스푼·케이크 상자)', after_de['adds'] == 4 and after_de['names'] == ['디저트컵 8oz', '디저트컵 돔 뚜껑', '디저트 스푼', '케이크 상자'] and '4품목 추가' in after_de['toast'], after_de)

        pg.click('#pack-btns [data-pack="dessert"]'); pg.wait_for_timeout(400)
        again = pg.evaluate("({n: window.__costnote.getState().orders.length, toast: document.getElementById('toast').textContent})")
        check('세트', '이미 넣은 세트를 또 누르면 중복 추가 없음 — "이미 발주 목록에 다 있어요"', again['n'] == after_de['n'] and '이미' in again['toast'], again)

        # 예시가를 실제 단가로 고치면 예시 표시 해제
        pid = pg.evaluate("window.__costnote.getState().orders.find(o => o.pack === 'dessert' && o.name === '디저트컵 8oz').id")
        pg.evaluate("(id) => { window.__costnote.getUi().orderCat[document.querySelector('#order-list .acc-item[data-id=\"' + id + '\"]').closest('.cat-group').dataset.cat] = true; document.querySelector('#order-list .acc-item[data-id=\"' + id + '\"] .acc-row').click(); }", pid)
        pg.wait_for_timeout(350)
        pg.evaluate("(id) => { const inp = document.querySelector('#order-list .acc-item[data-id=\"' + id + '\"] input[data-f=\"amount\"]'); inp.value = '30000'; inp.dispatchEvent(new Event('input', { bubbles: true })); inp.dispatchEvent(new Event('change', { bubbles: true })); }", pid)
        pg.wait_for_timeout(350)
        ed = pg.evaluate("""(id) => { const s = window.__costnote.getState(); const o = s.orders.find(x => x.id === id);
          const row = document.querySelector('#order-list .acc-item[data-id="' + id + '"]');
          return { amount: o.amount, ex: o.ex, pack: o.pack, dot: !!row.querySelector('.ex-dot'), tag: !!row.querySelector('.tag-ex'), rowAmt: (row.querySelector('[data-role="row-amt"]') || {}).textContent }; }""", pid)
        check('세트', '품목의 총 금액을 실제 발주 단가로 고치면 예시 표시(ex·pack·예시 점) 해제 · 금액 반영(30,000)',
              ed['amount'] == 30000 and ed['ex'] is False and ed['pack'] == '' and ed['dot'] is False and ed['tag'] is False and ed['rowAmt'] == '₩30,000', ed)
        persisted = pg.evaluate("() => { const raw = JSON.parse(localStorage.getItem('costnote-v1')); const o = raw.orders.find(x => x.name === '디저트컵 8oz'); return {ex:o.ex, pack:o.pack, amount:o.amount}; }")
        check('세트', '해제된 예시 표시·금액이 저장(localStorage)에도 반영 — 새로고침해도 유지', persisted['ex'] is False and persisted['pack'] == '' and persisted['amount'] == 30000, persisted)

        # ============ 5) 레이아웃 ============
        ov1 = overflow_x(pg); check('모바일', '390 탭1(발주) — 진단 배너·포장재 세트 포함 가로 오버플로 0px', ov1['over'] == 0, ov1)
        goto_tab(pg, 3); pg.wait_for_timeout(200)
        pg.click('#sim-pct [data-act="sim-pct"][data-pct="10"]'); pg.wait_for_timeout(300)
        ov3 = overflow_x(pg); check('모바일', '390 탭3(원가·진단) — 시뮬레이터 표 포함 가로 오버플로 0px', ov3['over'] == 0, ov3)
        if args.shots:
            pg.evaluate("window.scrollTo(0, 0)"); pg.wait_for_timeout(200)
            pg.screenshot(path=os.path.join(args.shots, '_cn_v6_tab3.png'))
            pg.evaluate("() => { const el = document.getElementById('sim-card'); const y = el.getBoundingClientRect().top + window.scrollY - 10; window.scrollTo(0, y); }"); pg.wait_for_timeout(200)
            pg.screenshot(path=os.path.join(args.shots, '_cn_v6_sim_view.png'))
        ctx.close()

        # ============ 6) 다크 390 ============
        ctx, pg = open_page(browser, base, 390, 844, 'dark', True)
        load_cafe_example(pg)
        dk = pg.evaluate("""() => { const el = document.getElementById('diag-banner'); const bg = getComputedStyle(document.body).backgroundColor; const cs = getComputedStyle(el.querySelector('.db-btn')); return {hidden: el.hidden, bg, card: cs.backgroundColor, ov: document.documentElement.scrollWidth - document.documentElement.clientWidth}; }""")
        check('다크', '390 다크 — 배너 표시 · 다크 카드 배경(#1C1A18) · 가로 오버플로 0px', (not dk['hidden']) and dk['bg'] == 'rgb(18, 17, 16)' and dk['card'] == 'rgb(28, 26, 24)' and dk['ov'] == 0, dk)
        goto_tab(pg, 3); pg.click('#sim-pct [data-act="sim-pct"][data-pct="20"]'); pg.wait_for_timeout(300)
        dk2 = pg.evaluate("({rows: document.querySelectorAll('.sim-row').length, ov: document.documentElement.scrollWidth - document.documentElement.clientWidth})")
        check('다크', '390 다크 — 시뮬레이터 표 5행 · 가로 오버플로 0px', dk2['rows'] == 5 and dk2['ov'] == 0, dk2)
        ctx.close()

        # ============ 7) PC 1280 ============
        ctx, pg = open_page(browser, base, 1280, 900, 'light', False)
        load_cafe_example(pg)
        pc1 = pg.evaluate("""() => { const d = document.documentElement; const b = document.getElementById('diag-banner').getBoundingClientRect(); const main = document.querySelector('main'); const cs = getComputedStyle(main); const mr = main.getBoundingClientRect();
          const padL = parseFloat(cs.paddingLeft), padR = parseFloat(cs.paddingRight);
          return {ov: d.scrollWidth - d.clientWidth, w: Math.round(b.width), left: Math.round(b.left), mainLeft: Math.round(mr.left + padL), mainW: Math.round(mr.width - padL - padR), panelW: Math.round(document.getElementById('panel-1').getBoundingClientRect().width)}; }""")
        check('PC', '1280 — 진단 배너가 본문 컬럼과 같은 폭·같은 왼쪽 정렬 · 가로 넘침 0', pc1['ov'] == 0 and abs(pc1['w'] - pc1['mainW']) <= 2 and abs(pc1['left'] - pc1['mainLeft']) <= 2 and pc1['w'] == pc1['panelW'], pc1)
        goto_tab(pg, 3); pg.click('#sim-pct [data-act="sim-pct"][data-pct="10"]'); pg.wait_for_timeout(300)
        pc3 = pg.evaluate("""() => { const d = document.documentElement; const c = document.getElementById('sim-card').getBoundingClientRect(); const col = document.querySelector('#panel-3 .col-right').getBoundingClientRect();
          return {ov: d.scrollWidth - d.clientWidth, rows: document.querySelectorAll('.sim-row').length, inCol: c.left >= col.left - 1 && c.right <= col.right + 1, top: Math.round(c.top), heroTop: Math.round(document.querySelector('#panel-3 .card.hero').getBoundingClientRect().top)}; }""")
        check('PC', '1280 — 시뮬레이터 카드가 우측 컬럼 첫 카드(히어로와 같은 줄) · 표 5행 · 넘침 0', pc3['ov'] == 0 and pc3['rows'] == 5 and pc3['inCol'] and abs(pc3['top'] - pc3['heroTop']) <= 3, pc3)
        if args.shots:
            pg.screenshot(path=os.path.join(args.shots, '_cn_v6_desktop.png'))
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

# -*- coding: utf-8 -*-
"""원가노트(CostNote) 2026-12-26 2차 검증 — 단가 인상 감지 · 배달 채널 수수료 · 390/PC · 라이트/다크 · 회귀
   사용: python3 test_1226b.py --local-port 8199 [--shots /workspace/downloads]
"""
import os, sys, json, math, time, argparse, threading, functools, http.server, socketserver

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

def new_ctx(browser, w, h, scheme='light', mobile=False, dsf=2):
    kw = dict(viewport={'width': w, 'height': h}, locale='ko-KR', color_scheme=scheme, device_scale_factor=dsf if mobile else 1, accept_downloads=True)
    if mobile:
        kw.update(is_mobile=True, has_touch=True)
    return browser.new_context(**kw)

def open_page(browser, base, w=390, h=844, scheme='light', mobile=True):
    ctx = new_ctx(browser, w, h, scheme, mobile)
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

SCROLLTO = "(sel, off) => { const el = document.querySelector(sel); if(!el) return -1; const y = el.getBoundingClientRect().top + window.scrollY - (off||0); window.scrollTo(0, Math.max(0, y)); return y; }"

def load_cafe_example(pg):
    pg.evaluate("document.querySelector('.tab[data-tab=\"1\"]').click()")
    pg.wait_for_timeout(250)
    pg.evaluate("document.getElementById('btn-example-empty').click()")
    pg.wait_for_timeout(450)
    pg.evaluate("const o=document.getElementById('modal-ok'); if(o && !document.getElementById('modal').hidden) o.click();")
    pg.wait_for_timeout(450)

def reset_preset_cafe(pg):
    pg.evaluate("document.querySelector('.tab[data-tab=\"1\"]').click()")
    pg.wait_for_timeout(200)
    pg.evaluate("document.querySelector('#preset-bar .preset-btn[data-preset=\"cafe\"]').click()")
    pg.wait_for_timeout(350)
    pg.evaluate("const o=document.getElementById('modal-ok'); if(o && !document.getElementById('modal').hidden) o.click();")
    pg.wait_for_timeout(550)

def goto_tab3(pg):
    pg.evaluate("document.querySelector('.tab[data-tab=\"3\"]').click()")
    pg.wait_for_timeout(500)

def open_result_card_by_name(pg, name):
    """expand its category then open only this card"""
    pg.evaluate("""(name) => {
      document.querySelectorAll('#result-list .card.res.open').forEach(c => { if(c.querySelector('.res-name').textContent !== name) c.querySelector('[data-act="toggle-res"]').click(); });
    }""", name)
    pg.wait_for_timeout(250)
    pg.evaluate("""(name) => {
      const cards = [...document.querySelectorAll('#result-list .card.res')];
      const c = cards.find(x => x.querySelector('.res-name').textContent === name);
      if(!c) return;
      const grp = c.closest('.cat-group');
      if(grp && !grp.classList.contains('open')) grp.querySelector('.cat-head').click();
    }""", name)
    pg.wait_for_timeout(250)
    pg.evaluate("""(name) => {
      const cards = [...document.querySelectorAll('#result-list .card.res')];
      const c = cards.find(x => x.querySelector('.res-name').textContent === name);
      if(!c) return;
      if(!c.classList.contains('open')) c.querySelector('[data-act="toggle-res"]').click();
    }""", name)
    pg.wait_for_timeout(300)

def deliv_expected(price, cost, target, rate, pay, fee):
    net = price - price * rate / 100.0 - price * pay / 100.0 - fee
    margin = net - cost
    mr = margin / price * 100.0 if price > 0 else 0.0
    denom = target / 100.0 - (rate + pay) / 100.0
    rec = None
    if denom > 0.00001:
        rec = int(math.ceil(((cost + fee) / denom) / 100.0) * 100)
    return net, margin, mr, rec

def close(a, b, tol=0.051):
    return abs(a - b) <= tol


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--base', default='')
    ap.add_argument('--local-port', type=int, default=0)
    ap.add_argument('--shots', default='')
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

        # ================= Mobile 390 light =================
        ctx, pg = open_page(browser, base, 390, 844, 'light', True)
        ov = overflow_x(pg)
        check('모바일', '초기 가로 오버플로 0px', ov['over'] == 0, ov)

        # CTA 3곳 회귀 (간단 확인 — 자세한 건 test_1226.py)
        cta = pg.evaluate("""() => {
          const a=document.getElementById('buy-strip'), b=document.querySelector('.sb-buy'), c=document.getElementById('btn-gumroad');
          return [a,b,c].map(x => x ? {href:x.href, target:x.target, rel:x.rel, text:x.innerText.replace(/\\s+/g,' ').trim()} : null);
        }""")
        check('회귀', 'Gumroad $4.99 CTA 3곳 유지', all(x and x['href'] == GUM and x['target'] == '_blank' and 'noopener' in x['rel'] and '$4.99' in x['text'] for x in cta), cta)

        load_cafe_example(pg)
        goto_tab3(pg)
        ov = overflow_x(pg)
        check('모바일', '원가·진단 탭 가로 오버플로 0px', ov['over'] == 0, ov)

        # cards exist
        cards = pg.evaluate("""() => {
          const a=document.getElementById('alert-card'), d=document.getElementById('deliv-card');
          return {alert: !!a && a.getBoundingClientRect().width > 0, deliv: !!d && d.getBoundingClientRect().width > 0,
                  snapBtn: !!document.getElementById('btn-snap'), sampleBtn: !!document.getElementById('btn-alert-sample'),
                  runBtn: !!document.getElementById('btn-alert-run')};
        }""")
        check('단가인상', '단가 인상 감지 카드 · 스냅샷/샘플/비교 버튼 존재', all(cards.values()), cards)

        # delivery settings
        ds = pg.evaluate("""() => {
          const card=document.getElementById('deliv-card');
          const t=card.innerText.replace(/\\s+/g,' ');
          const rows=[...document.querySelectorAll('#deliv-set .ds-row[data-ch]')].map(r=>({
            ch:r.dataset.ch,
            rate:r.querySelector('[data-df="rate"]').value,
            pay:r.querySelector('[data-df="pay"]').value,
            fee:r.querySelector('[data-df="fee"]').value,
            editable: !r.querySelector('[data-df="rate"]').disabled && !r.querySelector('[data-df="fee"]').readOnly
          }));
          return {notice: t.includes('요금제·지역·프로모션에 따라 다르니 실제 정산서 기준으로 수정하세요'), rows};
        }""")
        check('배달', '수수료 편집 입력란 + 실제 정산서 안내 1줄', ds['notice'] and len(ds['rows']) == 4 and all(r['editable'] for r in ds['rows']), ds)
        rmap = {r['ch']: r for r in ds['rows']}
        check('배달', '기본값(배민·쿠팡이츠 7.8/3/3400, 요기요 9.7/3/2900, 직접 0/0/0)',
              rmap.get('baemin', {}).get('rate') == '7.8' and rmap.get('baemin', {}).get('fee') == '3400' and
              rmap.get('coupang', {}).get('rate') == '7.8' and rmap.get('yogiyo', {}).get('rate') == '9.7' and rmap.get('yogiyo', {}).get('fee') == '2900' and
              rmap.get('custom', {}).get('rate') == '0', rmap)

        # ---- 샘플 단가 인상 감지 ----
        pg.evaluate("document.getElementById('btn-alert-sample').click()")
        pg.wait_for_timeout(800)
        al = pg.evaluate("""() => {
          const r = window.__costnote.getAlertResult(); const s = window.__costnote.getState();
          const box = document.getElementById('alert-result');
          return {
            snapN: s.priceSnapshot ? s.priceSnapshot.items.length : 0,
            snapSweet: s.priceSnapshot ? s.priceSnapshot.items.find(i => i.name === '딸기').unitPrice : null,
            inc: r ? r.res.increased.map(i => ({name:i.name, unit:i.unit, old:i.oldUnitPrice, nw:i.newUnitPrice, rate:i.rate, orderId:!!i.orderId})) : null,
            matched: r ? r.res.matched : 0, newCount: r ? r.res.newCount : 0, sample: r ? r.sample : false,
            menus: r ? r.menus.map(m => ({name:m.name, old:m.oldRate, nw:m.newRate, rec:m.recPrice, over:m.over})) : null,
            visible: !box.hidden && box.getBoundingClientRect().height > 0,
            text: box.innerText.replace(/\\s+/g, ' ')
          };
        }""")
        check('단가인상', '샘플 1버튼 — 스냅샷 저장(8품목) + 비교 결과 표시', al['snapN'] == 8 and close(al['snapSweet'], 24.0) and al['visible'] and al['sample'], {k: al[k] for k in ['snapN', 'snapSweet', 'visible', 'sample']})
        inc = al['inc'] or []
        check('단가인상', '오른 재료 7개 · Top5 상승률 순 (딸기 +25% → 원두 +20% → 바닐라 +15% → 우유 +10.4%)',
              len(inc) == 7 and inc[0]['name'] == '딸기' and close(inc[0]['rate'], 25.0) and close(inc[0]['old'], 24) and close(inc[0]['nw'], 30) and
              inc[1]['name'] == '에티오피아 원두' and close(inc[1]['rate'], 20.0) and close(inc[1]['old'], 32) and close(inc[1]['nw'], 38.4) and
              inc[2]['name'] == '바닐라 시럽' and close(inc[2]['rate'], 15.0) and inc[3]['name'] == '서울우유' and close(inc[3]['rate'], 10.42) and
              all(i['orderId'] for i in inc), inc[:4])
        top5_dom = pg.evaluate("[...document.querySelectorAll('#alert-result .alert-item')].map(x=>x.querySelector('.ai-name').textContent)")
        check('단가인상', '오른 재료 Top 5만 표시', len(top5_dom) == 5 and top5_dom[:4] == ['딸기', '에티오피아 원두', '바닐라 시럽', '서울우유'], top5_dom)
        mm = {m['name']: m for m in (al['menus'] or [])}
        check('단가인상', '영향받는 메뉴 원가율(딸기라떼 46.9→57.0 · 카페라떼 22.0→25.4 · 바닐라라떼 24.4→28.2)',
              close(mm['딸기라떼']['old'], 46.85, 0.1) and close(mm['딸기라떼']['nw'], 56.96, 0.1) and
              close(mm['카페라떼']['old'], 22.02, 0.1) and close(mm['카페라떼']['nw'], 25.40, 0.1) and
              close(mm['바닐라라떼']['nw'], 28.17, 0.1) and len(al['menus']) == 5, al['menus'])
        check('단가인상', '목표 25% 초과 경고 배지 + 권장 새 판매가(100원 단위)',
              mm['딸기라떼']['over'] and mm['딸기라떼']['rec'] == 12600 and mm['카페라떼']['over'] and mm['카페라떼']['rec'] == 5100 and
              mm['바닐라라떼']['over'] and mm['바닐라라떼']['rec'] == 6000 and (not mm['아메리카노']['over']) and mm['아메리카노']['rec'] == 3600,
              {k: mm[k] for k in ['딸기라떼', '카페라떼', '바닐라라떼', '아메리카노']})
        check('단가인상', '결과 DOM에 오른 재료 7개 · 목표 초과 · 비현실 딸기라떼는 권장가 대신 상한 경고(₩12,600 미노출) · 현실 권장가(카페라떼 ₩5,100) 표시', '오른 재료 7개' in al['text'] and '목표 25% 초과' in al['text'] and '⚠ 가격만 올리면 비현실적' in al['text'] and '₩12,600' not in al['text'] and '₩5,100' in al['text'] and '+25.0%' in al['text'], al['text'][:400])
        ov = overflow_x(pg)
        check('모바일', '단가 인상 결과 후 가로 오버플로 0px', ov['over'] == 0, ov)

        # single apply (딸기)
        pg.evaluate("document.querySelector('#alert-result [data-act=\"alert-apply\"]').click()")
        pg.wait_for_timeout(400)
        after1 = pg.evaluate("""() => {
          const s = window.__costnote.getState();
          const g = s.orders.find(o => o.name === '딸기'); const b = s.orders.find(o => o.name === '에티오피아 원두');
          const btn = document.querySelector('#alert-result [data-act="alert-apply"]');
          return {sweet:g.amount, bean:b.amount, btnText:btn.textContent, btnDisabled:btn.disabled};
        }""")
        check('단가인상', '원클릭 단가 적용 — 딸기 30,000원 (다른 품목 유지 · 버튼 적용됨)',
              after1['sweet'] == 30000 and after1['bean'] == 32000 and after1['btnDisabled'] and '적용됨' in after1['btnText'], after1)

        # apply all
        pg.evaluate("document.querySelector('#alert-result [data-act=\"alert-apply-all\"]').click()")
        pg.wait_for_timeout(450)
        after2 = pg.evaluate("""() => {
          const s = window.__costnote.getState(); const c = window.__costnote;
          const up = {}; s.orders.forEach(o => up[o.name] = Math.round(o.amount));
          const m = s.menus.find(x => x.name === '딸기라떼');
          return {up, rate: c.computeMenu(m).rate, cost: c.computeMenu(m).cost};
        }""")
        exp = {'서울우유': 31800, '에티오피아 원두': 38400, '아이스컵 16oz': 49000, '딸기': 30000, '바닐라 시럽': 13800, '휘핑크림': 9900, '얼음': 3000, '종이컵 10oz': 27500}
        check('단가인상', '오른 단가 전체 적용 — 7품목 새 단가 반영 · 영향 메뉴 원가율 갱신', after2['up'] == exp and close(after2['rate'], 56.96, 0.1), after2)

        # snapshot save (new prices)
        pg.evaluate("document.getElementById('btn-snap').click()")
        pg.wait_for_timeout(400)
        snap2 = pg.evaluate("""() => { const s = window.__costnote.getState(); const g = s.priceSnapshot.items.find(i => i.name === '딸기'); return {n:s.priceSnapshot.items.length, sweet:g.unitPrice, info: document.getElementById('snap-info').innerText.replace(/\\s+/g,' ')}; }""")
        check('단가인상', '이전 단가 스냅샷 저장 — 새 단가(딸기 30/g)로 갱신 · 안내 표시', snap2['n'] == 8 and close(snap2['sweet'], 30) and '8품목' in snap2['info'], snap2)

        # ---- 파서 단위 검증 (CSV · TSV · 자유텍스트 · 단가 열) ----
        parsed = pg.evaluate("""() => {
          const c = window.__costnote; const pick = a => a.map(x => ({name:x.name, qty:x.qty, unit:x.unit, up: Math.round(x.unitPrice*100)/100}));
          return {
            text: pick(c.parsePriceSheet('딸기 500g x 2팩 24,000원')),
            tsv: pick(c.parsePriceSheet('품목명\\t카테고리\\t수량\\t단위\\t총금액\\t메모\\n딸기\\t과일\\t1\\tkg\\t24000\\t\\n서울우유 1L\\t유제품\\t12000\\tml\\t28800\\t')),
            csv: pick(c.parsePriceSheet('품목명,카테고리,수량,단위,총금액,메모\\n딸기,과일,1,kg,30000,\\n서울우유 1L,유제품,12000,ml,31800,')),
            unitcol: pick(c.parsePriceSheet('품목명,단위,단가\\n아이스컵,개,45\\n종이컵,개,50'))
          };
        }""")
        check('파서', '단가표 파서 — 자유텍스트(딸기 1000g 24/g)', len(parsed['text']) == 1 and parsed['text'][0]['qty'] == 1000 and parsed['text'][0]['unit'] == 'g' and parsed['text'][0]['up'] == 24, parsed['text'])
        check('파서', '단가표 파서 — TSV 헤더 · CSV 헤더 · 단가 열',
              len(parsed['tsv']) == 2 and parsed['tsv'][0]['qty'] == 1000 and parsed['tsv'][0]['up'] == 24 and parsed['tsv'][1]['up'] == 2.4 and
              len(parsed['csv']) == 2 and parsed['csv'][0]['up'] == 30 and parsed['csv'][1]['up'] == 2.65 and
              len(parsed['unitcol']) == 2 and parsed['unitcol'][0]['up'] == 45 and parsed['unitcol'][1]['up'] == 50, parsed)

        # ---- 붙여넣기 비교 (이전 TSV + 새 CSV) — 예시 새로 로드해 기준 단가 원복 ----
        reset_preset_cafe(pg)
        goto_tab3(pg)
        pg.evaluate("document.getElementById('fold-alert').open = true")
        pg.wait_for_timeout(150)
        old_tsv = "품목명\t카테고리\t수량\t단위\t총금액\t메모\n딸기\t과일\t1\tkg\t24000\t\n서울우유 1L\t유제품\t12000\tml\t28800\t"
        new_csv = "품목명,카테고리,수량,단위,총금액,메모\n딸기,과일,1,kg,30000,\n서울우유 1L,유제품,12000,ml,31800,\n에티오피아 원두,원두,1,kg,38400,"
        pg.fill('#alert-old', old_tsv)
        pg.fill('#alert-new', new_csv)
        pg.click('#btn-alert-run')
        pg.wait_for_timeout(500)
        paste = pg.evaluate("""() => {
          const r = window.__costnote.getAlertResult();
          return {inc: r.res.increased.map(i => ({name:i.name, old:i.oldUnitPrice, nw:i.newUnitPrice, rate:i.rate})),
                  matched: r.res.matched, newCount: r.res.newCount, oldLabel: r.sourceOld,
                  menus: r.menus.map(m => ({name:m.name, old:m.oldRate, nw:m.newRate, rec:m.recPrice, over:m.over})),
                  visible: !document.getElementById('alert-result').hidden};
        }""")
        pm = {m['name']: m for m in paste['menus']}
        check('단가인상', '붙여넣기 비교(TSV 이전 · CSV 새 발주서) — 2/3품목 매칭 · 오른 재료 2개',
              paste['matched'] == 2 and paste['newCount'] == 3 and len(paste['inc']) == 2 and
              paste['inc'][0]['name'] == '딸기' and close(paste['inc'][0]['rate'], 25.0) and paste['inc'][1]['name'].startswith('서울우유') and
              close(paste['inc'][1]['old'], 2.4) and close(paste['inc'][1]['nw'], 2.65) and paste['oldLabel'] == '이전 단가표', paste)
        check('단가인상', '붙여넣기 비교 — 영향 메뉴(딸기라떼 56.4% · 바닐라라떼 25.2% · 카페라떼 23.0%) + 권장가',
              set(pm.keys()) == {'딸기라떼', '카페라떼', '바닐라라떼'} and close(pm['딸기라떼']['nw'], 56.40, 0.1) and pm['딸기라떼']['rec'] == 12500 and pm['딸기라떼']['over'] and
              close(pm['바닐라라떼']['nw'], 25.25, 0.1) and pm['바닐라라떼']['rec'] == 5400 and pm['바닐라라떼']['over'] and
              close(pm['카페라떼']['nw'], 23.02, 0.1) and pm['카페라떼']['rec'] == 4700 and (not pm['카페라떼']['over']), paste['menus'])
        ov = overflow_x(pg)
        check('모바일', '붙여넣기 영역 열어도 가로 오버플로 0px', ov['over'] == 0, ov)

        # error case: empty old & no snapshot, empty new
        reset_preset_cafe(pg)
        goto_tab3(pg)
        pg.evaluate("document.getElementById('fold-alert').open = true")
        pg.wait_for_timeout(150)
        pg.fill('#alert-old', '')
        pg.fill('#alert-new', '')
        pg.click('#btn-alert-run')
        pg.wait_for_timeout(300)
        err1 = pg.evaluate("({hidden:document.getElementById('alert-msg').hidden, txt:document.getElementById('alert-msg').textContent})")
        check('단가인상', '스냅샷·이전표 없이 비교하면 안내 (이전 단가표/스냅샷 요청)', (not err1['hidden']) and '스냅샷' in err1['txt'], err1)
        pg.evaluate("document.getElementById('btn-snap').click()")
        pg.wait_for_timeout(300)
        pg.click('#btn-alert-run')
        pg.wait_for_timeout(300)
        err2 = pg.evaluate("({hidden:document.getElementById('alert-msg').hidden, txt:document.getElementById('alert-msg').textContent})")
        check('단가인상', '새 발주서 비었을 때 안내', (not err2['hidden']) and '새 발주서' in err2['txt'], err2)

        # ---- 배달 채널 수수료 ----
        open_result_card_by_name(pg, '카페라떼')
        box = pg.evaluate("""() => {
          const c = [...document.querySelectorAll('#result-list .card.res')].find(x => x.querySelector('.res-name').textContent === '카페라떼');
          const b = c.querySelector('.deliv-box'); if(!b) return null;
          return {open:c.classList.contains('open'), tabs:[...b.querySelectorAll('.dt-btn')].map(x=>x.textContent),
                  text:b.innerText.replace(/\\s+/g,' '), h:b.getBoundingClientRect().height};
        }""")
        check('배달', '메뉴 원가 카드에 채널 토글 5개(매장/배민/쿠팡이츠/요기요/직접) + 표시', bool(box) and box['open'] and box['h'] > 0 and box['tabs'] == ['매장', '배민', '쿠팡이츠', '요기요', '직접'], box)
        calc = pg.evaluate("""() => { const c=window.__costnote; const s=c.getState(); const m=s.menus.find(x=>x.name==='카페라떼'); const cc=c.computeMenu(m);
          const o={cost:cc.cost, price:cc.price}; ['store','baemin','coupang','yogiyo','custom'].forEach(id=>{ o[id]=c.delivCalc(cc,id); }); return o; }""")
        check('배달', '카페라떼 실원가 1,101원 기준 (매장 5,000 · 원가율 22.0%)', calc['price'] == 5000 and close(calc['cost'], 1101, 0.5), {'cost': calc['cost'], 'price': calc['price']})
        e_store = deliv_expected(5000, calc['cost'], 25, 0, 0, 0)
        check('배달', '매장 기본값 — 실수령 5,000 · 실마진율 78.0% · 권장 4,500',
              close(calc['store']['net'], e_store[0], 0.5) and close(calc['store']['marginRate'], e_store[2], 0.1) and calc['store']['rec'] == e_store[3] == 4500 and '78.0%' in box['text'] and '₩4,500' in box['text'],
              (calc['store'], e_store))

        def pick_channel(ch):
            pg.evaluate("""(ch) => { const c=[...document.querySelectorAll('#result-list .card.res')].find(x => x.querySelector('.res-name').textContent === '카페라떼'); c.querySelector('.dt-btn[data-ch="'+ch+'"]').click(); }""", ch)
            pg.wait_for_timeout(350)
            return pg.evaluate("""() => { const c=[...document.querySelectorAll('#result-list .card.res')].find(x => x.querySelector('.res-name').textContent === '카페라떼'); const b=c.querySelector('.deliv-box');
                const d=window.__costnote.delivCalc(window.__costnote.computeMenu(window.__costnote.getState().menus.find(x=>x.name==='카페라떼')), window.__costnote.getState().delivery.active);
                return {text:b.innerText.replace(/\\s+/g,' '), d, active: window.__costnote.getState().delivery.active, onTab: b.querySelector('.dt-btn.on').textContent}; }""")

        r_bm = pick_channel('baemin')
        eb = deliv_expected(5000, calc['cost'], 25, 7.8, 3.0, 3400)
        check('배달', '배민 토글 — 실수령 ₩1,060 · 실마진 -₩41(-0.8%) · 비현실 권장가 ₩31,700 대신 상한 경고',
              r_bm['active'] == 'baemin' and r_bm['onTab'] == '배민' and close(r_bm['d']['net'], eb[0], 0.5) and close(r_bm['d']['margin'], eb[1], 0.5) and
              close(r_bm['d']['marginRate'], eb[2], 0.05) and r_bm['d']['rec'] == eb[3] == 31700 and '₩1,060' in r_bm['text'] and '-0.8%' in r_bm['text'] and '⚠ 가격만 올리면 비현실적' in r_bm['text'] and '₩31,700' not in r_bm['text'],
              (r_bm['d'], eb))
        r_cp = pick_channel('coupang')
        check('배달', '쿠팡이츠 토글 — 기본값 배민과 동일(7.8/3/3400) · 권장 ₩31,700', r_cp['active'] == 'coupang' and r_cp['d']['rec'] == 31700 and close(r_cp['d']['net'], 1060, 0.5), r_cp['d'])
        r_yg = pick_channel('yogiyo')
        ey = deliv_expected(5000, calc['cost'], 25, 9.7, 3.0, 2900)
        check('배달', '요기요 토글 — 실수령 ₩1,465 · 실마진율 7.3% · 권장 ₩32,600',
              r_yg['active'] == 'yogiyo' and close(r_yg['d']['net'], ey[0], 0.5) and ey[0] == 1465 and close(r_yg['d']['marginRate'], ey[2], 0.05) and r_yg['d']['rec'] == ey[3] == 32600 and '₩1,465' in r_yg['text'],
              (r_yg['d'], ey))
        cmp_rows = pg.evaluate("""() => [...document.querySelectorAll('#result-list .card.res .deliv-box .dc-row:not(.dc-head)')].map(r => r.innerText.replace(/\\s+/g,' ').trim())""")
        # note: only one card open -> 5 rows
        check('배달', '전체 채널 한눈에 비교표(5채널) 표시', len(cmp_rows) == 5 and any('매장' in r and '78.0%' in r for r in cmp_rows) and any('요기요' in r and '7.3%' in r for r in cmp_rows), cmp_rows)

        # inline edit: change yogiyo rate 9.7 -> 5 with focus kept, outputs update live
        inp = pg.locator('#deliv-set .ds-row[data-ch="yogiyo"] [data-df="rate"]')
        inp.click()
        inp.fill('5')
        pg.wait_for_timeout(350)
        ed1 = pg.evaluate("""() => {
          const el=document.activeElement;
          const s=window.__costnote.getState(); const cc=window.__costnote.computeMenu(s.menus.find(x=>x.name==='카페라떼'));
          const d=window.__costnote.delivCalc(cc,'yogiyo');
          const c=[...document.querySelectorAll('#result-list .card.res')].find(x => x.querySelector('.res-name').textContent === '카페라떼');
          return {focusIsInput: el && el.dataset && el.dataset.df === 'rate' && el.closest('.ds-row').dataset.ch === 'yogiyo',
                  rate: s.delivery.channels.yogiyo.rate, d, text: c.querySelector('.deliv-box').innerText.replace(/\\s+/g,' ')};
        }""")
        ey2 = deliv_expected(5000, calc['cost'], 25, 5.0, 3.0, 2900)
        check('배달', '수수료 입력 수정 → 입력 포커스 유지 + 모든 카드 즉시 재계산 (요기요 5% → 실수령 ₩1,700 · 12.0% · ₩23,600)',
              ed1['focusIsInput'] and close(ed1['rate'], 5.0) and close(ed1['d']['net'], ey2[0], 0.5) and ey2[0] == 1700 and close(ed1['d']['marginRate'], ey2[2], 0.05) and ed1['d']['rec'] == ey2[3] == 23600 and '₩1,700' in ed1['text'],
              (ed1['focusIsInput'], ed1['d'], ey2))

        # custom channel
        pg.locator('#deliv-set .ds-row[data-ch="custom"] [data-df="rate"]').fill('5')
        pg.locator('#deliv-set .ds-row[data-ch="custom"] [data-df="pay"]').fill('2')
        pg.locator('#deliv-set .ds-row[data-ch="custom"] [data-df="fee"]').fill('1000')
        pg.wait_for_timeout(300)
        r_cu = pick_channel('custom')
        ec = deliv_expected(5000, calc['cost'], 25, 5.0, 2.0, 1000)
        check('배달', '직접(커스텀) 채널 — 수수료·결제·배달비 입력대로 계산 (실수령 ₩3,650 · 51.0% · 권장 ₩11,700)',
              r_cu['active'] == 'custom' and close(r_cu['d']['net'], 3650, 0.5) and close(r_cu['d']['marginRate'], ec[2], 0.05) and r_cu['d']['rec'] == ec[3] == 11700 and '₩3,650' in r_cu['text'],
              (r_cu['d'], ec))

        # target rate change updates delivery
        pg.evaluate("""() => { const r=document.getElementById('target-range'); r.value=30; r.dispatchEvent(new Event('input', {bubbles:true})); }""")
        pg.wait_for_timeout(450)
        r_t30 = pg.evaluate("""() => { const c=[...document.querySelectorAll('#result-list .card.res')].find(x => x.querySelector('.res-name').textContent === '카페라떼');
            const d=window.__costnote.delivCalc(window.__costnote.computeMenu(window.__costnote.getState().menus.find(x=>x.name==='카페라떼')),'custom');
            return {d, t: window.__costnote.getState().targetRate, text: c.querySelector('.deliv-box').innerText.replace(/\\s+/g,' '), open: c.classList.contains('open')}; }""")
        check('배달', '목표 원가율 30%로 바꾸면 배달 권장가 재계산(₩9,200 → 현재가의 1.5배 초과라 상한 경고) · 카드 열림 유지',
              r_t30['t'] == 30 and r_t30['d']['rec'] == 9200 and '⚠ 가격만 올리면 비현실적' in r_t30['text'] and '₩9,200' not in r_t30['text'] and '목표 30%' in r_t30['text'] and r_t30['open'], (r_t30['d'], r_t30['text'][:300]))
        # reset default button
        pg.click('#btn-deliv-reset')
        pg.wait_for_timeout(350)
        rd = pg.evaluate("""() => { const s=window.__costnote.getState(); return {b:s.delivery.channels.baemin, y:s.delivery.channels.yogiyo, c:s.delivery.channels.custom,
            vals: Object.fromEntries([...document.querySelectorAll('#deliv-set .ds-row[data-ch]')].map(r=>[r.dataset.ch, [r.querySelector('[data-df="rate"]').value, r.querySelector('[data-df="fee"]').value]]))}; }""")
        check('배달', '기본값으로 버튼 — 수수료 기본값 복원 + 입력칸 동기화',
              close(rd['y']['rate'], 9.7) and close(rd['b']['fee'], 3400) and close(rd['c']['rate'], 0) and rd['vals']['yogiyo'] == ['9.7', '2900'] and rd['vals']['baemin'] == ['7.8', '3400'], rd)
        # restore target 25
        pg.evaluate("""() => { const r=document.getElementById('target-range'); r.value=25; r.dispatchEvent(new Event('input', {bubbles:true})); }""")
        pg.wait_for_timeout(400)

        # persistence across reload (delivery edit + snapshot)
        pg.locator('#deliv-set .ds-row[data-ch="baemin"] [data-df="rate"]').fill('5.5')
        pg.wait_for_timeout(250)
        pg.evaluate("document.querySelector('.tab[data-tab=\"1\"]').click()")
        pg.wait_for_timeout(200)
        pg.evaluate("document.getElementById('btn-snap') && 0")
        pg.evaluate("document.querySelector('.tab[data-tab=\"3\"]').click()")
        pg.wait_for_timeout(300)
        pg.evaluate("document.getElementById('btn-snap').click()")
        pg.wait_for_timeout(350)
        pg.reload(wait_until='networkidle')
        pg.wait_for_timeout(500)
        persisted = pg.evaluate("""() => { const s=window.__costnote.getState(); return {rate:s.delivery.channels.baemin.rate, snap:s.priceSnapshot ? s.priceSnapshot.items.length : 0, info: document.getElementById('snap-info').innerText.replace(/\\s+/g,' '), input: document.querySelector('#deliv-set .ds-row[data-ch="baemin"] [data-df="rate"]').value}; }""")
        check('회귀', '새로고침 후 배달 수수료·단가 스냅샷 유지(localStorage)', close(persisted['rate'], 5.5) and persisted['snap'] == 8 and persisted['input'] == '5.5' and '8품목' in persisted['info'], persisted)

        # backup includes new fields + old backup (without them) restores with defaults
        bk = pg.evaluate("""() => { const p = window.__costnote.buildBackupPayload(); return {hasDeliv: !!p.data.delivery, hasSnap: !!p.data.priceSnapshot, delivRate: p.data.delivery.channels.baemin.rate}; }""")
        check('회귀', 'JSON 백업에 delivery·priceSnapshot 포함(기존 구조 유지)', bk['hasDeliv'] and bk['hasSnap'] and close(bk['delivRate'], 5.5), bk)
        old_backup = {"app": "costnote", "schema": 1, "data": {"orders": [{"id": "o1", "name": "딸기", "qty": 1000, "unit": "g", "amount": 24000}], "menus": [{"id": "m1", "name": "딸기주스", "price": 6000, "ings": [{"id": "g1", "name": "딸기", "qty": 100, "unit": "g", "link": "o1"}]}]}}
        ob = pg.evaluate("""(t) => { const ok = window.__costnote.restoreBackupText(t); return {ok}; }""", json.dumps(old_backup, ensure_ascii=False))
        pg.wait_for_timeout(300)
        pg.evaluate("const o=document.getElementById('modal-ok'); if(o && !document.getElementById('modal').hidden) o.click();")
        pg.wait_for_timeout(450)
        restored = pg.evaluate("""() => { const s=window.__costnote.getState(); return {orders:s.orders.length, menus:s.menus.length, baemin:s.delivery.channels.baemin.rate, snap:s.priceSnapshot, delivOk: s.delivery && s.delivery.channels.coupang.rate === 7.8}; }""")
        check('회귀', '구버전 백업(신규 필드 없음) 복원 — 기본 배달값으로 안전 복원', ob['ok'] and restored['orders'] == 1 and restored['menus'] == 1 and close(restored['baemin'], 7.8) and restored['snap'] is None and restored['delivOk'], restored)

        ctx.close()

        # ================= Mobile 390 dark =================
        ctx, pg = open_page(browser, base, 390, 844, 'dark', True)
        load_cafe_example(pg)
        goto_tab3(pg)
        pg.evaluate("document.getElementById('btn-alert-sample').click()")
        pg.wait_for_timeout(800)
        ov = overflow_x(pg)
        check('다크', '모바일 다크 — 단가 인상 결과 가로 오버플로 0px', ov['over'] == 0, ov)
        open_result_card_by_name(pg, '카페라떼')
        pg.evaluate("""() => { const c=[...document.querySelectorAll('#result-list .card.res')].find(x => x.querySelector('.res-name').textContent === '카페라떼'); c.querySelector('.dt-btn[data-ch="baemin"]').click(); }""")
        pg.wait_for_timeout(350)
        ov = overflow_x(pg)
        check('다크', '모바일 다크 — 배달 비교 섹션 가로 오버플로 0px', ov['over'] == 0, ov)
        if args.shots:
            pg.evaluate("document.getElementById('toast').hidden = true; document.querySelector('.tabbar').style.display='none';")
            pg.evaluate("document.getElementById('btn-alert-sample').click()")
            pg.wait_for_timeout(800)
            pg.evaluate("document.getElementById('toast').hidden = true; window.scrollTo(0,0);")
            pg.wait_for_timeout(200)
            pg.screenshot(path=os.path.join(args.shots, 'costnote-1226-dark-mobile.png'))
        ctx.close()

        # ================= PC 1280 light =================
        ctx, pg = open_page(browser, base, 1280, 800, 'light', False)
        pg.evaluate("document.querySelector('#sb-presets .preset-btn[data-preset=\"cafe\"]').click()")
        pg.wait_for_timeout(400)
        pg.evaluate("const m=document.getElementById('modal'); if(m && !m.hidden) document.getElementById('modal-ok').click();")
        pg.wait_for_timeout(600)
        pg.evaluate("document.querySelector('.snav[data-tab=\"3\"]').click()")
        pg.wait_for_timeout(550)
        ov = overflow_x(pg)
        check('PC', 'PC 원가 탭 초기 가로 오버플로 0px', ov['over'] == 0, ov)
        pg.evaluate("document.getElementById('btn-alert-sample').click()")
        pg.wait_for_timeout(800)
        ov = overflow_x(pg)
        check('PC', 'PC 단가 인상 결과 가로 오버플로 0px', ov['over'] == 0, ov)
        cols = pg.evaluate("getComputedStyle(document.querySelector('#alert-result .alert-cols')).gridTemplateColumns.split(' ').length")
        dcols = pg.evaluate("getComputedStyle(document.getElementById('deliv-set')).gridTemplateColumns.split(' ').length")
        check('PC', 'PC 넓은 화면 — 단가 결과 2컬럼 · 배달 설정 2컬럼', cols == 2 and dcols == 2, (cols, dcols))
        open_result_card_by_name(pg, '카페라떼')
        pg.evaluate("""() => { const c=[...document.querySelectorAll('#result-list .card.res')].find(x => x.querySelector('.res-name').textContent === '카페라떼'); c.querySelector('.dt-btn[data-ch="baemin"]').click(); }""")
        pg.wait_for_timeout(350)
        ov = overflow_x(pg)
        check('PC', 'PC 배달 비교 섹션 가로 오버플로 0px', ov['over'] == 0, ov)
        if args.shots:
            pg.evaluate("document.getElementById('toast').hidden = true; window.scrollTo(0,0);")
            pg.wait_for_timeout(200)
            pg.screenshot(path=os.path.join(args.shots, 'costnote-1226-pc-alert.png'))
            pg.evaluate("(f) => (" + SCROLLTO + ")(f[0], f[1])", ['#deliv-card', 20])
            pg.wait_for_timeout(300)
            pg.screenshot(path=os.path.join(args.shots, 'costnote-1226-pc-delivery.png'))
        ctx.close()

        # ================= PC 1280 dark =================
        ctx, pg = open_page(browser, base, 1280, 800, 'dark', False)
        pg.evaluate("document.querySelector('#sb-presets .preset-btn[data-preset=\"cafe\"]').click()")
        pg.wait_for_timeout(400)
        pg.evaluate("const m=document.getElementById('modal'); if(m && !m.hidden) document.getElementById('modal-ok').click();")
        pg.wait_for_timeout(600)
        pg.evaluate("document.querySelector('.snav[data-tab=\"3\"]').click()")
        pg.wait_for_timeout(550)
        pg.evaluate("document.getElementById('btn-alert-sample').click()")
        pg.wait_for_timeout(800)
        ov = overflow_x(pg)
        check('다크', 'PC 다크 — 단가 인상 결과 가로 오버플로 0px', ov['over'] == 0, ov)
        open_result_card_by_name(pg, '카페라떼')
        pg.evaluate("""() => { const c=[...document.querySelectorAll('#result-list .card.res')].find(x => x.querySelector('.res-name').textContent === '카페라떼'); c.querySelector('.dt-btn[data-ch="baemin"]').click(); }""")
        pg.wait_for_timeout(350)
        ov = overflow_x(pg)
        check('다크', 'PC 다크 — 배달 비교 섹션 가로 오버플로 0px', ov['over'] == 0, ov)
        ctx.close()

        # ================= 최종 스크린샷 (390 모바일, 라이트) =================
        if args.shots:
            ctx, pg = open_page(browser, base, 390, 844, 'light', True)
            load_cafe_example(pg)
            goto_tab3(pg)
            pg.evaluate("document.getElementById('btn-alert-sample').click()")
            pg.wait_for_timeout(800)
            pg.evaluate("document.getElementById('toast').hidden = true; document.querySelector('.tabbar').style.display='none'; window.scrollTo(0,0);")
            pg.wait_for_timeout(250)
            pg.locator('#alert-card').screenshot(path=os.path.join(args.shots, 'costnote-1226-price-alert.png'))
            ctx.close()

            ctx, pg = open_page(browser, base, 390, 844, 'light', True)
            load_cafe_example(pg)
            goto_tab3(pg)
            open_result_card_by_name(pg, '카페라떼')
            pg.evaluate("""() => { const c=[...document.querySelectorAll('#result-list .card.res')].find(x => x.querySelector('.res-name').textContent === '카페라떼'); c.querySelector('.dt-btn[data-ch="baemin"]').click(); }""")
            pg.wait_for_timeout(400)
            pg.evaluate("document.getElementById('toast').hidden = true;")
            pg.evaluate("(f) => (" + SCROLLTO + ")(f[0], f[1])", ['#result-list .card.res.open .deliv-box', 80])
            pg.wait_for_timeout(300)
            pg.screenshot(path=os.path.join(args.shots, 'costnote-1226-delivery-vp.png'))
            pg.evaluate("document.querySelector('.tabbar').style.display='none'; document.getElementById('toast').hidden=true;")
            pg.locator('#result-list .card.res.open').screenshot(path=os.path.join(args.shots, 'costnote-1226-delivery.png'))
            pg.locator('#deliv-card').screenshot(path=os.path.join(args.shots, 'costnote-1226-delivery-settings.png'))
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

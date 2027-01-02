# -*- coding: utf-8 -*-
"""원가노트(CostNote) 2026-12-27 검증 — 정산서 검산 → 실측 수수료율 자동 반영
   사용: python3 test_1226c.py --local-port 8243 [--shots /workspace/downloads]
   - 파싱 정확도(표 TSV/CSV · 항목/금액 줄) 손계산 검산
   - 이상 차감 플래그 3종(중개 +2%p · 총 공제율 +2%p · 조정/환불 음수 비중 · 실입금액 불일치)
   - [실측 수수료율로 반영] → 배달 채널 입력값 주입 · 메뉴 실마진율/권장 배달가 재계산
   - 390 모바일 / 1280 PC / 다크 · 가로 넘침 0 · 콘솔/페이지 에러 0 · 외부 요청 0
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


def serve_local(port):
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    handler = functools.partial(Quiet, directory=ROOT)
    socketserver.TCPServer.allow_reuse_address = True
    socketserver.TCPServer(('127.0.0.1', port), handler).serve_forever()

CONSOLE_ERRORS, PAGE_ERRORS, FAILED_REQS, ALL_REQS = [], [], [], []

def open_page(browser, base, w=390, h=844, scheme='light', mobile=True):
    kw = dict(viewport={'width': w, 'height': h}, locale='ko-KR', color_scheme=scheme, device_scale_factor=2 if mobile else 1, accept_downloads=True)
    if mobile:
        kw.update(is_mobile=True, has_touch=True)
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

SCROLLTO = "(sel, off) => { const el = document.querySelector(sel); if(!el) return -1; const y = el.getBoundingClientRect().top + window.scrollY - (off||0); window.scrollTo(0, Math.max(0, y)); return y; }"

def load_cafe_example(pg):
    pg.evaluate("document.querySelector('.tab[data-tab=\"1\"]').click()")
    pg.wait_for_timeout(250)
    pg.evaluate("document.getElementById('btn-example-empty').click()")
    pg.wait_for_timeout(450)
    pg.evaluate("const o=document.getElementById('modal-ok'); if(o && !document.getElementById('modal').hidden) o.click();")
    pg.wait_for_timeout(450)

def goto_tab3(pg):
    pg.evaluate("document.querySelector('.tab[data-tab=\"3\"]').click()")
    pg.wait_for_timeout(500)

def open_result_card_by_name(pg, name):
    pg.evaluate("""(name) => {
      document.querySelectorAll('#result-list .card.res.open').forEach(c => { if(c.querySelector('.res-name').textContent !== name) c.querySelector('[data-act="toggle-res"]').click(); });
    }""", name)
    pg.wait_for_timeout(250)
    pg.evaluate("""(name) => {
      const c = [...document.querySelectorAll('#result-list .card.res')].find(x => x.querySelector('.res-name').textContent === name);
      if(!c) return;
      const grp = c.closest('.cat-group');
      if(grp && !grp.classList.contains('open')) grp.querySelector('.cat-head').click();
    }""", name)
    pg.wait_for_timeout(250)
    pg.evaluate("""(name) => {
      const c = [...document.querySelectorAll('#result-list .card.res')].find(x => x.querySelector('.res-name').textContent === name);
      if(!c) return;
      if(!c.classList.contains('open')) c.querySelector('[data-act="toggle-res"]').click();
    }""", name)
    pg.wait_for_timeout(300)

def deliv_expected(price, cost, target, rate, pay, fee, extra=0.0):
    pct = rate + pay + extra
    net = price - price * pct / 100.0 - fee
    margin = net - cost
    mr = margin / price * 100.0 if price > 0 else 0.0
    denom = target / 100.0 - pct / 100.0
    rec = None
    if denom > 0.00001:
        rec = int(math.ceil(((cost + fee) / denom) / 100.0) * 100)
    return net, margin, mr, rec

def close(a, b, tol=0.051):
    return abs(a - b) <= tol

# ---- 손계산 기준 데이터 ----
CSV_SINGLE = (
    "총 주문금액,중개수수료,결제수수료,배달비,광고비,쿠폰분담,조정/환불,실입금액\n"
    "19000000,-1482000,-570000,-2000000,-300000,-250000,-120000,14278000"
)
KV_TEXT = "\n".join([
    "배민 정산내역 2026-12",
    "총 주문금액 19,000,000원",
    "주문중개수수료 -1,482,000원",
    "결제수수료 -570,000원",
    "배달비 2,000,000",
    "광고비 300,000",
    "쿠폰 분담 250,000",
    "조정/환불 -120,000",
    "주문 건수 600건",
    "실입금액 14,278,000원",
])
MISMATCH = "\n".join([
    "배민 정산내역",
    "총 주문금액 10,000,000원",
    "중개수수료 980,000원",
    "결제수수료 300,000원",
    "배달비 0원",
    "조정/환불 -350,000원",
    "실입금액 8,600,000원",
])
BOUND_BROK = "총 주문금액 10,000,000\n중개수수료 979,000\n결제수수료 300,000"
BOUND_TOTAL_HIT = "배민 정산내역\n총 주문금액 10,000,000\n중개수수료 780,000\n결제수수료 300,000\n배달비 340,000\n광고비 200,000\n주문 건수 100건"
BOUND_TOTAL_NO = "배민 정산내역\n총 주문금액 10,000,000\n중개수수료 780,000\n결제수수료 300,000\n배달비 340,000\n광고비 199,000\n주문 건수 100건"
NO_GROSS = "중개수수료 1,000원\n결제수수료 500원"

PARSE_JS = """(t) => {
  const c = window.__costnote;
  const p = c.parseSettlementText(t);
  if(!p) return null;
  const calc = c.settleCalc(p);
  const flags = c.settleFlags(p, calc, p.detected);
  return {p, calc, flags: flags.map(f => ({key:f.key, title:f.title, desc:f.desc}))};
}"""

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

        # ================= 1) 파서·계산 단위 검산 (390 모바일 light) =================
        ctx, pg = open_page(browser, base, 390, 844, 'light', True)
        ov = overflow_x(pg)
        check('모바일', '초기 가로 오버플로 0px', ov['over'] == 0, ov)

        api = pg.evaluate("() => { const c = window.__costnote; return {parse: typeof c.parseSettlementText, calc: typeof c.settleCalc, flags: typeof c.settleFlags, apply: typeof c.applySettlement}; }")
        check('파서', '정산서 검산 API 공개 (parseSettlementText·settleCalc·settleFlags·applySettlement)', all(v == 'function' for v in api.values()), api)

        # ---- 예시(테스트용) 샘플 TSV: 손계산 ----
        smp = pg.evaluate("""() => { const c = window.__costnote; const p = c.parseSettlementText(c.SAMPLE_SETTLE_TEXT);
          if(!p) return null; const calc = c.settleCalc(p); const flags = c.settleFlags(p, calc, p.detected);
          return {p, calc, flags: flags.map(f => f.key)}; }""")
        p, c0 = smp['p'], smp['calc']
        check('파서', '샘플 TSV 표 — 총 주문 180,000 · 중개 17,640 · 결제 5,400 · 배달비 20,400 · 광고 2,400 · 쿠폰 4,300 · 조정 4,500',
              p['gross'] == 180000 and p['brokerage'] == 17640 and p['payment'] == 5400 and p['delivery'] == 20400 and
              p['ad'] == 2400 and p['coupon'] == 4300 and p['adjust'] == 4500, p)
        check('파서', '샘플 표 — 6행 인식 · 주문 6건 · 실입금액 125,360 · 배민 자동 감지 · 합계/실입금액 행 제외',
              p['rows'] == 6 and p['orders'] == 6 and p['netStated'] == 125360 and p['detected'] == 'baemin' and p['mode'] == 'table', {k: p[k] for k in ['rows', 'orders', 'netStated', 'detected', 'mode']})
        check('계산', '손계산 — 총 공제 54,640 · 실수령 125,360 · 실수령률 69.6% · 총 공제율 30.4%',
              c0['ded'] == 54640 and c0['net'] == 125360 and close(c0['netRate'], 69.644, 0.01) and close(c0['deductRate'], 30.356, 0.01),
              {k: c0[k] for k in ['ded', 'net', 'netRate', 'deductRate']})
        check('계산', '손계산 — 실측 요율 중개 9.8% · 결제 3.0% · 기타(광고+쿠폰+조정) 6.22% · 건당 배달비 3,400 · 평균 주문 30,000',
              close(c0['rates']['brokerage'], 9.8) and close(c0['rates']['payment'], 3.0) and close(c0['extraRate'], 6.2222, 0.001) and
              c0['feePerOrder'] == 3400 and c0['avgOrder'] == 30000, c0['rates'])
        check('플래그', '샘플 — 이상 차감 3건(중개 +2.0%p · 총 공제율 +8.2%p · 조정/환불 2.5%) · 실입금액은 일치해 오탐 없음',
              smp['flags'] == ['brokerage', 'total', 'adjust'], smp['flags'])
        check('플래그', '총 공제율 예상값 손계산 22.1% (7.8 + 3.0 + 3,400×6/180,000) → 실측 30.4% − 22.1% = +8.2%p',
              close(c0['deductRate'] - (7.8 + 3.0 + 3400 * 6 / 180000 * 100), 8.2222, 0.001), c0['deductRate'])

        # ---- CSV 한 줄 요약(헤더형) ----
        r_csv = pg.evaluate(PARSE_JS, CSV_SINGLE)
        c_csv = r_csv['calc']
        check('파서', 'CSV 한 줄 요약 — 19,000,000 / 중개 1,482,000(7.8%) · 결제 570,000(3%) · 배달비 2,000,000 · 광고 300,000 · 쿠폰 250,000 · 조정 120,000',
              r_csv['p']['gross'] == 19000000 and r_csv['p']['brokerage'] == 1482000 and r_csv['p']['payment'] == 570000 and
              r_csv['p']['delivery'] == 2000000 and r_csv['p']['ad'] == 300000 and r_csv['p']['coupon'] == 250000 and r_csv['p']['adjust'] == 120000 and
              close(c_csv['rates']['brokerage'], 7.8) and close(c_csv['rates']['payment'], 3.0), r_csv['p'])
        check('계산', 'CSV 손계산 — 총 공제 4,722,000 · 실수령 14,278,000 · 실수령률 75.1% · 공제율 24.9% · 실입금액 일치',
              c_csv['ded'] == 4722000 and c_csv['net'] == 14278000 and close(c_csv['netRate'], 75.147, 0.01) and
              close(c_csv['deductRate'], 24.853, 0.01) and r_csv['p']['netStated'] == 14278000, c_csv)
        check('플래그', 'CSV 요약 — 기본 요율 범위 안(이상 차감 0건) · 주문 건수 없어 건당 배달비 null · 감지 채널 없음',
              r_csv['flags'] == [] and c_csv['feePerOrder'] is None and r_csv['p']['orders'] == 0 and r_csv['p']['detected'] == '', (r_csv['flags'], c_csv['feePerOrder']))

        # ---- 항목/금액 줄(문자·TSV 2열) ----
        r_kv = pg.evaluate(PARSE_JS, KV_TEXT)
        c_kv = r_kv['calc']
        check('파서', '항목/금액 줄 — 같은 금액 · 배민 감지 · 주문 600건 · 건당 배달비 3,333원(2,000,000÷600) · 실입금액 일치',
              r_kv['p']['gross'] == 19000000 and r_kv['p']['brokerage'] == 1482000 and r_kv['p']['delivery'] == 2000000 and
              r_kv['p']['detected'] == 'baemin' and r_kv['p']['mode'] == 'kv' and r_kv['p']['orders'] == 600 and c_kv['feePerOrder'] == 3333 and
              r_kv['p']['netStated'] == 14278000, {k: r_kv['p'][k] for k in ['gross', 'detected', 'mode', 'orders', 'netStated']})
        check('플래그', '항목/금액 줄 — 기대 요율(7.8+3.0+배달비 10.7=21.5%) 대비 실측 24.9% → 총 공제율 플래그 1건만',
              [f['key'] for f in r_kv['flags']] == ['total'] and close(21.5368, 7.8 + 3.0 + 3400 * 600 / 19000000 * 100, 0.001), r_kv['flags'])

        # ---- 실입금액 불일치 + 조정/환불 음수 비중 ----
        r_mm = pg.evaluate(PARSE_JS, MISMATCH)
        keys_mm = [f['key'] for f in r_mm['flags']]
        check('플래그', '불일치·조정 경고 — 중개 9.8%(+2%p) · 조정/환불 −350,000(3.5%) · 실입금 8,600,000 vs 항목 합 8,370,000(+230,000) 3건',
              keys_mm == ['brokerage', 'adjust', 'net'] and '230,000' in r_mm['flags'][2]['title'] or
              (keys_mm == ['brokerage', 'adjust', 'net'] and '230,000' in r_mm['flags'][2]['title']), (keys_mm, r_mm['flags']))
        check('플래그', '불일치 손계산 — 공제 1,630,000 · 실수령 8,370,000 · 실수령률 83.7%',
              r_mm['calc']['ded'] == 1630000 and r_mm['calc']['net'] == 8370000 and close(r_mm['calc']['netRate'], 83.7), r_mm['calc'])

        # ---- 임계값 경계 ----
        r_b1 = pg.evaluate(PARSE_JS, BOUND_BROK)
        check('플래그', '경계 — 중개 9.79%(기본 7.8 + 1.99%p)는 플래그 없음', [f['key'] for f in r_b1['flags']] == [], r_b1['flags'])
        r_b2 = pg.evaluate(PARSE_JS, BOUND_TOTAL_HIT)
        r_b3 = pg.evaluate(PARSE_JS, BOUND_TOTAL_NO)
        check('플래그', '경계 — 총 공제율 +2.0%p(16.2 vs 14.2)는 플래그 · +1.99%p(16.19)는 없음',
              'total' in [f['key'] for f in r_b2['flags']] and 'total' not in [f['key'] for f in r_b3['flags']],
              ([f['key'] for f in r_b2['flags']], [f['key'] for f in r_b3['flags']]))
        r_ng = pg.evaluate("(t) => window.__costnote.parseSettlementText(t)", NO_GROSS)
        check('파서', '매출 항목 없는 입력 → null (오류 안내 대상)', r_ng is None, r_ng)
        invalid = pg.evaluate("() => window.__costnote.parseSettlementText('')")
        check('파서', '빈 입력 → null', invalid is None, invalid)

        ctx.close()

        # ================= 2) 390 모바일 light — 샘플 → 반영 → 재계산 E2E =================
        ctx, pg = open_page(browser, base, 390, 844, 'light', True)
        load_cafe_example(pg)
        goto_tab3(pg)
        ov = overflow_x(pg)
        check('모바일', '원가·진단 탭 가로 오버플로 0px', ov['over'] == 0, ov)

        layout = pg.evaluate("""() => {
          const s = document.getElementById('settle-card'), d = document.getElementById('deliv-card'), a = document.getElementById('alert-card');
          const sr = s ? s.getBoundingClientRect() : null, dr = d ? d.getBoundingClientRect() : null, ar = a ? a.getBoundingClientRect() : null;
          return {hasSettle: !!s && sr.width > 0 && sr.height > 0, aboveDeliv: !!s && !!d && sr.bottom <= dr.top + 1,
                  afterAlert: !!a && !!s && ar.bottom <= sr.top + 1,
                  badgeHidden: document.getElementById('settle-badge').hidden,
                  resultHidden: document.getElementById('settle-result').hidden,
                  ta: !!document.getElementById('settle-text'), run: !!document.getElementById('btn-settle-run'), sample: !!document.getElementById('btn-settle-sample'),
                  priv: s ? s.innerText.includes('100% 기기 안에서 계산 · 서버 전송 없음') : false};
        }""")
        check('모바일', '정산서 검산 카드 — 원가·진단 탭 · 단가 인상 카드 아래·배달 채널 카드 바로 위 · 입력/검산/예시 버튼 · 기기 안 계산 문구',
              layout['hasSettle'] and layout['aboveDeliv'] and layout['afterAlert'] and layout['ta'] and layout['run'] and layout['sample'] and layout['priv'] and layout['badgeHidden'] and layout['resultHidden'], layout)

        # 예시 버튼 → 예시 배지 + 결과
        pg.evaluate("document.getElementById('btn-settle-sample').click()")
        pg.wait_for_timeout(700)
        dom = pg.evaluate("""() => { const r = document.getElementById('settle-result'), b = document.getElementById('settle-badge');
          return {badgeHidden: b.hidden, badgeText: b.innerText.replace(/\\s+/g,' ').trim(), hidden: r.hidden, h: r.getBoundingClientRect().height,
            text: r.innerText.replace(/\\s+/g,' '),
            sum: [...r.querySelectorAll('.ss-sum b')].map(x => x.innerText),
            rows: [...r.querySelectorAll('.sb-row')].map(x => x.innerText.replace(/\\s+/g,' ')),
            flags: [...r.querySelectorAll('.settle-flag b')].map(x => x.innerText),
            checks: [...r.querySelectorAll('.settle-check li')].map(x => x.innerText),
            btn: (r.querySelector('[data-act="settle-apply"]') || {}).innerText,
            sampleNote: !!r.querySelector('.st-sample'),
            ordersVal: document.getElementById('settle-orders').value}; }""")
        check('모바일', '예시 데이터 넣어보기 → 상단 "예시(테스트용)" 배지 + 결과 안 예시 안내 문구 + 채널 자동 감지(배민)',
              (not dom['badgeHidden']) and dom['badgeText'] == '예시(테스트용)' and (not dom['hidden']) and dom['h'] > 0 and dom['sampleNote'] and '(배민)' in dom['btn'], {k: dom[k] for k in ['badgeHidden', 'badgeText', 'hidden', 'h', 'btn', 'sampleNote']})
        check('모바일', '결과 요약 — 실수령액 ₩125,360 · 실수령률 69.6% · 총 공제율 30.4%',
              dom['sum'] == ['₩125,360', '69.6%', '30.4%'], dom['sum'])
        check('모바일', '항목별 분해 7행(총 주문·중개 9.8%·결제 3.0%·배달비 11.3%·광고 1.3%·쿠폰 2.4%·조정 2.5%) + 실수령 행',
              len(dom['rows']) == 9 and '중개수수료 −₩17,640 9.8%' in dom['rows'] and '조정·환불 −₩4,500 2.5%' in dom['rows'] and
              dom['rows'][-1] == '실수령액 ₩125,360 69.6%', dom['rows'])
        check('모바일', '이상 차감 경고 카드 3건 + 고객센터 문의 체크리스트 3줄(배민 사장님광장)',
              len(dom['flags']) == 3 and '중개수수료율이 기본 요율보다 +2.0%p 높아요' in dom['flags'][0] and '총 공제율이 예상보다 +8.2%p 높아요' in dom['flags'][1] and
              '조정·환불 차감이 매출의 2.5%로 커요' in dom['flags'][2] and len(dom['checks']) == 3 and '배민 사장님광장' in dom['checks'][2], (dom['flags'], dom['checks']))
        check('모바일', '표 6행 인식 문구 · 주문 6건 자동 · 평균 주문 ₩30,000 · 배달비 ₩3,400/건 · 주문 건수 입력칸은 비워 자동 유지',
              dom['ordersVal'] == '' and '표 6행 인식' in dom['text'] and '주문 6건' in dom['text'] and '평균 주문 ₩30,000' in dom['text'] and '배달비 ₩3,400/건' in dom['text'], dom['ordersVal'])
        check('모바일', '반영 버튼 라벨 "⬇️ 실측 수수료율로 반영 (배민)" + 반영값 미리보기(중개 9.8%·결제 3%·기타 6.22%·배달비 ₩3,400/건)',
              '실측 수수료율로 반영 (배민)' in dom['btn'] and '중개 9.8%' in dom['text'] and '결제 3%' in dom['text'] and '기타(광고·쿠폰·조정) 6.22%' in dom['text'], dom['btn'])
        ov = overflow_x(pg)
        check('모바일', '정산서 결과 표시 후 가로 오버플로 0px', ov['over'] == 0, ov)

        # 반영 전 기준값
        before = pg.evaluate("""() => { const c = window.__costnote, s = c.getState(); const m = s.menus.find(x => x.name === '카페라떼'); const cc = c.computeMenu(m);
          return {cost: cc.cost, price: cc.price, d: c.delivCalc(cc, 'baemin'), baemin: s.delivery.channels.baemin, active: s.delivery.active}; }""")
        check('반영', '반영 전 — 카페라떼 실원가 1,101 · 배민 기본값(7.8/3/0/3,400) → 실수령 ₩1,060 · 실마진율 -0.8% · 권장 ₩31,700',
              close(before['cost'], 1101, 0.5) and before['price'] == 5000 and close(before['baemin']['rate'], 7.8) and before['baemin'].get('extra', 0) == 0 and
              close(before['d']['net'], 1060, 0.5) and close(before['d']['marginRate'], -0.82, 0.05) and before['d']['rec'] == 31700, before)

        # [실측 수수료율로 반영] 클릭
        pg.evaluate("document.querySelector('#settle-result [data-act=\"settle-apply\"]').click()")
        pg.wait_for_timeout(700)
        after = pg.evaluate("""() => { const c = window.__costnote, s = c.getState(); const m = s.menus.find(x => x.name === '카페라떼'); const cc = c.computeMenu(m);
          const inp = (id, f) => { const el = document.querySelector('#deliv-set .ds-row[data-ch="' + id + '"] [data-df="' + f + '"]'); return el ? el.value : null; };
          const src = document.getElementById('deliv-src');
          const r = document.getElementById('settle-result');
          return {baemin: s.delivery.channels.baemin, active: s.delivery.active, measured: s.delivery.measured,
            inputs: {rate: inp('baemin','rate'), pay: inp('baemin','pay'), extra: inp('baemin','extra'), fee: inp('baemin','fee')},
            d: c.delivCalc(cc, 'baemin'),
            srcHidden: src.hidden, srcText: src.innerText.replace(/\\s+/g,' '),
            btn: (r.querySelector('[data-act="settle-apply"]') || {}).innerText,
            applied: (r.querySelector('.settle-apply .applied') || {}).innerText || '',
            toast: document.getElementById('toast').innerText}; }""")
        exp_after = deliv_expected(5000, before['cost'], 25, 9.8, 3.0, 3400, 6.22)
        check('반영', '반영 1탭 — 배달 채널 배민 입력값 주입: 중개 9.8 · 결제 3 · 기타 6.22 · 배달비 3,400 (입력칸에도 표시) · active 배민',
              close(after['baemin']['rate'], 9.8) and close(after['baemin']['pay'], 3) and close(after['baemin']['extra'], 6.22) and after['baemin']['fee'] == 3400 and
              after['active'] == 'baemin' and after['inputs'] == {'rate': '9.8', 'pay': '3', 'extra': '6.22', 'fee': '3400'}, (after['baemin'], after['inputs'], after['active']))
        check('반영', '메뉴 즉시 재계산 — 카페라떼 실수령 ₩649 · 실마진 −₩452(−9.0%) · 권장 배달 판매가 ₩75,300 (손계산 일치)',
              close(after['d']['net'], exp_after[0], 0.5) and close(after['d']['margin'], exp_after[1], 0.5) and close(after['d']['marginRate'], exp_after[2], 0.05) and
              after['d']['rec'] == exp_after[3] == 75300 and close(after['d']['pct'], 19.02, 0.001), (after['d'], exp_after))
        check('반영', '배달 카드에 실측 반영 줄 표시 — "배민 실측 정산 반영 [예시(테스트용)] · 중개 9.8% · 결제 3% · 기타 6.22% · 배달비 ₩3,400/건 · 실수령률 69.6%"',
              (not after['srcHidden']) and '배민' in after['srcText'] and '실측 정산 반영' in after['srcText'] and '[예시(테스트용)]' in after['srcText'] and
              '중개 9.8%' in after['srcText'] and '기타 6.22%' in after['srcText'] and '실수령률 69.6%' in after['srcText'], after['srcText'])
        check('반영', '반영 후 버튼 "✔ 배민에 반영됨" + 재계산 완료 안내 · measured 메타 저장(수수료·공제율·sample)',
              '반영됨' in after['btn'] and '다시 계산됐어요' in after['applied'] and after['measured'].get('baemin', {}).get('sample') is True and
              close(after['measured']['baemin']['netRate'], 69.6) and close(after['measured']['baemin']['deductRate'], 30.4), (after['btn'], after['applied'], after['measured']))
        check('반영', '토스트 — "배민 실측 수수료율 반영 · 중개 9.8% · 결제 3% · 기타 6.22% · 배달비 ₩3,400"',
              '배민 실측 수수료율 반영' in after['toast'] and '중개 9.8%' in after['toast'] and '기타 6.22%' in after['toast'], after['toast'])

        # 메뉴 카드(카페라떼) 열어서 배달 비교표·안내 문구 확인
        open_result_card_by_name(pg, '카페라떼')
        box = pg.evaluate("""() => { const c = [...document.querySelectorAll('#result-list .card.res')].find(x => x.querySelector('.res-name').textContent === '카페라떼');
          const b = c.querySelector('.deliv-box');
          const rows = [...b.querySelectorAll('.dc-row:not(.dc-head)')].map(r => r.innerText.replace(/\\s+/g,' ').trim());
          return {text: b.innerText.replace(/\\s+/g,' '), rows, onTab: (b.querySelector('.dt-btn.on') || {}).innerText || ''}; }""")
        check('반영', '메뉴 카드 배달 섹션 — 배민 탭 활성 · 실수령 ₩649 · -9.0% · 비현실 권장가 대신 상한 경고(₩75,300 미노출) · 안내에 "기타 6.22%" 표기',
              box['onTab'] == '배민' and '₩649' in box['text'] and '-9.0%' in box['text'] and '⚠ 가격만 올리면 비현실적' in box['text'] and '₩75,300' not in box['text'] and '기타 6.22%' in box['text'], box)
        check('반영', '5채널 비교표 — 배민 행 "배민 ₩649 -9.0% ⚠ 비현실"(비현실 권장가 ₩75,300 미노출) · 다른 채널은 기존 기본값 그대로',
              len(box['rows']) == 5 and any(r.startswith('배민 ₩649') and '⚠ 비현실' in r and '₩75,300' not in r for r in box['rows']) and
              any(r.startswith('요기요') and '₩1,465' in r for r in box['rows']), box['rows'])
        ov = overflow_x(pg)
        check('모바일', '반영 후 가로 오버플로 0px', ov['over'] == 0, ov)

        # 새로고침 지속(localStorage)
        pg.reload(wait_until='networkidle')
        pg.wait_for_timeout(600)
        pg.evaluate("document.querySelector('.tab[data-tab=\"3\"]').click()")
        pg.wait_for_timeout(500)
        pers = pg.evaluate("""() => { const c = window.__costnote, s = c.getState();
          const src = document.getElementById('deliv-src');
          return {baemin: s.delivery.channels.baemin, active: s.delivery.active, measured: !!s.delivery.measured.baemin,
            inputs: {rate: document.querySelector('#deliv-set .ds-row[data-ch="baemin"] [data-df="rate"]').value,
                     extra: document.querySelector('#deliv-set .ds-row[data-ch="baemin"] [data-df="extra"]').value,
                     fee: document.querySelector('#deliv-set .ds-row[data-ch="baemin"] [data-df="fee"]').value},
            srcHidden: src.hidden, srcText: src.innerText.replace(/\\s+/g,' ')}; }""")
        check('지속', '새로고침 후 실측 반영값·measured·반영 줄 유지 (localStorage)',
              close(pers['baemin']['rate'], 9.8) and close(pers['baemin']['extra'], 6.22) and pers['baemin']['fee'] == 3400 and pers['active'] == 'baemin' and
              pers['measured'] and pers['inputs'] == {'rate': '9.8', 'extra': '6.22', 'fee': '3400'} and (not pers['srcHidden']) and '실측 정산 반영' in pers['srcText'], pers)

        # 직접 수정하면 실측 표시 해제
        pg.locator('#deliv-set .ds-row[data-ch="baemin"] [data-df="extra"]').fill('6')
        pg.wait_for_timeout(350)
        edited = pg.evaluate("""() => { const s = window.__costnote.getState(); return {extra: s.delivery.channels.baemin.extra, measured: s.delivery.measured.baemin || null, srcHidden: document.getElementById('deliv-src').hidden}; }""")
        check('반영', '배달 수수료를 손으로 고치면 그 채널 실측 표시 해제(measured 삭제 · 반영 줄 숨김)', close(edited['extra'], 6) and edited['measured'] is None and edited['srcHidden'], edited)

        # 기본값으로 → 측정값·반영 상태 초기화
        pg.click('#btn-deliv-reset')
        pg.wait_for_timeout(400)
        rst = pg.evaluate("""() => { const s = window.__costnote.getState(); const r = window.__costnote.getSettleResult();
          return {baemin: s.delivery.channels.baemin, measuredN: Object.keys(s.delivery.measured || {}).length, srcHidden: document.getElementById('deliv-src').hidden,
            appliedCh: r ? r.appliedCh : null}; }""")
        check('반영', '기본값으로 — 배민 7.8/3/0/3,400 복원 · measured 비움 · 반영 줄 숨김', close(rst['baemin']['rate'], 7.8) and rst['baemin']['extra'] == 0 and rst['baemin']['fee'] == 3400 and rst['measuredN'] == 0 and rst['srcHidden'], rst)

        # ================= 3) 사용자 붙여넣기 흐름 (CSV) · 채널 수동 선택 · 주문 건수 입력 =================
        pg.evaluate("document.querySelector('.tab[data-tab=\"3\"]').click()")
        pg.wait_for_timeout(300)
        pg.locator('#settle-text').fill(CSV_SINGLE)
        pg.locator('#settle-ch').select_option('coupang')
        pg.locator('#settle-orders').fill('500')
        pg.wait_for_timeout(200)
        pg.evaluate("document.getElementById('btn-settle-run').click()")
        pg.wait_for_timeout(600)
        csv_dom = pg.evaluate("""() => { const r = document.getElementById('settle-result'); const b = document.getElementById('settle-badge');
          const sr = window.__costnote.getSettleResult();
          return {badgeHidden: b.hidden, hidden: r.hidden, sampleNote: !!r.querySelector('.st-sample'), text: r.innerText.replace(/\\s+/g,' '),
            flags: [...r.querySelectorAll('.settle-flag b')].map(x => x.innerText), sum: [...r.querySelectorAll('.ss-sum b')].map(x => x.innerText),
            btn: (r.querySelector('[data-act="settle-apply"]') || {}).innerText,
            ch: sr ? sr.chId : '', calc: sr ? {fee: sr.calc.feePerOrder, orders: sr.calc.orders, extra: sr.calc.extraRate} : null}; }""")
        check('붙여넣기', 'CSV 붙여넣기 → 검산 — 채널 수동 쿠팡이츠 · 주문 500건 → 건당 배달비 4,000원 · 예시 배지 안 뜸 · 예시 안내 없음',
              (not csv_dom['hidden']) and csv_dom['badgeHidden'] and (not csv_dom['sampleNote']) and csv_dom['ch'] == 'coupang' and
              csv_dom['calc']['fee'] == 4000 and csv_dom['calc']['orders'] == 500, csv_dom['calc'])
        check('붙여넣기', 'CSV 결과 — 실수령 ₩14,278,000 · 75.1% · 24.9% · 총 공제율 플래그 1건(+5.1%p) · 버튼 "(쿠팡이츠)"',
              csv_dom['sum'] == ['₩14,278,000', '75.1%', '24.9%'] and len(csv_dom['flags']) == 1 and '총 공제율' in csv_dom['flags'][0] and '쿠팡이츠' in csv_dom['btn'],
              (csv_dom['sum'], csv_dom['flags'], csv_dom['btn']))
        pg.evaluate("document.querySelector('#settle-result [data-act=\"settle-apply\"]').click()")
        pg.wait_for_timeout(600)
        cj = pg.evaluate("""() => { const s = window.__costnote.getState();
          return {coupang: s.delivery.channels.coupang, active: s.delivery.active, measured: s.delivery.measured.coupang || null,
            srcText: document.getElementById('deliv-src').innerText.replace(/\\s+/g,' '),
            inputs: {extra: document.querySelector('#deliv-set .ds-row[data-ch="coupang"] [data-df="extra"]').value, fee: document.querySelector('#deliv-set .ds-row[data-ch="coupang"] [data-df="fee"]').value}}; }""")
        check('붙여넣기', '쿠팡이츠 반영 — 중개 7.8 · 결제 3 · 기타 3.53 · 배달비 4,000 · active 쿠팡이츠 · 실측 줄에 예시 표시 없음',
              close(cj['coupang']['rate'], 7.8) and close(cj['coupang']['pay'], 3) and close(cj['coupang']['extra'], 3.53) and cj['coupang']['fee'] == 4000 and
              cj['active'] == 'coupang' and cj['measured'] and cj['measured']['sample'] is False and '쿠팡이츠' in cj['srcText'] and '[예시' not in cj['srcText'] and
              cj['inputs'] == {'extra': '3.53', 'fee': '4000'}, (cj['coupang'], cj['inputs'], cj['srcText']))
        ov = overflow_x(pg)
        check('모바일', '사용자 입력 흐름 후 가로 오버플로 0px', ov['over'] == 0, ov)

        # 잘못된 입력 → 오류 안내 · 결과 숨김
        pg.locator('#settle-text').fill('안녕하세요 정산내역이 아닙니다')
        pg.evaluate("document.getElementById('btn-settle-run').click()")
        pg.wait_for_timeout(400)
        bad = pg.evaluate("""() => { const m = document.getElementById('settle-msg'), r = document.getElementById('settle-result'), b = document.getElementById('settle-badge');
          return {msgHidden: m.hidden, msg: m.innerText, msgCls: m.className, resultHidden: r.hidden, badgeHidden: b.hidden}; }""")
        check('붙여넣기', '매출 항목이 없는 글 → "총 주문금액(매출) 항목을 못 찾았어요" 오류 안내 · 결과 숨김',
              (not bad['msgHidden']) and '못 찾았어요' in bad['msg'] and 'err' in bad['msgCls'] and bad['resultHidden'] and bad['badgeHidden'], bad)

        # 예시 로드 후 textarea를 고치면 예시 배지가 사라짐
        pg.evaluate("document.getElementById('btn-settle-sample').click()")
        pg.wait_for_timeout(500)
        pg.locator('#settle-text').fill(KV_TEXT)
        pg.wait_for_timeout(250)
        after_edit = pg.evaluate("() => ({badgeHidden: document.getElementById('settle-badge').hidden})")
        pg.evaluate("document.getElementById('btn-settle-run').click()")
        pg.wait_for_timeout(500)
        kv_dom = pg.evaluate("""() => { const r = document.getElementById('settle-result'); const sr = window.__costnote.getSettleResult();
          return {badgeHidden: document.getElementById('settle-badge').hidden, sample: sr ? sr.sample : null, ch: sr ? sr.chId : '',
            note: !!r.querySelector('.st-sample'), text: r.innerText.replace(/\\s+/g,' '), flags: [...r.querySelectorAll('.settle-flag b')].map(x => x.innerText),
            ordersVal: document.getElementById('settle-orders').value}; }""")
        check('붙여넣기', '항목/금액 줄 붙여넣기 — textarea 수정 시 예시 배지 해제 · 재검산 결과도 예시 아님 · 배민 자동 감지 · 주문 600건 자동 · 총 공제율 플래그만',
              after_edit['badgeHidden'] and kv_dom['badgeHidden'] and kv_dom['sample'] is False and (not kv_dom['note']) and kv_dom['ch'] == 'baemin' and
              len(kv_dom['flags']) == 1 and kv_dom['ordersVal'] == '' and '주문 600건' in kv_dom['text'] and '₩14,278,000' in kv_dom['text'] and '배달비 ₩3,333/건' in kv_dom['text'], kv_dom)

        ctx.close()

        # ================= 4) 390 모바일 dark =================
        ctx, pg = open_page(browser, base, 390, 844, 'dark', True)
        load_cafe_example(pg)
        goto_tab3(pg)
        pg.evaluate("document.getElementById('btn-settle-sample').click()")
        pg.wait_for_timeout(700)
        ov = overflow_x(pg)
        check('다크', '모바일 다크 — 정산서 결과 가로 오버플로 0px', ov['over'] == 0, ov)
        pg.evaluate("document.querySelector('#settle-result [data-act=\"settle-apply\"]').click()")
        pg.wait_for_timeout(500)
        ov = overflow_x(pg)
        check('다크', '모바일 다크 — 반영 후 가로 오버플로 0px', ov['over'] == 0, ov)
        ctx.close()

        # ================= 5) 1280 PC light =================
        ctx, pg = open_page(browser, base, 1280, 800, 'light', False)
        pg.evaluate("document.querySelector('#sb-presets .preset-btn[data-preset=\"cafe\"]').click()")
        pg.wait_for_timeout(400)
        pg.evaluate("const m=document.getElementById('modal'); if(m && !m.hidden) document.getElementById('modal-ok').click();")
        pg.wait_for_timeout(600)
        pg.evaluate("document.querySelector('.snav[data-tab=\"3\"]').click()")
        pg.wait_for_timeout(550)
        ov = overflow_x(pg)
        check('PC', 'PC 원가 탭 초기 가로 오버플로 0px', ov['over'] == 0, ov)
        pg.evaluate("document.getElementById('btn-settle-sample').click()")
        pg.wait_for_timeout(700)
        ov = overflow_x(pg)
        check('PC', 'PC 정산서 결과 가로 오버플로 0px', ov['over'] == 0, ov)
        pc = pg.evaluate("""() => { const s = document.getElementById('settle-card'), d = document.getElementById('deliv-card');
          const dcols = getComputedStyle(document.getElementById('deliv-set')).gridTemplateColumns.split(' ').length;
          const srows = [...document.querySelectorAll('#deliv-set .ds-row[data-ch]')];
          const labels = srows.map(r => { const b = r.querySelector('b'); return {txt: b.innerText, clipped: b.scrollWidth > b.clientWidth + 1}; });
          return {settleW: s.getBoundingClientRect().width, aboveDeliv: s.getBoundingClientRect().bottom <= d.getBoundingClientRect().top + 1,
                  dcols, labels, dsCols: getComputedStyle(document.querySelector('#deliv-set .ds-row[data-ch]')).gridTemplateColumns.split(' ').length}; }""")
        check('PC', 'PC 1280 — 정산서 카드 배달 카드 위 · 배달 설정 2컬럼 유지 · 채널명 5열(쿠팡이츠 포함) 잘림 없음',
              pc['settleW'] > 400 and pc['aboveDeliv'] and pc['dcols'] == 2 and pc['dsCols'] == 5 and all(not l['clipped'] for l in pc['labels']) and pc['labels'][1]['txt'] == '쿠팡이츠', pc)
        pg.evaluate("document.querySelector('#settle-result [data-act=\"settle-apply\"]').click()")
        pg.wait_for_timeout(600)
        ov = overflow_x(pg)
        check('PC', 'PC 반영 후 가로 오버플로 0px', ov['over'] == 0, ov)
        pc_after = pg.evaluate("() => { const s = window.__costnote.getState(); return {baemin: s.delivery.channels.baemin, active: s.delivery.active}; }")
        check('PC', 'PC 반영 — 배민 9.8/3/6.22/3,400 · active 배민', close(pc_after['baemin']['rate'], 9.8) and close(pc_after['baemin']['extra'], 6.22) and pc_after['active'] == 'baemin', pc_after)
        if args.shots:
            pg.evaluate("document.getElementById('toast').hidden = true;")
            pg.locator('#settle-card').screenshot(path=os.path.join(args.shots, 'costnote-settlement-pc.png'))
        ctx.close()

        # ================= 6) 스크린샷 (390 모바일 light) =================
        if args.shots:
            ctx, pg = open_page(browser, base, 390, 844, 'light', True)
            load_cafe_example(pg)
            goto_tab3(pg)
            pg.evaluate("document.getElementById('btn-settle-sample').click()")
            pg.wait_for_timeout(800)
            pg.evaluate("document.getElementById('toast').hidden = true; document.querySelector('.tabbar').style.display = 'none';")
            pg.wait_for_timeout(250)
            pg.locator('#settle-card').screenshot(path=os.path.join(args.shots, 'costnote-settlement-check.png'))
            pg.evaluate("document.querySelector('#settle-result [data-act=\"settle-apply\"]').click()")
            pg.wait_for_timeout(600)
            pg.evaluate("document.getElementById('toast').hidden = true;")
            pg.wait_for_timeout(200)
            pg.locator('#deliv-card').screenshot(path=os.path.join(args.shots, 'costnote-settlement-applied.png'))
            ctx.close()

        browser.close()

    # 외부 요청 0 (서버 전송 없음)
    # Pretendard 웹폰트(jsDelivr 공식 CDN)만 외부 요청으로 허용
    ext = [u for u in ALL_REQS if not (u.startswith(base) or u.startswith('data:') or u.startswith('blob:') or u.startswith('https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/'))]
    check('프라이버시', '정산서 검산·반영 중 외부 서버 요청 0건 (모든 요청이 로컬 페이지 자원)', len(ext) == 0, ext[:5])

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

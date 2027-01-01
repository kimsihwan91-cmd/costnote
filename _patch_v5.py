# -*- coding: utf-8 -*-
"""원가노트 v5 패치 — ① 과세/면세(부가세 10%) 토글 ② 목표 원가율 → 권장 판매가 역산 카드"""
import sys
from pathlib import Path

P = Path('/workspace/work/costnote-web/index.html')
s = P.read_text(encoding='utf-8')
orig = s
count = 0


def rep(old, new='', n=1):
    global s, count
    c = s.count(old)
    if c != n:
        print('ANCHOR FAIL(%d != %d): %r' % (c, n, old[:120]))
        sys.exit(1)
    s = s.replace(old, new)
    count += 1


# ---------------------------------------------------------------- 1) CSS
CSS = r'''
/* ===== v5: 과세/면세 토글 + 목표 원가율 역산 카드 ===== */
.tax-row{display:flex;align-items:center;gap:7px;margin-top:10px;flex-wrap:wrap}
.tax-lbl{font-size:11.5px;font-weight:800;color:var(--muted)}
.tax-seg{display:inline-flex;border:1px solid var(--line);border-radius:999px;background:var(--field);padding:2px;gap:2px}
.tax-btn{border:0;background:transparent;border-radius:999px;padding:6px 12px;font-size:12px;font-weight:800;color:var(--muted);font-family:inherit;cursor:pointer;min-height:34px;-webkit-tap-highlight-color:transparent;white-space:nowrap}
.tax-btn.on{background:var(--ink);color:var(--bg)}
.tax-btn.tax-on.on{background:var(--orange);color:var(--on-orange)}
.tax-calc{flex:1 1 100%;font-size:11px;font-weight:600;color:var(--muted);line-height:1.45}
.tax-calc b{color:var(--orange);font-weight:800;font-variant-numeric:tabular-nums}
.tax-tag{flex:none;font-size:10px;font-weight:800;padding:2px 6px;border-radius:999px;background:var(--orange-soft);color:var(--orange);letter-spacing:-.01em;white-space:nowrap}
.tax-check{display:flex;align-items:center;gap:8px;margin-top:9px;font-size:12px;font-weight:700;color:var(--ink);cursor:pointer}
.tax-check input{width:18px;height:18px;margin:0;accent-color:var(--orange);flex:none}
.tax-check em{font-style:normal;font-weight:600;color:var(--muted);font-size:11px}
.tax-sum{font-size:11px;font-weight:700;color:var(--muted);margin:7px 0 0;line-height:1.45}
.tax-sum b{color:var(--orange);font-variant-numeric:tabular-nums}
.tax-note{margin-top:9px;padding:8px 11px;border-radius:11px;background:var(--orange-soft);color:var(--orange);font-size:11.5px;font-weight:700;line-height:1.5}
.tax-note b{font-variant-numeric:tabular-nums}
.rev-ctl{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:8px;margin-top:10px}
.rev-ctl .f,.rev-manual .f{display:flex;flex-direction:column;gap:4px;min-width:0}
.rev-ctl .f>span:first-child,.rev-manual .f>span:first-child{font-size:11px;font-weight:800;color:var(--muted)}
.rev-ctl .f em,.rev-manual .f em{font-style:normal;font-weight:600;color:var(--muted);font-size:10.5px;margin-left:3px}
.rev-ctl .inp{width:100%;height:44px;padding:8px 26px 8px 10px;text-align:right;font-weight:800;font-variant-numeric:tabular-nums}
.rev-ctl select.inp{padding:0 4px 0 10px;text-align:left}
.rev-manual{margin-top:8px}
.rev-manual .inp{width:100%;height:44px;padding:8px 26px 8px 10px;text-align:right;font-weight:800}
.rev-out{margin-top:8px;padding:11px 13px;border-radius:13px;background:var(--orange-soft);color:var(--orange);font-size:13px;font-weight:800;line-height:1.4}
.rev-out b{font-size:20px;font-variant-numeric:tabular-nums;letter-spacing:-.03em}
.rev-out small{display:block;font-size:11px;font-weight:600;opacity:.9;margin-top:2px;line-height:1.45}
.rev-formula{font-size:11px;color:var(--muted);font-weight:600;margin-top:8px;line-height:1.45}
.rev-list{display:flex;flex-direction:column;gap:6px;margin-top:10px}
.rev-item{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px 10px;align-items:center;padding:10px 12px;border:1px solid var(--line);border-radius:13px;background:var(--field)}
.rev-item.up{border-color:var(--amber);background:var(--amber-soft)}
.rev-item .ri-name{font-size:13.5px;font-weight:800;letter-spacing:-.02em;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.rev-item .ri-sub{font-size:11px;font-weight:600;color:var(--muted);font-variant-numeric:tabular-nums;line-height:1.4}
.rev-item .ri-price{font-size:17px;font-weight:800;font-variant-numeric:tabular-nums;letter-spacing:-.03em;text-align:right;white-space:nowrap}
.rev-item .ri-badge{font-size:10.5px;font-weight:800;color:var(--muted);text-align:right;white-space:nowrap}
.rev-item.up .ri-badge{color:var(--amber)}
.rev-item .ri-apply{grid-column:1 / -1;justify-self:end;border:1px solid var(--line);background:var(--card);color:var(--ink);border-radius:999px;padding:7px 13px;font-size:11.5px;font-weight:800;font-family:inherit;min-height:34px;cursor:pointer;-webkit-tap-highlight-color:transparent}
.rev-item .ri-apply:active{background:var(--line-soft)}
'''
rep('</style>', CSS + '</style>')

# ---------------------------------------------------------------- 2) 발주 넣기 폼: 과세 체크박스
rep('''                <button id="btn-quick-order" class="btn primary qadd-btn" type="button">추가</button>
              </div>
              <p class="hint" id="qo-msg" hidden></p>''',
    '''                <button id="btn-quick-order" class="btn primary qadd-btn" type="button">추가</button>
              </div>
              <label class="tax-check" for="qo-tax"><input id="qo-tax" type="checkbox"><span>과세 품목 (부가세 10% 포함 금액) <em>— 체크하면 공급가액(금액 ÷ 1.1)으로 원가 계산</em></span></label>
              <p class="hint" id="qo-msg" hidden></p>''')

# 발주 목록 헤더에 과세 합계 요약
rep('''                <span class="sum">합계 <b id="order-total">0원</b></span>
              </div>
            </div>
''',
    '''                <span class="sum">합계 <b id="order-total">0원</b></span>
              </div>
            </div>
            <p class="tax-sum" id="order-tax-sum" hidden></p>
''')

# ---------------------------------------------------------------- 3) 결과 탭: 역산 카드 + 각주
rep('''              <input id="target-range" type="range" min="15" max="50" step="1" value="25" aria-label="목표 원가율">''',
    '''              <input id="target-range" type="range" min="15" max="50" step="1" value="25" aria-label="목표 원가율">''')

rep('''            <div id="monthly-strip" class="strip" hidden></div>
          </div>
''',
    '''            <div id="monthly-strip" class="strip" hidden></div>

            <!-- v5: 목표 원가율 → 권장 판매가 역산 -->
            <div class="card rev-card" id="rev-card">
              <h3 class="card-t">🎯 목표 원가율 → 권장 판매가 역산</h3>
              <p class="hint" style="margin-top:6px">목표 원가율을 정하면 1개 원가에서 <b>필요한 판매가</b>를 거꾸로 계산해요. 위 슬라이더와 같은 목표 원가율을 써요.</p>
              <div class="rev-ctl">
                <label class="f" for="rev-rate"><span>목표 원가율</span><span class="won-wrap"><input id="rev-rate" class="inp" type="number" inputmode="decimal" min="15" max="50" step="1" value="25" aria-label="목표 원가율 %"><em>%</em></span></label>
                <label class="f" for="rev-round"><span>올림 단위</span><select id="rev-round" class="inp" aria-label="권장가 올림 단위"><option value="100">100원</option><option value="500">500원</option><option value="1000">1,000원</option></select></label>
              </div>
              <div class="rev-manual">
                <label class="f" for="rev-cost"><span>1개 원가 직접 넣기 <em>선택 · 메뉴 없이도 계산</em></span><span class="won-wrap"><input id="rev-cost" class="inp" type="number" inputmode="numeric" min="0" step="10" placeholder="예: 1120" aria-label="1개 원가"><em>원</em></span></label>
              </div>
              <div class="rev-out" id="rev-out" aria-live="polite">1개 원가를 넣으면 권장 판매가가 바로 나와요</div>
              <div class="rev-formula" id="rev-formula">권장 판매가 = 1개 원가 ÷ 목표 원가율(÷100) → 올림</div>
              <div class="rev-list" id="rev-list"></div>
            </div>
          </div>
''')

rep('''            <p class="foot-note">※ 원가율 = 실원가 ÷ 판매가 · 월 예상 순이익은 임대료·인건비·카드수수료 제외 기준이에요.</p>''',
    '''            <p class="foot-note">※ 원가율 = 실원가 ÷ 판매가 · 과세 품목은 부가세 10%를 뺀 공급가액(금액 ÷ 1.1) 기준, 면세 품목은 입력 금액 그대로예요. · 월 예상 순이익은 임대료·인건비·카드수수료 제외 기준이에요.</p>''')

# ---------------------------------------------------------------- 4) 상태 모델
rep('''  return {orders:[], menus:[], targetRate:25, monthlyQty:100, tab:1, preset:'cafe',''',
    '''  return {orders:[], menus:[], targetRate:25, monthlyQty:100, revRound:100, tab:1, preset:'cafe',''')

rep('''    targetRate: clamp(num(o.targetRate) || 25, 15, 50),''',
    '''    targetRate: clamp(num(o.targetRate) || 25, 15, 50),
    revRound: [100,500,1000].indexOf(num(o.revRound)) >= 0 ? num(o.revRound) : 100,''')

rep('''      return {id:x.id || uid(), name:nm, qty:num(x.qty),
        unit:['g','ml','개'].indexOf(x.unit) >= 0 ? x.unit : '개', amount:num(x.amount), spec:String(x.spec || ''),
        cat:String(x.cat || '').trim() || clsOrder(nm), ex:!!x.ex};''',
    '''      return {id:x.id || uid(), name:nm, qty:num(x.qty),
        unit:['g','ml','개'].indexOf(x.unit) >= 0 ? x.unit : '개', amount:num(x.amount), spec:String(x.spec || ''),
        cat:String(x.cat || '').trim() || clsOrder(nm), ex:!!x.ex, tax:(x.tax === 'taxable' ? 'taxable' : 'exempt')};''')

# ---------------------------------------------------------------- 5) 계산 (부가세)
rep('''function unitPriceText(o){ return '₩' + fmtUnitPrice(orderUnitPrice(o)) + ' / ' + o.unit; }''',
    '''function unitPriceText(o){ return '₩' + fmtUnitPrice(orderUnitPrice(o)) + ' / ' + o.unit; }
/* ===== v5: 과세/면세 =====
   orderUnitPrice(o) = 입력한 총 금액 그대로 ÷ 수량 (실제 결제 현금 단가, 부가세 포함)
   orderCostUnit(o)  = 원가율에 쓰는 단가 — 과세 품목은 부가세 10% 제외 공급가액(금액 ÷ 1.1), 면세 품목은 입력 금액 그대로
   기본값은 '면세'(exempt) → 기존 저장 데이터·기존 예시와 계산 결과가 그대로 유지됨 */
var VAT_DIV = 1.1;
function isTaxable(o){ return !!(o && o.tax === 'taxable'); }
function orderCostUnit(o){ var p = orderUnitPrice(o); return isTaxable(o) ? p / VAT_DIV : p; }
function supplyOf(amount){ return (num(amount) || 0) / VAT_DIV; }
function vatOf(amount){ return (num(amount) || 0) - supplyOf(amount); }
function revUnit(){ var u = num(state.revRound); return (u === 500 || u === 1000) ? u : 100; }
function revPrice(cost, rate, unit){
  var r = num(rate), c0 = num(cost), u = num(unit) || 100;
  if(!(c0 > 0) || !(r > 0)) return 0;
  return Math.ceil((c0 / (r / 100)) / u) * u;
}''')

rep('''function computeMenu(m){
  var price = +m.price || 0;
  var cost = 0, matchedCount = 0, missing = [];
  (m.ings || []).forEach(function(ing){
    var o = resolveIng(ing);
    if(o && o.qty > 0){ cost += orderUnitPrice(o) * (num(ing.qty) || 0); matchedCount++; }
    else missing.push(ing.name || '재료');
  });''',
    '''function computeMenu(m){
  var price = +m.price || 0;
  var cost = 0, cashCost = 0, matchedCount = 0, taxableCount = 0, missing = [];
  (m.ings || []).forEach(function(ing){
    var o = resolveIng(ing);
    if(o && o.qty > 0){
      var q = num(ing.qty) || 0;
      cost += orderCostUnit(o) * q;           /* 원가율 기준 — 과세 품목은 공급가액 */
      cashCost += orderUnitPrice(o) * q;      /* 실제 결제 현금 원가 — 부가세 포함 */
      if(isTaxable(o)) taxableCount++;
      matchedCount++;
    }
    else missing.push(ing.name || '재료');
  });''')

rep('''  return {price:price, cost:cost, margin:margin, rate:rate, matchedCount:matchedCount, missing:missing, status:status, computable:(price > 0 && matchedCount > 0)};''',
    '''  return {price:price, cost:cost, cashCost:cashCost, vatCredit:Math.max(0, cashCost - cost), taxableCount:taxableCount, margin:margin, rate:rate, matchedCount:matchedCount, missing:missing, status:status, computable:(price > 0 && matchedCount > 0)};''')

# ---------------------------------------------------------------- 6) 발주 행 UI
rep('''function orderBodyHTML(o){
  return '<div class="edit-top">' +''',
    '''function taxCalcText(o){
  if(isTaxable(o)){
    return '과세 품목 = 부가세 10% 제외 <b>공급가액 ₩' + fmt(supplyOf(o.amount)) + '</b>으로 원가 계산 (부가세 ₩' + fmt(vatOf(o.amount)) + '은 매입세액 공제분)';
  }
  return '면세 품목 = 입력한 금액 ₩' + fmt(o.amount) + ' 그대로 원가에 반영';
}
function taxRowHTML(o){
  var tx = isTaxable(o);
  return '<div class="tax-row">' +
      '<span class="tax-lbl">부가세 구분</span>' +
      '<div class="tax-seg" role="group" aria-label="부가세 구분">' +
        '<button class="tax-btn tax-ex' + (!tx ? ' on' : '') + '" type="button" data-act="tax" data-tax="exempt" aria-pressed="' + (!tx ? 'true' : 'false') + '">면세</button>' +
        '<button class="tax-btn tax-on' + (tx ? ' on' : '') + '" type="button" data-act="tax" data-tax="taxable" aria-pressed="' + (tx ? 'true' : 'false') + '">과세 VAT 10%</button>' +
      '</div>' +
      '<span class="tax-calc" data-role="taxcalc">' + taxCalcText(o) + '</span>' +
    '</div>';
}
function orderBodyHTML(o){
  return '<div class="edit-top">' +''')

rep('''    '<label class="f" style="margin-top:8px"><span>카테고리</span><select class="inp cat-sel" data-f="cat" aria-label="카테고리">' + catOptions(state.orderCats, orderCatOf(o)) + '</select></label>' +
    '<div class="item-foot">' +''',
    '''    '<label class="f" style="margin-top:8px"><span>카테고리</span><select class="inp cat-sel" data-f="cat" aria-label="카테고리">' + catOptions(state.orderCats, orderCatOf(o)) + '</select></label>' +
    taxRowHTML(o) +
    '<div class="item-foot">' +''')

rep('''      '<span class="acc-name" data-role="row-name">' + esc(o.name || '이름 없음') + '</span>' +
      '<span class="acc-unit" data-role="row-unit">₩' + fmtUnitPrice(up) + '/' + esc(o.unit) + '</span>' +''',
    '''      '<span class="acc-name" data-role="row-name">' + esc(o.name || '이름 없음') + '</span>' +
      (isTaxable(o) ? '<span class="tax-tag" data-role="row-tax">과세</span>' : '') +
      '<span class="acc-unit" data-role="row-unit">₩' + fmtUnitPrice(up) + '/' + esc(o.unit) + '</span>' +''')

# 발주 합계 아래 과세 요약
rep('''function updateOrderTotals(){
  var total = state.orders.reduce(function(s, o){ return s + (+o.amount || 0); }, 0);
  $('#order-total').textContent = fmt(total) + '원';''',
    '''function updateOrderTotals(){
  var total = state.orders.reduce(function(s, o){ return s + (+o.amount || 0); }, 0);
  $('#order-total').textContent = fmt(total) + '원';
  var tsum = $('#order-tax-sum');
  if(tsum){
    var txItems = state.orders.filter(isTaxable);
    if(txItems.length){
      var txAmt = txItems.reduce(function(s, o){ return s + (+o.amount || 0); }, 0);
      tsum.hidden = false;
      tsum.innerHTML = '과세 품목 ' + txItems.length + '개 · 입력 금액 ₩' + fmt(txAmt) + ' → 부가세 제외 공급가액 <b>₩' + fmt(supplyOf(txAmt)) + '</b> (부가세 ₩' + fmt(vatOf(txAmt)) + ')';
    } else {
      tsum.hidden = true; tsum.innerHTML = '';
    }
  }''')

# ---------------------------------------------------------------- 7) 메뉴 재료 원가 표기 (원가 기준 단가)
rep('''  if(o){
    var cost = orderUnitPrice(o) * (num(ing.qty) || 0);
    return '<div class="ing" data-ing="' + ing.id + '">' +''',
    '''  if(o){
    var cost = orderCostUnit(o) * (num(ing.qty) || 0);
    return '<div class="ing" data-ing="' + ing.id + '">' +''')

rep('''      costEl.className = 'ing-cost';
      costEl.textContent = '₩' + fmt(orderUnitPrice(o) * (num(g.qty) || 0));''',
    '''      costEl.className = 'ing-cost';
      costEl.textContent = '₩' + fmt(orderCostUnit(o) * (num(g.qty) || 0));''')

# ---------------------------------------------------------------- 8) 결과 카드: 현금 원가 투명 표시
rep('''      '<div class="res-figs">' +
        '<div><span>판매가</span><b>₩' + fmt(c.price) + '</b></div>' +
        '<div><span>실원가</span><b>₩' + fmt(c.cost) + '</b></div>' +
        '<div><span>개당 마진</span><b>₩' + fmt(c.margin) + '</b></div>' +
      '</div>' +
      '<div class="advice ' + adv.cls + '">' + adv.html + '</div>' +''',
    '''      '<div class="res-figs">' +
        '<div><span>판매가</span><b>₩' + fmt(c.price) + '</b></div>' +
        '<div><span>실원가' + (c.taxableCount ? ' <em style="font-style:normal;font-weight:700;color:var(--orange)">부가세 제외</em>' : '') + '</span><b>₩' + fmt(c.cost) + '</b></div>' +
        '<div><span>개당 마진</span><b>₩' + fmt(c.margin) + '</b></div>' +
      '</div>' +
      (c.taxableCount ? '<div class="tax-note">과세 재료 ' + c.taxableCount + '종은 부가세 10%를 뺀 공급가액으로 계산했어요 · 실제 결제 현금 원가는 <b>₩' + fmt(c.cashCost) + '</b> (부가세 ₩' + fmt(c.vatCredit) + ' 포함) · 현금 기준 개당 마진 <b>₩' + fmt(c.price - c.cashCost) + '</b></div>' : '') +
      '<div class="advice ' + adv.cls + '">' + adv.html + '</div>' +''')

# ---------------------------------------------------------------- 9) adviceFor → 올림 단위 반영
rep('''  var need = c.cost / (t / 100);
  var rec = Math.ceil(need / 100) * 100;''',
    '''  var need = c.cost / (t / 100);
  var rec = revPrice(c.cost, t, revUnit());''')

# ---------------------------------------------------------------- 10) 역산 카드 렌더
rep('''function renderResults(){''',
    '''function revItemHTML(x, t, unit){
  var m = x.m, c = x.c;
  var rec = revPrice(c.cost, t, unit);
  var diff = rec - c.price;
  var up = diff > 0.5;
  var badge = up ? ('권장가까지 +₩' + fmt(diff)) : (diff < -0.5 ? ('현재가가 ₩' + fmt(-diff) + ' 여유') : '권장가와 같음');
  return '<div class="rev-item' + (up ? ' up' : '') + '" data-id="' + m.id + '">' +
    '<div><div class="ri-name">' + esc(m.name || '이름 없음') + '</div>' +
      '<div class="ri-sub">현재 ₩' + fmt(c.price) + ' · 원가 ₩' + fmt(c.cost) + ' (' + c.rate.toFixed(1) + '%)</div></div>' +
    '<div><div class="ri-price" data-role="rev-rec">₩' + fmt(rec) + '</div><div class="ri-badge">' + badge + '</div></div>' +
    (Math.abs(diff) >= 0.5 ? '<button class="ri-apply" type="button" data-act="rev-apply" data-id="' + m.id + '">이 가격 적용</button>' : '') +
  '</div>';
}
function renderRevCard(){
  var t = state.targetRate, unit = revUnit();
  var rateEl = $('#rev-rate'), roundEl = $('#rev-round');
  if(rateEl && document.activeElement !== rateEl) rateEl.value = t;
  if(roundEl) roundEl.value = String(unit);
  var out = $('#rev-out'); if(!out) return;
  var mc = num($('#rev-cost') ? $('#rev-cost').value : 0);
  if(mc > 0){
    var need = mc / (t / 100);
    var rec = revPrice(mc, t, unit);
    out.innerHTML = '권장 판매가 <b>₩' + fmt(rec) + '</b><small>원가 ₩' + fmt(mc) + ' ÷ ' + t + '% = ₩' + fmt(need) + ' → ' + fmt(unit) + '원 올림</small>';
  } else {
    out.textContent = '1개 원가를 넣으면 권장 판매가가 바로 나와요';
  }
  var fEl = $('#rev-formula');
  if(fEl) fEl.textContent = '권장 판매가 = 1개 원가 ÷ 목표 원가율(' + t + '%) → ' + fmt(unit) + '원 단위 올림 · 예) 원가 ₩1,000 → ₩' + fmt(revPrice(1000, t, unit));
  var list = $('#rev-list'); if(!list) return;
  var comp = state.menus.map(function(m){ return {m:m, c:computeMenu(m)}; }).filter(function(x){ return x.c.computable && x.c.cost > 0; });
  if(!comp.length){
    list.innerHTML = '<p class="hint" style="margin:0">발주와 레시피가 연결된 메뉴가 있으면 메뉴별 권장 판매가가 여기에 나와요.</p>';
  } else {
    list.innerHTML = comp.map(function(x){ return revItemHTML(x, t, unit); }).join('');
  }
}

function renderResults(){''')

rep('''  } else {
    $('#result-list').innerHTML = '';
  }
  syncToggleButtons();
}''',
    '''  } else {
    $('#result-list').innerHTML = '';
  }
  renderRevCard();
  syncToggleButtons();
}''')

rep('''function renderAll(){
  renderOrders();
  renderMenus();
  renderResults();
  renderSummary();''',
    '''function renderAll(){
  renderOrders();
  renderMenus();
  renderResults();
  renderRevCard();
  renderSummary();''')

# ---------------------------------------------------------------- 11) syncControls
rep('''  $('#target-out').textContent = state.targetRate + '%';
  $('#monthly-qty').value = state.monthlyQty;
}''',
    '''  $('#target-out').textContent = state.targetRate + '%';
  $('#monthly-qty').value = state.monthlyQty;
  var rr = $('#rev-rate'); if(rr) rr.value = state.targetRate;
  var ro = $('#rev-round'); if(ro) ro.value = String(revUnit());
}''')

# ---------------------------------------------------------------- 12) addOrderObj / quickAddOrder
rep('''function addOrderObj(o){
  var cat = String(o.cat || '').trim() || autoClassifyOrder(o.name);
  state.orders.push({id:uid(), name:o.name, qty:o.qty, unit:o.unit, amount:o.amount, spec:o.spec || '', cat:cat, ex:!!o.ex});
  return state.orders[state.orders.length - 1];
}''',
    '''function addOrderObj(o){
  var cat = String(o.cat || '').trim() || autoClassifyOrder(o.name);
  state.orders.push({id:uid(), name:o.name, qty:o.qty, unit:o.unit, amount:o.amount, spec:o.spec || '', cat:cat, ex:!!o.ex, tax:(o.tax === 'taxable' ? 'taxable' : 'exempt')});
  return state.orders[state.orders.length - 1];
}''')

rep('''  var item = {name:name, qty:Math.round(q * 100) / 100, unit:u, amount:amount, spec:spec, cat:catSel || autoClassifyOrder(name), ex:false};
  var added = addOrderObj(item);
  ui.orderCat[orderCatOf(added)] = true;
  save();
  $('#qo-name').value = ''; $('#qo-qty').value = ''; $('#qo-amount').value = '';
  if($('#qo-cat')) $('#qo-cat').value = '';
  qoCatTouched = false;
  showMsg('#qo-msg', '', false);
  renderOrders();
  var up = unitPriceText(added);
  toast(name + ' 추가 · ' + up);''',
    '''  var taxOn = !!($('#qo-tax') && $('#qo-tax').checked);
  var item = {name:name, qty:Math.round(q * 100) / 100, unit:u, amount:amount, spec:spec, cat:catSel || autoClassifyOrder(name), ex:false, tax:(taxOn ? 'taxable' : 'exempt')};
  var added = addOrderObj(item);
  ui.orderCat[orderCatOf(added)] = true;
  save();
  $('#qo-name').value = ''; $('#qo-qty').value = ''; $('#qo-amount').value = '';
  if($('#qo-cat')) $('#qo-cat').value = '';
  if($('#qo-tax')) $('#qo-tax').checked = false;
  qoCatTouched = false;
  showMsg('#qo-msg', '', false);
  renderOrders();
  var up = unitPriceText(added) + (taxOn ? ' · 과세(공급가액 ₩' + fmt(supplyOf(amount)) + ')' : '');
  toast(name + ' 추가 · ' + up);''')

# 예시 데이터: 기본 면세 명시
rep('''    return {id:uid(), name:it.name, qty:it.qty, unit:it.unit, amount:it.amount, spec:it.spec, cat:autoClassifyOrder(it.name), ex:true};''',
    '''    return {id:uid(), name:it.name, qty:it.qty, unit:it.unit, amount:it.amount, spec:it.spec, cat:autoClassifyOrder(it.name), ex:true, tax:'exempt'};''')

# ---------------------------------------------------------------- 13) 이벤트: 발주 행 과세 토글 + 금액 변경 시 계산문구
rep('''    var upEl = item.querySelector('[data-role="unitprice"]'); if(upEl) upEl.outerHTML = unitPriceHTML(o);
    updateOrderGroupMeta(item.closest('.cat-group'));
    updateOrderTotals();
  }''',
    '''    var upEl = item.querySelector('[data-role="unitprice"]'); if(upEl) upEl.outerHTML = unitPriceHTML(o);
    var tcEl = item.querySelector('[data-role="taxcalc"]'); if(tcEl) tcEl.innerHTML = taxCalcText(o);
    updateOrderGroupMeta(item.closest('.cat-group'));
    updateOrderTotals();
  }''')

rep('''    if(act === 'del-order'){''',
    '''    if(act === 'tax'){
      var tItem = btn.closest('.acc-item'); if(!tItem) return;
      var to = findOrder(tItem.dataset.id); if(!to) return;
      var want = btn.dataset.tax === 'taxable' ? 'taxable' : 'exempt';
      if((to.tax === 'taxable' ? 'taxable' : 'exempt') === want) return;
      to.tax = want;
      save();
      renderOrders();
      renderMenus();
      renderResults();
      renderSummary();
      toast(want === 'taxable' ? (to.name + ' · 과세(VAT 10%) — 공급가액 ₩' + fmt(supplyOf(to.amount)) + '으로 원가 계산') : (to.name + ' · 면세 — 입력 금액 그대로 원가'));
      return;
    }
    if(act === 'del-order'){''')

# ---------------------------------------------------------------- 14) 역산 카드 이벤트 (목표 원가율 입력 · 올림 · 직접 원가 · 적용)
rep('''  $('#monthly-qty').addEventListener('input', function(e){''',
    '''  var revRate = $('#rev-rate');
  if(revRate){
    revRate.addEventListener('input', function(e){
      var v = num(e.target.value);
      if(!(v > 0)) return;
      state.targetRate = clamp(Math.round(v), 15, 50);
      var range = $('#target-range');
      range.value = state.targetRate;
      range.style.setProperty('--fill', ((state.targetRate - 15) / (50 - 15) * 100).toFixed(1) + '%');
      $('#target-out').textContent = state.targetRate + '%';
      save();
      renderResults();
      renderSummary();
    });
    revRate.addEventListener('change', function(e){
      var v = num(e.target.value);
      state.targetRate = clamp(Math.round(v > 0 ? v : 25), 15, 50);
      e.target.value = state.targetRate;
      save();
      renderResults();
      renderSummary();
    });
  }
  var revRound = $('#rev-round');
  if(revRound) revRound.addEventListener('change', function(e){
    var v = num(e.target.value);
    state.revRound = (v === 500 || v === 1000) ? v : 100;
    save();
    renderResults();
  });
  var revCost = $('#rev-cost');
  if(revCost) revCost.addEventListener('input', function(){ renderRevCard(); });
  var revList = $('#rev-list');
  if(revList) revList.addEventListener('click', function(e){
    var b = e.target.closest ? e.target.closest('[data-act="rev-apply"]') : null;
    if(!b) return;
    var m = findMenu(b.dataset.id); if(!m) return;
    var c = computeMenu(m);
    var rec = revPrice(c.cost, state.targetRate, revUnit());
    if(!(rec > 0)) return;
    m.price = rec;
    save();
    renderResults();
    renderMenus();
    renderSummary();
    toast((m.name || '메뉴') + ' 판매가를 ₩' + fmt(rec) + '(으)로 바꿨어요 · 목표 ' + state.targetRate + '% · ' + fmt(revUnit()) + '원 올림');
  });

  $('#monthly-qty').addEventListener('input', function(e){''')

# ---------------------------------------------------------------- 15) 테스트 API
rep('''  renderDelivSource:renderDelivSource, SAMPLE_SETTLE_TEXT:SAMPLE_SETTLE_TEXT,
  getSettleResult:function(){ return settleResult; }''',
    '''  renderDelivSource:renderDelivSource, SAMPLE_SETTLE_TEXT:SAMPLE_SETTLE_TEXT,
  getSettleResult:function(){ return settleResult; },
  isTaxable:isTaxable, orderCostUnit:orderCostUnit, supplyOf:supplyOf, vatOf:vatOf,
  revPrice:revPrice, revUnit:revUnit, renderRevCard:renderRevCard, addOrderObj:addOrderObj, findMenu:findMenu''')

# ---------------------------------------------------------------- 16) sw 버전
P.write_text(s, encoding='utf-8')
print('index.html patched · replacements:', count, '· bytes', len(orig), '->', len(s))

sw = Path('/workspace/work/costnote-web/sw.js')
t = sw.read_text(encoding='utf-8')
assert "var VERSION = 'costnote-v4';" in t
sw.write_text(t.replace("var VERSION = 'costnote-v4';", "var VERSION = 'costnote-v5';"), encoding='utf-8')
print('sw.js -> costnote-v5')

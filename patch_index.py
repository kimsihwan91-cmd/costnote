# -*- coding: utf-8 -*-
"""downloads/costnote-final.html → work/costnote-web/index.html
   정식 PWA 메타 · 정적 양식 링크 · SW 등록 패치"""
import os, sys

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = '/workspace/downloads/costnote-final.html'
DST = os.path.join(ROOT, 'index.html')
SITE = os.environ.get('COSTNOTE_SITE', 'https://costnote-theta.vercel.app')

html = open(SRC, encoding='utf-8').read()

def rep(old, new, count=1):
    global html
    if html.count(old) < 1:
        sys.exit('NOT FOUND: ' + old[:80])
    if count and html.count(old) != count:
        sys.exit('COUNT %d != %d for: %s' % (html.count(old), count, old[:80]))
    html = html.replace(old, new)

# 1) head
old_head = '''<title>원가노트 · 발주·레시피 자동 원가계산</title>
<meta name="description" content="원가노트(CostNote) · 발주·레시피만 넣으면 원가율 끝. 카페·식당·베이커리·주점·공방 전업종 대응, 오프라인 단일 HTML.">'''
new_head = '''<title>원가노트 (CostNote) · 발주·레시피만 넣으면 원가율 끝</title>
<meta name="description" content="원가노트(CostNote) · 발주·레시피만 넣으면 원가율 끝. 카페·식당·베이커리·주점·공방 전업종 원가율·마진 자동 계산. 표준 엑셀 양식 내장, 무료·오프라인·서버 전송 없음.">
<meta name="application-name" content="원가노트">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="default">
<meta name="apple-mobile-web-app-title" content="원가노트">
<meta name="format-detection" content="telephone=no">
<link rel="canonical" href="''' + SITE + '''/">
<link rel="manifest" href="/manifest.json">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="icon" href="/icons/favicon-32.png" type="image/png" sizes="32x32">
<link rel="apple-touch-icon" href="/icons/apple-touch-icon.png" sizes="180x180">
<meta property="og:type" content="website">
<meta property="og:site_name" content="원가노트 (CostNote)">
<meta property="og:locale" content="ko_KR">
<meta property="og:title" content="원가노트 (CostNote) · 발주·레시피만 넣으면 원가율 끝">
<meta property="og:description" content="카페·식당·베이커리·주점·공방 전업종 원가율·마진 자동 계산. 표준 엑셀 양식 내장, 무료·오프라인.">
<meta property="og:url" content="''' + SITE + '''/">
<meta property="og:image" content="''' + SITE + '''/og.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="원가노트 (CostNote) — 발주·레시피만 넣으면 원가율 끝">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="원가노트 (CostNote) · 발주·레시피만 넣으면 원가율 끝">
<meta name="twitter:description" content="카페·식당·베이커리·주점·공방 전업종 원가율·마진 자동 계산. 표준 엑셀 양식 내장, 무료·오프라인.">
<meta name="twitter:image" content="''' + SITE + '''/og.png">'''
rep(old_head, new_head)

# 2) CSS additions (before the closing </style> right before </head>)
css_add = '''/* ===== 원가노트: 정식 PWA · 정적 양식 링크 ===== */
a.btn{text-decoration:none}
.tpl-dl-row{display:flex;flex-direction:column;gap:8px;margin:0 0 4px}
.tpl-dl-row .btn{width:100%}
.tpl-link-list{display:flex;flex-direction:column;gap:8px}
.tpl-link-row{display:flex;align-items:center;gap:6px}
.tpl-link-lb{flex:none;width:42px;font-size:12px;font-weight:800;color:var(--muted);letter-spacing:-.01em}
.tpl-link-row a.btn{flex:1;min-width:0;margin:0;min-height:42px;font-size:13px;padding:6px 4px}
.sb-install{display:flex;align-items:center;gap:7px;font-size:11px;color:var(--muted);line-height:1.45;margin:0 0 10px;padding:9px 10px;border-radius:11px;background:var(--line-soft)}
.sb-install b{color:var(--ink);font-weight:800}
</style>'''
rep('</style>', css_add)

# 3) template card buttons (tab 1, tab 2)
rep('''<button id="btn-tpl-order" class="btn soft tpl-open" data-tpl="order" type="button">📥 발주 양식 (.csv)</button>''',
    '''<button id="btn-tpl-order" class="btn soft tpl-open" data-tpl="order" type="button">📥 발주 양식 (.xlsx·.csv)</button>''')
rep('''<button id="btn-tpl-recipe" class="btn soft tpl-open" data-tpl="recipe" type="button">📥 레시피 양식 (.csv)</button>''',
    '''<button id="btn-tpl-recipe" class="btn soft tpl-open" data-tpl="recipe" type="button">📥 레시피 양식 (.xlsx·.csv)</button>''')
rep('''<div class="tpl-txt"><b>엑셀로 한 번에</b><span>표준 양식 받아서 채워 올리면 기존 목록에 더해져요 · 다운로드가 막히면 복사해서 붙여넣기</span></div>''',
    '''<div class="tpl-txt"><b>엑셀로 한 번에</b><span>표준 양식(.xlsx·.csv) 받아서 채워 올리면 기존 목록에 더해져요 · 다운로드가 막히면 복사해서 붙여넣기</span></div>''')
rep('''<div class="tpl-txt"><b>엑셀로 한 번에</b><span>메뉴·판매가·재료·사용량을 양식에 적어서 올리면 끝 · 다운로드가 막히면 복사해서 붙여넣기</span></div>''',
    '''<div class="tpl-txt"><b>엑셀로 한 번에</b><span>메뉴·판매가·재료·사용량을 양식(.xlsx·.csv)에 적어서 올리면 끝 · 다운로드가 막히면 복사해서 붙여넣기</span></div>''')

# 4) tab 4 template card → static HTTPS links
rep('''<div class="card">
              <h3 class="card-t">표준 양식 파일</h3>
              <p class="hint">채팅으로 받은 엑셀 양식(원가노트_발주_표준양식.xlsx · 원가노트_레시피_표준양식.xlsx)과 같은 CSV예요. 구글시트·엑셀·한셀에서 열려요.</p>
              <div class="btn-row">
                <button id="btn-tpl-order2" class="btn soft tpl-open" data-tpl="order" type="button">📥 발주 양식</button>
                <button id="btn-tpl-recipe2" class="btn soft tpl-open" data-tpl="recipe" type="button">📥 레시피 양식</button>
              </div>
            </div>''',
    '''<div class="card">
              <h3 class="card-t">표준 양식 파일</h3>
              <p class="hint">엑셀(.xlsx)은 단위단가 자동 수식·드롭다운이 들어 있어요. CSV는 구글시트·엑셀·한셀에서 열려요. 채운 파일은 그대로 <b>📤 양식 파일 올리기</b>로 올리면 돼요. 예시 3줄은 지우고 쓰세요.</p>
              <div class="tpl-link-list">
                <div class="tpl-link-row"><span class="tpl-link-lb">발주</span><a id="lnk-order-xlsx" class="btn soft" href="/templates/order-template.xlsx" download="원가노트_발주_표준양식.xlsx">⬇️ 엑셀 .xlsx</a><a id="lnk-order-csv" class="btn outline" href="/templates/order-template.csv" download="원가노트_발주_표준양식.csv">⬇️ CSV</a></div>
                <div class="tpl-link-row"><span class="tpl-link-lb">레시피</span><a id="lnk-recipe-xlsx" class="btn soft" href="/templates/recipe-template.xlsx" download="원가노트_레시피_표준양식.xlsx">⬇️ 엑셀 .xlsx</a><a id="lnk-recipe-csv" class="btn outline" href="/templates/recipe-template.csv" download="원가노트_레시피_표준양식.csv">⬇️ CSV</a></div>
              </div>
            </div>''')

# 5) tpl modal markup
rep('''<!-- template download fallback modal -->
<div id="tpl-modal" class="backdrop" hidden>
  <div class="sheet-card modal-card">
    <h3 id="tpl-title">발주 표준양식 (.csv)</h3>
    <p id="tpl-desc"></p>
    <div class="btn-row">
      <button id="tpl-copy" class="btn soft" type="button">📋 표 내용 복사하기</button>
      <button id="tpl-download" class="btn primary" type="button">⬇️ CSV 내려받기</button>
    </div>
    <button id="tpl-close" class="btn ghost" type="button">닫기</button>
  </div>
</div>''',
    '''<!-- template download modal (정적 HTTPS 양식 + 오프라인 fallback) -->
<div id="tpl-modal" class="backdrop" hidden>
  <div class="sheet-card modal-card">
    <h3 id="tpl-title">발주 표준양식</h3>
    <p id="tpl-desc"></p>
    <div class="tpl-dl-row">
      <a id="tpl-xlsx" class="btn primary" href="/templates/order-template.xlsx" download>⬇️ 엑셀 양식 (.xlsx)</a>
      <a id="tpl-csv-link" class="btn soft" href="/templates/order-template.csv" download>⬇️ CSV 양식 (.csv)</a>
    </div>
    <div class="btn-row">
      <button id="tpl-copy" class="btn soft" type="button">📋 표 내용 복사</button>
      <button id="tpl-download" class="btn outline" type="button">⬇️ 오프라인 CSV</button>
    </div>
    <button id="tpl-close" class="btn ghost" type="button">닫기</button>
  </div>
</div>''')

# 6) openTplModal JS
rep('''function openTplModal(kind){
  tplKind = kind === 'recipe' ? 'recipe' : 'order';
  var isOrder = tplKind === 'order';
  $('#tpl-title').textContent = (isOrder ? '발주' : '레시피') + ' 표준양식 (.csv)';
  $('#tpl-desc').innerHTML = '앱 안(카카오톡·인스타 웹뷰)에서 다운로드가 막히면 <b>표 내용 복사하기</b>를 누른 뒤 엑셀·구글시트에 붙여넣기(Ctrl+V) 하세요.<br>채팅으로 받은 <b>원가노트_' + (isOrder ? '발주' : '레시피') + '_표준양식.xlsx</b>를 그대로 올려도 돼요. 예시 3줄은 지우고 쓰세요.';
  $('#tpl-modal').hidden = false;
}''',
    '''function openTplModal(kind){
  tplKind = kind === 'recipe' ? 'recipe' : 'order';
  var isOrder = tplKind === 'order';
  var base = isOrder ? 'order' : 'recipe';
  var kor = isOrder ? '발주' : '레시피';
  $('#tpl-title').textContent = kor + ' 표준양식';
  $('#tpl-desc').innerHTML = '<b>엑셀(.xlsx)</b>은 단위단가 자동 수식·드롭다운이 들어 있어요. CSV는 구글시트·엑셀·한셀에서 열려요.<br>채운 파일은 그대로 <b>📤 양식 파일 올리기</b>로 올리면 기존 목록에 더해져요. 예시 3줄은 지우고 쓰세요.<br>버튼이 안 열리면 <b>표 내용 복사하기</b> → 엑셀·구글시트에 붙여넣기(Ctrl+V).';
  var ax = $('#tpl-xlsx'), ac = $('#tpl-csv-link');
  if(ax){ ax.setAttribute('href', '/templates/' + base + '-template.xlsx'); ax.setAttribute('download', '원가노트_' + kor + '_표준양식.xlsx'); }
  if(ac){ ac.setAttribute('href', '/templates/' + base + '-template.csv'); ac.setAttribute('download', '원가노트_' + kor + '_표준양식.csv'); }
  $('#tpl-modal').hidden = false;
}''')

# 6b) hash shortcut (#tab1..#tab4) support
rep('''  syncControls();
  setTab(state.tab || 1);
  renderAll();
}''', '''  syncControls();
  setTab(state.tab || 1);
  var hm = /^#tab([1-4])$/.exec(location.hash || '');
  if(hm) setTab(+hm[1]);
  renderAll();
}''')

# 7) SW registration before </body>
rep('''</script>
</body>
</html>''',
    '''</script>
<script>
/* PWA service worker (업데이트 즉시 반영) */
(function(){
  if(!('serviceWorker' in navigator)) return;
  var hadController = !!navigator.serviceWorker.controller, reloaded = false;
  navigator.serviceWorker.addEventListener('controllerchange', function(){
    if(hadController && !reloaded){ reloaded = true; location.reload(); }
  });
  window.addEventListener('load', function(){
    navigator.serviceWorker.register('/sw.js', {updateViaCache:'none'}).then(function(reg){
      try{ reg.update(); }catch(e){}
    }).catch(function(){});
  });
})();
</script>
</body>
</html>''')

open(DST, 'w', encoding='utf-8').write(html)
print('written', DST, len(html))

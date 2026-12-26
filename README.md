# 원가노트 (CostNote)

발주·레시피만 넣으면 원가율 끝. 카페·식당·베이커리·주점·공방 전업종 원가율·마진 자동 계산.
무료 · 오프라인 · 서버 전송 없음 (모든 계산·저장은 브라우저 localStorage).

- 라이브: https://costnote-theta.vercel.app
- 설치형 PWA (홈 화면에 추가 → 앱처럼 standalone 실행)
- 표준 양식 4종(정적 URL):
  - `/templates/order-template.xlsx` · `/templates/order-template.csv`
  - `/templates/recipe-template.xlsx` · `/templates/recipe-template.csv`

## 구성
| 파일 | 설명 |
|---|---|
| `index.html` | 단일 파일 앱 (인라인 CSS/JS, 외부 요청 0, `downloads/costnote-final.html` 기반 + PWA·양식 링크 패치) |
| `manifest.json` | PWA 매니페스트 (`standalone`, theme `#1C1917`, bg `#F8F6F1`) |
| `sw.js` | 가벼운 오프라인 캐시 (network-first, 버전 `costnote-v1`) |
| `icons/` | `icon-192.png` `icon-512.png` `icon-512-maskable.png` `apple-touch-icon.png` `favicon-32.png` |
| `favicon.svg` · `og.png` (1200×630) | ₩ 심볼 아이콘 · 카톡/스레드 공유 미리보기 |
| `vercel.json` | 보안 헤더 + 양식 `Content-Disposition: attachment` + `sw.js` no-cache |
| `templates/` | 표준 양식 4종 (발주/레시피 · xlsx/csv) |

## 빌드 도구
- `build_icons.py` — 아이콘 PNG·favicon.svg 생성 (PIL + Pretendard ExtraBold)
- `og.html` + `build_og.py` — og.png 렌더 (Playwright)
- `patch_index.py` — 원본 `costnote-final.html` → `index.html` 패치 (`COSTNOTE_SITE` 로 도메인 교체)
- `test_live.py` — 라이브 E2E (`python3 test_live.py --base https://costnote-theta.vercel.app`)
- `test_1226.py` — 2026-12-26 추가분 검증 (Gumroad $4.99 CTA · JSON 백업/복원 · 390px/PC)
- `test_1226b.py` — 2026-12-26 2차 검증 (단가 인상 감지 · 배달 채널 수수료 · 390/1280 · 라이트/다크)

## 2026-12-26 · 마지막 1m 전환 수정
- **평생 소장 패키지 CTA**: 상단 스트립(`#buy-strip`) · 사이드바(`.sb-buy`) · 내보내기 탭 카드(`#buy-card`/`#btn-gumroad`) → `https://kimsihwan.gumroad.com/l/costnote` ($4.99, `target=_blank rel=noopener noreferrer`). 문구는 Gumroad 실제 구성(오프라인 HTML · 표준 양식 4종 · 빠른 시작 PDF · PWA)과 일치, 거짓 유료 잠금 없음.
- **JSON 백업·복원**: 내보내기 탭 `#backup-card` — `백업 저장 (.json)` (`{app:'costnote', schema:1, savedAt, data}`) / `백업 복원 (.json)` (파일 선택 → 덮어쓰기 확인 → 정규화 복원 · 손상 파일은 에러 안내). "브라우저 캐시·사이트 데이터를 지우면 … 지우기 전에 백업하세요" 1줄 안내 + 초기화 확인창에도 백업 안내. 서버 전송 없음.
- 검증: 로컬 `test_1226.py` 25/25 PASS · `test_live.py` 30/30 PASS (pageerror 0 · 가로 넘침 0).
- 배포(2026-12-26): 커밋 `bf4e350` → Vercel 프로덕션 `dpl_89hFoX3QwWCMKa9wGUZVA2WLc9B9` READY → https://costnote-theta.vercel.app · 라이브 `test_1226.py` 25/25 · `test_live.py` 30/30 PASS · 임시 Vercel 토큰(프로젝트 costnote·1h)은 배포 직후 UI 삭제 + 삭제 후 HTTP 403 `invalidToken:true` 확인 + Vault 삭제 완료.
- 스크린샷: `downloads/costnote-1226-fixed.png` (390 첫 화면) · `costnote-1226-tab4-mobile.png` · `costnote-1226-backup-mobile.png` · `costnote-1226-pc.png`.

## 2026-12-26 · 2차 업그레이드 — 단가 인상 감지 + 배달 채널 수수료 (서버비 ₩0 · 온디바이스 · 기존 데이터/백업 호환)

### 1) 단가 인상 감지 (원가·진단 탭 상단 카드 `#alert-card`)
- **이전 단가 스냅샷 저장** `#btn-snap`: 현재 발주 품목의 단가(qty·amount→단위단가)를 `state.priceSnapshot`에 저장(localStorage·JSON 백업 포함).
- **샘플로 체험** `#btn-alert-sample`: 카페 예시 데이터 + 인상된 새 발주서 8줄을 1클릭으로 채워 비교 결과까지 즉시 표시(예시 데이터 기준임을 표기).
- **단가 인상 비교** `#btn-alert-run`: 이전 = 붙여넣은 단가표(CSV·TSV·자유텍스트) 또는 스냅샷, 새 = 붙여넣은 새 발주서. `parsePriceSheet`가 헤더형(품목명·수량·단위·총금액/단가)과 자유텍스트를 모두 파싱.
  - 오른 재료 **Top 5**(상승률 순): 기존 단가 → 새 단가 · 상승률 % · +₩차액 · 품목별 `적용` 버튼(발주 `amount = 새 단가 × qty`).
  - **영향받는 메뉴**: 새 단가 반영 시 원가율(%) · 목표 원가율 초과 경고 배지 · 권장 새 판매가(`ceil(새 원가 / 목표원가율 / 100) × 100`) + `권장가 적용` 버튼.
  - `오른 단가 전체 적용`: 오른 재료 전부를 1번 탭 발주에 반영 후 전체 재계산.
- 샘플 검증값(카페 예시): 딸기 +25.0%(24→30/g) · 에티오피아 원두 +20.0%(32→38.4/g) · 바닐라 시럽 +15.0% · 서울우유 +10.4% · 딸기라떼 46.9→57.0%(권장 ₩12,600, 목표 초과) · 카페라떼 22.0→25.4%(₩5,100) · 바닐라라떼 24.4→28.2%(₩6,000).

### 2) 배달 채널 수수료 (원가·진단 탭 `#deliv-card` + 각 메뉴 카드 `.deliv-box`)
- 채널 5종 토글: **매장 / 배민 / 쿠팡이츠 / 요기요 / 직접**. 각 메뉴 카드에서 선택하면 **실수령액 · 실마진 · 실마진율 · 권장 배달 판매가**와 5채널 비교표(실수령·실마진율·권장가)를 동시에 표시.
- 수수료 입력(`state.delivery.channels[id] = {rate, pay, fee}`): 중개수수료 % · 결제수수료 % · 배달비(원) — 편집 즉시 모든 카드 재계산(포커스 유지).
- 기본값은 2026-12 공개 요율 **참고값**(부가세 별도): 배민 7.8/3.0/3,400 · 쿠팡이츠 7.8/3.0/3,400 · 요기요 9.7/3.0/2,900 · 직접 0/0/0 · 매장 0. 화면에 **"요금제·지역·프로모션에 따라 다르니 실제 정산서 기준으로 수정하세요"** 안내 상시 표시 + `기본값으로` 버튼.
- 계산식: `실수령 = 판매가 − 판매가×(중개%+결제%)/100 − 배달비` · `실마진 = 실수령 − 식재료 원가` · `실마진율 = 실마진 ÷ 판매가` · `권장 배달 판매가 = ceil((식재료 원가 + 배달비) ÷ (목표 원가율 − 수수료 합계율) ÷ 100)×100` (수수료 합계 ≥ 목표 원가율이면 `계산 불가` 표시). 부가세·광고비·사장님 부담 할인 쿠폰 제외(안내 문구 표기).
- 검증: `test_1226b.py` 45/45 PASS · `test_1226.py` 25/25 · `test_live.py` 30/30 (회귀 0 · pageerror 0 · 가로 넘침 0px · 390/1280 · 라이트/다크).
- 스크린샷: `downloads/costnote-1226-price-alert.png` · `downloads/costnote-1226-delivery.png` (390px 모바일). 추가: `-delivery-settings.png` · `-delivery-vp.png` · `-pc-alert.png` · `-pc-delivery.png` · `-dark-mobile.png`.
- 상태: **커밋·푸시만 완료, Vercel 배포는 대기**(병렬 작업 충돌 방지). `sw.js` 버전 `costnote-v3`.

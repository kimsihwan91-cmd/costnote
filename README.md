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

## 2026-12-26 · 마지막 1m 전환 수정
- **평생 소장 패키지 CTA**: 상단 스트립(`#buy-strip`) · 사이드바(`.sb-buy`) · 내보내기 탭 카드(`#buy-card`/`#btn-gumroad`) → `https://kimsihwan.gumroad.com/l/costnote` ($4.99, `target=_blank rel=noopener noreferrer`). 문구는 Gumroad 실제 구성(오프라인 HTML · 표준 양식 4종 · 빠른 시작 PDF · PWA)과 일치, 거짓 유료 잠금 없음.
- **JSON 백업·복원**: 내보내기 탭 `#backup-card` — `백업 저장 (.json)` (`{app:'costnote', schema:1, savedAt, data}`) / `백업 복원 (.json)` (파일 선택 → 덮어쓰기 확인 → 정규화 복원 · 손상 파일은 에러 안내). "브라우저 캐시·사이트 데이터를 지우면 … 지우기 전에 백업하세요" 1줄 안내 + 초기화 확인창에도 백업 안내. 서버 전송 없음.
- 검증: 로컬 `test_1226.py` 25/25 PASS · `test_live.py` 30/30 PASS (pageerror 0 · 가로 넘침 0).
- 배포(2026-12-26): 커밋 `bf4e350` → Vercel 프로덕션 `dpl_89hFoX3QwWCMKa9wGUZVA2WLc9B9` READY → https://costnote-theta.vercel.app · 라이브 `test_1226.py` 25/25 · `test_live.py` 30/30 PASS · 임시 Vercel 토큰(프로젝트 costnote·1h)은 배포 직후 UI 삭제 + 삭제 후 HTTP 403 `invalidToken:true` 확인 + Vault 삭제 완료.
- 스크린샷: `downloads/costnote-1226-fixed.png` (390 첫 화면) · `costnote-1226-tab4-mobile.png` · `costnote-1226-backup-mobile.png` · `costnote-1226-pc.png`.

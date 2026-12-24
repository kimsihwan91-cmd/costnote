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

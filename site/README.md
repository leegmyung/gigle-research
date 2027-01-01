# 기글 공연 찾기 (site/) — Evidence 뼈대

국내 인디·마이너 씬 공연·파티를 찾는 새 앱이에요. 방향은 `docs/pivot_plan_2026-12-30.md` 4·7절을 따라요.
지금 앱(`docs/dashboard.html`·`docs/app/`)은 연구판으로 그대로 두고, 이 폴더는 따로 움직여요.

- 바탕: [Evidence](https://github.com/evidence-dev/evidence) (MIT, ★7.2k) 공식 템플릿
  - 템플릿 최신판(2026-08~)은 로그인이 필요한 'Evidence Studio'로 바뀌어서, **마지막 오픈소스판**(`evidence-dev/template#4b13d42e15`, 2026-02-06, `@evidence-dev/evidence` 40.1.8)으로 시작했어요.
  - 안 쓰는 연결(빅쿼리 등)과 예제 데이터는 뺐어요. DuckDB 연결 하나만 써요.
- 올라가는 곳: GitHub Pages `https://leegmyung.github.io/gigle-research/gigs/` (빌드 결과 → `docs/gigs/`)

## 화면 5개

| 화면 | 주소 | 하는 일 |
|---|---|---|
| 이번 주 | `/gigs/` | 오늘·주말·이번 주 버튼, 공연/파티 탭, 날짜·공연장·출연 팀 링크. 기본은 인디 공연장만, '대형·공공 공연도 보기' 칸 |
| 내 근처 | `/gigs/near/` | '내 위치 쓰기'(브라우저 위치 허용) 또는 시·군·구 고르기 → 지도 + 거리순 목록(30일). 위치는 이 기기 안에서만 계산하고 서버로 보내지 않아요. 고른 동네는 이 브라우저에 기억해요. 인디 기본값·'대형·공공 공연도 보기' 같음 |
| 아티스트 | `/gigs/artist/?team=키` | 검색 → 다음 공연·지난 공연(1년) · 비슷한 팀 5개(최근 1년 공연 기록이 있는 팀 중 점수 순) |
| 공연장 | `/gigs/venue/?v=키` | 목록·검색(인디 기본값·'대형·공공 공연도 보기' 같음), 다음 공연·자주 서는 팀 |
| 내 취향 | `/gigs/mine/` | 좋아하는 팀 고르기 → 브라우저 `localStorage`(`gigle.favTeams`)에 저장 → 그 팀의 다가오는 공연 + 비슷한 팀의 다가오는 공연(줄마다 '○○ — 좋아하는 △△와 비슷해요') |
| 이렇게 써요 | `/gigs/guide/` | 3단계 사용 안내(이번 주 → 좋아하는 팀 → 내 근처), 위치·저장 정보는 어디로도 보내지 않는다는 한 줄 |

팀(3.1만)·공연장마다 페이지를 만들지 않고, **주소 조건값(`?team=`·`?v=`) 하나로 한 페이지를 돌려 써요** (빌드 가벼움).

화면 사진: `docs/ux/2026-12-30/gigs/` (1280·375 각 5장 + 파티 탭 + 안내 375). 점검 기록: `docs/ux/2026-12-30/gigs/check.md`, 앱 소개: `docs/gigs_overview_2026-12-30.md`

## 데이터 — 입구는 한 곳

`sources/gigs/initialize.sql` 하나가 파일을 읽어 뷰 3개를 만들어요. 나머지 쿼리(`events`·`event_teams`·`teams`·`venues`·`areas`)는 이 뷰만 봐요.

| 뷰 | 읽는 파일 |
|---|---|
| `src_event_rows` (공연 × 출연 팀 한 줄: `event_id, event_date, start_time, kind, title, venue, venue_name, team_key, source, ticket_url`) | **[A] `docs/data/events.parquet`** (공연 한 줄 표, `scripts/build_events.py`) — `lineup`을 팀마다 펼쳐요. 출연 팀이 없는 공연·파티도 남겨요. 파일이 없을 때는 같은 파일 안 **[B] 임시판**(랩 데이터 `signals.csv`의 공연 신호, 같은 날·같은 공연장 = 1건)으로 바꿔 쓰면 돼요 |
| `src_teams` | `docs/lab/data/teams.csv` (화면 이름·장르) |
| `src_venues` | `docs/lab/data/venue_index.json`(좌표) + `venue_districts.csv`(시·군·구) |

- 실은 범위: 지난 1년 + 앞으로. 2026-12-30 기준 공연 7,012 · 파티 232 (앞으로 공연 340 · 파티 17, 이번 주 공연 131 · 파티 8) · 공연×팀 19,816줄 · 팀 8,012 · 공연장 968 · 동네 177. 좌표가 붙은 공연 94%.
- `venue_profiles.json`(2.6MB)을 DuckDB `json_each`로 풀면 메모리가 수 GB까지 올라가서 쓰지 않아요. 좌표는 작은 `venue_index.json`에서 가져와요. `initialize.sql`에 메모리 1GB·스레드 2 상한을 걸어 뒀어요.
- **인디 기본값** (`src_event_scene.is_indie`): '공연장이 인디인가'로만 정하고 출처(KOPIS 등)는 보지 않아요. `venue_profiles.json`에서 `scene·tier·map_only·type·display_name` 칸만 지도형(`MAP`)으로 읽어요(0.2초, 메모리 약 110MB). 숨김(대형·공공) = 체급 XL · `map_only` kopis_major · 이름이 공공 회관·대형 시설(문화회관·예술의전당·아트센터·체육관·아레나·컨벤션 등, 라이브클럽·카페 종류는 예외). 그 밖에 프로필이 있으면 scene이 indie이거나 종류가 라이브클럽·카페·창작공간일 때 인디(주류 공연장은 숨김), 프로필이 없으면 포함. 2026-12-30 기준 이번 주 공연 131건 중 92건(롤링홀·구름아래소극장 포함). '대형·공공 공연도 보기'는 세 화면이 같은 값을 쓰고 이 브라우저에 기억해요(`gigle.showMajor`).
- **비슷한 팀**: `scripts/taste_als.py`가 만든 `docs/data/similar/<팀 키 sha1 앞 2글자>.json`(ALS 이웃 30)을 화면이 필요한 조각만 받아요(`components/similar.js`). 앱 빌드에는 넣지 않고 Pages의 `/gigle-research/data/similar/`에서 읽어요. 받기 실패하면 화면에 안내가 떠요.
- 빈 날짜는 브라우저 DuckDB에서 1970-01-01로 바뀌어 와요. 날짜가 있는지는 SQL에서 `(칸 is not null) as has_...`로 따로 받아 써요.
- 라인업 중 아직 팀과 이어지지 않은 인스타 계정(`@...`)은 링크 없이 회색 글씨로 보여요.

## 실행

```bash
cd site
npm install                 # 처음 한 번 (약 850개 패키지, 40초)
npm run sources             # 데이터 → .evidence/template/static/data (약 6초)
npm run dev                 # 미리보기 http://localhost:3000/gigle-research/gigs/
npm run build:pages         # 지우고 → sources → build → docs/gigs 로 복사 (약 20초)
```

빌드 결과를 Pages와 같은 주소로 미리 보기:

```bash
mkdir -p /tmp/gigs-www && ln -sfn "$PWD/../docs" /tmp/gigs-www/gigle-research
cd /tmp/gigs-www && python3 -m http.server 8765
# → http://127.0.0.1:8765/gigle-research/gigs/
```

### 결과 크기 (2026-12-30)

- `docs/gigs/` 전체 **약 6MB**(처음 87.5MB). 이 중 데이터(parquet)는 **1.0MB**.
- 브라우저 DuckDB 엔진(`duckdb-eh.wasm` 33MB)은 저장소에 넣지 않고 **jsdelivr CDN에서 정확한 버전(`@duckdb/duckdb-wasm@1.32.0`)으로** 받아요. 빌드 뒤 `scripts/cdn_wasm.mjs`가 엔진 주소가 적힌 작은 조각을 CDN 주소로 바꾸고 wasm 파일을 지워요. 엔진 조각을 못 찾으면 아무것도 바꾸지 않고 멈춰요. 버전은 `node_modules`의 duckdb-wasm `package.json`에서 읽어요.
- 오래된 브라우저용 엔진(mvp, 38MB)과 그 작업 파일은 뺐어요. 요즘 브라우저는 모두 eh를 써요.
- 글꼴(Inter)도 `@evidence-dev/tailwind@3.1.4`의 CDN 파일로 받아요(`components/fonts_cdn.css`).
- 머리말 아이콘 묶음(`@steeze-ui/simple-icons`, 4.8MB)은 쓰는 4개만 남긴 대체 파일(`components/simple_icons_stub.js`)로 바꿨어요(`svelte.config.js`의 `kit.alias`).
- 남은 큰 파일: 차트 조각(VennDiagram 등) 2.5MB, DuckDB 작업 파일 0.8MB, 데이터 parquet 2개 0.9MB.

## 설정 메모

- `scripts/ko_labels.mjs` → Evidence 기본 메뉴·버튼의 영어 글자('Print PDF'·'Appearance'·'Open sidebar' 등)를 빌드 뒤 한국어로 바꿔요(설정이 없어서). 꼭 있어야 할 글자를 못 찾으면 빌드가 멈춰요 — Evidence를 올린 뒤 규칙을 다시 맞춰 주세요.
- `evidence.config.yaml` → `deployment.basePath: /gigle-research/gigs`, **강조색 토큰은 `theme.colors.primary` 한 곳**(화면에선 `text-primary`·`border-primary` 클래스로만 써요).
- `svelte.config.js` → `kit.appDir: 'app'`. Pages가 `docs/`를 Jekyll로 처리하면서 `_app` 폴더를 빼 버려서, 기존 docs 사이트를 건드리지 않으려고 `.nojekyll` 대신 폴더 이름을 바꿨어요.
- `components/stores.js` → Evidence는 SQL 블록을 화면 코드보다 먼저 두기 때문에, SQL 안 `${...}`에 넣을 값은 store로 넘겨요(화면 안 `let` 변수를 쓰면 빌드가 깨져요).
- 아티스트·공연장 링크는 `data-sveltekit-reload`(전체 새로 열기). 같은 페이지 안에서 주소 조건값만 바꾸면 쿼리가 다시 돌지 않는 문제가 있어서예요.
- 컴포넌트(`components/*.svelte`) 안 링크는 Evidence가 basePath를 붙여 주지 않아서 `$app/paths`의 `base`를 직접 붙여요.

## 지도

- Evidence 기본 지도 부품(`PointMap`, Leaflet). 기본 배경(CARTO)이 이제 API 키를 요구해서 **OpenStreetMap 공개 타일**로 바꿨어요(출처 표시 포함).
- OSM 공개 타일은 가벼운 사용만 허용해요. 사용자가 늘면 계획대로 **MapLibre + PMTiles**(한국 범위 타일 파일을 Pages에 직접 올림)로 바꿔야 해요. 그러면 지도 타일 요청도 외부로 나가지 않아요.

## 테스트

```bash
node --test tests/js/gigs_site.test.mjs                 # 날짜 범위·거리·내 취향 저장·SQL 따옴표 (10개)
node --test tests/js/gigs_site_build.test.mjs           # 빌드 뒤 wasm을 CDN 주소로 바꾸기 (4개)
node --test tests/js/gigs_similar.test.mjs              # 비슷한 팀 조각 이름·받기·모으기·'와/과' (7개)
.venv/bin/python -m unittest tests.test_gigs_site_sql   # 데이터 입구 SQL을 가짜 파일로, 인디 판정 포함 (7개)
```

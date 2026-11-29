# 디자인 토큰 점검 — 2026-11-29

디자인 단계 준비: 색·글자 크기·간격·둥근 모서리·그림자 값을 `docs/app/style.css` + `docs/app/css/*.css` 전체에서 모아,
'같은 뜻인데 값이 다른 것'과 토큰으로 묶을 후보를 적었어요. 토큰 정의는 `docs/app/style.css` 맨 위(`:root` 밝은 테마 · `[data-theme="dark"]` 어두운 테마).
줄 번호는 이 점검을 마친 뒤 파일 기준이에요.

## 1. 강조색 바꾸는 법 (사용자가 시안을 주면)

`docs/app/style.css` 두 줄만 바꾸면 앱 전체가 바뀌어요.

| 테마 | 줄 | 지금 값 |
|---|---|---|
| 밝은 테마 (+ 인쇄 · 그림 주인공) | `--accent-light` (style.css 21줄) | `#a94b1c` |
| 어두운 테마 | `[data-theme="dark"]` 의 `--accent` (style.css 151줄) | `#f08a4b` |

따라오는 것: `--accent-hover` · `--accent-soft` · 진하기 사다리 `--ramp-1~5`(지도 면·색 지도) · 관계망 `--graph-*` · 그림 주인공 `--viz-focus`(Chart.js·막대·지도 점) · 링크 · 고른 탭 · 단추 · 발굴 단계 '여러 곳' 꼬리표.
같이 볼 것: 강조색 위 글자색 `--accent-ink`(밝은 `#ffffff` / 어두운 `#121110`) — 아주 밝은 강조색을 받으면 이 줄도 바꿔야 대비가 맞아요.

**확인 방법(2026-11-29 실제로 함)**: 헤드리스 크롬에서 `--accent-light: #2f6fde` · 어두운 `--accent: #7aa7ff`(파랑)로 바꿔 끼우고 홈·발굴·차트·팀·공연장·알림 6화면 × 밝은/어두운 테마를 훑어, 화면에 보이는 모든 요소의 글자·바탕·테두리·SVG 색 중 주황 계열(색상 12~32°, 채도 45% 넘음)이 남았는지 셌어요.
→ 남은 것은 힙합 장르 아바타 글자색(`#78350f`, 장르 색이라 강조색과 별개) 하나뿐. 발굴 화면에서 링크·탭·꼬리표·다음 공연 칩·정렬 화살표가 모두 파랑으로 바뀌는 것을 사진으로도 확인했어요.

### 고친 것 (강조색을 바꿔도 안 바뀌던 곳)

| 곳 | 예전 | 지금 |
|---|---|---|
| `css/graph.css:8` 그림 주인공 `--viz-focus` (밝은 테마) | `#b4501f` 고정 — 강조색을 바꿔도 Chart.js 그림·막대·지도 점·공연장 점은 주황 그대로 | `var(--accent)` (어두운 테마는 원래 이랬음). 색이 `#b4501f` → `#a94b1c`로 아주 조금 진해짐(대비는 더 좋아짐) |
| `css/print.css:47·49` 한 장 요약 인쇄의 별·꼬리표 | `#b4501f` 고정 | `var(--accent-light)` — 종이는 늘 흰 바탕이라 어두운 테마에서 인쇄해도 밝은 테마 강조색 |
| `style.css` `--accent` (밝은 테마) | 값이 직접 | `--accent-light` 를 가리킴 — 인쇄도 같은 한 줄을 따라가게 |
| `css/player.css:120·132` 유튜브 빨강 3번 | `#c4302b` | `--brand-youtube` 토큰(같은 값) — 강조색과 헷갈리지 않게 브랜드 색으로 따로 |

JS 쪽 `#b4501f`(`chart_theme.js` FALLBACK, `views/graph_scene.js` resolveColor)는 CSS 토큰을 못 읽었을 때만 쓰는 대비용이라 그대로 뒀어요.

## 2. 같은 값끼리 토큰으로 바꾼 것 (화면 모양 그대로)

토큰과 **값이 정확히 같은** px만 바꿨어요(토큰을 다른 곳에서 다시 정의하는 곳이 없는 것도 확인). 테스트(node 436 · unittest 2596) 통과, 밝은·어두운 테마 사진(`docs/ux/2026-11-29/tokens/`)도 전과 같아요.

| 종류 | 바꾼 수 | 규칙 |
|---|---|---|
| 간격 (padding·margin·gap) | 418 | 4→`--space-1` · 8→`--space-2` · 12→`--space-3` · 16→`--space-4` · 24→`--space-5` · 32→`--space-6` |
| 글자 크기 | 44 | 12→`--text-xs` · 14→`--text-sm` · 15→`--text-base` · 17→`--text-lg` · 20→`--text-xl` · 24→`--text-h1` |
| 둥근 모서리 | 28 | 4→`--radius` · 8→`--radius-card` |
| 정리 | 22 | `var(--text-xs, var(--text-xs))`처럼 자기 자신을 대비로 가진 것 · 없는 토큰 `--text-md`(ux.css 6줄, 늘 15px 대비로 보였음) → `var(--text-base)` |

## 3. 같은 뜻인데 값이 다른 것 (남은 것 — 묶으면 화면이 조금 바뀌므로 디자인 시안 때 결정)

### 3-1. 글자 크기 — 토큰 6단계(12/14/15/17/20/24) 밖 값

| 지금 값 | 쓰는 곳 | 묶을 토큰 |
|---|---|---|
| 10px / 10.5px | 7곳 — `style.css:2989`, `style.css:4307`, `style.css:5083`, `css/compare.css:33` … · 4곳 — `style.css:3970`, `style.css:4075`, `css/citymap.css:554` … | `--text-2xs: 11px`(새로) 또는 `--text-xs` — 아주 작은 꼬리표 |
| 11px / 11.5px | 30곳 — `style.css:567`, `style.css:602`, `style.css:644`, `style.css:680` … · 33곳 — `style.css:374`, `style.css:1477`, `style.css:1866` … | `--text-xs`(12px)로 모으거나 `--text-2xs: 11px` 한 단계 추가 — 표 머리·꼬리표·숫자 단위 |
| 12.5px | 13곳 — `style.css:1469`, `style.css:1658`, `style.css:2039`, `style.css:2289` … | `--text-xs`(12px) |
| 13px / 13.5px | 18곳 — `style.css:1991`, `style.css:2011`, `style.css:2166`, `style.css:2387` … · 11곳 — `style.css:1332`, `style.css:1457`, `style.css:1694` … | `--text-sm`(14px)로 모으거나 `--text-caption: 13px` 추가 — 줄 설명·이유 글 |
| 14.5px | 2곳 — `style.css:2070`, `style.css:4740` | `--text-sm`(14px) 또는 `--text-base`(15px) |
| 22px / 26px | 2곳 — `style.css:1358`, `style.css:6344` · 3곳 — `style.css:4868`, `style.css:6283`, `style.css:6567` | `--text-h1`(24px) — 큰 숫자 칸 |
| 0.72~0.9rem (`css/home.css`·`css/verify.css`) | `css/home.css:24`, `css/home.css:46`, `css/home.css:101`, `css/home.css:108`, `css/home.css:125`, `css/home.css:149`, `css/home.css:182`, `css/home.css:244`, `css/home.css:272`, `css/home.css:277`, `css/home.css:300`, `css/home.css:328`, `css/home.css:349`, `css/home.css:418`, `css/home.css:445`, `css/home.css:462`, `css/home.css:578`, `css/home.css:597`, `css/home.css:629`, `css/home.css:657`, `c … | px 토큰으로(0.78rem≈12.5px → `--text-xs`, 0.82~0.86rem≈13~14px → `--text-sm`, 0.9rem≈14.4px → `--text-sm`) — 이 두 파일만 rem을 써서 같은 '작은 글자'가 화면마다 다름 |

### 3-2. 간격 — 4px 격자(4/8/12/16/24/32) 밖 값

| 지금 값 | 쓰는 곳 | 묶을 토큰 |
|---|---|---|
| 2px | 120곳 — `style.css:848`, `style.css:1171`, `style.css:1689`, `style.css:1715`, `style.css:1726` … | `--space-0-5: 2px` 새로(아주 작은 틈 — 꼬리표 안쪽) |
| 6px | 152곳 — `style.css:537`, `style.css:601`, `style.css:642`, `style.css:696`, `style.css:713` … | `--space-1-5: 6px` 새로 또는 `--space-2`(8px) — 꼬리표·칩 안쪽 여백에 가장 많음 |
| 10px | 114곳 — `style.css:430`, `style.css:696`, `style.css:1012`, `style.css:1081`, `style.css:1213` … | `--space-3`(12px) 또는 `--space-2`(8px) — 카드 안쪽 |
| 14px | 49곳 — `style.css:278`, `style.css:880`, `style.css:1285`, `style.css:1550`, `style.css:1554` … | `--space-4`(16px) 또는 `--space-3` — 블록 안쪽 |
| 5px | 45곳 — `style.css:385`, `style.css:492`, `style.css:517`, `style.css:569`, `style.css:712` … | `--space-1`(4px) |
| 7px | 29곳 — `style.css:543`, `style.css:543`, `style.css:1652`, `style.css:1920`, `style.css:2120` … | `--space-2`(8px) |
| 3px | 15곳 — `style.css:331`, `style.css:569`, `style.css:1138`, `style.css:1437`, `style.css:2208` … | `--space-1`(4px) |
| 9px | 14곳 — `style.css:353`, `style.css:492`, `style.css:747`, `style.css:1154`, `style.css:1603` … | `--space-2`(8px) |
| 1px | 20곳 — `style.css:642`, `style.css:2284`, `style.css:2673`, `style.css:2748`, `style.css:2956` … | 그대로(선 두께 보정) |
| 18px / 20px | 5곳 — `style.css:2858`, `style.css:3770`, `style.css:3888` … · 3곳 — `style.css:1192`, `style.css:3721`, `style.css:4416` | `--space-5`(24px) 또는 `--space-4` |

### 3-3. 둥근 모서리 — 토큰 2개(4·8px) 밖 값

| 지금 값 | 쓰는 곳 | 묶을 토큰 |
|---|---|---|
| 2px | 16곳 — `style.css:269`, `style.css:1043`, `style.css:1442`, `style.css:1480`, `style.css:2908` … | `--radius-sm: 2px` 새로(작은 꼬리표·막대 끝) — 3px와 합침 |
| 3px | 16곳 — `style.css:2674`, `style.css:2718`, `style.css:2749`, `style.css:2815`, `style.css:2837` … | `--radius-sm` |
| 6px | 9곳 — `style.css:1730`, `style.css:2486`, `style.css:3235`, `style.css:3390`, `css/compare.css:17` … | `--radius`(4) 또는 `--radius-card`(8) |
| 10px | 5곳 — `style.css:1835`, `style.css:2055`, `style.css:2350`, `style.css:4422`, `css/graph.css:327` | `--radius-card`(8) |
| 12px | 3곳 — `css/compare.css:61`, `css/graph.css:465`, `css/graph.css:467` | `--radius-card` 또는 `--radius-lg: 12px` 새로(시트·패널) |
| 999px | 12곳 — `css/citymap.css:467`, `css/citymap.css:502`, `css/compare.css:51`, `css/compare.css:99`, `css/dev_feedback.css:13` … | `--radius-pill: 999px` 새로 — 알약 꼬리표 |
| 50% | 12곳 — `style.css:1831`, `style.css:3004`, `style.css:5069`, `style.css:5331`, `css/graph.css:157` … | 그대로(동그라미 — 사진·점) |
| 7px · 9px · 14px · 2.5px · 1.5px | `style.css:4935` · `style.css:5645` · `style.css:1839` · `css/graph.css:171` · `style.css:7206` | 가까운 토큰으로 |

### 3-4. 그림자 — 토큰 없음, 같은 '떠 있는 상자'가 6가지 값

| 지금 값 | 쓰는 곳 | 묶을 토큰 |
|---|---|---|
| `0 6px 18px rgba(0, 0, 0, 0.12)` | `css/compare.css:10` | `--shadow-pop`(말풍선·떠 있는 패널) |
| `0 6px 18px rgba(0, 0, 0, 0.14)` | `css/compare.css:52` | `--shadow-pop`(말풍선·떠 있는 패널) |
| `0 4px 12px rgba(0, 0, 0, 0.12)` | `css/dev_feedback.css:19` | `--shadow-pop`(말풍선·떠 있는 패널) |
| `0 10px 28px rgba(0, 0, 0, 0.18)` | `css/dev_feedback.css:38` | `--shadow-pop`(말풍선·떠 있는 패널) |
| `0 -8px 24px rgba(0, 0, 0, 0.16)` | `css/graph.css:421` | `--shadow-sheet`(아래에서 올라오는 시트) |
| `0 4px 14px color-mix(in srgb, var(--ink) 18%, transparent)` | `css/places.css:463` | `--shadow-pop`(말풍선·떠 있는 패널) |
| `0 -4px 16px rgba(0, 0, 0, 0.08)` | `css/player.css:11` | `--shadow-sheet`(아래에서 올라오는 시트) |
| `0 6px 20px color-mix(in srgb, var(--ink) 14%, transparent)` | `css/ux.css:42` | `--shadow-pop`(말풍선·떠 있는 패널) |
| `--rg-shadow` 밝은 `0 1px 2px rgba(0,0,0,.06), 0 4px 14px rgba(0,0,0,.06)` / 어두운 `… .4 / .35` | `css/graph.css:53·65` (관계망 3곳) | `--shadow-pop` 의 테마별 값으로 |

### 3-5. 색 — 토큰 밖 하드코딩 (강조색과 별개인 '뜻 색')

| 뜻 | 지금 값 (밝은 / 어두운) | 쓰는 곳 | 묶을 토큰 |
|---|---|---|---|
| 좋음·확인(초록) | `#d1fae5`/`#065f46` · 어두운 `#0f2f26`/`#a7f3d0` · `#6ee7b7` · 막대 `#10b981` | `style.css:2134·2135` (badge-ok), `:2150·2151`, `:4540~4542` (단계 상승 칩 어두운), `:4893` (공연장 비율 막대) | `--ok-bg` · `--ok-ink` · `--ok-line` (밝은/어두운) — 지금 `--up`(`#246b42`)과 초록이 세 가지 |
| 새 정답(호박색) | `#fef3c7`/`#92400e`/`#fcd34d` · 어두운 `#3b2607`/`#fcd34d`/`#92400e` | `style.css:4493~4495`, `:4527~4529` | `--warn-bg`·`--warn-ink`·`--warn-line` 이 이미 비슷한 뜻(값은 다름 `#fbf6e8`/`#6b4509`/`#b87c18`) → 그쪽으로 합치기 |
| 쉬는 팀(회색) | `#e5e7eb`/`#4b5563`/`#d1d5db` · 어두운 `#272b33`/`#9ca3af`/`#3a404c` | `style.css:4342~4344`, `:4348~4350` | `--na-bg`·`--na-ink`·`--line` — 앱 회색은 따뜻한 회색인데 여기만 차가운 회색(Tailwind) |
| 알림 종류 칩(어두운 테마) | 회색 `#1f2430`/`#cbd5e1`/`#334155`, 청록 `#0e2f38`/`#67e8f9`/`#155e75` | `style.css:4549~4557` | 갈래 색 `--branch-*` 의 soft 판(`color-mix`)으로 |
| 큰 무대 S 꼬리표(청록) | `#ecfeff`/`#99f6e4`/`#0f766e` · 어두운 `rgba(20,184,166,.16)`/`rgba(45,212,191,.35)`/`#5eead4` | `style.css:4669~4671`, `:4693~4695` | `--branch-gigs`(`#1b7a78`/`#4eb8b4`) 기반 color-mix |
| 장르 아바타 5색 | 밝은 `#e0e7ff`… 어두운 `#1e2547`… (20개) | `style.css:1852~1862` | `--genre-rock-bg` 등 장르 토큰 묶음(지금은 한 곳에만 있어 급하지 않음) |
| 겹쳐 덮는 어두운 막 | `rgba(8,9,10,.88)` · `rgba(8,9,10,.72)` · `rgba(0,0,0,.48)` | `style.css:1440` (사진 위 글자), `:3736` (확대 보기), `:1541` (휴대폰 메뉴 뒤) | `--scrim: rgba(8,9,10,.72)` 하나로 |
| 그림 회색 | `--viz-compare-2`·`--viz-neutral` `#929190`, `--bar-gigs` `#969087`, `--scene-c-other` `#969087`, `--rg-scene` `#857f75`, `--vfl-same` `#8f897f` | `css/graph.css:10·11·46·767`, `style.css` 토큰 | 거의 같은 회색 5가지 → `--viz-neutral` 하나 |
| 관계망 어두운 바탕 | `--rg-stage`·`--vfl-stage` `#121110` | `css/graph.css:61·766` | `var(--bg)`(어두운 테마 값과 같음) |
| 지도 올린 구역(파랑) | `#2f6fde` / `#7aa7ff` | `css/citymap.css:7·11` | 이미 `--map-hover` 토큰 — 강조색과 일부러 다른 색(사용자 요청) |
| 바깥 브랜드 | 스포티파이 `#1db954`, 멜론 `#00cd3c`, 유튜브 `--brand-youtube` | `css/player.css:131·133` | `--brand-spotify` · `--brand-melon` 로 (브랜드 색이라 강조색 바뀌어도 그대로) |
| 인쇄 회색 | `#111` `#555` `#777` `#ccc` `#fff` | `css/print.css:27~50` | 종이용이라 그대로 두거나 `--print-ink` 등 |

### 3-6. 이상한 참조 (값이 없는 토큰)

| 곳 | 내용 |
|---|---|
| `style.css:4201` | `var(--ink-soft, var(--ink))` — `--ink-soft` 는 어디에도 없어 늘 `--ink`. `--ink-muted` 를 뜻했을 가능성 |
| `css/citymap.css:204` | `var(--text-md, 16px)` — `--text-md` 없음 → 늘 16px(토큰 단계 밖) |
| `css/search.css:11` | `var(--text-h3, var(--text-base))` — `--text-h3` 는 있음(15px) · 대비 필요 없음 |

## 4. 디자인 시안 때 제안 순서

1. 강조색: §1 두 줄(+ 필요하면 `--accent-ink`).
2. 새 토큰 추가: `--space-0-5`(2) · `--space-1-5`(6) · `--radius-sm`(2~3) · `--radius-pill` · `--shadow-pop` · `--shadow-sheet` · `--scrim` · `--ok-*`.
3. §3 표의 값을 가까운 토큰으로 옮기기(화면이 1~2px씩 바뀌니 시안 사진과 같이 확인).
4. 차가운 회색(Tailwind) 3곳을 따뜻한 회색 토큰으로.

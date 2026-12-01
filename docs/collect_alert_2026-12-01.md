# '데이터 수집 확인 필요' 경고 원인 (2026-12-01)

화면 맨 위 경고(11-30 실행분 `docs/data/collect.json`):
- 수집 건수 0건: 상상마당 · regional
- 평소 대비 급감: overtone 614→4 · musicy 794→5 · instagram 3054→187

근거로 본 것: `records/daily_run.log` 11-30 실행 줄, `data/raw/` 날짜별 원본 줄 수, `data/raw/state/collect_runs.json`·`insta_state.json`, 각 `collect_*.py` 설명.
수집기를 따로 다시 돌리지는 않았다(로그만으로 판정이 됨, aside 안 씀).

## 소스별 결론

| 소스 | 진짜 고장? | 원인 | 조치 |
|---|---|---|---|
| 상상마당(sangsangmadang) | 아니요 — 착시 | 새 행만 쓰는 수집기다. 11-30 로그: "목록 1513건 · 음악 공연 1328건 · 상세 11건 읽음(출연 팀 찾음 7) · 새 행 0개". 사이트는 정상으로 읽혔고, 찾은 공연은 이미 받은 것이었다. 성공 기록(`collect_runs.json` last_ok 11-30)이 남았는데, 앱이 '공연 표는 매일 전부 받는다'고 보고 0건을 고장으로 셌다 | 앱 규칙 수정: 수집기가 남긴 '잘 돌았음(ran)'의 새 행 0개는 정상 (`docs/app/collect_health.js isRunZeroAlarm`, 경고 띠·품질 화면 같이 씀) |
| regional(세종 누리락·부산음악창작소 등) | 아니요 — 착시 | 11-30 로그: "합계 629행 중 새 행 0행 (이미 쓴 지역 원본과 겹치는 행은 안 씀)". 페이지는 읽혔고 새 공연이 없었다 | 위와 같음 |
| overtone | 아니요 — 착시 | `collect_webzines.py`는 '마지막 실행 14일 전부터 새 글만' 받는다. 11-27(503)·11-29(614)는 처음 몰아 받은 날이고, 11-30은 진짜 새 글 4개였다(로그 "2026-11-15~ 글 4개 → 4행, 팀 찾음 4/4") | 새 글만 받는 수집기에는 급감 기준을 안 붙임 (`scripts/build_site_data.py NEW_ONLY_SOURCES` → `prev_rows` 비움) |
| musicy(음악취향Y) | 아니요 — 착시 | overtone과 같은 수집기. 11-26(1053)·11-28(794)이 몰아 받은 날, 11-30은 새 글 5개 | 위와 같음 |
| instagram — 3054→187 (11-29 기사) | 경고 숫자는 착시 | 새 게시물만 받는다. 11-27(1622)·11-28(4486)은 계정마다 처음 몰아 받은 날(기준 3054 = 두 날 중앙값)이고, 11-29는 평소 하루치 187이었다 | 위와 같음 (NEW_ONLY_SOURCES) |
| instagram — 11-30 기사 0행 | **예 — 숨은 고장** | 11-30에 254계정 모두 "새 게시물 0개"로 적혔지만, 같은 날 프로필 수집에서는 로그인 벽이 27번 나왔다("⏸ 로그인 벽 3번 연속" 반복). 11-28까지는 계정마다 새 게시물이 보였다(1개 이상 261줄). 막혀서 게시물 목록이 안 보였는데, 수집기가 이것을 '새 글 없음'으로 셌다. 그 결과 232계정의 '연속 0행'이 1씩 늘었다. 3이 되면 확인 주기가 2배로 늘어나니, 사흘 더 막혔다면 주기가 길어졌을 것이다(지금은 영향 없음) | 수집기 수정(`scripts/collect_insta.py`): 로그인 화면이거나 '게시물 n개' 프로필인데 게시물이 하나도 안 보이면 로그인 벽으로 본다. 0개로 세지 않고, 그 계정의 확인일·연속 0행·본 게시물은 그대로 둔다(다음 실행에 다시 봄). 5계정 연속 막히면 그날은 멈춘다(CLAUDE.md "로그인 요구로 막히면 그때만 늦춘다"). 실제 화면에서는 아직 확인하지 못했다(aside 금지) → 오늘 21:00 실행 로그에 '⏸ @계정: 로그인 벽' 줄이 나오는지 보면 된다 |

## 같이 찾은 것

- 경고에 안 보였던 급감도 같은 이유였다. 화면은 앞 3개만 보여 준다. bugs 39165→45, poclanos, muzeplatform 1644→9, hiphople 3565→13 모두 새 앨범·새 글만 받는 수집기라서, 하루 몰아 받은 날이 기준을 끌어올렸다.
- 같은 기간을 매일 다시 읽는 수집기(indiego·indistreet 다가오는 공연)는 계속 급감을 비교한다. 다만 이름표(_history·_backfill) 없이 몰아 받은 날이 기준을 끌어올리지 않도록, 다른 날 중앙값의 5배가 넘는 날은 기준에서 뺀다(`SPIKE_FACTOR`). 예: indistreet 11-28 16936행.
- 새 규칙을 지금 원본(`data/raw/`)에 돌려 보면 급감 0건, 경고감 0건이다. `docs/data/collect.json`은 오늘 21:00 실행이 새 규칙으로 다시 만든다. 그때까지는 overtone·musicy 급감 경고가 남는다. 바로 없애려면 `python3 scripts/build_site_data.py`를 돌리면 된다.

## 남은 점

- 새 수집기를 만들 때 '새 것만 받는' 방식이면 `NEW_ONLY_SOURCES`에 넣어야 한다. 넣지 않으면 급감 비교 대상이 된다(놓치기보다 경고가 뜨는 쪽).
- `data_checks.py`의 '출처별 마지막 수집'은 새 행이 있는 날만 성공으로 본다. 그래서 조용한 웹진(파일이 안 생김)은 이틀 뒤 경고가 뜰 수 있다. 상상마당·지역·KOPIS·선정처럼 `run_log.record_run`을 웹진·인스타 수집기에도 넣으면 해결된다. 이번에는 손대지 않았다.

## 바뀐 파일

- `scripts/collect_insta.py` — 로그인 벽 판정(`profile_blocked`·`meta_post_count`·`LoginWall`), 막힌 계정은 상태를 그대로 두기, `WALL_STOP` 연속이면 멈춤
- `scripts/build_site_data.py` — `NEW_ONLY_SOURCES`(급감 기준 없음), `SPIKE_FACTOR`(몰아 받은 날 기준에서 빼기)
- `docs/app/collect_health.js`(새로 만듦) — `isRunDropped`·`isRunZeroAlarm`(잘 돈 날의 새 행 0개는 정상). `docs/app/db.js`·`docs/app/views/quality.js`가 같이 씀
- 테스트: `tests/test_collect_insta.py`(+2), `tests/test_build_site_data.py`(+2, 몰아 받은 날을 빼는 규칙에 맞춰 기존 기대값 1개 110→105), `tests/js/collect_health.test.mjs`(새로 만듦, 3개)

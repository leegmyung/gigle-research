# 점수 가중치 고르기 (교차 검증)

_자동 생성: `.venv/bin/python scripts/score_tune.py`_

**데이터 갱신 (2026-11-28 오후)**: 과거 기록 되짚기(신호 32,244 → 62,079: 인디스트릿 2018~·포크라노스 2020~·웹진 2020~·인스타 옛 글)와 정답 정리(부산록페 본무대에 섞인 신인 경연 39행 제외·기획사 아이돌 제외·펜타 TOP10 탈락 한 등급 아래·음악취향Y 2023·2024 추가, outcomes.csv 1,272 → 1,218행) 적재. 전 → 후: 후보 8,091 → 15,131행, 정답 84 → 150행, 고른 가중치 평균 AUC 0.809 → 0.878, v0 0.819 → 0.851, 상위 50 적중 합계 고른 것 30 → 41, v0 24 → 39.

**순위 규칙 변경 (2026-11-27)**: 동점 처리를 앱 후보 목록과 같게 바꿨다(점수 → 마지막 신호 최근 순 → md5). 전에는 AUC에서 동점을 절반으로, 상위 K에서 팀 이름 순으로 쳐서 문서 숫자가 앱 화면 순위와 달랐다. 같은 데이터(랩 데이터 2026-11-27 20:36)로 전 → 후: 고른 가중치 평균 AUC 0.786 → 0.805, v0 0.783 → 0.799, 상위 50 적중 합계 고른 것 23 → 23, v0 22 → 22.

기준일 하나를 빼고 나머지 기준일의 평균 AUC가 가장 높은 가중치를 고른 뒤, **뺀 기준일**에서 채점했다(고를 때 안 본 시점).
관찰 기간 24개월(2025-07-01은 데이터 끝 2026-11까지라 약 17개월), 신호 3년·신인 3년·유명 팀 제외, 공연장 수는 최근 2년(2026-11-28 사용자 결정, docs/methods.md). 가중치 후보 10,368가지.

AUC = 정답 팀 하나와 아닌 팀 하나를 골랐을 때 **앱 순위에서** 정답 팀이 더 위에 있을 확률(0.5 = 무작위). 순위는 앱 후보 목록과 같다 — 점수(소수 둘째 자리) 높은 순 → 마지막 신호 최근 순 → md5(team_key). 아래 AUC는 정답 등급 가중(S=3·A=2·B=1). 점수에는 '발굴 신호' 출처만 쓴다(config/source_roles.json).

| 뺀 기준일 | 후보 | 정답 | 고른 가중치(나머지로 고름) | AUC 고른 것 | AUC v0 | AUC 공연 수만 | AUC 갈래 수만 | 상위50 고른 것 | 상위50 v0 |
|---|---|---|---|---|---|---|---|---|---|
| 2023-01-01 | 2,570 | 25 | branch 1 · stage 1 · peer 1 · dmz 0 · gigs 0 · outlets 2 · recent 2 · venues 1 · winner 1 · context 1 · collab 0 · release 1 | 0.897 | 0.852 | 0.753 | 0.812 | 8 | 11 |
| 2023-07-01 | 2,667 | 19 | branch 1 · stage 1 · peer 0 · dmz 0 · gigs 0 · outlets 2 · recent 2 · venues 0 · winner 2 · context 1 · collab 0 · release 1 | 0.808 | 0.767 | 0.696 | 0.746 | 8 | 7 |
| 2024-01-01 | 2,698 | 17 | branch 1 · stage 1 · peer 1 · dmz 0 · gigs 0 · outlets 2 · recent 1 · venues 1 · winner 1 · context 1 · collab 0 · release 1 | 0.930 | 0.913 | 0.808 | 0.872 | 5 | 5 |
| 2024-07-01 | 2,551 | 29 | branch 1 · stage 1 · peer 1 · dmz 0 · gigs 0 · outlets 2 · recent 1 · venues 1 · winner 1 · context 1 · collab 0 · release 1 | 0.870 | 0.853 | 0.768 | 0.803 | 6 | 4 |
| 2025-01-01 | 2,446 | 33 | branch 2 · stage 1 · peer 1 · dmz 0 · gigs 0 · outlets 2 · recent 2 · venues 0 · winner 2 · context 1 · collab 0 · release 1 | 0.861 | 0.851 | 0.776 | 0.788 | 8 | 6 |
| 2025-07-01 | 2,199 | 27 | branch 3 · stage 1 · peer 1 · dmz 0 · gigs 0 · outlets 2 · recent 2 · venues 0 · winner 2 · context 0.5 · collab 0 · release 1 | 0.901 | 0.868 | 0.835 | 0.839 | 6 | 6 |

**평균 AUC (뺀 기준일 기준)**: 고른 가중치 0.878 · v0 0.851 · 공연 수만 0.773 · 갈래 수만 0.810
**상위 50 적중 합계**: 고른 가중치 41 · v0 39 · 고른 가중치가 v0보다 AUC가 높았던 기준일 6/6

## 추천 가중치 (기준일 전체로 고름)

`branch 2 · stage 1 · peer 1 · dmz 0 · gigs 0 · outlets 2 · recent 2 · venues 0 · winner 2 · context 1 · collab 0 · release 1`

교차 검증에서 기준일마다 골라진 가중치의 범위(안정성 확인):

- branch: 1, 2, 3
- stage: 1
- peer: 0, 1
- dmz: 0
- gigs: 0
- outlets: 2
- recent: 1, 2
- venues: 0, 1
- winner: 1, 2
- context: 0.5, 1
- collab: 0
- release: 1

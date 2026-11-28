# 검수 결과 반영 절차 (한 장)

> 사용자가 앱 **검수** 화면에서 누른 뒤 **'결과 복사'** 한 글을 채팅에 붙여 주면, 그 글을 받아 반영하는 순서입니다.
> 기준 문서: [metadata_quality.md](metadata_quality.md) · 미리 돌려 보기: `bash scripts/review_rehearsal.sh`

## 명령 3줄

```bash
# 1) 붙여 받은 글을 파일로 저장한 뒤 반영 (인사말·코드 울타리가 섞여 있어도 읽음)
.venv/bin/python scripts/apply_review.py --paste < 받은글.txt        # 내려받은 CSV 면: apply_review.py 파일.csv

# 2) 제안 목록을 보고, 고칠 것을 설정 파일에 직접 옮김 (아래 표)
open records/review_results/apply_suggestions.md

# 3) 검수 목록·점수판 다시 만들기 (설정을 고쳤으면 그 전에 전체 적재)
.venv/bin/python scripts/review_queue.py && .venv/bin/python scripts/quality_scorecard.py
```

먼저 확인만 하려면 `--dry-run`(아무것도 안 씀), 결과를 다른 폴더에만 쓰려면 `--out-dir <폴더>`.

## 1번이 하는 일

| 무엇 | 어디 | 커밋 |
|---|---|---|
| 판정 누적 (팀·이유마다 가장 최근 것, 메모 포함) | `records/review_results/results.csv` | 안 함(개인 기록) |
| 고칠 것 목록 — 설정 파일별 | `records/review_results/apply_suggestions.md` · `.json` | 안 함 |
| '맞음' 확인 (다음 검수 목록에서 빠짐) | `config/review_confirmed.json` | **함** |
| 표본 검사 집계 (점수판 '정확도') | `config/quality_sample_results.json` | **함** |

- 같은 글을 두 번 넣어도 결과가 같습니다.
- '모름'은 아무 데도 반영하지 않습니다(목록에 그대로 남음).
- 설정 파일은 **자동으로 바뀌지 않습니다.** 근거 링크와 확인 날짜를 붙여 사람이 옮깁니다.

## 2번 — 제안을 어느 설정에 어떻게 옮기나

제안 파일의 '읽어 낸 값'은 자동으로 읽은 초안, '채울 것'은 직접 채워야 하는 칸입니다. 모든 항목에 `reason`(이유) · `evidence`(근거 링크) · `checked`(확인 날짜)를 넣습니다. 파일을 통째로 다시 쓰지 말고 **끝에 덧붙입니다.**

| 줄 종류 · 판정 | 뜻 | 옮길 곳 | 넣는 모양 |
|---|---|---|---|
| 기성 의심 · **맞음** | 기성 팀이 맞다 | `config/debut_overrides.json` → `teams` | `"팀 키": {"debut": "YYYY-MM-DD", "reason", "evidence": [...], "checked"}` |
| 신인 미확인 · **틀림** | 신인이 아니다 | 같은 곳 | 메모의 데뷔 연도를 `debut` 로 (연도만 알면 `YYYY-01-01`, reason 에 '연도만 확인') |
| 표본 · 데뷔일 · **틀림** | 적힌 데뷔일이 틀림 | 같은 곳 | 맞는 날짜로 |
| 장르 추정 · **틀림** / 표본 · 장르 · **틀림** | 장르가 다르다 | `config/genre_overrides.json` → `teams` | `"팀 키": {"genre": "갈래 키", ...}` — 갈래 키는 `config/genre_map.json` 의 것(rock·folk·jazz …) |
| 연결 애매 · **틀림** / 표본 · 링크 · **틀림** | 다른 팀 계정이 붙었다 | `config/link_blocklist.json` → `blocked` | `{"team_key", "platform", "ref": "계정·번호·주소", "reason", "checked"}` |
| 동명 위험 · **맞음** | 다른 사람 프로필이 붙었다 | `config/artist_aliases.json` → `platform_ids` | `{"team", "platform", "id": "맞는 번호", "not": ["틀린 번호"], ...}` — 제안의 `not` 이 붙어 있던 번호 |
| 중복 의심 · **맞음** | 두 이름은 같은 팀 | `config/artist_aliases.json` → `aliases` | `{"main": "대표 이름", "aliases": ["다른 표기"], ...}` |
| 중복 의심 · **틀림** | 서로 다른 팀 | `config/artist_aliases.json` → `distinct` | `{"names": ["이름1", "이름2"], ...}` — 다시 안 뜨게 |
| 표시 이름 이상 · **맞음** | 화면 이름이 이상하다 | `config/artist_aliases.json` → `aliases` | `{"main": "바른 이름", "aliases": [...], "display": true, ...}` |
| 공연장 짝 · 맞음/틀림, 공연장 종류·크기 · 틀림 | 공연장 표기·종류 | 제안 파일에 적힌 곳(`config/venue_aliases.json` · `venues_kr.json` · `venue_capacity.json`) | 제안의 '할 일' 문장대로 |
| 표본 · 공연 출연진 · **틀림** | 출연 기록이 틀림 | 설정이 아니라 **원본·수집 규칙** | 원본 줄을 찾아 원인을 보고, 수집기 규칙을 고치고 테스트를 붙임 |
| 표본 · 수상·선정 · **틀림** | 정답 기록이 틀림 | **정답 원본** | 프로그램·결과·발표일을 원본에서 바로잡음 |

위 표에 없는 조합(예: 기성 의심 · 틀림, 장르 · 맞음)은 고칠 것이 없어서 제안이 생기지 않습니다. '맞음'은 확인 완료로만 적힙니다.

주의할 것:

- **데뷔일·장르·정답을 고치면 순위와 검증 숫자가 바뀝니다.** 사실 바로잡기(근거 2곳 이상)는 바로 넣고, 판단이 갈리는 것(예: 솔로로는 신인인데 밴드 경력이 있는 경우)은 사용자에게 묻습니다.
- 설정을 고친 뒤에는 전체 적재(`load_pg` → `export_lab_data`)가 있어야 화면에 반영됩니다. 적재는 한 사람만 돌립니다.
- 표본 검사의 '틀림'은 그 한 건만 고치지 말고, 같은 종류가 더 있는지(같은 출처·같은 규칙) 살펴봅니다.

## 확인이 지워지지 않는 이유

'맞음' 확인은 문장이 아니라 **핵심 값**(첫 포착일·대표 장르·계정·번호 등)의 지문으로 적힙니다. 적재 뒤 근거 문장이 바뀌어도 핵심 값이 같으면 다시 뜨지 않고, 핵심 값이 바뀌면(예: 더 이른 발매 기록이 새로 들어옴) 다시 뜹니다.

## 잘 안 될 때

| 증상 | 볼 것 |
|---|---|
| "읽을 수 있는 검수 줄이 없어요" | 붙여 받은 글에 첫 줄(`team_key,display_name,…`)이 빠졌는지. 앱에서 '검수 결과 내보내기 (CSV)'로 파일을 받아 다시 |
| 버린 줄이 있다 | 판정이 비어 있거나(메모만 적음) 줄이 중간에 잘린 것 — 그 줄만 다시 받음 |
| 확인했는데 목록에 다시 뜬다 | 핵심 값이 바뀐 것 — 줄의 문장에서 무엇이 달라졌는지 확인 후 다시 판정 |
| 흐름 전체를 미리 보고 싶다 | `bash scripts/review_rehearsal.sh --keep` — 앱에서 20줄을 눌러 복사한 글을 임시 폴더에 반영해 봄(실제 파일은 그대로) |

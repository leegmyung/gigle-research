#!/bin/bash
# 매일 저녁 자동 실행: 수집 → 진행판 갱신 → 일일 기록 → 커밋·push
#   직접 실행: bash scripts/daily_run.sh
#   예약: ~/Library/LaunchAgents/com.crate-digger.daily.plist (scripts/install_daily.sh 로 설치)
# 공개 저장소에는 진행판·일일 기록·대시보드·SQL 결과·랩 데이터만 커밋한다 (원본 data/raw/, 개인 기록 records/ 제외).
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT" || exit 1
export PATH="$HOME/.local/bin:/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin:$PATH"
PY="$ROOT/.venv/bin/python"
DAY="$(TZ=Asia/Seoul date +%Y-%m-%d)"
export RUN_TIMED_DAY="$DAY"          # 자정을 넘겨도 이 실행의 날짜로 기록
T="bash $ROOT/scripts/run_timed.sh"  # 단계 시각 → records/daily_run_steps.tsv (docs/daily_run_budget_2026-11-29.md)
ODD=$(( 10#$(TZ=Asia/Seoul date +%d) % 2 ))   # 격일 번갈아 돌리기 (1 = 홀수일)
RUN_MARK="$(mktemp)"   # 이 실행이 만든 원본 파일 표시 (자정을 넘겨 파일 날짜가 바뀌어도 형식 검사에 포함)
mkdir -p records
LOG="$ROOT/records/daily_run.log"
exec >>"$LOG" 2>&1
echo "===== $DAY $(TZ=Asia/Seoul date +%H:%M:%S) 시작"
if ! bash "$ROOT/scripts/wait_online.sh"; then   # 인터넷이 없으면 헛돌지 않고 끝냄 (최대 1시간 기다림) → 아침 07:30 보조 예약이 다시 돌림
  echo "$DAY" > "$ROOT/records/daily_run.offline"
  echo "===== 끝 (인터넷 없음) $(TZ=Asia/Seoul date +%H:%M:%S)"
  exit 0
fi
rm -f "$ROOT/records/daily_run.offline"

"$PY" scripts/collect_poclanos.py --days 3 || echo "⚠️ 포크라노스 수집 실패"
"$PY" scripts/collect_muzeplatform.py || echo "⚠️ 뮤즈플랫폼 신보 수집 실패"   # 셀프 유통 신보 목록 (공개 페이지, 검증 대기 출처)
"$PY" scripts/collect_selection.py --site all || echo "⚠️ 선정 명단(부산 루키즈·세종·경북) 수집 실패"
"$PY" scripts/collect_superrookie.py || echo "⚠️ 슈퍼루키챌린지 수집 실패"
"$PY" scripts/collect_regional_gigs.py || echo "⚠️ 지역 공연(세종 누리락 등) 수집 일부 실패"   # 공개 페이지(aside 안 씀)
"$PY" scripts/collect_kopis.py || echo "⚠️ KOPIS 공연 수집 실패"   # 공개 API(KOPIS_API_KEY), 지난 7일~앞으로 60일
[ "$(TZ=Asia/Seoul date +%u)" = 1 ] && { "$PY" scripts/collect_festivallife.py --pages 3 || echo "⚠️ 페스티벌라이프 목록 실패"; }   # 월요일: 국내 페스티벌 날짜·장소 목록 (공개 페이지)
"$PY" scripts/collect_trackzero.py || echo "⚠️ 멜론 트랙제로 수집 실패"   # 새 글만, 공개 페이지(aside 안 씀)
"$PY" scripts/collect_webzines.py || echo "⚠️ 웹 매거진(음악취향Y·IZM·VISLA 등) 수집 실패"   # 새 글만(마지막 실행 14일 전부터), 공개 API·목록(aside 안 씀)
"$PY" scripts/collect_ssm_shows.py || echo "⚠️ 상상마당 공연 수집 실패"   # 끝난 공연은 상태 파일로 건너뜀, 공개 JSON(aside 안 씀)
$T --limit 300 --skip-after 22:30 moss "$PY" scripts/collect_moss.py || echo "⚠️ 모스(moss.events) 파티·공연 수집 실패"   # 첫 화면·이벤트 페이지만(robots: /api 막힘 지킴), 약 10초 → raw_kr_event_*.jsonl
$T --limit 300 --skip-after 22:30 visla_parties "$PY" scripts/collect_visla_parties.py || echo "⚠️ VISLA 파티 글 수집 실패"   # 공개 검색 API, 날짜·장소 있는 글만, 약 10초
if command -v aside >/dev/null 2>&1; then
  "$PY" scripts/collect_gigs.py --site all --days 7 || echo "⚠️ 공연 수집 일부 실패 (aside 앱이 꺼져 있으면 실패해요)"
  $T --limit 600 --skip-after 22:30 ra "$PY" scripts/collect_ra.py || echo "⚠️ RA 서울 파티 수집 실패 (aside 앱이 꺼져 있으면 실패해요)"   # ra.co 서울 목록·이벤트 페이지(일반 요청 403이라 aside, /api·/graphql 안 씀, 페이지 최대 40) → raw_kr_event_*_ra.jsonl
  "$PY" scripts/collect_platforms.py --days 3 || echo "⚠️ 음원 플랫폼 신보 수집 전부 실패 (일부 실패는 위 로그에 ⚠️로 표시)"
  "$PY" scripts/collect_artists.py || echo "⚠️ 아티스트 프로필(멜론) 수집 실패"
  "$PY" scripts/collect_hiphople.py --no-time-guard || echo "⚠️ 힙합엘이 국내 뉴스 수집 실패"
  "$PY" scripts/melon_names.py || echo "⚠️ 멜론 보강 명단 만들기 실패"
  NAMES="$(ls -t data/raw/review/melon_names_*.txt 2>/dev/null | head -1)"   # 후보·수상 팀 프로필 보강 (한도 없이 명단 전체)
  [ -n "$NAMES" ] && { $T --limit 1500 --skip-after 22:15 melon_names "$PY" scripts/collect_artists.py --names-file "$NAMES" --limit 120 || echo "⚠️ 후보 팀 멜론 프로필 보강 실패"; }
  "$PY" scripts/profile_queue.py || echo "⚠️ 멜론 고른 큐 만들기 실패"   # 후보 풀 전체를 정답 여부 안 보고 (팀 키 해시 순)
  pgrep -f melon_queue_runner.sh >/dev/null || $T --limit 1200 --skip-after 22:20 melon_queue "$PY" scripts/collect_artists.py --names-file data/raw/state/profile_queue.txt --limit 100 || echo "⚠️ 멜론 고른 큐 프로필 실패"   # 하루 250팀 (검색 막힘 대비)
  "$PY" scripts/collect_artists.py --refresh || echo "⚠️ 멜론 팬 수 다시 받기 실패"   # 관찰 팀 팬 수 7일마다 (팬 수 날짜별 기록용)
  if [ "$(TZ=Asia/Seoul date +%u)" = 1 ]; then   # 월요일: 팔로워 관찰 목록 다시 보기 (docs/followers_plan.md)
    "$PY" scripts/collect_indistreet_sns.py || echo "⚠️ 인디스트릿 공식 SNS 실패"   # 30일 지난 팀만 (약 1~2분)
    "$PY" scripts/collect_indiego_sns.py || echo "⚠️ 인디고 공식 인스타 실패"   # 30일 지난 팀만
    "$PY" scripts/followers_watch.py || echo "⚠️ 팔로워 관찰 목록 실패"
    [ -s data/raw/state/followers_watch_melon_extra.txt ] && { "$PY" scripts/collect_artists.py --ids-file data/raw/state/followers_watch_melon_extra.txt || echo "⚠️ 관심 팀 멜론 팬 수 다시 받기 실패"; }
    "$PY" scripts/collect_ig_artists.py --handles-file data/raw/state/followers_watch_instagram.txt --limit 220 || echo "⚠️ 관찰 팀 인스타 팔로워 다시 보기 실패"
  fi
  [ "$(TZ=Asia/Seoul date +%d)" = 01 ] && { "$PY" scripts/collect_hello_rookie_applicants.py || echo "⚠️ 헬로루키 응모 목록 실패"; }   # 매달 1일: 올해 응모작 (aside, 팀·곡 제목·응모일만)
  [ "$(TZ=Asia/Seoul date +%d)" = 01 ] && { "$PY" scripts/collect_moonlight_walk.py --pages 2 || echo "⚠️ 천안 달빛산책 블로그 실패"; }   # 매달 1일 (aside, 약 5초)
  $T --limit 1800 --skip-after 22:30 insta "$PY" scripts/collect_insta.py || echo "⚠️ 인스타 매거진 수집 실패"   # 가장 오래 걸려서 aside 묶음 끝쪽 (길어져도 다른 수집이 안 밀리게, 바로 뒤 새 태그 프로필만)
  "$PY" scripts/collect_ig_artists.py --limit 100 || echo "⚠️ 인스타 아티스트 프로필(새로 태그된 계정) 수집 실패"   # 그날 인스타 글에 새로 태그된 계정, 하루 100개(차단 위험 관리)
  $T --limit 600 --skip-after 22:40 insta_caption_dates "$PY" scripts/insta_caption_dates.py || echo "⚠️ 인스타 라인업 글 공연 날짜 보강 실패"   # 날짜 없는 공연장 라인업 글을 다시 열어 캡션 전체에서 날짜 (하루 60개, 약 3분) → build_events 가 읽음
else
  echo "⚠️ aside 명령이 없어 공연·인스타·음원 플랫폼 수집을 건너뜀"
fi
"$PY" scripts/fan_history.py || echo "⚠️ 팬 수 기록 실패"
"$PY" scripts/collect_spotify.py || echo "⚠️ 스포티파이 발매 이력 수집 일부 실패 (하루 한도에 걸리면 다음 날 이어서)"
"$PY" scripts/collect_spotify_collabs.py --max-requests 1500 || echo "⚠️ 스포티파이 협업 수집 일부 실패 (한도에 걸리면 다음 날 이어서)"
NEW_RAW="$(find data/raw -maxdepth 1 -name "*.csv" -newer "$RUN_MARK" | sort)"
[ -n "$NEW_RAW" ] && { "$PY" scripts/validate_csv.py $NEW_RAW || echo "⚠️ 형식 검사에서 오류 발견 (진행판에 실패로 표시됨)"; }
"$PY" scripts/collect_videos.py || echo "⚠️ 유튜브 무대 영상 수집 일부 실패 (하루 한도에 걸리면 다음 날 이어서)"
[ "$ODD" = 1 ] && { $T --limit 600 --skip-after 22:50 musicbrainz "$PY" scripts/collect_musicbrainz.py --max-requests 600 || echo "⚠️ MusicBrainz 링크 일부 실패"; }
"$PY" scripts/en_names.py || echo "⚠️ 영문 활동명 모으기 실패"
"$PY" scripts/yt_channel_search.py --max-searches 30 $([ "$ODD" = 1 ] && echo --photo-gaps) || echo "⚠️ 유튜브 채널 검색 일부 실패"   # 홀수일: 사진 빈칸 팀 · 짝수일: 바로 듣기 빈칸 팀 (횟수는 그대로)
"$PY" scripts/collect_yt_channels.py --budget 400 || echo "⚠️ 유튜브 공식 채널 일부 실패"
"$PY" scripts/build_site_data.py || echo "⚠️ 진행판 데이터 갱신 실패"
case "$(TZ=Asia/Seoul date +%m)" in 01|02|03) "$PY" scripts/collect_outcome_pages.py --site khha || echo "⚠️ 한국힙합어워즈 후보·수상 수집 실패" ;; esac   # 1~3월만 (정답)
case "$(TZ=Asia/Seoul date +%m)" in 08|09|10) "$PY" scripts/collect_outcome_pages.py --site burock || echo "⚠️ 부산록페 라인업 수집 실패" ;; esac   # 8~10월만 (정답, 루키즈는 자동으로 뺌)
case "$(TZ=Asia/Seoul date +%m)" in 12|01) "$PY" scripts/collect_year_end_rookies.py || echo "⚠️ 연말 결산(음악취향Y·IZM 올해의 신인) 수집 실패" ;; esac   # 12월·1월만 (정답)
[ "$ODD" = 0 ] && { $T --limit 900 --skip-after 22:45 bugs_artists "$PY" scripts/collect_bugs_artists.py --max 150 || echo "⚠️ 벅스 아티스트(장르·데뷔) 받기 실패"; }   # aside, 장르 빈칸·짐작 팀 검색
[ "$ODD" = 1 ] && { $T --limit 900 --skip-after 22:45 bugs_genre "$PY" scripts/collect_bugs_genre.py --max 120 || echo "⚠️ 벅스 앨범 장르 받기 실패"; }   # aside, 장당 약 4초 (장르 짐작·빈칸 팀의 벅스 앨범)
"$PY" scripts/load_pg.py || echo "⚠️ PostgreSQL 적재 실패 (brew services start postgresql@17 확인)"
"$PY" scripts/artist_xref.py --load-pg || echo "⚠️ 아티스트 연결표(같은 팀 다른 표기) 갱신 실패"
"$PY" scripts/venue_xref.py --load-pg || echo "⚠️ 공연장 연결표 갱신 실패"
$T --limit 900 ticket_links "$PY" scripts/ticket_links.py || echo "⚠️ 예매 링크 보강 일부 실패"   # 인디스트릿 공연 페이지(robots 허용 /gigs/)·KOPIS 공연상세 relates → data/raw/state/ticket_links.json (하루 각 300건, 약 5분) → build_events 가 채움
"$PY" scripts/build_events.py || echo "⚠️ 공연·파티 한 줄 표(events.parquet) 실패"   # 공연 원본+인스타 라인업+파티 원본 → 겹침 합치기 (docs/events_schema.md), 약 5초
$T --limit 300 taste_als "$PY" scripts/taste_als.py || echo "⚠️ 비슷한 팀(ALS) 계산 실패"   # 이벤트 표 뒤: 팀 × (출연·페스티벌·기사·레이블·소속사) → docs/data/similar/ (약 6초)
"$PY" scripts/build_dashboard_data.py || echo "⚠️ 데이터 대시보드 갱신 일부 실패"
"$PY" scripts/run_pg_queries.py || echo "⚠️ SQL 결과 문서 일부 실패"
"$PY" scripts/collect_artist_images.py || echo "⚠️ 아티스트 사진 수집 일부 실패"
[ "$ODD" = 0 ] && { $T --limit 1200 --skip-after 22:40 itunes "$PY" scripts/collect_itunes.py --max-requests 300 || echo "⚠️ iTunes 미리듣기 일부 실패"; }   # 약 18분
"$PY" scripts/export_lab_data.py || echo "⚠️ 랩(설정형 분석 도구) 데이터 갱신 실패"
"$PY" scripts/genre_seen.py || echo "⚠️ 장르 처음 확인한 날(genre_seen.csv) 갱신 실패"   # 랩 내보내기 뒤(teams·signals 를 읽음), 장르 검증의 기준일 시점 판용
"$PY" scripts/key_aliases.py || echo "⚠️ 옛 팀 키 → 새 키 표(key_aliases.csv) 갱신 실패"   # 랩 내보내기 뒤·점수 스냅샷 앞: 키가 바뀐 팀의 관심·비교·주소·지난주 순위 비교를 잇는다
[ "$(TZ=Asia/Seoul date +%u)" = 1 ] && { "$PY" scripts/source_roles_doc.py || echo "⚠️ 출처 분류 문서 갱신 실패"; }   # 월요일: 출처 성적표 표 자동 갱신
"$PY" scripts/source_review.py || echo "⚠️ 출처 재분류 제안 실패"
if [ "$(TZ=Asia/Seoul date +%u)" = 1 ]; then "$PY" scripts/festival_outcome_retest.py --json docs/data/festival_validation.json || echo "⚠️ 페스티벌 판(두 번째 검증 지표) 실패"; fi   # 월요일만: score_review 앞 (그 결과를 읽음)
if [ "$(TZ=Asia/Seoul date +%u)" = 1 ]; then "$PY" scripts/score_review.py || echo "⚠️ 점수 재검토 실패"; fi   # 월요일만 (약 3분)
if [ "$(TZ=Asia/Seoul date +%u)" = 1 ]; then bash scripts/refresh_analyses.sh || echo "⚠️ 분석 문서 일부 다시 만들기 실패"; fi   # 월요일만 (약 2분, 부하 높으면 더)
"$PY" scripts/collect_video_stats.py || echo "⚠️ 유튜브 지표 수집 실패"
"$PY" scripts/export_video_momentum.py || echo "⚠️ 유튜브 7일 증가량 실패"
if [ "$(TZ=Asia/Seoul date +%u)" = 1 ]; then "$PY" scripts/export_excel.py || echo "⚠️ 주간 엑셀 실패"; fi   # 월요일만
"$PY" scripts/lab_snapshot.py || echo "⚠️ 점수 스냅샷 실패 (.venv에 duckdb 필요)"
"$PY" scripts/coverage_targets.py || echo "⚠️ 사진·바로 듣기 대상 실패"
bash scripts/build_app_extras.sh || echo "⚠️ 앱 보조 데이터(공연장·도시·페스티벌·라인업·사건·알림) 일부 실패"   # 스냅샷 뒤(알림의 순위 비교에 씀)
if [ "$(TZ=Asia/Seoul date +%u)" = 1 ]; then "$PY" scripts/quality_scorecard.py || echo "⚠️ 품질 점수판 실패"; fi   # 월요일만: 채움률·일치율·최신성·정확도 주간 기록
"$PY" scripts/build_scene_map.py || echo "⚠️ 사운드 지도 실패"
"$PY" scripts/daily_note.py "$DAY" || echo "⚠️ 일일 기록 실패"
"$PY" scripts/outcome_calendar.py || echo "⚠️ 정답 발표 일정표 갱신 실패"   # 다음 발표 예상·늦음 표시 (홈 '곧 발표' 줄)
"$PY" scripts/data_checks.py || echo "⚠️ 데이터 검사에서 실패 항목 발견 (docs/data_checks.md)"
"$PY" scripts/review_inbox.py --count || echo "⚠️ 열린 검수 이슈 세기 실패"   # 세기만(반영은 코디네이터가 review_inbox.py — config 를 고치므로) → docs/data/review_inbox.json
if [ "$(TZ=Asia/Seoul date +%u)" = 1 ]; then bash scripts/e2e_check.sh > records/e2e_check.log 2>&1 || echo "⚠️ 앱 화면 점검 실패 (records/e2e_check.log)"; fi   # 월요일만 (약 5분, 크롬 필요)
"$PY" scripts/prediction_log.py $( [ "$(TZ=Asia/Seoul date +%u)" = 1 ] && echo --freeze ) || echo "⚠️ 예측 명단 채점 실패"   # 매일 채점, 월요일만 새 명단 고정 (docs/predictions/)
"$PY" scripts/build_status_report.py || echo "⚠️ 진행 점검표 실패"   # 일일 기록까지 끝난 뒤 (최근 기록 링크 포함)

git add docs/data/collect.json "docs/log/$DAY.md" docs/data/dashboard.json docs/sql/README.md docs/lab/data docs/data/source_review.json docs/report docs/status_report.html docs/data/score_review.json docs/score_tuning.md docs/source_roles.md docs/fan_history.md docs/debut_cohort.md docs/missed_analysis.md docs/rule_leakage.md docs/same_house.md docs/genre_bias.md docs/score_model.md docs/candidate_audit.md docs/discovery_stage.md docs/data/alerts.json docs/data_checks.md docs/data/data_checks.json docs/venues_kr.md docs/data/quality_scorecard.json docs/quality_scorecard.md docs/data/festival_validation.json docs/predictions docs/outcome_calendar.md docs/data/outcome_calendar.json docs/data/review_inbox.json docs/data/events.parquet docs/data/events_upcoming.json
if git diff --cached --quiet; then
  echo "바뀐 내용 없음 → 커밋 안 함"
else
  git commit -q -m "chore: $DAY 일일 수집·기록" && git push -q origin main && echo "✅ 커밋·push 완료" || echo "❌ 커밋 또는 push 실패"
fi
echo "===== 끝 $(TZ=Asia/Seoul date +%H:%M:%S)"

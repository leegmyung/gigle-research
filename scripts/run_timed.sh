#!/bin/bash
# 매일 실행 단계 하나를 감싸 걸린 시간을 남긴다 → records/daily_run_steps.tsv (day·name·start·end·seconds·code·note)
#   bash scripts/run_timed.sh [--limit 초] [--skip-after HH:MM] 이름 명령 [인자...]
#   예: bash scripts/run_timed.sh --limit 1500 --skip-after 22:30 insta "$PY" scripts/collect_insta.py || echo "⚠️ ..."
# - 명령의 출력·종료 코드를 그대로 넘긴다(daily_run 의 '|| echo ⚠️' 가 그대로 동작).
# - --limit: 그 초를 넘기면 명령이 띄운 손자 프로세스까지 묶음째 끄고 124 (note 'limit N초').
# - --skip-after: 서울 시각이 그 시각을 지났으면 명령을 안 돌리고 0 (code 'skip'). 정오 전 시각은 '다음 날 새벽'으로 봐서
#   자정을 넘긴 뒤에도 '늦음'으로 친다 — 날짜가 바뀌어 기록이 꼬이지 않게 23:30 안에 끝내기 (docs/daily_run_budget_2026-11-29.md).
# 환경변수: RUN_TIMED_TSV(기록 파일) · RUN_TIMED_DAY(이 실행의 날짜 — daily_run 이 시작 때 정한 DAY) · RUN_TIMED_NOW(시험용 지금 HH:MM)
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TSV="${RUN_TIMED_TSV:-$ROOT/records/daily_run_steps.tsv}"
DAY="${RUN_TIMED_DAY:-$(TZ=Asia/Seoul date +%Y-%m-%d)}"
KILL_GRACE=5   # TERM 뒤 KILL 까지 기다리는 초

usage() { echo "사용법: run_timed.sh [--limit 초] [--skip-after HH:MM] 이름 명령 [인자...]" >&2; exit 2; }

LIMIT=""
SKIP_AFTER=""
while [ $# -gt 0 ]; do
  case "$1" in
    --limit) [[ "${2:-}" =~ ^[0-9]+$ ]] || usage; LIMIT="$2"; shift 2 ;;
    --skip-after) [[ "${2:-}" =~ ^[0-9]{2}:[0-9]{2}$ ]] || usage; SKIP_AFTER="$2"; shift 2 ;;
    --) shift; break ;;
    -*) usage ;;
    *) break ;;
  esac
done
[ $# -ge 2 ] || usage
NAME="$1"
shift

now_hms() { TZ=Asia/Seoul date +%H:%M:%S; }

# HH:MM → 저녁 기준 분 (정오 전이면 +24시간: 자정 넘은 새벽은 늦은 시각)
eve_minutes() {
  local h=$((10#${1%%:*})) m=$((10#${1##*:}))
  [ "$h" -lt 12 ] && h=$((h + 24))
  echo $((h * 60 + m))
}

record() {   # start end seconds code note
  mkdir -p "$(dirname "$TSV")"
  [ -s "$TSV" ] || printf 'day\tname\tstart\tend\tseconds\tcode\tnote\n' >>"$TSV"
  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$DAY" "$NAME" "$1" "$2" "$3" "$4" "$5" >>"$TSV"
}

if [ -n "$SKIP_AFTER" ]; then
  NOW="${RUN_TIMED_NOW:-$(TZ=Asia/Seoul date +%H:%M)}"
  if [ "$(eve_minutes "$NOW")" -ge "$(eve_minutes "$SKIP_AFTER")" ]; then
    t="$(now_hms)"
    echo "⏭ $NAME 건너뜀 ($SKIP_AFTER 지남 — 23:30 안에 끝내려고)"
    record "$t" "$t" 0 skip "skip-after $SKIP_AFTER"
    exit 0
  fi
fi

START="$(now_hms)"
T0=$(date +%s)
NOTE=""
if [ -z "$LIMIT" ]; then
  "$@"
  RC=$?
else
  FIRED="$(mktemp)"
  rm -f "$FIRED"
  set -m   # 명령을 자기 프로세스 묶음으로 띄워 시간 초과 때 손자까지 끈다
  "$@" &
  PID=$!
  ( sleep "$LIMIT"; touch "$FIRED"; kill -TERM -- -"$PID" 2>/dev/null; sleep "$KILL_GRACE"; kill -KILL -- -"$PID" 2>/dev/null ) &
  WATCH=$!
  wait "$PID"
  RC=$?
  kill -- -"$WATCH" 2>/dev/null
  wait "$WATCH" 2>/dev/null
  set +m
  if [ -e "$FIRED" ]; then
    RC=124
    NOTE="limit ${LIMIT}s"
    echo "⚠️ $NAME ${LIMIT}초를 넘겨 껐어요" >&2
    rm -f "$FIRED"
  fi
fi
record "$START" "$(now_hms)" $(($(date +%s) - T0)) "$RC" "$NOTE"
exit "$RC"

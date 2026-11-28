#!/bin/bash
# 멜론 고른 큐(data/raw/state/profile_queue.txt)를 막힐 때까지 계속 받는 회차 스크립트.
#   bash scripts/melon_queue_runner.sh [시간=20] [한 회차 검색 수=300]
# 한 회차 = 큐 다시 만들기(profile_queue.py) → 검색 CHUNK개 + 찾은 팀 프로필(collect_artists.py --names-file).
# 검색 페이지가 모두 막히면 수집기가 종료 코드 3으로 멈춘다 → 풀릴 때까지 PROBE_EVERY초마다 확인(--probe)만 하고 이어서.
# 막혔을 때 말고는 일부러 쉬지 않는다 (2026-11-26 사용자 지시). 큐가 비거나, 회차를 돌아도 큐가 줄지 않거나,
# 시간이 다 되면 끝. 수집기끼리는 잠금(data/raw/state/melon.lock)으로 한 번에 하나만 돈다 — 21시 매일 실행과 겹쳐도 안전.
# 막힘·확인 기록은 data/raw/state/melon_search_log.jsonl (막히는 조건 재기용).
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT" || exit 1
export PATH="$HOME/.local/bin:/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin:$PATH"
PY="${MELON_RUNNER_PY:-$ROOT/.venv/bin/python}"
QUEUE="${MELON_QUEUE:-data/raw/state/profile_queue.txt}"
PROBE_EVERY="${MELON_PROBE_EVERY:-300}"   # 막혔을 때 확인 간격(초)
HOURS="${1:-20}"
CHUNK="${2:-300}"
MAX_FAILS=3
END=$(awk -v h="$HOURS" -v n="$(date +%s)" 'BEGIN { printf "%d", n + h * 3600 }')

log() { echo "[$(date '+%m-%d %H:%M:%S')] $*"; }
time_left() { [ "$(date +%s)" -lt "$END" ]; }

# 회차 스크립트도 한 번에 하나만 (하루 여러 번 예약해도 앞 것이 돌고 있으면 뒤 것은 바로 끝).
# mkdir 은 한 번에 하나만 성공한다. 남은 잠금의 번호가 끝난 프로세스면 이어받는다.
RUNNER_LOCK="${MELON_RUNNER_LOCK:-data/raw/state/melon_runner.lock.d}"
if ! mkdir "$RUNNER_LOCK" 2>/dev/null; then
  old=$(cat "$RUNNER_LOCK/pid" 2>/dev/null || true)
  if [ -n "$old" ] && kill -0 "$old" 2>/dev/null; then
    log "회차 스크립트가 이미 돌고 있음(pid $old) — 끝"
    exit 0
  fi
  log "남은 잠금(pid ${old:-?}, 이미 끝난 프로세스) — 이어받음"
fi
echo $$ >"$RUNNER_LOCK/pid"
trap 'rm -rf "$RUNNER_LOCK"' EXIT

wait_until_open() {   # 검색이 풀릴 때까지 확인. 풀리면 0, 시간이 다 되면 1
  while time_left; do
    if "$PY" scripts/collect_artists.py --probe; then
      log "검색 풀림 — 이어서"
      return 0
    fi
    sleep "$PROBE_EVERY"
  done
  return 1
}

fails=0
prev=-1
while time_left; do
  "$PY" scripts/profile_queue.py || { log "⚠️ 큐 만들기 실패 — 멈춤"; exit 1; }
  n=$(grep -c . "$QUEUE" 2>/dev/null || true)
  n=${n:-0}
  if [ "$n" -eq 0 ]; then log "✅ 큐가 비었음 — 끝"; exit 0; fi
  if [ "$n" -eq "$prev" ]; then log "큐가 줄지 않음(${n}개) — 같은 일을 되풀이하지 않고 멈춤"; exit 0; fi
  prev=$n
  log "회차 시작: 큐 ${n}개 · 이번 검색 ${CHUNK}개"
  "$PY" scripts/collect_artists.py --names-file "$QUEUE" --limit "$CHUNK"
  rc=$?
  case $rc in
    0) fails=0 ;;
    3) fails=0
       prev=-1   # 막혀서 덜 줄어든 것은 '진전 없음'으로 치지 않음
       log "⚠️ 멜론 검색 막힘 — ${PROBE_EVERY}초마다 확인"
       wait_until_open || break ;;
    *) fails=$((fails + 1))
       prev=-1
       log "⚠️ 회차 실패(종료 코드 $rc, 연속 ${fails}번)"
       if [ "$fails" -ge "$MAX_FAILS" ]; then log "연속 실패 ${MAX_FAILS}번 — 멈춤"; exit 1; fi ;;
  esac
done
log "시간 다 됨(${HOURS}시간) — 멈춤"
exit 0

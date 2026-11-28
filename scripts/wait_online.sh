#!/bin/bash
# 인터넷 연결 확인 — 매일 실행(scripts/daily_run.sh) 맨 앞에서 부른다 (2026-11-28 21시 실행이 끊김으로 통째로 헛돈 뒤).
#   bash scripts/wait_online.sh        # 연결되면 0, 끝까지 안 되면 1
# 순서: 바로 WAIT_ONLINE_TRIES(3)번 확인(사이 WAIT_ONLINE_RETRY_SEC 5초) → 안 되면 WAIT_ONLINE_INTERVAL_SEC(600 = 10분)마다
#       다시, 최대 WAIT_ONLINE_MAX_WAIT_SEC(3600 = 1시간) → 그래도 안 되면 '인터넷 없음' 한 줄을 쓰고 1로 끝낸다.
# 확인 방법: 잘 알려진 두 사이트 중 하나라도 10초 안에 응답하면 연결됨 (주소 찾기 실패·응답 없음 = 끊김).
# 테스트용: WAIT_ONLINE_CHECK(확인 명령) · WAIT_ONLINE_SLEEP(잠자기 명령, 기본 sleep)을 바꿀 수 있다.
set -u
TRIES="${WAIT_ONLINE_TRIES:-3}"
RETRY_SEC="${WAIT_ONLINE_RETRY_SEC:-5}"
INTERVAL_SEC="${WAIT_ONLINE_INTERVAL_SEC:-600}"
MAX_WAIT_SEC="${WAIT_ONLINE_MAX_WAIT_SEC:-3600}"
SLEEP="${WAIT_ONLINE_SLEEP:-sleep}"
CHECK="${WAIT_ONLINE_CHECK:-curl -s -o /dev/null --max-time 10 -I https://www.google.com || curl -s -o /dev/null --max-time 10 -I https://www.naver.com}"

online() { bash -c "$CHECK" >/dev/null 2>&1; }

for ((i = 1; i <= TRIES; i++)); do
  if online; then
    echo "✅ 인터넷 연결됨"
    exit 0
  fi
  [ "$i" -lt "$TRIES" ] && $SLEEP "$RETRY_SEC"
done

waited=0
while [ "$waited" -lt "$MAX_WAIT_SEC" ]; do
  echo "⏳ 인터넷 없음 — $((INTERVAL_SEC / 60))분 뒤 다시 확인 (기다린 시간 $((waited / 60))분 / 최대 $((MAX_WAIT_SEC / 60))분)"
  $SLEEP "$INTERVAL_SEC"
  waited=$((waited + INTERVAL_SEC))
  if online; then
    echo "✅ 기다린 끝에 인터넷 연결됨 ($((waited / 60))분 기다림)"
    exit 0
  fi
done

echo "❌ 인터넷 없음 — $((MAX_WAIT_SEC / 60))분 기다려도 연결 안 됨, 오늘 수집을 건너뜀"
exit 1

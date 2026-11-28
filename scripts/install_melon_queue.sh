#!/bin/bash
# 멜론 고른 큐 회차 스크립트(scripts/melon_queue_runner.sh)를 하루 두 번 예약한다 (기본 01:00 · 13:00, 한 번에 11시간).
#   bash scripts/install_melon_queue.sh --print        # 설치하지 않고 예약 내용(plist)만 보기
#   bash scripts/install_melon_queue.sh                # 01:00 · 13:00 설치
#   bash scripts/install_melon_queue.sh 2 14           # 02:00 · 14:00
#   해제: launchctl unload ~/Library/LaunchAgents/com.crate-digger.melon-queue.plist && rm 그 파일
# 앞 회차 스크립트가 아직 돌면 뒤 것은 바로 끝나고(회차 스크립트 잠금), 21시 매일 실행과는 멜론 잠금으로 번갈아 돈다.
# 도는 동안만 맥이 잠들지 않게 caffeinate -i 로 감싼다(잠들면 수집이 멈춤). 큐가 비면 바로 끝나므로 다 받은 뒤에도 그대로 두면 새로 생긴 팀만 받는다.
set -eu
PRINT=0
if [ "${1:-}" = "--print" ]; then PRINT=1; shift; fi
FIRST="${1:-1}"
SECOND="${2:-13}"
HOURS=11
CHUNK=300
ROOT="$(cd "$(dirname "$0")/.." && pwd -P)"
LABEL="com.crate-digger.melon-queue"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"

plist() {
  cat <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key>
  <array><string>/usr/bin/caffeinate</string><string>-i</string><string>/bin/bash</string><string>$ROOT/scripts/melon_queue_runner.sh</string><string>$HOURS</string><string>$CHUNK</string></array>
  <key>StartCalendarInterval</key>
  <array>
    <dict><key>Hour</key><integer>$FIRST</integer><key>Minute</key><integer>0</integer></dict>
    <dict><key>Hour</key><integer>$SECOND</integer><key>Minute</key><integer>0</integer></dict>
  </array>
  <key>StandardOutPath</key><string>$ROOT/records/melon_runner.log</string>
  <key>StandardErrorPath</key><string>$ROOT/records/melon_runner.log</string>
</dict>
</plist>
EOF
}

if [ "$PRINT" = 1 ]; then plist; exit 0; fi
case "$ROOT" in
  "$HOME/Desktop"*|"$HOME/Documents"*|"$HOME/Downloads"*)
    echo "⚠️ 프로젝트가 $ROOT 에 있어요. macOS 보안 때문에 자동 실행이 실패해요. ~/Projects 같은 곳으로 옮긴 뒤 다시 실행하세요." >&2
    exit 1 ;;
esac
mkdir -p "$HOME/Library/LaunchAgents" "$ROOT/records"
plist >"$PLIST"
launchctl unload "$PLIST" 2>/dev/null || true
launchctl load "$PLIST"
echo "✅ 멜론 고른 큐를 매일 $(printf '%02d:00' "$FIRST") · $(printf '%02d:00' "$SECOND")에 ${HOURS}시간씩 돌도록 예약했어요: $PLIST"

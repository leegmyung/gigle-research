#!/bin/bash
# 전체 적재 한 번에 — 코디네이터가 손으로 돌리던 'DB 적재 → 랩 데이터 → 앱 데이터 → 검사' 묶음 (2026-11-29).
#   bash scripts/full_load.sh                  # 처음부터 끝까지
#   bash scripts/full_load.sh --dry-run        # 돌릴 명령만 출력 (아무것도 안 돌림)
#   bash scripts/full_load.sh --from export_lab_data   # 중간 단계부터 (실패한 단계부터 이어서)
#   bash scripts/full_load.sh --e2e            # 맨 끝에 앱 화면 점검(e2e_check.sh, 약 5분·크롬 필요)까지
#   bash scripts/full_load.sh --list           # 단계 이름만
# 순서(인자는 scripts/daily_run.sh 에서 쓰는 그대로):
#   artist_xref --load-pg → load_pg → venue_xref --load-pg → export_lab_data → key_aliases → genre_seen → lab_snapshot
#   → build_app_extras.sh(venue_profiles·venue_index·venue_districts 포함) → quality_scorecard → prediction_log
#   → outcome_calendar → data_checks → (--e2e) e2e_check
#   - artist_xref 를 load_pg 앞에: load_pg 가 끝에 core 뷰를 다시 만들 때 ref.artist_xref 가 있어야 연결표를 쓰는 뷰가 만들어진다
#     (artist_xref 는 원본 CSV 를 읽고 ref 표만 비우고 채움). venue_xref 표는 뷰가 그대로 참조해서 load_pg 뒤에 채워도 반영된다.
#   - prediction_log 는 채점만 (명단 고정 --freeze 는 월요일 매일 실행만).
# 단계마다 nice -n 10, 걸린 시간·성공 여부 → records/full_load_steps.tsv (run·step·start·end·seconds·status·code).
# 한 단계가 실패하면 거기서 멈추고 어느 단계인지와 이어서 돌리는 명령을 출력한다(종료 코드 = 그 단계의 코드).
# 21시 매일 실행(scripts/daily_run.sh)이 돌고 있거나 막 시작할 시각(20:58~21:05)이면 끝날 때까지 기다렸다 시작한다.
# 같은 묶음이 이미 돌고 있어도(잠금 records/full_load.lock.d) 기다린다. 너무 오래(기본 4시간) 기다리면 시작하지 않고 3.
# 시험용 환경변수: FULL_LOAD_PY·FULL_LOAD_SH(명령 바꾸기) · FULL_LOAD_TSV · FULL_LOAD_LOCK · FULL_LOAD_DAILY_PATTERN
#   · FULL_LOAD_NOW(HH:MM) · FULL_LOAD_WAIT_SEC(확인 간격) · FULL_LOAD_MAX_WAIT(최대 기다림 초)   (tests/test_full_load.py)
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT" || exit 1
export PATH="$HOME/.local/bin:/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin:$PATH"
PY="${FULL_LOAD_PY:-$ROOT/.venv/bin/python}"
SH="${FULL_LOAD_SH:-bash}"
TSV="${FULL_LOAD_TSV:-$ROOT/records/full_load_steps.tsv}"
LOCK="${FULL_LOAD_LOCK:-$ROOT/records/full_load.lock.d}"
DAILY_PATTERN="${FULL_LOAD_DAILY_PATTERN:-scripts/daily_run.sh}"
WAIT_SEC="${FULL_LOAD_WAIT_SEC:-60}"
MAX_WAIT="${FULL_LOAD_MAX_WAIT:-14400}"
DAILY_WINDOW_FROM="20:58"   # 매일 실행 예약 21:00 (scripts/install_daily.sh) — 막 시작할 즈음은 비켜 준다
DAILY_WINDOW_TO="21:05"

# "이름|종류(py·sh)|인자"
STEPS=("artist_xref|py|scripts/artist_xref.py --load-pg"
       "load_pg|py|scripts/load_pg.py"
       "venue_xref|py|scripts/venue_xref.py --load-pg"
       "export_lab_data|py|scripts/export_lab_data.py"
       "key_aliases|py|scripts/key_aliases.py"
       "genre_seen|py|scripts/genre_seen.py"
       "lab_snapshot|py|scripts/lab_snapshot.py"
       "build_app_extras|sh|scripts/build_app_extras.sh"
       "quality_scorecard|py|scripts/quality_scorecard.py"
       "prediction_log|py|scripts/prediction_log.py"
       "outcome_calendar|py|scripts/outcome_calendar.py"
       "data_checks|py|scripts/data_checks.py")
E2E_STEP="e2e_check|sh|scripts/e2e_check.sh"

usage() { echo "사용법: full_load.sh [--dry-run] [--from 단계] [--e2e] [--list]" >&2; exit 2; }

DRY=0; FROM=""; E2E=0; LIST=0
while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run) DRY=1; shift ;;
    --from) [ -n "${2:-}" ] || usage; FROM="$2"; shift 2 ;;
    --e2e) E2E=1; shift ;;
    --list) LIST=1; shift ;;
    *) usage ;;
  esac
done
[ "$E2E" = 1 ] && STEPS+=("$E2E_STEP")

if [ "$LIST" = 1 ]; then
  for s in "${STEPS[@]}" "$E2E_STEP"; do echo "${s%%|*}"; done | awk '!seen[$0]++'
  exit 0
fi

# --from: 그 단계부터
START=0
if [ -n "$FROM" ]; then
  START=-1
  for i in "${!STEPS[@]}"; do [ "${STEPS[$i]%%|*}" = "$FROM" ] && START=$i && break; done
  if [ "$START" -lt 0 ]; then
    echo "❌ 모르는 단계: $FROM — 단계 이름은 --list 로 보세요" >&2
    exit 2
  fi
fi

cmd_of() {   # 단계 한 줄 → 실제 명령 (배열 CMD 에 채움)
  local rest="${1#*|}" kind args
  kind="${rest%%|*}"; args="${rest#*|}"
  read -r -a parts <<< "$args"
  if [ "$kind" = sh ]; then CMD=(nice -n 10 "$SH" "${parts[@]}"); else CMD=(nice -n 10 "$PY" "${parts[@]}"); fi
}

if [ "$DRY" = 1 ]; then
  echo "===== 전체 적재 (명령만, 돌리지 않음)"
  n=0
  for ((i = START; i < ${#STEPS[@]}; i++)); do
    n=$((n + 1)); cmd_of "${STEPS[$i]}"
    echo "[$n] ${STEPS[$i]%%|*}: ${CMD[*]}"
  done
  exit 0
fi

now_hm() { echo "${FULL_LOAD_NOW:-$(TZ=Asia/Seoul date +%H:%M)}"; }
in_daily_window() { local t; t="$(now_hm)"; [[ ! "$t" < "$DAILY_WINDOW_FROM" && ! "$t" > "$DAILY_WINDOW_TO" ]]; }
daily_running() { pgrep -f "$DAILY_PATTERN" >/dev/null 2>&1; }
lock_held() {   # 살아 있는 다른 전체 적재가 잡은 잠금이면 0
  [ -d "$LOCK" ] || return 1
  local old; old="$(cat "$LOCK/pid" 2>/dev/null || true)"
  [ -n "$old" ] && [ "$old" != "$$" ] && kill -0 "$old" 2>/dev/null
}

waited=0
while daily_running || in_daily_window || lock_held; do
  if [ "$waited" -ge "$MAX_WAIT" ]; then
    echo "❌ ${MAX_WAIT}초 기다려도 매일 실행·다른 전체 적재가 안 끝나서 시작하지 않음" >&2
    exit 3
  fi
  why="매일 실행(21시) 중"; lock_held && why="다른 전체 적재 중"
  echo "⏳ ${why} — ${WAIT_SEC}초 뒤 다시 확인 (기다림 ${waited}초)"
  sleep "$WAIT_SEC"
  waited=$((waited + WAIT_SEC))
done

mkdir -p "$LOCK" "$(dirname "$TSV")"
echo $$ > "$LOCK/pid"
trap 'rm -rf "$LOCK"' EXIT
[ -s "$TSV" ] || printf 'run\tstep\tstart\tend\tseconds\tstatus\tcode\n' > "$TSV"

RUN="$(TZ=Asia/Seoul date +%Y-%m-%dT%H:%M:%S)"
T_ALL=$(date +%s)
echo "===== 전체 적재 시작 $RUN${FROM:+ (--from $FROM)}"
for ((i = START; i < ${#STEPS[@]}; i++)); do
  name="${STEPS[$i]%%|*}"
  cmd_of "${STEPS[$i]}"
  echo "▶ $name: ${CMD[*]}"
  s_hms="$(TZ=Asia/Seoul date +%H:%M:%S)"; t0=$(date +%s)
  "${CMD[@]}"
  code=$?
  secs=$(( $(date +%s) - t0 )); e_hms="$(TZ=Asia/Seoul date +%H:%M:%S)"
  if [ "$code" -eq 0 ]; then
    printf '%s\t%s\t%s\t%s\t%s\tok\t0\n' "$RUN" "$name" "$s_hms" "$e_hms" "$secs" >> "$TSV"
    echo "✅ $name ${secs}초"
  else
    printf '%s\t%s\t%s\t%s\t%s\tfail\t%s\n' "$RUN" "$name" "$s_hms" "$e_hms" "$secs" "$code" >> "$TSV"
    echo "❌ $name 실패 (코드 $code, ${secs}초) — 여기서 멈춤. 고친 뒤 이어서: bash scripts/full_load.sh --from $name" >&2
    exit "$code"
  fi
done
echo "===== 전체 적재 끝: $(( $(date +%s) - T_ALL ))초 (단계 기록 ${TSV#$ROOT/})"

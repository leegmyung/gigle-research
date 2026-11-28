#!/bin/bash
# 성적 재측정 한 번에 (적재 뒤 · 코디네이터나 사람이 손으로) — 순서·요약은 scripts/remeasure.py 설명 참고
#   bash scripts/remeasure_all.sh [--skip-slow] [--date YYYY-MM-DD]
set -u
cd "$(dirname "$0")/.." || exit 1
exec .venv/bin/python scripts/remeasure.py "$@"

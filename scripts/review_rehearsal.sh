#!/bin/bash
# 검수 흐름 리허설 (수동 실행): 앱에서 '오늘 먼저 볼' 줄을 실제로 누르고 → '결과 복사' 글을 받아 → apply_review 에 넣어 끝까지 되는지 본다.
#   bash scripts/review_rehearsal.sh                 # 통과하면 0, 하나라도 어긋나면 1
#   bash scripts/review_rehearsal.sh --keep          # 임시 폴더를 지우지 않고 경로를 알려 준다 (제안 파일을 눈으로 볼 때)
# 결과물은 모두 임시 폴더에만 쓴다 — 실제 config/review_confirmed.json · config/quality_sample_results.json · records/ 는 건드리지 않는다
# (끝에 실제 파일이 그대로인지도 검사). 필요한 것: node 22 이상, 크롬 또는 크로미움 (scripts/e2e_check.sh 와 같음).
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="${PY:-$ROOT/.venv/bin/python}"
[ -x "$PY" ] || PY=python3
KEEP=0
[ "${1:-}" = "--keep" ] && KEEP=1
OUT="$(mktemp -d)"
PORT="$(node -e "const s = require('net').createServer(); s.listen(0, '127.0.0.1', () => { console.log(s.address().port); s.close(); });")"
sum_of() { cat "$ROOT/config/review_confirmed.json" "$ROOT/config/quality_sample_results.json" 2>/dev/null | shasum | cut -d' ' -f1; }
BEFORE="$(sum_of)"

node "$ROOT/tests/e2e/static_server.mjs" "$ROOT/docs" "$PORT" >/dev/null 2>&1 &
SERVER=$!
cleanup() { kill "$SERVER" 2>/dev/null; [ "$KEEP" = 1 ] || rm -rf "$OUT"; }
trap cleanup EXIT
for _ in 1 2 3 4 5 6 7 8 9 10; do curl -s -o /dev/null "http://127.0.0.1:$PORT/dashboard.html" && break; sleep 0.3; done

echo "1) 앱에서 누르기 → 결과 복사"
PRESSED="$(node "$ROOT/tests/e2e/review_rehearsal.mjs" --base "http://127.0.0.1:$PORT/dashboard.html" --out "$OUT/pasted.txt")" || { echo "❌ 앱 단계 실패: $PRESSED"; exit 1; }
echo "   $PRESSED"

echo "2) 붙여 넣은 글 → apply_review (리허설 폴더)"
"$PY" "$ROOT/scripts/apply_review.py" --paste --out-dir "$OUT" < "$OUT/pasted.txt" || { echo "❌ apply_review 실패"; exit 1; }

echo "3) 결과 검사"
"$PY" - "$OUT" "$PRESSED" <<'PYEOF' || exit 1
import csv, json, sys
from pathlib import Path
out, pressed = Path(sys.argv[1]), json.loads(sys.argv[2])
rows = list(csv.DictReader(open(out / "review_results" / "results.csv", encoding="utf-8")))
conf = json.loads((out / "review_confirmed.json").read_text(encoding="utf-8"))["confirmed"]
months = json.loads((out / "quality_sample_results.json").read_text(encoding="utf-8"))["months"]
sug = json.loads((out / "review_results" / "apply_suggestions.json").read_text(encoding="utf-8"))["suggestions"]
md = (out / "review_results" / "apply_suggestions.md").read_text(encoding="utf-8")
by = {v: sum(1 for r in rows if r["verdict"] == v) for v in ("right", "wrong", "unsure")}
queue_right = [r for r in rows if r["verdict"] == "right" and not r["reason"].startswith("sample_")]
sample = [r for r in rows if r["reason"].startswith("sample_")]
counted = sum(sum(c.values()) for items in months.values() for c in items.values())
problems = []
def check(ok, what):
    print(("   ✓ " if ok else "   ✗ ") + what)
    if not ok:
        problems.append(what)
check(len(rows) == pressed["total"] == pressed["lines"], f"누른 {pressed['total']}줄이 모두 읽힘 (복사 {pressed['lines']}줄 · 누적 {len(rows)}줄)")
check(by == pressed["pressed"], f"판정 수가 같음 {by}")
check(all(r["memo"] == '재즈, "퓨전" 쪽 — 2019 데뷔' for r in rows if r["verdict"] == "wrong"), "메모의 쉼표·따옴표가 깨지지 않음")
check(all(r["key_hash"] for r in rows if not r["reason"].startswith("sample_")), "검수 줄마다 핵심 값 지문(key_hash)이 실려 옴")
check(all(f"{r['team_key']}|{r['reason']}" in conf and conf[f"{r['team_key']}|{r['reason']}"].get("key_hash") == r["key_hash"] for r in queue_right),
      f"'맞음' {len(queue_right)}줄이 확인 완료 표에 지문과 함께 적힘 (합친 줄의 장르 포함 {len(conf)}항목)")
check(not any(k in conf for k in (f"{r['team_key']}|{r['reason']}" for r in rows if r["verdict"] != "right")), "'틀림'·'모름'은 확인 완료 표에 안 들어감")
check(counted == len(sample), f"표본 {len(sample)}줄이 달·항목별 정확도 집계에 들어감 {months}")
check(len(sug) >= 1 and all(s["verdict"] in ("right", "wrong") for s in sug) and "## " in md, f"적용 제안 {len(sug)}건이 설정 파일별로 정리됨")
check(all(s["memo"] for s in sug if s["verdict"] == "wrong"), "틀림 제안에 메모가 실림")
sys.exit(1 if problems else 0)
PYEOF
[ "$(sum_of)" = "$BEFORE" ] && echo "   ✓ 실제 config 파일은 그대로" || { echo "   ✗ 실제 config 파일이 바뀌었습니다"; exit 1; }
[ "$KEEP" = 1 ] && echo "리허설 폴더: $OUT (apply_suggestions.md 를 열어 보세요)"
echo "✅ 리허설 통과"

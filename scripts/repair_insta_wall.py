"""인스타 로그인 벽 날의 '확인함·연속 0행' 되돌리기 (한 번만) — data/raw/state/insta_state.json

    python3 scripts/repair_insta_wall.py                 # 기본: 2026-11-30 몫
    python3 scripts/repair_insta_wall.py --day 2026-11-30

2026-11-30 매일 실행에서 인스타가 로그인 벽에 막혔는데, 계정마다 '새 게시물 0개'로 적혀
확인일(last_checked)이 그날로 바뀌고 연속 0행(zero_streak)이 1씩 늘었다. 연속 0행이 3이 되면 확인 주기가 2배가 된다
(collect_insta.effective_every). 그날 로그에 '새 게시물 0개'로 적힌 계정 중 그 뒤 다시 확인되지 않은 계정만:
  - zero_streak 1 빼기(0 아래로는 안 내려감)
  - last_checked 를 그 전 실행 로그의 마지막 확인일로(없으면 지워서 처음 보는 계정처럼 다시 배정)
고치기 전 상태는 insta_state.before_wallfix_<날>.json.bak 로 남기고, 상태 파일의 repairs 에 표시를 남겨 두 번 빼지 않는다.
(원인과 수집기 수정: docs/collect_alert_2026-12-01.md)
"""
import argparse
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "data" / "raw" / "state" / "insta_state.json"
LOG = ROOT / "records" / "daily_run.log"
DEFAULT_DAY = "2026-11-30"
RUN_HEAD = re.compile(r"^===== (\d{4}-\d{2}-\d{2}) ", re.M)
ACCOUNT_LINE = re.compile(r"^✅ @([A-Za-z0-9._]+): 새 게시물 (\d+)개", re.M)


def _runs(log_text):
    """로그 → [(실행 날짜, 그 실행의 글)] (날짜순)."""
    heads = list(RUN_HEAD.finditer(log_text or ""))
    return [(m.group(1), log_text[m.end():(heads[i + 1].start() if i + 1 < len(heads) else len(log_text))])
            for i, m in enumerate(heads)]


def blocked_accounts(log_text, day):
    """그날 실행에서 '새 게시물 0개'로 적힌 계정 (적힌 순서, 중복 없이)."""
    out = []
    for d, body in _runs(log_text):
        if d == day:
            out += [h for h, n in ACCOUNT_LINE.findall(body) if n == "0" and h not in out]
    return out


def previous_checks(log_text, day):
    """그날 전 실행에서 계정마다 마지막으로 확인한 날."""
    last = {}
    for d, body in _runs(log_text):
        if d < day:
            for h, _ in ACCOUNT_LINE.findall(body):
                last[h] = d
    return last


def repair(state, log_text, day):
    """(새 상태, 되돌린 계정 수). 이미 고친 날이면 그대로 (0)."""
    mark = f"login_wall_{day}"
    if mark in (state.get("repairs") or []):
        return state, 0
    last_checked = dict(state.get("last_checked") or {})
    streaks = dict(state.get("zero_streak") or {})
    prev = previous_checks(log_text, day)
    n = 0
    for h in blocked_accounts(log_text, day):
        if last_checked.get(h) != day:          # 그 뒤 다시 확인했으면 그날 결과가 맞다
            continue
        streaks[h] = max(0, int(streaks.get(h, 0)) - 1)
        if h in prev:
            last_checked[h] = prev[h]
        else:
            last_checked.pop(h, None)
        n += 1
    new = {**state, "last_checked": last_checked, "zero_streak": streaks,
           "repairs": [*(state.get("repairs") or []), mark]}
    return new, n


def main(argv):
    ap = argparse.ArgumentParser(description="인스타 로그인 벽 날의 확인일·연속 0행 되돌리기 (한 번만)")
    ap.add_argument("--day", default=DEFAULT_DAY)
    ap.add_argument("--state", default=str(STATE))
    ap.add_argument("--log", default=str(LOG))
    args = ap.parse_args(argv)
    state_path, log_path = Path(args.state), Path(args.log)
    try:
        state = json.loads(state_path.read_text(encoding="utf-8"))
        log_text = log_path.read_text(encoding="utf-8")
    except (OSError, json.JSONDecodeError) as e:
        print(f"❌ 읽기 실패: {e}")
        return 1
    new, n = repair(state, log_text, args.day)
    if new is state:
        print(f"⏭ {args.day} 몫은 이미 되돌렸어요 (상태 파일 repairs 표시) — 바꾸지 않음")
        return 0
    backup = state_path.with_name(f"{state_path.stem}.before_wallfix_{args.day}.json.bak")
    if not backup.exists():
        shutil.copy2(state_path, backup)
    state_path.write_text(json.dumps(new, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"✅ {args.day} 로그인 벽 몫 되돌림: {n}계정 (연속 0행 -1, 확인일은 그 전 날로) · 백업 {backup.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

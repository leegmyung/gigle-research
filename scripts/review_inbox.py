"""검수 결과 이슈 받기 — 앱 #/review '검수 결과 올리기'로 만든 GitHub 이슈를 읽어 반영하고 닫는다 (2026-11-29).

    python3 scripts/review_inbox.py              # 열린 검수 이슈 → apply_review 로 반영 → 규칙 다시 배우기 → 이슈에 댓글 달고 닫기
    python3 scripts/review_inbox.py --dry-run    # 무엇을 반영할지만 보기 (파일·이슈 그대로)
    python3 scripts/review_inbox.py --count      # 열린 검수 이슈 수만 세서 docs/data/review_inbox.json 에 (매일 실행용)
    python3 scripts/review_inbox.py --ensure-label   # review 라벨이 없으면 만들기 (한 번만)

읽는 이슈: 라벨 review · 열림 · 내가 만든 것(--author @me — 공개 저장소라 다른 사람이 올린 이슈는 읽지 않음).
이슈 본문은 외부 입력이라 칸마다 검증한다: 알 수 없는 이유·판정 줄은 버리고 댓글로 알린다, 긴 칸은 자른다, 지문 꼴이 아니면 비운다.
반영은 scripts/apply_review.py apply_rows 그대로(누적·적용 제안·확인 완료·표본 정확도) — 설정 파일 고치기는 여전히 사람·코디네이터가 한다.
gh 가 없거나 인터넷이 없으면 조용히 안내만 하고 끝낸다(종료 코드 2).
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path
from typing import Callable, List, Mapping, Optional, Sequence, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import apply_review as ar  # noqa: E402
import review_queue as rq  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
COUNT_OUT = ROOT / "docs" / "data" / "review_inbox.json"
LABEL = "review"
LABEL_COLOR = "0E8A16"
LABEL_NOTE = "#/review 검수 결과 (scripts/review_inbox.py 가 반영하고 닫음)"
FETCH_LIMIT = "50"
GH_TIMEOUT = 60
LIMITS = {"team_key": 200, "display_name": 200, "reason_label": 60, "memo": 500, "detail": 1000}
SAMPLE_REASON = re.compile(r"sample_(debut|genre|link|lineup|outcome)@\d{4}-\d{2}")
HASH = re.compile(r"[0-9a-f]{8}")
CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
FENCE = re.compile(r"```(?:csv)?\s*\n(.*?)```", re.S)

Runner = Callable[[Sequence[str]], str]


class GhError(RuntimeError):
    """gh 를 못 쓰거나(설치 안 됨·로그인 안 됨·인터넷 없음) 명령이 실패함."""


def run_gh(args: Sequence[str]) -> str:
    try:
        done = subprocess.run(["gh", *args], capture_output=True, text=True, timeout=GH_TIMEOUT, cwd=ROOT)
    except FileNotFoundError as e:
        raise GhError("gh 명령이 없어요 (brew install gh 후 gh auth login)") from e
    except subprocess.TimeoutExpired as e:
        raise GhError("gh 가 응답하지 않아요 (인터넷 확인)") from e
    if done.returncode != 0:
        first = (done.stderr or done.stdout or "").strip().splitlines()[:1]
        raise GhError(f"gh {' '.join(args[:2])} 실패: {first[0] if first else done.returncode}")
    return done.stdout


# ---------- 본문 읽기·검증 (순수) ----------
def extract_csv(body: str) -> str:
    """이슈 본문에서 CSV 코드 울타리 안만 — 울타리가 여럿이면(나눠 올린 이슈를 손으로 합친 경우) 이어 붙인다."""
    blocks = FENCE.findall(str(body or "").replace("\r\n", "\n"))
    if not blocks:
        return str(body or "")
    head, *rest = [b.strip("\n") for b in blocks]
    extra = ["\n".join(b.split("\n")[1:]) if b.startswith("team_key") else b for b in rest]
    return "\n".join([head, *[e for e in extra if e]]) + "\n"


def _known_reason(reason: str) -> bool:
    return reason in rq.REASONS or bool(SAMPLE_REASON.fullmatch(reason))


def _clean_cell(name: str, value: str) -> str:
    v = CONTROL.sub(" ", str(value or "")).strip()
    return v[:LIMITS[name]] if name in LIMITS else v


def validate(rows: Sequence[Mapping]) -> Tuple[List[dict], List[str]]:
    """칸 검증 — (쓸 줄, 버린 이유 목록). 판정 없는 메모 줄은 남긴다(apply_review 가 notes.csv 로)."""
    good, problems = [], []
    for i, r in enumerate(rows, start=1):
        row = {c: _clean_cell(c, r.get(c, "")) for c in ar.COLUMNS}
        who = row["team_key"][:30] or f"{i}번째 줄"
        if not row["team_key"]:
            problems.append(f"{i}번째 줄: 팀 칸이 비어 있어요")
            continue
        if not _known_reason(row["reason"]):
            problems.append(f"{who}: 알 수 없는 이유 '{row['reason'][:30]}'")
            continue
        if row["verdict"] and row["verdict"] not in ar.VERDICTS:
            problems.append(f"{who}: 알 수 없는 판정 '{row['verdict'][:20]}'")
            continue
        if not row["verdict"] and not row["memo"]:
            continue                                          # 판정도 메모도 없는 줄 — 조용히 건너뜀
        if row["key_hash"] and not HASH.fullmatch(row["key_hash"]):
            row["key_hash"] = ""
        if row["sub_keys"]:
            try:
                ok = isinstance(json.loads(row["sub_keys"]), list)
            except ValueError:
                ok = False
            row["sub_keys"] = row["sub_keys"] if ok else ""
        good.append(row)
    return good, problems


def issue_rows(body: str) -> Tuple[List[dict], List[str]]:
    return validate(ar.parse_pasted(extract_csv(body)))


def summary_text(confirmed: int, suggestions: int, memos: int, problems: Sequence[str]) -> str:
    lines = [f"반영함: 확인 {confirmed} · 제안 {suggestions} · 메모 {memos}"]
    if problems:
        lines += ["", f"버린 줄 {len(problems)}개:"] + [f"- {p}" for p in problems[:20]]
    lines += ["", "_scripts/review_inbox.py 가 records/review_results/ 에 쌓고 이슈를 닫았어요. 설정 파일 고치기는 적용 제안을 보고 따로 해요._"]
    return "\n".join(lines)


# ---------- gh ----------
def list_issues(runner: Runner) -> List[dict]:
    out = runner(["issue", "list", "--label", LABEL, "--state", "open", "--author", "@me",
                  "--json", "number,title,body", "--limit", FETCH_LIMIT])
    data = json.loads(out or "[]")
    return [d for d in data if isinstance(d, dict) and isinstance(d.get("number"), int)]


def ensure_label(runner: Runner) -> bool:
    """review 라벨이 없으면 만든다 — 만들었으면 True."""
    names = {d.get("name") for d in json.loads(runner(["label", "list", "--json", "name", "--limit", "200"]) or "[]")}
    if LABEL in names:
        return False
    runner(["label", "create", LABEL, "--color", LABEL_COLOR, "--description", LABEL_NOTE])
    return True


def process(issues: Sequence[Mapping], paths: "ar.Paths", today: str, runner: Runner, dry_run: bool = False,
            touch_issues: bool = True) -> List[dict]:
    """이슈마다 반영 → 댓글 → 닫기(dry_run·touch_issues=False 면 이슈는 그대로). 반영 결과 목록을 돌려준다."""
    out = []
    for issue in sorted(issues, key=lambda x: x["number"]):
        rows, problems = issue_rows(issue.get("body") or "")
        if rows:
            s = ar.apply_rows(rows, paths, today, dry_run=dry_run)
            judged, _ = ar.clean_rows(rows, today)
            res = {"number": issue["number"], "confirmed": s["rows"], "suggestions": len(ar.suggestions(judged)),
                   "memos": s["memos"], "problems": problems}
            text = summary_text(res["confirmed"], res["suggestions"], res["memos"], problems)
        else:
            res = {"number": issue["number"], "confirmed": 0, "suggestions": 0, "memos": 0, "problems": problems}
            text = "읽을 수 있는 검수 줄이 없어서 닫아요 — 본문에 ```csv 울타리와 team_key 로 시작하는 머리글이 있어야 해요." + \
                   ("\n\n" + "\n".join(f"- {p}" for p in problems[:20]) if problems else "")
        if touch_issues and not dry_run:
            runner(["issue", "comment", str(issue["number"]), "--body", text])
            runner(["issue", "close", str(issue["number"])])
        out.append(res)
    return out


def _read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def count_open(runner: Runner, path: Path = COUNT_OUT, today: str = "") -> Optional[int]:
    """열린 검수 이슈 수 → path(홈 '지금 확인할 것' 용). 실패하면 지난 수를 남기고 ok=false, None 을 돌려준다."""
    day = today or date.today().isoformat()
    try:
        n: Optional[int] = len(json.loads(runner(["issue", "list", "--label", LABEL, "--state", "open", "--author", "@me",
                                                  "--json", "number", "--limit", "100"]) or "[]"))
        data = {"checked": day, "open": n, "ok": True}
    except (GhError, ValueError) as e:
        n = None
        data = {"checked": day, "open": _read_json(path).get("open"), "ok": False, "note": str(e)[:120]}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"_설명": "열린 검수 결과 이슈 수 (scripts/review_inbox.py --count, 매일 실행). 반영은 review_inbox.py 를 돌려서.",
                                **data}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return n


def main(argv: Optional[Sequence[str]] = None, runner: Runner = run_gh) -> int:
    ap = argparse.ArgumentParser(description="#/review 검수 결과 GitHub 이슈 반영")
    ap.add_argument("--dry-run", action="store_true", help="무엇을 반영할지만 (파일·이슈 그대로)")
    ap.add_argument("--count", action="store_true", help="열린 검수 이슈 수만 세서 docs/data/review_inbox.json 에")
    ap.add_argument("--ensure-label", action="store_true", help="review 라벨이 없으면 만들기")
    ap.add_argument("--no-learn", action="store_true", help="반영 뒤 규칙 다시 배우기(review_learn.py)를 건너뜀")
    ap.add_argument("--out-dir", type=Path, help="리허설: 반영 결과를 이 폴더에만 (이슈는 댓글·닫기 없이 그대로)")
    args = ap.parse_args(argv)
    today = date.today().isoformat()
    try:
        if args.count:
            n = count_open(runner, today=today)
            print(f"열린 검수 이슈 {n}건" if n is not None else "⚠️ 검수 이슈를 세지 못했어요 (gh·인터넷 확인)")
            return 0
        if args.ensure_label:
            print("✅ review 라벨을 만들었어요" if ensure_label(runner) else "review 라벨이 이미 있어요")
            return 0
        issues = list_issues(runner)
        if not issues:
            print("열린 검수 이슈가 없어요")
            return 0
        paths = ar.rehearsal_paths(args.out_dir) if args.out_dir else ar.Paths()
        results = process(issues, paths, today, runner, dry_run=args.dry_run, touch_issues=not args.out_dir)
    except GhError as e:
        print(f"⚠️ {e} — 검수 이슈를 읽지 못했어요. 앱 '결과 복사'를 채팅에 붙여 넣어도 돼요.", file=sys.stderr)
        return 2
    for r in results:
        print(f"{'(미리 보기) ' if args.dry_run else '✅ '}#{r['number']} 확인 {r['confirmed']} · 제안 {r['suggestions']} · 메모 {r['memos']}"
              + (f" · 버린 줄 {len(r['problems'])}" if r["problems"] else ""))
    if not args.dry_run and not args.out_dir and not args.no_learn and any(r["confirmed"] for r in results):
        import review_learn as rl
        s = rl.learn(today)
        print(f"   → 규칙 다시 배움: 켜진 규칙 {s['on']}개 (docs/review_rules.md) — 검수 목록에 쓰려면 scripts/review_queue.py 다시 돌리기")
    if not args.dry_run:
        count_open(runner, today=today)
    return 0


if __name__ == "__main__":
    sys.exit(main())

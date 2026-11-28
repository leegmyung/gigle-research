"""정답 발표 일정표 — 프로그램별 예상 발표 달·수집 방식 → docs/outcome_calendar.md · docs/data/outcome_calendar.json

    .venv/bin/python scripts/outcome_calendar.py            # 오늘(KST) 기준
    .venv/bin/python scripts/outcome_calendar.py --date 2026-12-10

- 왜: 예측 명단(docs/predictions)은 고정한 뒤 발표된 새 정답으로 채점한다. 정답 대부분이 사람이 넣는 수동 수집이라,
  언제 무엇이 나올지 알고 발표 뒤 며칠 안에 넣어야 채점이 늦지 않는다.
- 설정: config/outcome_calendar.json (프로그램·예상 달·출처 URL·수집 방식·절차).
- 결과:
  · docs/outcome_calendar.md — 사람이 보는 일정표(다음 예상·마지막 정답·수집 방식·절차)
  · docs/data/outcome_calendar.json — 홈 '지금 확인할 것'용 줄('곧 발표: ○○ (예상 12월)')과 늦은 프로그램 목록
- data_checks(data_checks_extra.check_outcome_calendar)가 같은 계산으로 '예상 발표 달이 지났는데 새 정답 없음'을 경고한다.
읽기만: 랩 데이터(outcomes.csv·festival_profiles.json)·config. docs/lab/data 에는 쓰지 않는다.
"""
from __future__ import annotations

import argparse
import calendar
import csv
import json
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config" / "outcome_calendar.json"
LAB = ROOT / "docs" / "lab" / "data"
DOC = ROOT / "docs" / "outcome_calendar.md"
HOME_JSON = ROOT / "docs" / "data" / "outcome_calendar.json"
KST = timezone(timedelta(hours=9))
GRACE_DAYS = 30          # 예상 창이 끝나고 이만큼 지나도 새 정답이 없으면 '늦음'
SOON_DAYS = 60           # 홈 '곧 발표'에 올릴 범위
Window = Tuple[date, date]


# ---------- 설정 ----------

def load_full(path: Path = CONFIG) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load_config(path: Path = CONFIG) -> List[dict]:
    return load_full(path).get("programs", [])


# ---------- 창 계산 ----------

def _groups(months: Sequence[int]) -> List[List[int]]:
    """이어진 달끼리 묶는다. 12와 1이 둘 다 있으면 해를 넘는 한 묶음."""
    ms = sorted(set(int(m) for m in months))
    groups: List[List[int]] = []
    for m in ms:
        if groups and m == groups[-1][-1] + 1:
            groups[-1].append(m)
        else:
            groups.append([m])
    if len(groups) > 1 and groups[0][0] == 1 and groups[-1][-1] == 12:
        groups = [groups[-1] + groups[0]] + groups[1:-1]
    return groups


def windows(months: Sequence[int], year: int) -> List[Window]:
    """그해에 시작하는 예상 창 [(첫날, 끝날)]. 해를 넘는 창은 다음 해 끝 달까지."""
    out = []
    for g in _groups(months):
        start = date(year, g[0], 1)
        end_year = year + (1 if g[-1] < g[0] else 0)
        out.append((start, date(end_year, g[-1], calendar.monthrange(end_year, g[-1])[1])))
    return sorted(out)


def _all_windows(entry: dict, years: Iterable[int]) -> List[Window]:
    return sorted(w for y in years for w in windows(entry["months"], y))


def last_due_window(entry: dict, today: date, grace_days: int = GRACE_DAYS) -> Optional[Window]:
    """끝난 지 grace_days 넘게 지난 가장 최근 창."""
    due = [w for w in _all_windows(entry, range(today.year - 2, today.year + 1))
           if w[1] + timedelta(days=grace_days) < today]
    return due[-1] if due else None


def _arrived(entry: dict, w: Window, dates: Iterable[str], today: date, festivals: Optional[dict]) -> bool:
    if entry.get("kind") == "festival":
        ed = ((festivals or {}).get(entry["program"], {}).get("editions") or {}).get(str(w[0].year)) or {}
        return bool(ed.get("teams"))
    return any(w[0].isoformat() <= str(d)[:10] <= today.isoformat() for d in dates)


def is_overdue(entry: dict, dates: Iterable[str], today: date, grace_days: int = GRACE_DAYS,
               festivals: Optional[dict] = None) -> bool:
    w = last_due_window(entry, today, grace_days)
    return bool(w) and not _arrived(entry, w, list(dates), today, festivals)


def month_text(months: Sequence[int]) -> str:
    return ", ".join(f"{g[0]}월" if len(g) == 1 else f"{g[0]}~{g[-1]}월" for g in _groups(months))


def upcoming(entries: Iterable[dict], today: date, days: int = SOON_DAYS) -> List[dict]:
    """지금 열린 창(open)과 days 안에 시작하는 창(soon). 시작일 순."""
    out = []
    for e in entries:
        for w in _all_windows(e, range(today.year - 1, today.year + 2)):
            if w[0] <= today <= w[1]:
                status = "open"
            elif today < w[0] <= today + timedelta(days=days):
                status = "soon"
            else:
                continue
            word = "곧 발표" if status == "soon" else "발표 시기"
            out.append({"program": e["program"], "label": e["label"], "kind": e.get("kind", "outcome"),
                        "status": status, "window": [w[0].isoformat(), w[1].isoformat()], "collect": e.get("collect", ""),
                        "line": f"{word}: {e['label']} (예상 {month_text(e['months'])})"})
            break
    return sorted(out, key=lambda i: i["window"][0])


def home_json(entries: Sequence[dict], dates_by_program: Dict[str, List[str]], festivals: dict, today: date,
              grace_days: int = GRACE_DAYS) -> dict:
    """홈 '지금 확인할 것'용 — 이미 들어온 열린 창은 빼고, 늦은 프로그램을 따로."""
    by_prog = {e["program"]: e for e in entries}
    items = []
    for i in upcoming(entries, today):
        w = (date.fromisoformat(i["window"][0]), date.fromisoformat(i["window"][1]))
        if i["status"] == "open" and _arrived(by_prog[i["program"]], w, dates_by_program.get(i["program"], []), today, festivals):
            continue
        items.append(i)
    overdue = [e["label"] for e in entries
               if is_overdue(e, dates_by_program.get(e["program"], []), today, grace_days, festivals)]
    return {"as_of": today.isoformat(), "lines": [i["line"] for i in items], "upcoming": items, "overdue": overdue}


# ---------- 문서 ----------

def _next_window(entry: dict, today: date) -> Optional[Window]:
    nxt = [w for w in _all_windows(entry, range(today.year - 1, today.year + 2)) if w[1] >= today]
    return nxt[0] if nxt else None


def _last_text(entry: dict, dates: List[str], festivals: dict) -> str:
    if entry.get("kind") == "festival":
        eds = ((festivals.get(entry["program"]) or {}).get("editions") or {})
        years = [y for y, ed in eds.items() if ed.get("teams")]
        return f"{max(years)}년 라인업" if years else "—"
    return max(dates, default="") or "—"


def render_md(cfg: dict, dates_by_program: Dict[str, List[str]], festivals: dict, today: date) -> str:
    entries = cfg.get("programs", [])
    grace = int(cfg.get("grace_days", GRACE_DAYS))
    lines = ["# 정답 발표 일정표", "",
             f"> 자동 생성: `scripts/outcome_calendar.py` (설정 `config/outcome_calendar.json`) · 기준일 {today}. "
             "예측 명단([docs/predictions](predictions/README.md))을 제때 채점하려면 새 정답이 발표 뒤 며칠 안에 들어와야 한다.", "",
             "## 일정 (다음 예상 순)", "",
             "| 프로그램 | 종류 | 예상 발표 달 | 다음 예상 창 | 마지막 정답 | 수집 | 출처 | 메모 |", "|---|---|---|---|---|---|---|---|"]
    for e in sorted(entries, key=lambda x: (_next_window(x, today) or (date.max, date.max))[0]):
        nw = _next_window(e, today)
        dates = dates_by_program.get(e["program"], [])
        flag = " ⚠️ 늦음" if is_overdue(e, dates, today, grace, festivals) else ""
        how = ("자동" if e.get("collect") == "auto" else "수동") + (f" — `{e['collector']}`" if e.get("collector") else "")
        kind = "페스티벌 라인업" if e.get("kind") == "festival" else "정답"
        nwt = f"{nw[0]:%Y-%m}~{nw[1]:%Y-%m}" if nw else "—"
        lines.append(f"| {e['label']} (`{e['program']}`) | {kind} | {month_text(e['months'])} | {nwt}{flag} "
                     f"| {_last_text(e, dates, festivals)} | {how} | {e.get('source_url', '')} | {e.get('note', '')} |")
    home = home_json(entries, dates_by_program, festivals, today, grace)
    lines += ["", "## 지금 볼 것", ""]
    lines += [f"- {l}" for l in home["lines"]] or ["- 60일 안에 예상되는 발표 없음"]
    if home["overdue"]:
        lines.append(f"- ⚠️ 늦음(예상 창이 끝나고 {grace}일 지났는데 새 정답 없음): {', '.join(home['overdue'])}")
    lines += ["", "## 수동 정답 넣는 절차", "", cfg.get("procedure", ""), "",
              "- 늦음 경고는 매일 데이터 검사(`docs/data_checks.md` '정답 발표 일정')에도 뜬다.",
              "- 예상 달은 지난 발표일로 정했다. 해마다 바뀌면 `config/outcome_calendar.json` 의 months 만 고친다."]
    return "\n".join(lines) + "\n"


# ---------- 실행 ----------

def raw_outcome_dates(raw_dir: Path = ROOT / "data" / "raw") -> Dict[str, List[str]]:
    """수집 원본(data/raw/raw_outcome_*.csv)의 프로그램별 발표일 — 정리 규칙으로 랩 정답에서 빠진 행(아이돌 등)도 '발표는 들어옴'으로 센다."""
    out: Dict[str, List[str]] = defaultdict(list)
    for p in sorted(Path(raw_dir).glob("raw_outcome_*.csv")):
        try:
            with open(p, encoding="utf-8") as f:
                for r in csv.DictReader(f):
                    if r.get("program") and r.get("announced_at"):
                        out[r["program"]].append(str(r["announced_at"])[:10])
        except OSError:
            continue
    return dict(out)


def merge_dates(*parts: Dict[str, List[str]]) -> Dict[str, List[str]]:
    out: Dict[str, List[str]] = defaultdict(list)
    for part in parts:
        for k, v in part.items():
            out[k].extend(v)
    return dict(out)


def load_inputs(lab: Path = LAB) -> Tuple[Dict[str, List[str]], dict]:
    dates: Dict[str, List[str]] = defaultdict(list)
    try:
        with open(lab / "outcomes.csv", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r.get("announced_date"):
                    dates[r["program"]].append(r["announced_date"][:10])
    except OSError:
        pass
    try:
        festivals = json.loads((lab / "festival_profiles.json").read_text(encoding="utf-8")).get("festivals", {})
    except (OSError, ValueError):
        festivals = {}
    return merge_dates(dict(dates), raw_outcome_dates()), festivals


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="정답 발표 일정표")
    ap.add_argument("--date", help="기준일 YYYY-MM-DD (기본: 오늘, KST)")
    args = ap.parse_args(argv)
    try:
        today = date.fromisoformat(args.date) if args.date else datetime.now(KST).date()
        cfg = load_full()
    except (ValueError, OSError) as e:
        print(f"❌ {e}", file=sys.stderr)
        return 2
    dates, festivals = load_inputs()
    DOC.write_text(render_md(cfg, dates, festivals, today), encoding="utf-8")
    home = home_json(cfg.get("programs", []), dates, festivals, today, int(cfg.get("grace_days", GRACE_DAYS)))
    HOME_JSON.write_text(json.dumps(home, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("\n".join(home["lines"]) or "60일 안 발표 없음")
    if home["overdue"]:
        print("⚠️ 늦음: " + ", ".join(home["overdue"]))
    print(f"✅ → {DOC.relative_to(ROOT)} · {HOME_JSON.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

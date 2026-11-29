"""인스타 라인업 공지 → 공연 날짜·공연장 (2026-11-29 공연장 출처 점검)

왜: 라인업 공지(raw_press pick_label = venue_lineup)는
  1) 공연 날짜 대신 '글 올린 날'(published_at)이 공연 날짜로 쓰여 '다가오는 공연'에 하나도 안 잡혔고,
  2) 기획·행사·레이블 계정 글은 공연장 칸이 '@기획사'라 어느 공연장인지 몰랐으며,
  3) 본문에 태그된 공연장 계정(@clubff_hongdae 같은)이 팀 한 줄로 잘못 들어갔다.
그래서 수집할 때(collect_insta.to_rows) 본문에서
  - event_date: 본문의 공연 날짜 (글 올린 날 기준 30일 전 ~ 180일 뒤 안에서 본문에 먼저 나온 것, 못 읽으면 빈칸)
  - venue_text: 공연장이 아닌 계정 글에 공연장 계정이 딱 하나 태그됐으면 '@그 공연장 계정' (여럿이면 투어 글 → 빈칸)
을 채우고, 공연장 계정 태그는 팀 줄에서 뺀다. core.v_signal_base 는 coalesce(event_date, published_at)·
coalesce(venue_text, outlet) 을 쓴다.

옛 원본 채우기(본문은 앞 80자 'title' 만 남아 있어 날짜는 그 안에서만 읽힘):
    python3 scripts/insta_lineup.py --backfill [--dry-run]
    → data/raw/raw_press_*instagram*.csv 를 새 칸을 붙여 다시 쓰고, 원래 파일은 data/raw/_replaced/ 로 옮긴다.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
import sys
from collections import Counter, defaultdict
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Iterable, List, Optional, Sequence

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
REPLACED = RAW_DIR / "_replaced"
VENUES_KR = ROOT / "config" / "venues_kr.json"
INSTA_ACCOUNTS = ROOT / "config" / "insta_accounts.json"
LINEUP = "venue_lineup"
VENUE_ROLE = "venue_showcase"

BACK_DAYS = 30      # 공연 뒤 '와 주셔서 감사' 글까지 (이보다 오래된 날짜는 회고·연혁이라 공연 날짜로 안 씀)
AHEAD_DAYS = 180    # 반년 뒤까지 미리 알리는 공지

_FULL = re.compile(r"(?<!\d)(20\d{2})\s*(?:년\s*|[./-]\s*)(\d{1,2})\s*(?:월\s*|[./-]\s*)(\d{1,2})(?!\d)")
_KO = re.compile(r"(?<!\d)(\d{1,2})\s*월\s*(\d{1,2})\s*일")
_WEEK = r"(?:[월화수목금토일](?:요일)?|mon|tue|wed|thu|fri|sat|sun)"
# 12.24 / 12/6 — 뒤에 (요일)·요일·물결·화살표·줄 끝이 와야 날짜로 본다 (가격 10.000원·시간 8:30·소수점 4.5점 제외)
_MD = re.compile(r"(?<![\d.:/,])(\d{1,2})\s*[./]\s*(\d{1,2})(?![\d.,:])(?=\s*(?:\(|" + _WEEK + r"|[~→\-–]|$))", re.I)


def _ok(y: int, m: int, d: int) -> Optional[date]:
    try:
        return date(y, m, d)
    except ValueError:
        return None


def _in_window(d: Optional[date], posted: date) -> bool:
    return d is not None and posted - timedelta(days=BACK_DAYS) <= d <= posted + timedelta(days=AHEAD_DAYS)


def _guess_year(m: int, d: int, posted: date) -> Optional[date]:
    """연도 없는 날짜 → 글 올린 날에 가장 가까운 해 (12월 글의 '1월 10일' = 다음 해)."""
    options = [x for y in (posted.year - 1, posted.year, posted.year + 1) if _in_window(x := _ok(y, m, d), posted)]
    return min(options, key=lambda x: abs((x - posted).days)) if options else None


def gig_date(caption: str, posted: date) -> Optional[date]:
    """본문에서 공연 날짜 하나. 본문에 먼저 나온 것 중 창(30일 전~180일 뒤) 안에 드는 첫 날짜, 없으면 None."""
    found = []
    for m in _FULL.finditer(caption or ""):
        found.append((m.start(), _ok(int(m.group(1)), int(m.group(2)), int(m.group(3)))))
    for rx in (_KO, _MD):
        for m in rx.finditer(caption or ""):
            if any(s <= m.start() < s + 12 for s, _ in found):   # '2026.12.05' 안의 '12.05' 를 또 세지 않음
                continue
            found.append((m.start(), _guess_year(int(m.group(1)), int(m.group(2)), posted)))
    for _, d in sorted(found, key=lambda x: x[0]):
        if _in_window(d, posted):
            return d
    return None


def _handle(h: str) -> str:
    return (h or "").strip().lstrip("@").rstrip(".").lower()


def venue_mention(handles: Iterable[str], venue_handles: frozenset) -> str:
    """태그된 계정 중 공연장 계정이 딱 하나면 '@계정', 없거나 여럿(투어 글)이면 ''."""
    hits = sorted({h for h in map(_handle, handles) if h in venue_handles})
    return f"@{hits[0]}" if len(hits) == 1 else ""


def is_venue_handle(handle: str, venue_handles: frozenset) -> bool:
    return _handle(handle) in venue_handles


def lineup_fields(caption: str, posted: str, own_is_venue: bool, handles: Sequence[str],
                  venue_handles: frozenset) -> dict:
    """라인업 공지 한 글의 새 칸 {event_date, venue_text}."""
    try:
        day = gig_date(caption, date.fromisoformat(posted[:10]))
    except ValueError:
        day = None
    return {"event_date": day.isoformat() if day else "",
            "venue_text": "" if own_is_venue else venue_mention(handles, venue_handles)}


def backfill_rows(rows: Sequence[dict], venue_handles: frozenset) -> List[dict]:
    """옛 원본 줄 → 새 칸을 붙인 새 줄 목록 (입력은 안 바꿈). 라인업 공지만 채우고, 공연장 계정 태그 줄은 뺀다.
    본문은 title(앞 80자)뿐이라 날짜는 그 안에서만 읽는다. 이미 채운 칸은 그대로 둔다."""
    by_post = defaultdict(list)
    for r in rows:
        if r.get("pick_label") == LINEUP:
            by_post[r.get("url", "")].append(r)
    fields = {}
    for url, rs in by_post.items():
        own = _handle(rs[0].get("outlet", ""))
        fields[url] = lineup_fields(rs[0].get("title", ""), rs[0].get("published_at", ""), own in venue_handles,
                                    [r.get("artist_handle", "") for r in rs], venue_handles)
    out = []
    for r in rows:
        if r.get("pick_label") != LINEUP:
            out.append({**r, "event_date": r.get("event_date", ""), "venue_text": r.get("venue_text", "")})
            continue
        if is_venue_handle(r.get("artist_handle", ""), venue_handles):
            continue
        f = fields[r.get("url", "")]
        out.append({**r, "event_date": r.get("event_date") or f["event_date"],
                    "venue_text": r.get("venue_text") or f["venue_text"]})
    return out


def load_venue_handles(venues_path: Path = VENUES_KR, accounts_path: Path = INSTA_ACCOUNTS) -> frozenset:
    """공연장 계정 = 마스터(config/venues_kr.json)의 instagram 칸 ∪ 인스타 계정 목록의 venue_showcase 계정."""
    out = set()
    try:
        for v in json.loads(venues_path.read_text(encoding="utf-8")).get("venues", []):
            if v.get("instagram"):
                out.add(_handle(str(v["instagram"])))
    except (OSError, ValueError, AttributeError):
        pass
    try:
        for a in json.loads(accounts_path.read_text(encoding="utf-8")).get("accounts", []):
            if a.get("role") == VENUE_ROLE and a.get("handle"):
                out.add(_handle(a["handle"]))
    except (OSError, ValueError, AttributeError):
        pass
    return frozenset(h for h in out if h)


@lru_cache(maxsize=1)
def cached_venue_handles() -> frozenset:
    """한 번 수집하는 동안 공연장 계정 목록은 바뀌지 않으므로 한 번만 읽는다."""
    return load_venue_handles()


def _read(path: Path) -> tuple[list, list]:
    with open(path, encoding="utf-8", newline="") as f:
        rd = csv.DictReader(f)
        return list(rd.fieldnames or []), list(rd)


def backfill_files(raw_dir: Path, venue_handles: frozenset, columns: Sequence[str], dry_run: bool) -> Counter:
    stats: Counter = Counter()
    for path in sorted(raw_dir.glob("raw_press_*instagram*.csv")):
        _, rows = _read(path)
        new = backfill_rows(rows, venue_handles)
        lineup = [r for r in new if r.get("pick_label") == LINEUP]
        stats["files"] += 1
        stats["lineup_rows"] += len(lineup)
        stats["dropped_venue_tags"] += len(rows) - len(new)
        stats["event_date"] += sum(1 for r in lineup if r["event_date"])
        stats["venue_text"] += sum(1 for r in lineup if r["venue_text"])
        if dry_run or new == rows:
            continue
        REPLACED.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, REPLACED / path.name)
        with open(path, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(columns), extrasaction="ignore")
            w.writeheader()
            w.writerows({c: r.get(c, "") for c in columns} for r in new)
    return stats


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--backfill", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    if not args.backfill:
        ap.print_help()
        return 0
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from csv_schema import TABLES
    columns = [f.name for f in TABLES["raw_press"]["fields"]]
    stats = backfill_files(RAW_DIR, load_venue_handles(), columns, args.dry_run)
    print(("(미리보기) " if args.dry_run else "") + " · ".join(f"{k} {v}" for k, v in stats.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""KOPIS 공연을 더하면 지역 공연이 얼마나 늘어나나 → docs/kopis_coverage.md

    python3 scripts/kopis_coverage.py

읽기만: 랩 신호(docs/lab/data/signals.csv, 공연 갈래), 공연장 목록(config/venues_kr.json), 점수 스냅샷(상위 300),
       collect_kopis 의 상세 모음(data/raw/state/kopis_performances.json).
1) 시·도별 최근 2년 공연 수 — 전: 우리 공연 기록(같은 공연장·같은 날 = 1건), 후: + KOPIS 공연 중 우리 기록과 겹치지 않는 것
   (겹침 = 같은 공연장 키·같은 날). KOPIS 전체(대중음악 전부) / 팀 이름을 잡은 공연 / 우리에게 없던 공연을 따로 보인다.
2) 오늘 후보 상위 300팀 중 KOPIS 에서 공연이 잡힌 팀 · 우리에게 없던 날짜의 공연이 생긴 팀 · 공연 기록이 처음 생긴 팀.
"""
from __future__ import annotations

import csv
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Set, Tuple

import collect_kopis as ck
import venue_xref as vx
import venues_kr as vk

ROOT = Path(__file__).resolve().parent.parent
LAB = ROOT / "docs" / "lab" / "data"
SIGNALS = LAB / "signals.csv"
SNAPSHOTS = LAB / "snapshots"
DOC = ROOT / "docs" / "kopis_coverage.md"
KST = timezone(timedelta(hours=9))
UNKNOWN = "모름"
TOTAL = "합계"
TOP_N = 300
YEARS_DAYS = 730
BIG_FLAGS = frozenset({"대형 공연장", "투어·팬미팅", "트로트", "팝페라", "뮤지컬"})


def area_province(area: str) -> str:
    return vk.parse_region(area or "")["province"] or vk.SIDO.get((area or "").split(" ")[0], "") or UNKNOWN


def overlap_key(venue: str, day: str) -> Tuple[str, str]:
    return vx.venue_key(venue), day


def _in_range(day: str, start: date, end: date) -> bool:
    return start.isoformat() <= (day or "") <= end.isoformat()


def _our_gig_rows(rows: Iterable[dict], start: date, end: date) -> Iterable[dict]:
    for r in rows:
        if r.get("branch") == "공연" and r.get("source") != ck.SOURCE and _in_range(r.get("signal_date", ""), start, end):
            yield r


def our_events(rows: Iterable[dict], venue_prov: Dict[str, str], start: date, end: date) -> Dict[Tuple[str, str], str]:
    """우리 공연 기록 → {(공연장 키, 날짜): 시·도}. 같은 공연장·같은 날 = 1건."""
    out = {}
    for r in _our_gig_rows(rows, start, end):
        v = r.get("venue", "")
        out[overlap_key(v, r["signal_date"])] = venue_prov.get(v) or UNKNOWN
    return out


def our_team_dates(rows: Iterable[dict], start: date, end: date) -> Dict[str, Set[str]]:
    out: Dict[str, Set[str]] = defaultdict(set)
    for r in _our_gig_rows(rows, start, end):
        out[r["team_key"]].add(r["signal_date"])
    return out


def province_counts(provinces: Iterable[str]) -> Counter:
    return Counter(provinces)


def event_province(d: dict, facilities: Dict[str, dict]) -> str:
    """공연시설 주소로 시·도 (2026 광주·전남 통합 이름은 구가 있어야 광주로 나뉨) → 없으면 공연목록의 지역 이름."""
    adres = (facilities.get(d.get("mt10id", "")) or {}).get("adres", "")
    return vk.parse_region(adres)["province"] or area_province(d.get("area", ""))


def kopis_events(cache: Dict[str, dict], start: date, end: date, team_key: Callable[[str], str],
                 facilities: Optional[Dict[str, dict]] = None) -> List[dict]:
    facilities = facilities or {}
    out = []
    for pid, d in cache.items():
        day = d.get("prfpdfrom", "")
        if not _in_range(day, start, end):
            continue
        teams = [team_key(name) for name, _basis in d.get("performers", [])] if d.get("fetched") else []
        out.append({"mt20id": pid, "day": day, "province": event_province(d, facilities),
                    "venue_key": vx.venue_key(ck.venue_text(d.get("fcltynm", ""))), "teams": teams,
                    "flags": d.get("flags", []), "fetched": bool(d.get("fetched"))})
    return out


def is_overlap(e: dict, ours: Dict[Tuple[str, str], str]) -> bool:
    return (e["venue_key"], e["day"]) in ours


def _growth(before: int, after: int) -> str:
    if not before:
        return "새로" if after else ""
    return f"+{round(100 * (after - before) / before)}%"


def is_small(e: dict) -> bool:
    """대형 기획 표시(대형 공연장·투어·트로트·팝페라·뮤지컬)가 없는 공연."""
    return not set(e["flags"]) & BIG_FLAGS


def province_table(before: Counter, kopis_all: Counter, kopis_team: Counter, kopis_new: Counter,
                   kopis_new_small: Optional[Counter] = None) -> List[dict]:
    kopis_new_small = kopis_new_small or Counter()
    provinces = sorted(set(before) | set(kopis_all), key=lambda p: (p == UNKNOWN, -before.get(p, 0), p))
    rows = []
    for p in [*provinces, TOTAL]:
        pick = (lambda c: sum(c.values())) if p == TOTAL else (lambda c, p=p: c.get(p, 0))
        b, n = pick(before), pick(kopis_new)
        rows.append({"province": p, "before": b, "kopis_all": pick(kopis_all), "kopis_team": pick(kopis_team),
                     "kopis_new": n, "kopis_new_small": pick(kopis_new_small), "after": b + n, "growth": _growth(b, b + n)})
    return rows


def top_team_gain(top: Sequence[str], kopis: Dict[str, Set[str]], ours: Dict[str, Set[str]]) -> dict:
    with_kopis = [t for t in top if kopis.get(t)]
    new = [t for t in with_kopis if kopis[t] - ours.get(t, set())]
    return {"top": len(top), "with_kopis": len(with_kopis), "new_gig": len(new),
            "no_prior_gig": sum(1 for t in new if not ours.get(t)), "new_gig_teams": new}


# ---------- 읽기·쓰기 ----------

def venue_provinces(names: Iterable[str]) -> Dict[str, str]:
    master = (vk.load_json(vk.CONFIG, {}) or {}).get("venues", [])
    names = sorted(set(names))
    match = vk.match_our_venues(master, names)
    addresses = vk.our_addresses()
    out = {}
    for n in names:
        prov = master[match[n]].get("province") if n in match else ""
        out[n] = prov or vk.parse_region(addresses.get(n, ""))["province"] or UNKNOWN
    return out


def latest_top(n: int = TOP_N) -> List[str]:
    files = sorted(SNAPSHOTS.glob("20*.csv"))
    if not files:
        return []
    with open(files[-1], encoding="utf-8", newline="") as fh:
        rows = sorted(csv.DictReader(fh), key=lambda r: int(r.get("rank") or 10 ** 9))
    return [r["team_key"] for r in rows[:n]]


def render(table: List[dict], gain: dict, info: dict) -> str:
    lines = [f"# KOPIS 를 더하면 늘어나는 공연 ({info['today']})", "",
             "`python3 scripts/kopis_coverage.py` 가 만듦. 기간: 최근 2년 "
             f"({info['start']}~{info['end']}). 공연 1건 = 같은 공연장·같은 날.", "",
             f"- KOPIS 대중음악 공연 {info['kopis_total']}건 (상세 받은 것 {info['kopis_fetched']}건) · "
             f"팀 이름을 잡은 공연 {info['kopis_team_total']}건 · 그중 우리 기록에 없던 공연 {info['kopis_new_total']}건",
             f"- 표시(대형 기획 의심): {info['flags']}", "",
             "| 시·도 | 전 (우리 기록) | KOPIS 전체 | KOPIS 팀 잡힘 | 새로 더해짐 | 그중 대형 표시 없음 | 후 | 늘어난 비율 |",
             "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for r in table:
        lines.append(f"| {r['province']} | {r['before']:,} | {r['kopis_all']:,} | {r['kopis_team']:,} | "
                     f"{r['kopis_new']:,} | {r['kopis_new_small']:,} | {r['after']:,} | {r['growth']} |")
    lines += ["", "'새로 더해짐' = KOPIS 공연 중 팀 이름을 잡았고 우리 기록과 같은 공연장·같은 날이 아닌 것. "
              "'KOPIS 전체'에는 아이돌·트로트·대형 콘서트도 섞여 있다. '대형 표시 없음' = 대형 공연장(객석 2,000+)·투어·팬미팅·"
              "트로트·팝페라·뮤지컬 표시가 없는 공연(인디에 가까운 쪽).", "",
              f"## 후보 상위 {gain['top']}팀", "",
              f"- KOPIS 에서 공연이 잡힌 팀 **{gain['with_kopis']}팀**",
              f"- 우리에게 없던 날짜의 공연이 생긴 팀 **{gain['new_gig']}팀** (그중 공연 기록이 처음 생긴 팀 "
              f"{gain['no_prior_gig']}팀)",
              f"- 예: {', '.join(gain['new_gig_teams'][:20])}", ""]
    return "\n".join(lines)


def main(argv: Sequence[str]) -> int:
    import artist_xref as ax
    today = datetime.now(KST).date()
    start, end = today - timedelta(days=YEARS_DAYS), today
    with open(SIGNALS, encoding="utf-8", newline="") as fh:
        signals = list(csv.DictReader(fh))
    prov = venue_provinces(r.get("venue", "") for r in signals if r.get("branch") == "공연")
    ours = our_events(signals, prov, start, end)
    index = ax.load_xref()
    cache = ck.load_cache(ck.PERF_CACHE)
    events = kopis_events(cache, start, end, team_key=lambda n: ax.canonical_key(n, index),
                          facilities=ck.load_cache(ck.FAC_CACHE))
    team_events = [e for e in events if e["teams"]]
    new_events = [e for e in team_events if not is_overlap(e, ours)]
    table = province_table(province_counts(ours.values()), province_counts(e["province"] for e in events),
                           province_counts(e["province"] for e in team_events),
                           province_counts(e["province"] for e in new_events),
                           province_counts(e["province"] for e in new_events if is_small(e)))
    kopis_dates: Dict[str, Set[str]] = defaultdict(set)
    for e in team_events:
        for t in e["teams"]:
            kopis_dates[t].add(e["day"])
    gain = top_team_gain(latest_top(), kopis_dates, our_team_dates(signals, start, end))
    info = {"today": today.isoformat(), "start": start, "end": end, "kopis_total": len(events),
            "kopis_fetched": sum(e["fetched"] for e in events), "kopis_team_total": len(team_events),
            "kopis_new_total": len(new_events), "flags": dict(Counter(f for e in events for f in e["flags"]))}
    text = render(table, gain, info)
    DOC.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

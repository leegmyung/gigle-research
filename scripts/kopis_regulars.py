"""KOPIS 소형 공연에만 서로 다른 공연장 3곳 넘게 나오는 이름 → docs/kopis_small_regulars_<날짜>.md (2026-11-29)

    python3 scripts/kopis_regulars.py

왜: KOPIS 에만 나오는 팀은 후보에서 뺀다(kopis_only, 틀린 이름이 섞여서). 그중 작은 공연장에서 여러 곳을 돌며
반복해서 나오는 이름은 실제로 활동하는 인디 팀일 가능성이 높아, 사람이 보고 후보로 넣을지 정하게 목록을 만든다.
대상: 공연 원본 KOPIS 행 중 gig_scale = small 인 공연에만 나오고(대형·규모 모름 공연엔 안 나옴), 다른 출처 신호엔 없는 이름,
서로 다른 공연장 min_venues(3)곳 이상. 후보 편입은 제안만.
"""
from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Set

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
SIGNALS = ROOT / "docs" / "lab" / "data" / "signals.csv"
VENUES = ROOT / "config" / "venues_kr.json"
MIN_VENUES = 3


def regulars(rows: Iterable[dict], other_keys: Set[str], key_of: Callable[[str], str],
             min_venues: int = MIN_VENUES) -> List[dict]:
    """KOPIS 행 → [{name, key, shows, venues, venue_names, first, last, titles}] (공연장 수·공연 수 많은 순)."""
    acc: Dict[str, dict] = {}
    not_small: Set[str] = set()
    for r in rows:
        k = key_of(r.get("artist_text", ""))
        if not k:
            continue
        if r.get("gig_scale") != "small":
            not_small.add(k)
            continue
        a = acc.setdefault(k, {"name": r["artist_text"], "key": k, "shows": set(), "venue_names": set(), "days": set(),
                               "titles": []})
        a["shows"].add(r.get("source_id") or f"{r.get('venue_text')}|{r.get('gig_date')}")
        a["venue_names"].add(r.get("venue_text", ""))
        a["days"].add(r.get("gig_date", ""))
        if r.get("title") and r["title"] not in a["titles"]:
            a["titles"].append(r["title"])
    out = []
    for k, a in acc.items():
        if k in other_keys or k in not_small or len(a["venue_names"]) < min_venues:
            continue
        out.append({"name": a["name"], "key": k, "shows": len(a["shows"]), "venues": len(a["venue_names"]),
                    "venue_names": sorted(a["venue_names"]), "first": min(a["days"]), "last": max(a["days"]),
                    "titles": a["titles"][:3]})
    return sorted(out, key=lambda g: (-g["venues"], -g["shows"], g["name"]))


def render(items: List[dict], types: Dict[str, str], day: str) -> str:
    lines = [f"# KOPIS 소형 공연에만 반복해서 나오는 이름 ({day})", "",
             "`python3 scripts/kopis_regulars.py` 가 만듦. KOPIS 소형 공연(객석 300 이하·대형 표시 없음)에만, 서로 다른 공연장 "
             f"{MIN_VENUES}곳 이상 나오고 다른 출처엔 없는 이름 — 지금은 kopis_only 라 후보에서 빠져 있다.",
             f"- {len(items)}개. '판단'은 사람이 채움(아래 표의 공연장·제목을 보고). **후보 편입은 제안만.**", "",
             "| 이름 | 공연 | 공연장 수 | 공연장(종류) | 처음~마지막 | 제목 예 |", "|---|---:|---:|---|---|---|"]
    for g in items:
        vs = ", ".join(f"{v}({types.get(v) or '?'})" for v in g["venue_names"][:5])
        lines.append(f"| {g['name']} | {g['shows']} | {g['venues']} | {vs} | {g['first']}~{g['last']} | "
                     f"{' / '.join(t[:40] for t in g['titles'][:2])} |")
    return "\n".join(lines) + "\n"


def main() -> int:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import artist_xref as ax
    index = ax.load_xref()
    key_of = lambda n: ax.canonical_key(n, index)  # noqa: E731
    rows: List[dict] = []
    for f in sorted(RAW.glob("raw_kr_gig_*_kopis*.csv")):
        with open(f, encoding="utf-8", newline="") as fh:
            rows += list(csv.DictReader(fh))
    with open(SIGNALS, encoding="utf-8", newline="") as fh:
        other = {r["team_key"] for r in csv.DictReader(fh) if r.get("source") != "kopis"}
    master = json.loads(VENUES.read_text(encoding="utf-8")).get("venues", [])
    types = {(e.get("our_venue") or e["name"]): e.get("type") or "" for e in master}
    items = regulars(rows, other, key_of)
    day = max((r.get("collected_at") or "")[:10] for r in rows) if rows else ""
    out = ROOT / "docs" / f"kopis_small_regulars_{day}.md"
    out.write_text(render(items, types, day), encoding="utf-8")
    print(f"✅ {len(items)}개 → {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

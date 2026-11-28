"""해외 팀 목록 → config/foreign_teams.json — 팀 국적 칸이 없어서, 공개된 표시 세 가지를 모은다.

    python3 scripts/foreign_teams.py            # 모아서 config 를 다시 씀
    python3 scripts/foreign_teams.py --dry-run  # 몇 팀인지만

출처
1. 페스티벌 라인업(config/festival_lineups.json)의 korean=false 팀 — 공식 포스터를 옮길 때 사람이 표시한 것.
2. KOPIS 공연 원본(data/raw/raw_kr_gig_*_kopis*.csv) 제목에 '내한'이 있는 공연의 팀.
   ('Live in Seoul'·'Asia Tour' 만으로는 세지 않는다 — CIX·n.SSign 같은 국내 팀도 그렇게 쓴다.)
3. 후보 제외 목록(config/source_roles.json candidate_rules.excluded_teams) 중 이유가 '해외 팀'으로 시작하는 팀
   ('해외 레이블' 배급 같은 국내 팀은 아님).
쓰는 곳: scripts/city_profiles.py — 목록에 있는 팀은 활동 기반(base)을 'foreign'(해외 팀)으로 두어
'지방 기반'·'지방 씬'에서 뺀다 (한 지방 도시에서 내한 공연 2번 한 해외 팀이 지방 기반으로 잡히던 문제).
팀 키는 공연 원본과 같은 규칙(이름 키 → artist_xref 대표 키).
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from datetime import date
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parent.parent
LINEUPS = ROOT / "config" / "festival_lineups.json"
ROLES = ROOT / "config" / "source_roles.json"
RAW_DIR = ROOT / "data" / "raw"
OUT = ROOT / "config" / "foreign_teams.json"
XREF = RAW_DIR / "state" / "artist_xref.json"   # 공연 원본·festival_profiles 와 같은 연결표
NAEHAN = re.compile(r"내한")
RULE_FOREIGN = re.compile(r"^\s*해외\s*팀")
URL = re.compile(r"https?://[^\s)'\"]+")

Found = Tuple[str, str, str]   # (팀 이름 또는 키, 이유, 근거 주소)

# 국내 같은 이름 팀과 키가 겹치는 경우(라인업의 영문 해외 팀 이름이 연결표로 국내 팀 키가 됨) — 해외 팀으로 치지 않는다.
NOT_FOREIGN = {
    "알리": "DMZ 피스트레인 2025 'ALI'(일본 밴드)와 이름이 같은 국내 팀 — 우리 공연 기록은 국내 팀(광주 등 11회)",
    "수민": "펜타포트 2022 라인업 'SUMIN'과 키가 같은 국내 싱어송라이터 수민",
    "쏠": "잔다리페스타 2026 'S.O.L.E.'과 키가 같은 국내 가수 쏠(SOLE)",
    "수아": "잔다리페스타 2023 'SUA'와 키가 같은 국내 팀 이름",
}


def from_lineups(lineups: dict) -> List[Found]:
    out = []
    for fest in (lineups.get("festivals") or {}).values():
        label = fest.get("label") or ""
        for year, ed in sorted((fest.get("editions") or {}).items()):
            for act in ed.get("acts") or []:
                if act.get("korean") is False and act.get("name"):
                    out.append((act["name"], f"페스티벌 라인업 해외 팀({label} {year})", ed.get("source_url") or ""))
    return out


def from_rules(rules: dict) -> List[Found]:
    out = []
    for key, reason in (rules.get("excluded_teams") or {}).items():
        text = reason if isinstance(reason, str) else json.dumps(reason, ensure_ascii=False)
        if RULE_FOREIGN.search(text):
            m = URL.search(text)
            out.append((key, f"후보 제외 목록: {text.split('—')[0].strip()}", m.group(0) if m else ""))
    return out


def from_kopis(rows: Iterable[dict]) -> List[Found]:
    out = []
    for r in rows:
        name = (r.get("artist_text") or "").strip()
        title = (r.get("title") or "").strip()
        if name and NAEHAN.search(title):
            out.append((name, f"KOPIS 내한 공연 '{title}'", r.get("gig_url") or ""))
    return out


def build(found: Iterable[Found], key_of: Callable[[str], str]) -> Dict[str, dict]:
    teams: Dict[str, dict] = {}
    for name, reason, url in found:
        k = key_of(name)
        if not k or k in NOT_FOREIGN:
            continue
        e = teams.setdefault(k, {"name": name, "reasons": [], "sources": []})
        if reason not in e["reasons"]:
            e["reasons"].append(reason)
        if url and url not in e["sources"]:
            e["sources"].append(url)
    return dict(sorted(teams.items()))


def kopis_rows(raw_dir: Path) -> List[dict]:
    rows: List[dict] = []
    for path in sorted(raw_dir.glob("raw_kr_gig_*_kopis*.csv")):
        with open(path, encoding="utf-8", newline="") as fh:
            rows.extend(csv.DictReader(fh))
    return rows


def make_key_of(use_xref: bool) -> Callable[[str], str]:
    import normalize as nz
    key2team: Dict[str, str] = {}
    if use_xref and XREF.exists():
        for e in json.loads(XREF.read_text(encoding="utf-8")):
            for k in [*e.get("keys", []), e["artist_key"]]:
                key2team.setdefault(k, e["artist_key"])
    return lambda name: key2team.get(nz.artist_key(name), nz.artist_key(name))


def load_foreign(path: Path = OUT) -> set:
    """city_profiles 등이 쓰는 해외 팀 키 집합 (파일이 없으면 빈 집합)."""
    try:
        return set((json.loads(path.read_text(encoding="utf-8")).get("teams") or {}).keys())
    except (OSError, ValueError):
        return set()


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="해외 팀 목록 → config/foreign_teams.json")
    ap.add_argument("--lineups", type=Path, default=LINEUPS)
    ap.add_argument("--roles", type=Path, default=ROLES)
    ap.add_argument("--raw-dir", type=Path, default=RAW_DIR)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--no-xref", action="store_true", help="artist_xref 대표 키로 묶지 않음 (검사용)")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    lineups = json.loads(args.lineups.read_text(encoding="utf-8"))
    rules = (json.loads(args.roles.read_text(encoding="utf-8")).get("candidate_rules") or {})
    parts = {"lineup": from_lineups(lineups), "kopis": from_kopis(kopis_rows(args.raw_dir)), "rules": from_rules(rules)}
    teams = build([f for fs in parts.values() for f in fs], make_key_of(not args.no_xref))
    print(f"해외 팀 {len(teams)} (라인업 {len(parts['lineup'])}·KOPIS 내한 {len(parts['kopis'])}·제외 목록 {len(parts['rules'])} 표시)")
    if args.dry_run:
        return 0
    data = {"_설명": "해외 팀 목록 (scripts/foreign_teams.py 가 만듦 — 직접 고치지 말 것). 출처: 페스티벌 라인업 korean=false · "
                   "KOPIS 공연 제목 '내한' · 후보 제외 목록 '해외 팀'. city_profiles.py 가 이 팀들의 활동 기반을 'foreign'으로 둔다.",
            "checked": date.today().isoformat(), "teams": teams}
    args.out.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"✅ → {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

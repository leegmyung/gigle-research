"""서울 주요 공연장 50곳 점검 → docs/major_venues_seoul_2026-11-29.md (2026-11-29 사용자 '메이저 공연장도 다 들어가 있나')

목록 config/major_venues_seoul.json 을 마스터(config/venues_kr.json)·크기(config/venue_capacity.json)·랩 공연장 프로필과 대조:
마스터에 있는지(이름·별칭) · 체급이 기대와 맞는지 · 좌표가 있는지 · scene(인디/대형) 표시가 종류와 어긋나지 않는지.
scene 은 '중소형 라이브홀(club)인데 대형·대중' 또는 '체육관·경기장(arena)인데 인디'만 어긋남으로 본다
(대형 홀에 인디 팀 단독 공연이 있으면 indie 가 맞을 수 있어 hall 은 표시만).

실행: python3 scripts/major_venues.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence

ROOT = Path(__file__).resolve().parent.parent
LIST = ROOT / "config" / "major_venues_seoul.json"
OUT = ROOT / "docs" / "major_venues_seoul_2026-11-29.md"
KINDS = {"arena": "체육관·경기장·야외", "hall": "콘서트홀·극장·대형 라이브홀", "club": "중소형 라이브홀"}
FIXES = (
    "뮤즈라이브: KOPIS 홀을 잘못 이어(핸드볼경기장 FC001247-02) 객석 5,003석으로 들어가 있던 것을 237석(FC001247-04)으로 바로잡고, "
    "핸드볼경기장 공연 33줄이 '뮤즈라이브'로 붙던 것을 새 항목 '올림픽공원 티켓링크 라이브 아레나'(5,003석)로 옮김. 원인 = 곁 홀 이름의 "
    "흔한 낱말 '라이브'를 증거로 쓴 것(scripts/kopis_venue_link.py HALL_GENERIC, 시험 추가)",
    "마스터에 없던 5곳을 KOPIS 공연시설 정보(주소·좌표·객석)로 추가: 잠실종합운동장 주경기장 · 예술의전당 콘서트홀·오페라극장 · "
    "국립극장 해오름극장 · 블루스퀘어 우리은행홀(구 신한카드홀). 대중음악 공연 기록이 없어 운영 상태는 '확인 필요'",
    "같은 곳 두 항목: '신한pLay 스퀘어 라이브홀'은 'NOL 씨어터 합정'의 옛 이름(KOPIS FC000847, 같은 주소) → 별칭으로 합치고 묶기 규칙 추가",
    "웨스트브릿지 라이브홀 크기 M(스탠딩 300)은 KOPIS 등록 160석과 맞아 그대로 둠",
)
SCENE_LABEL = {"indie": "인디", "mainstream": "대형·대중", "": "공연 기록 없음"}


def _key(s: str) -> str:
    return re.sub(r"[\s()\[\].·]+", "", (s or "").lower())


def _find(name: str, master: Sequence[dict]) -> Optional[dict]:
    k = _key(name)
    exact = [e for e in master if _key(e.get("name", "")) == k]
    if exact:
        return exact[0]
    return next((e for e in master if any(_key(a) == k for a in (e.get("aliases") or []))), None)


def check(item: dict, master: Sequence[dict], cap: Dict[str, dict], profiles: Dict[str, dict]) -> dict:
    e = _find(item["name"], master)
    row = {"name": item["name"], "kind": item["kind"], "expect": item["expect"], "in_master": bool(e),
           "master_name": e["name"] if e else "", "capacity": None, "tier": "", "coords": False, "scene": "",
           "issues": []}
    if not e:
        row["issues"].append("마스터에 없음")
        return row
    key = e.get("our_venue") or e["name"]
    c = cap.get(key) or cap.get(e["name"]) or {}
    p = profiles.get(key) or profiles.get(e["name"]) or {}
    row.update(capacity=c.get("capacity") or e.get("capacity"), tier=c.get("tier") or "",
               coords=e.get("lat") is not None and e.get("lon") is not None, scene=p.get("scene", ""))
    if row["tier"] not in item["expect"]:
        row["issues"].append(f"체급 {row['tier'] or '모름'} (기대 {'·'.join(item['expect'])})")
    if not row["coords"]:
        row["issues"].append("좌표 없음")
    if item["kind"] == "club" and row["scene"] == "mainstream":
        row["issues"].append("중소형 라이브홀인데 대형·대중 표시")
    if item["kind"] == "arena" and row["scene"] == "indie":
        row["issues"].append("체육관·경기장인데 인디 표시")
    return row


def render(rows: List[dict], as_of: str) -> str:
    bad = [r for r in rows if r["issues"]]
    L = [f"# 서울 주요 공연장 {len(rows)}곳 점검 ({as_of})", "",
         "사용자 질문 '메이저 공연장(현대카드 언더스테이지·블루스퀘어)도 다 들어가 있나' 점검. 목록 `config/major_venues_seoul.json`, "
         "스크립트 `scripts/major_venues.py`, 검사 `tests/test_major_venues.py`(마스터에 없거나 좌표 없으면 실패).", "",
         f"- 마스터에 있음 {sum(r['in_master'] for r in rows)}/{len(rows)} · 좌표 있음 {sum(r['coords'] for r in rows)} · "
         f"걸리는 점 있는 곳 {len(bad)}",
         "- scene: '공연 기록 없음' = 우리 공연 데이터(인디스트릿·인디고·인스타·KOPIS 대중음악)에 아직 공연이 없어 프로필이 없는 곳.", "",
         "### 이번에 고친 것", "",
         *[f"- {x}" for x in FIXES], "",
         "| 공연장 | 종류 | 마스터 이름 | 수용 | 체급 | 좌표 | scene | 걸리는 점 |", "|---|---|---|---:|---|---|---|---|"]
    for r in rows:
        cap = f"{r['capacity']:,}" if isinstance(r["capacity"], int) else (r["capacity"] or "—")
        L.append(f"| {r['name']} | {KINDS[r['kind']]} | {r['master_name'] or '—'} | {cap} | {r['tier'] or '—'} | "
                 f"{'○' if r['coords'] else '✕'} | {SCENE_LABEL.get(r['scene'], r['scene'])} | {', '.join(r['issues']) or '—'} |")
    return "\n".join(L) + "\n"


def _load(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def build() -> List[dict]:
    items = _load(LIST, {}).get("venues", [])
    master = _load(ROOT / "config" / "venues_kr.json", {}).get("venues", [])
    cap = _load(ROOT / "config" / "venue_capacity.json", {}).get("venues", {})
    profiles = _load(ROOT / "docs" / "lab" / "data" / "venue_profiles.json", {}).get("venues", {})
    return [check(i, master, cap, profiles) for i in items]


def main() -> int:
    rows = build()
    as_of = _load(ROOT / "docs" / "lab" / "data" / "meta.json", {}).get("data_end", "")
    OUT.write_text(render(rows, as_of), encoding="utf-8")
    bad = [r for r in rows if r["issues"]]
    print(f"{OUT.name}: {len(rows)}곳 · 걸리는 점 {len(bad)}")
    for r in bad:
        print(f"  {r['name']}: {', '.join(r['issues'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

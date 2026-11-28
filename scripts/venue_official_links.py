"""공연장 공식 계정·누리집 후보 — 검색 엔진 대신 우리가 이미 가진 원본의 링크에서 모은다(종류·크기 수동 확인용).

    .venv/bin/python scripts/venue_official_links.py 이름1 이름2 ...    # 후보 링크를 JSON 으로 출력

출처 순서: 마스터 instagram 칸 → 마스터 sources(공식 인스타·누리집) → KOPIS 공연시설 누리집 주소(relateurl)
→ 인디고 공연장 페이지 sameAs(data/raw/state/indiego_venue_intros.json). 공연 페이지·검색 결과·게시물 링크는 공식 계정이 아니라 뺀다.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
FACILITIES = ROOT / "data" / "raw" / "state" / "kopis_facilities.json"
NOT_OFFICIAL = re.compile(r"indistreet\.com|indiego\.co\.kr|kopis\.or\.kr|search\.naver\.com|namu\.wiki|khan\.co\.kr|"
                          r"youtube\.com/watch|/gigs/|/events/|/board/", re.I)


def classify_link(url: str) -> Optional[Tuple[str, str]]:
    """(종류, 다듬은 주소) — 종류 instagram·blog·facebook·homepage. 공식 계정이 아니거나 주소가 아니면 None."""
    u = str(url or "").strip()
    if not re.match(r"^https?://", u) or NOT_OFFICIAL.search(u):
        return None
    m = re.match(r"^https?://(?:www\.)?instagram\.com/([A-Za-z0-9._]{2,30})/?(?:\?.*)?$", u)
    if m:
        return None if m.group(1) in ("p", "reel", "explore", "accounts") else ("instagram", f"https://www.instagram.com/{m.group(1)}/")
    if "instagram.com" in u:
        return None
    if re.search(r"blog\.naver\.com|tistory\.com|blog\.daum\.net", u):
        return "blog", u
    if re.search(r"facebook\.com", u):
        return "facebook", u
    return "homepage", u


def official_links(entry: dict, facilities: Dict[str, dict], intros: Dict[str, dict]) -> List[dict]:
    """[{kind, url, from}] 순서대로, 같은 주소는 한 번."""
    cands: List[Tuple[str, str]] = []
    if entry.get("instagram"):
        cands.append((f"https://www.instagram.com/{entry['instagram']}/", "마스터 instagram"))
    for s in entry.get("sources") or []:
        cands.append(((s or {}).get("url") or "", "마스터 sources"))
    for kid in entry.get("kopis_ids") or []:
        f = facilities.get(str(kid).split("-")[0]) or {}
        cands.append((f.get("relateurl") or "", "KOPIS 공연시설 누리집"))
    for u in (intros.get(entry.get("indiego_url") or "") or {}).get("same_as") or []:
        cands.append((u, "인디고 sameAs"))
    out, seen = [], set()
    for url, src in cands:
        c = classify_link(url)
        if c and c[1].rstrip("/") not in seen:
            seen.add(c[1].rstrip("/"))
            out.append({"kind": c[0], "url": c[1], "from": src})
    return out


def main(argv=None) -> int:
    import venue_intros as vi
    names = list(argv if argv is not None else sys.argv[1:])
    cfg = json.loads((ROOT / "config" / "venues_kr.json").read_text(encoding="utf-8"))
    by = {e["name"]: e for e in cfg["venues"]}
    fac = json.loads(FACILITIES.read_text(encoding="utf-8")) if FACILITIES.exists() else {}
    intros = vi.load_cache()
    out = {n: official_links(by[n], fac, intros) for n in names if n in by}
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())

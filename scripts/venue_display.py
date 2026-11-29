"""공연장 화면 이름·표기 정돈 (2026-11-29 사용자 피드백 '데이터 정형이 아직 지저분함') — venue_profiles.py 가 display_name 을 붙인다.

공연장 키(주소·연결·저장값에 쓰는 이름)는 그대로 두고 화면에 보일 이름만 정돈한다. 떼어 낸 옛 이름·다른 글자 이름은 별칭으로.
규칙 (화면에 실제로 보이던 값에서 뽑음):
1. '[폐관]'·'[폐업]' 같은 앞 대괄호 꼬리표 → 뗌 (폐업 여부는 status 칸이 따로 보여 줌)
2. '(재)'·'(사)'·'(주)' 같은 법인 표시 → 뗌
3. '(구. 옛 이름)'·'(구 옛 이름)' → 뗌, 옛 이름은 별칭
4. 끝 괄호가 다른 글자로 같은 이름을 다시 적은 것(한글 이름(영문)·영문 이름(한글)) → 뗌, 괄호 속은 별칭.
   단, 앞 이름이 3글자 미만이면(심심(XIMXIM)) 떼면 흔한 말이 돼 그대로. 같은 글자끼리 괄호(검단홀(대극장))는 설명이라 그대로.
5. 끝 괄호가 층 표시('(B2)'·'(15F)'·'(지하 1층)')면 별칭 없이 뗌
6. 공백 정리
도시 표기 규칙(마스터 config/venues_kr.json city): 시는 떼고(수원) 군은 붙인다(철원군), 특별·광역시도 짧게(서울·부산).

실행: python3 scripts/venue_display.py   → 지금 공연장 프로필에서 바뀌는 이름·겹치는 이름 요약
"""
from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Iterable, List, Tuple

ROOT = Path(__file__).resolve().parent.parent
_PREFIX_TAG = re.compile(r"^\s*\[[^\]]{1,6}\]\s*")
_LEGAL = re.compile(r"^\s*\((?:재|사|주|유)\)\s*")
_OLD = re.compile(r"\s*\(\s*구\s*\.?\s*([^)]+?)\s*\)")
_TAIL = re.compile(r"^(?P<base>.*\S)\s*\((?P<inner>[^()]+)\)\s*$")
_HANGUL = re.compile(r"[가-힣]")
_LATIN = re.compile(r"[A-Za-z]")
_FLOOR = re.compile(r"^(?:B\d{1,2}|\d{1,2}F|(?:지하\s*)?\d{1,2}\s*층)$", re.I)
MIN_BASE = 3
LONG_CITY = re.compile(r"(특별시|광역시|특별자치시|특별자치도)$")


def _script(s: str) -> str:
    h, latin = bool(_HANGUL.search(s)), bool(_LATIN.search(s))
    return "ko" if h and not latin else "en" if latin and not h else "mixed" if h else "other"


def display_name(name: str) -> Tuple[str, List[str]]:
    """(화면 이름, 별칭으로 남길 떼어 낸 이름들)."""
    s = re.sub(r"\s+", " ", (name or "").strip())
    aliases: List[str] = []
    s = _LEGAL.sub("", _PREFIX_TAG.sub("", s))
    for m in _OLD.finditer(s):
        aliases.append(m.group(1).strip())
    s = re.sub(r"\s+", " ", _OLD.sub("", s)).strip()
    m = _TAIL.match(s)
    if m and _FLOOR.match(m.group("inner").strip()):   # 층 표시 '(B2)'·'(15F)'·'(지하 1층)' → 별칭 없이 뗌
        return m.group("base").strip(), aliases
    if m:
        base, inner = m.group("base").strip(), m.group("inner").strip()
        a, b = _script(base), _script(inner)
        if {a, b} == {"ko", "en"} or (a == "mixed" and b == "en"):
            if len(re.sub(r"\s", "", base)) >= MIN_BASE:
                s = base
                aliases.append(inner)
    return (s or (name or "").strip()), aliases


def display_collisions(names: Iterable[str]) -> List[Tuple[str, List[str]]]:
    """정돈한 이름이 겹치는 원래 이름들 → [(화면 이름, [원래 이름…])] — 같은 곳 다른 이름일 수 있어 사람 확인용."""
    groups = defaultdict(set)
    for n in names:
        groups[display_name(n)[0]].add(n)
    return sorted((d, sorted(ns)) for d, ns in groups.items() if len(ns) > 1)


def city_issue(city: str) -> str:
    """도시 표기 규칙 어긋남 ('' = 괜찮음)."""
    c = (city or "").strip()
    if not c:
        return "빈칸"
    if LONG_CITY.search(c):
        return "긴 이름"
    if c.endswith("시") and len(c) > 2:
        return "'시' 붙음"
    return ""


def main() -> int:
    prof = json.loads((ROOT / "docs" / "lab" / "data" / "venue_profiles.json").read_text(encoding="utf-8"))["venues"]
    changed = [(n, display_name(n)[0]) for n in prof if display_name(n)[0] != n]
    print(f"화면 이름이 바뀌는 공연장 {len(changed)}곳")
    for n, d in changed:
        print(f"  {n} → {d}")
    for d, ns in display_collisions(prof):
        print(f"겹침: {d} ← {ns}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

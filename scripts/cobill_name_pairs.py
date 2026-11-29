"""같은 날·같은 공연장에 영문·한글 두 이름으로 따로 잡힌 같은 팀 찾기 (예: 'Music Mantra' · '뮤직만트라')

    .venv/bin/python scripts/cobill_name_pairs.py            # 찾기만 (숫자와 쌍 목록)
    .venv/bin/python scripts/cobill_name_pairs.py --write --date 2026-11-29
        # 확인된 쌍 → config/artist_aliases.json aliases, 확인 못 한 쌍 → 같은 파일 review_pairs(검수 목록 '중복 의심')

- 같은 날·같은 공연장 공연 신호에 함께 나온 두 팀 키 중 한쪽은 한글, 한쪽은 영문 이름이고 발음 뼈대(자음 갈래:
  ㅂㅍ/b·p·f·v, ㄷㅌ/d·t, ㄱㅋ/g·k·c, ㅅㅈㅊ/s·j·z·ch, ㄹ/l·r, ㅁ/m, ㄴ/n — 모음·ㅎ은 뺌)가 같은 쌍을 뽑는다.
  한글 → 로마자는 data_checks.romanize(국어의 로마자 표기법) 를 다시 쓴다. 뼈대가 다섯 갈래 이상이면 한 갈래 차이까지 본다.
- 확인(같은 팀): ① 한글 이름 팀의 인스타 계정 주소에 영문 이름(또는 모음 뺀 영문 이름 — @pchslmmr = PeachSlammer)이 들어 있거나
  ② 두 팀이 같은 멜론·벅스·스포티파이·인스타 주소를 가지면(우리 링크 표) 같은 팀으로 본다.
- 다른 팀: 두 팀 모두 인스타(또는 멜론) 주소가 있는데 하나도 안 겹치면 뺀다. 이름 뜻이 다른 쌍은 KNOWN_DIFFERENT 에 이유와 함께 고정.
  나머지는 '확인 필요'(review_pairs).
- 묶을 때 대표 이름(main)은 한글 이름, 별칭은 영문 이름 — 근거는 인스타 주소와 같은 날·같은 공연장 기록.
"""
from __future__ import annotations

import argparse
import csv
import itertools
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, Iterable, List, Mapping, Optional, Set

sys.path.insert(0, str(Path(__file__).resolve().parent))
import data_checks as dc  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LAB = ROOT / "docs" / "lab" / "data"
ALIASES = ROOT / "config" / "artist_aliases.json"
MIN_SKELETON = 3       # 뼈대가 이보다 짧으면(노·no) 우연히 같기 쉬워 안 본다
FUZZY_FROM = 5         # 뼈대가 이만큼 길면 한 갈래 차이까지 같은 이름으로 본다
UNKNOWN_VENUES = {"", "공연장 미정"}
HANGUL, LATIN = re.compile(r"[가-힣]"), re.compile(r"[a-zA-Z]")
CLASS = {"b": "P", "p": "P", "f": "P", "v": "P", "d": "T", "t": "T", "g": "K", "k": "K", "c": "K", "q": "K",
         "x": "KS", "j": "S", "s": "S", "z": "S", "l": "L", "r": "L", "m": "M", "n": "N", "N": "N", "h": ""}


def skel_latin(text: str) -> str:
    s = re.sub(r"[^a-z]", "", (text or "").lower())
    for a, b in (("ph", "f"), ("ch", "j"), ("sh", "s"), ("ck", "k"), ("th", "t"), ("ng", "N"), ("qu", "kw")):
        s = s.replace(a, b)
    return re.sub(r"(.)\1+", r"\1", "".join(CLASS.get(c, "") for c in s))


def skel_hangul(text: str) -> str:
    return skel_latin(dc.romanize(text).replace("eu", ""))   # 'ㅡ' 받침 모음(트·드)은 영문 자음 뒤 모음 없음과 같게


def _script(name: str) -> str:
    h, l = bool(HANGUL.search(name or "")), bool(LATIN.search(name or ""))
    return "h" if h and not l else "l" if l and not h else "mixed"


def sound_alike(hangul: str, latin: str) -> bool:
    kh, kl = skel_hangul(hangul), skel_latin(latin)
    if len(kl) < MIN_SKELETON:
        return False
    return kh == kl or (len(kl) >= FUZZY_FROM and dc.one_edit_apart(kh, kl))


def find_pairs(signals: Iterable[Mapping], names: Mapping[str, str]) -> List[dict]:
    """같은 날·같은 공연장에 함께 나온 한글·영문 이름 쌍 중 발음 뼈대가 같은 것. n = 함께 나온 날 수.
    cross_source = 함께 나온 모든 공연에서 한 출처가 두 이름을 같이 적은 적이 없음(한 출처는 한글, 다른 출처는 영문) — 같은 팀 정황."""
    groups: Dict[tuple, Dict[str, Set[str]]] = defaultdict(lambda: defaultdict(set))
    for r in signals:
        if r.get("branch") == "공연" and (r.get("venue") or "") not in UNKNOWN_VENUES and r.get("team_key") in names:
            groups[(r.get("signal_date"), r.get("venue"))][r["team_key"]].add(r.get("source") or "")
    count, example, same_source = Counter(), {}, set()
    for (day, venue), srcs in groups.items():
        for a, b in itertools.combinations(sorted(srcs), 2):
            na, nb = names[a] or a, names[b] or b
            if {_script(na), _script(nb)} != {"h", "l"}:
                continue
            (h, hk), (l, lk) = ((na, a), (nb, b)) if _script(na) == "h" else ((nb, b), (na, a))
            if sound_alike(h, l):
                count[(a, b)] += 1
                if srcs[a] & srcs[b]:
                    same_source.add((a, b))
                example.setdefault((a, b), {"day": day, "venue": venue, "hangul": hk, "latin": lk,
                                            "hangul_name": h, "latin_name": l})
    return [{"a": a, "b": b, "n": n, **example[(a, b)], "cross_source": (a, b) not in same_source}
            for (a, b), n in sorted(count.items(), key=lambda x: (-x[1], x[0]))]


def _handle(url: str) -> str:
    return re.sub(r"[^a-z0-9]", "", url.rstrip("/").split("/")[-1].lower())


SHARED_PLATFORMS = ("melon", "bugs", "spotify", "instagram")   # 이 주소가 같으면 같은 아티스트
DIFFERENT_PLATFORMS = ("instagram", "melon")                    # 둘 다 있는데 안 겹치면 다른 아티스트
# 발음 뼈대는 같거나 한 갈래 차이지만 이름 뜻이 달라 다른 팀으로 본 쌍 (같은 날 한영 표기 점검 2026-11-29, (영문 키, 한글 키) 가나다순)
KNOWN_DIFFERENT = {
    ("acidsnot", "더사운드"): "Acid Snot ≠ The Sound(더 사운드, 인스타 @thesound_dsnd) — 이름 뜻이 다름",
    ("norenn", "행로난"): "Norenn ≠ 행로난(行路難, 인스타 @hangronan_official) — 이름 뜻이 다름",
    ("porcelain", "브리니클레인"): "Porcelain ≠ Brinicle Rain(브리니클레인, 인스타 @briniclerain) — 이름 뜻이 다름",
    ("velotines", "브라이튼"): "Velotine's ≠ Brighten(브라이튼, 인스타 @brighten_band) — 이름 뜻이 다름",
    ("turnforour", "에이틴에이프릴"): "Turn for Our(@turnforour) ≠ 에이틴 에이프릴(@band1804) — 인스타 계정이 다름",
    ("fleet", "플러터"): "FLEET(@fleet_official_) ≠ 플러터 Flutter(@band_flutter) — 인스타 계정이 다름",
}


def _consonants(text: str) -> str:
    return re.sub(r"[aeiouy]", "", text)


def confirm(pair: Mapping, links: Mapping[str, Mapping[str, Set[str]]]) -> Optional[str]:
    """같은 팀 근거 주소 하나, 없으면 None.
    ① 한글 이름 팀의 인스타 계정 주소에 영문 이름(앞 6글자, 또는 모음을 뺀 영문 이름) ② 두 팀이 같은 플랫폼 주소를 가짐."""
    latin = re.sub(r"[^a-z0-9]", "", pair["latin"].lower())
    if len(latin) < 4:
        return None
    hl, ll = links.get(pair["hangul"]) or {}, links.get(pair["latin"]) or {}
    bare = _consonants(latin)
    for url in sorted(hl.get("instagram", set())):
        handle = _handle(url)
        if latin[:6] in handle or (len(bare) >= 5 and bare in handle):
            return url
    for platform in SHARED_PLATFORMS:
        shared = sorted(set(hl.get(platform, set())) & set(ll.get(platform, set())))
        if shared:
            return shared[0]
    return None


def different(pair: Mapping, links: Mapping[str, Mapping[str, Set[str]]]) -> bool:
    """두 팀 모두 인스타(또는 멜론) 주소가 있는데 하나도 안 겹치면 다른 팀."""
    hl, ll = links.get(pair["hangul"]) or {}, links.get(pair["latin"]) or {}
    return any(hl.get(p) and ll.get(p) and not (set(hl[p]) & set(ll[p])) for p in DIFFERENT_PLATFORMS)


def _read(path: Path) -> List[dict]:
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load_inputs(lab: Path = LAB):
    names = {r["team_key"]: r.get("display_name") or r["team_key"] for r in _read(lab / "teams.csv")}
    links: Dict[str, Dict[str, Set[str]]] = defaultdict(lambda: defaultdict(set))
    for r in _read(lab / "links.csv"):
        links[r["team_key"]][r["platform"]].add(r["url"])
    return _read(lab / "signals.csv"), names, links


def _why(url: str) -> str:
    if "instagram.com" in url:
        return "계정 주소가 영문 이름"
    if "search.naver.com" in url:
        return "웹 검색에서 두 이름을 나란히 적은 글 확인(공식 채널·공연 안내·인디고 프로필 등)"
    return "두 이름이 같은 플랫폼 주소를 가짐"


def _block(obj, indent: int) -> str:
    return " " * indent + json.dumps(obj, ensure_ascii=False)   # 항목 하나 = 한 줄 (최근 항목들과 같은 모양)


def insert_entries(text: str, new_aliases: List[dict], review_pairs: List[dict]) -> str:
    """기존 파일 글자 모양(줄 안 목록 등)을 그대로 두고 aliases 끝에 새 항목, 파일 끝에 review_pairs 구역을 넣는다."""
    # 이전 review_pairs 는 새로 씀 — 구역 끝(첫 '\n  ]')까지만 지운다. 뒤에 다른 구역(record_splits)이 와도 건드리지 않음
    text = re.sub(r',\n  "review_pairs": \[.*?\n  \](?=,?\n)', "", text, count=1, flags=re.S)
    if new_aliases:
        m = re.search(r'\n  \],\n  "distinct"', text)   # aliases 구역 바로 뒤가 distinct
        if not m:
            raise ValueError("artist_aliases.json 의 aliases 구역 끝을 못 찾음")
        add = ",\n" + ",\n".join(_block(e, 4) for e in new_aliases)
        text = text[:m.start()] + add + text[m.start():]
    if review_pairs:
        body = ",\n".join(_block(e, 4) for e in review_pairs)
        text = re.sub(r"\n\}\s*$", f',\n  "review_pairs": [\n{body}\n  ]\n}}\n', text)
    json.loads(text)   # 깨지지 않았는지 확인
    return text


ALREADY = "이미 artist_aliases.json 에 있음"


def curated_pairs(data: Mapping) -> Set[tuple]:
    """이미 사람이 별칭으로 묶은 (대표, 별칭) 쌍 — 다시 돌려도 '확인 필요'로 되돌리지 않게."""
    return {(e["main"], a) for e in data.get("aliases", []) for a in e.get("aliases", [])}


def classify(pairs: List[dict], links: Mapping, skip: Set[tuple], extra: Mapping[tuple, str],
             have: Set[tuple]) -> tuple:
    """쌍 → (같은 팀, 다른 팀, 확인 필요). 같은 팀의 instagram 칸 = 근거 주소(이미 묶은 쌍은 ALREADY)."""
    ok, dropped, review = [], [], []
    for p in pairs:
        key = tuple(sorted((p["a"], p["b"])))
        if (p["hangul_name"], p["latin_name"]) in have:
            ok.append({**p, "instagram": ALREADY})
            continue
        url = None if key in skip else confirm(p, links) or extra.get(key)
        if url:
            ok.append({**p, "instagram": url})
        elif key in skip or different(p, links):
            dropped.append(p)
        else:
            review.append({**p, "instagram": None})
    return ok, dropped, review


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="같은 날·같은 공연장 한영 두 이름 찾기")
    ap.add_argument("--write", action="store_true", help="확인된 쌍은 aliases, 나머지는 review_pairs 로 config/artist_aliases.json 에")
    ap.add_argument("--skip", action="append", default=[], help="다른 팀으로 확인된 쌍 'a|b' (여러 번)")
    ap.add_argument("--confirm", action="append", default=[], help="이름 뼈대 밖에서 확인된 쌍 '한글키|영문키|근거 주소' (여러 번)")
    ap.add_argument("--date", default="", help="확인 날짜 YYYY-MM-DD")
    args = ap.parse_args(argv)
    signals, names, links = load_inputs()
    pairs = find_pairs(signals, names)
    skip = {tuple(sorted(s.split("|"))) for s in args.skip} | set(KNOWN_DIFFERENT)
    extra = {tuple(sorted(c.split("|")[:2])): c.split("|", 2)[2] for c in args.confirm if c.count("|") >= 2}
    text = ALIASES.read_text(encoding="utf-8")
    ok, dropped, review = classify(pairs, links, skip, extra, curated_pairs(json.loads(text)))
    print(f"찾은 쌍 {len(pairs)} · 같은 팀 확인 {len(ok)} · 다른 팀으로 뺀 쌍 {len(dropped)} · 확인 필요 {len(review)}")
    for p in dropped:
        print(f"  다른 팀: {p['hangul_name']} · {p['latin_name']}")
    for p in review:
        print(f"  확인 필요: {p['hangul_name']} · {p['latin_name']} ({p['day']} {p['venue']}, {p['n']}번"
              f"{', 출처 교차' if p.get('cross_source') else ', 한 출처에 둘 다'})")
    if not args.write:
        return 0
    new_entries = []
    for p in ok:
        if p["instagram"] == ALREADY:
            continue
        new_entries.append({
            "main": p["hangul_name"], "aliases": [p["latin_name"]],
            "reason": f"같은 팀 — 같은 날·같은 공연장 공연({p['day']} {p['venue']} 등 {p['n']}번)에 한글·영문 두 이름으로 따로 잡힘, "
                      f"{_why(p['instagram'])} (같은 날 한영 표기 점검 {args.date})",
            "evidence": [p["instagram"], f"우리 데이터: {p['day']} {p['venue']} 공연에 '{p['hangul_name']}'·'{p['latin_name']}' 함께"],
            "checked": args.date})
    pairs_out = [{"names": [p["hangul"], p["latin"]],
                  "note": f"{p['day']} {p['venue']} 등 {p['n']}번 같은 무대 · 발음 같음"
                          + (" · 같은 공연을 출처마다 한 이름씩만 적음(같은 팀 정황)" if p.get("cross_source") else " · 한 출처가 두 이름을 같이 적은 공연 있음")
                          + " · 인스타·멜론으로 확인 못 함"}
                 for p in review]
    ALIASES.write_text(insert_entries(text, new_entries, pairs_out), encoding="utf-8")
    print(f"✅ aliases +{len(new_entries)} · review_pairs {len(review)} → {ALIASES.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

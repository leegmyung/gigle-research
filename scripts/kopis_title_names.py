"""KOPIS 공연 제목 → 팀 이름 (collect_kopis.performers 가 출연진·'X 단독 공연' 다음으로 쓴다).

출연진 칸이 비었거나 멤버 개인 이름뿐인 공연이 많아, 제목에서 팀 이름이 드러나는 모양만 골라 읽는다.
  title_pair    'A X B' · 'A x B X C' · '시리즈 vol.N: A X B' · '(A X B)' — 구간(쉼표·콜론으로 나눔) 안의 X 짝
  title_concert 'A 콘서트' · 'A 6주년 콘서트' · 'A 쇼케이스' · 'A 내한공연' · 'A 1ST RELEASE EVENT' · 'A & B 콘서트'
                · '밴드 A 연말 콘서트'(→ A)
  title_list    콜론 뒤 'A, B 콘서트' · 'A, B 합동 공연'
멤버 개인 이름(출연진)은 우리에게 팀 멤버 표가 없으니 여기서 쓰지 않는다.
정답지: tests/test_kopis_title_names.py (실제 KOPIS 제목 62개, 2026-11-29). 일반 낱말(시리즈·재즈·크리스마스·presents·
KOREA·학부 …)이 들어간 이름, 공연장 이름(그 공연의 공연장·마스터 목록), 너무 긴 이름은 버린다.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Iterable, List, Optional, Set, Tuple

REGION_TAG = re.compile(r"\s*\[[^\]]*\]\s*")
DATE_PAREN = re.compile(r"\s*\((?:\d{1,2}월|\d{1,2}\.\d{1,2})\)\s*")
SEGMENT_SEP = re.compile(r"\s*[:,]\s*")
PAIR_SEP = re.compile(r"\s+[xX×]\s+")
AMP_SEP = re.compile(r"\s+&\s+")
SEASON_PREFIX = re.compile(r"^(?:봄|여름|가을|겨울|연말|송년|신년|크리스마스)\s+(?=\S)")
TIME_WORD = re.compile(r"^\d{1,2}시$")
POSSESSIVE_SPLIT = re.compile(r"(?<=[가-힣])의\s+")
REGION_WORDS = re.compile(r"\[([^\]]+)\]")
SERIES_PREFIX = re.compile(r"^.*(?:\bvol\.?\s*\d+|#\s*\d+\.?|\bseries\.?\s*\d+\.?|\bweek\b|제?\s*\d+\s*(?:화|회|기|탄)(?!\w))"
                           r"\s*[.:]?\s*", re.I)
POSSESSIVE = re.compile(r"['’]s$", re.I)
WITH_PREFIX = re.compile(r"^with\s+", re.I)
ORDINAL_PREFIX = re.compile(r"^\d+(?:st|nd|rd|th)\s+", re.I)
ROLE_PREFIX = re.compile(r"^(?:밴드|싱어송라이터|피아니스트|기타리스트|재즈\s*보컬리스트|보컬리스트|가수|래퍼|DJ|전자음악가|음악가|"
                         r"작곡가|프로듀서|드러머|베이시스트|첼리스트|바이올리니스트|색소포니스트)\s+(?=\S)", re.I)
MOD = (r"(?:\d+(?:\+\d+)?(?:주년|st|nd|rd|th|번째|회)?|첫\s*번째|첫|두\s*번째|first|second|미니|mini|라이브|live|단독|"
       r"연말|송년|신년|크리스마스|와인|재즈|기념|스페셜|special|쇼케이스|showcase|합동|정기|여름|겨울|봄|가을|앵콜|데뷔|팬|"
       r"new\s*album|album|앨범|ep|소극장|하계|동계|장기|콜라보레이션|collaboration|전국\s*투어|월드\s*투어|투어|tour|"
       r"수채화|힐링|감성|낭만|매달리스트|새해|(?:ep|정규|싱글)?\s*(?:앨범\s*)?발매\s*기념)")
KEYWORD = r"(?:내한\s*공연|콘서트|공연|쇼케이스|concert|showcase|release\s*(?:event|party|show|live)|\d\s*man(?:\s*live)?)"
CONCERT = re.compile(rf"^(?P<name>.+?)\s+(?:{MOD}\s*)*{KEYWORD}(?![\w가-힣])", re.I)
TAIL = re.compile(rf"(?:^|\s+)(?:{MOD}\s*)*{KEYWORD}(?![\w가-힣]).*$", re.I)
PAREN = re.compile(r"\s*\([^)]*\)")
NOT_WORD = re.compile(r"[^0-9a-z가-힣ぁ-んァ-ン一-龥]+")
HANGUL = re.compile(r"[가-힣]")
SKIP_SEGMENT = re.compile(r"\bpresents?\b", re.I)

GENERIC_STRONG = frozenset("""
vol fes fest festival presents present series exchange korea japan idol records label entertainment curated tour
release event showcase concert christmas xmas tribute family bgm kpop
페스티벌 페스타 축제 시리즈 재즈 크리스마스 연말 송년 신년 기획 정기 기념 레이블 레코드 스튜디오 아이돌 합동 특별 초청
음악회 버스킹 잼 세션 오픈 무대 교류 마티네 브런치 와인 라이브 클럽 데이 공연 콘서트 쇼케이스 파티 나이트 발매 앨범
프로젝트 위크 시즌 특집 캐주얼 그루브 로맨틱 팝스 트리뷰트 헌정 패밀리 데뷔 맞춤형 찾아가는 금요일 월요일 화요일 수요일 목요일 토요일 일요일 기획공연 정기공연
""".split())
GENERIC_SOFT = frozenset("""
live club night party stage studio special jazz jazzy session jam open seoul busan week day friday monday saturday
sunday music play playlist culture smooth groove mini piano 피아노 last first talent soop
""".split())       # 'X 콘서트' 이름에만 적용 — 짝(A X B)에서는 The Mows·Dinosaur Running Club 같은 실제 팀 이름에 들어감
GENERIC_PARTS = ("페스티벌", "시리즈", "기념", "발매", "학부", "학원", "아카데미", "캠퍼스", "앙상블", "합창", "아이돌", "신협", "은행", "재단", "문화원", "구청", "시청", "군청",
                 "프로젝트", "트롯", "트로트", "크리스마스", "음악회",
                 "정기공연", "기획공연")
VERBISH = re.compile(r"(?:하게|하는|즐기는|있는|없는|적인|같은)$")
MAX_WORDS_PAIR = 4
MAX_WORDS_LATIN = 3
MAX_WORDS_HANGUL = 2
MIN_KEY_LEN = 2

Named = Tuple[str, str]


def _squash(text: str) -> str:
    return NOT_WORD.sub("", unicodedata.normalize("NFKC", text or "").lower())


def is_venue_name(name: str, venue: str, venue_keys: Iterable[str] = ()) -> bool:
    """이름이 그 공연의 공연장(또는 마스터 목록 공연장) 이름이거나 그 앞부분인가 ('롤링' ⊂ '롤링홀')."""
    k, v = _squash(name), _squash(venue)
    return bool(k) and ((bool(v) and v.startswith(k)) or k in set(venue_keys))


def name_like(name: str, pair: bool = False) -> bool:
    core = PAREN.sub("", name or "").strip()
    if len(_squash(name)) < MIN_KEY_LEN or not _squash(core) or _squash(core).isdigit():
        return False
    words = core.split()
    limit = MAX_WORDS_PAIR if pair else (MAX_WORDS_HANGUL if HANGUL.search(core) else MAX_WORDS_LATIN)
    if len(words) > limit or core.endswith("의"):
        return False
    if TIME_WORD.match(words[0]) or (len(words) > 1 and len(set(words)) == 1):   # '19시 야민락'·'어슬렁 어슬렁' = 시리즈 이름
        return False
    generic = GENERIC_STRONG if pair else GENERIC_STRONG | GENERIC_SOFT
    for w in words:
        lw = NOT_WORD.sub("", w.lower())
        if lw in generic or re.sub(r"\d+", "", lw) in generic or any(p in w for p in GENERIC_PARTS):
            return False
        if not pair and VERBISH.search(w):
            return False
    return True


def _clean(part: str) -> str:
    part = SERIES_PREFIX.sub("", part.strip()).strip(" .:-")
    part = POSSESSIVE.sub("", WITH_PREFIX.sub("", ORDINAL_PREFIX.sub("", part)))
    part = SEASON_PREFIX.sub("", part)
    return ROLE_PREFIX.sub("", part).strip()


def _pair_names(seg: str) -> Optional[List[str]]:
    """구간 안 'A X B' → [A, B]. 일반 낱말이 섞인 짝(KOREA x JAPAN)·presents 는 None(구간 전체 버림)."""
    inner = re.search(r"\(([^()]*\s[xX×]\s[^()]*)\)", seg)
    text = inner.group(1) if inner else seg
    if not PAIR_SEP.search(text) or SKIP_SEGMENT.search(seg):
        return None if SKIP_SEGMENT.search(seg) else []
    parts = [_clean(TAIL.sub("", SERIES_PREFIX.sub("", p.strip()))) for p in PAIR_SEP.split(text)]
    if any(not name_like(p, pair=True) for p in parts if p):
        return None
    return [p for p in parts if p]


def _concert_names(seg: str) -> List[str]:
    m = CONCERT.match(_clean(seg) if not ROLE_PREFIX.match(seg) else seg)
    if not m:
        return []
    name = _clean(m.group("name"))
    owner = POSSESSIVE_SPLIT.split(name, maxsplit=1)
    if len(owner) == 2 and len(owner[0].strip()) >= 2:     # '윤희찬의 티키타카 콘서트' → 윤희찬
        name = owner[0].strip()
    parts = AMP_SEP.split(name) if AMP_SEP.search(name) else [name]
    return parts if all(name_like(p) for p in parts) else []


def _list_names(title: str) -> List[str]:
    if ":" not in title:
        return []
    tail = title.rsplit(":", 1)[1].strip()
    if "," not in tail:
        return []
    m = CONCERT.match(tail)
    if not m:
        return []
    parts = [_clean(p) for p in m.group("name").split(",")]
    return parts if all(name_like(p) for p in parts) else []


def title_team_names(title: str, venue: str = "", venue_keys: Iterable[str] = ()) -> List[Named]:
    """제목 → [(팀 이름, 근거)] (근거: title_pair · title_concert · title_list). 같은 이름은 한 번."""
    tags = {w for tag in REGION_WORDS.findall(title or "") for w in tag.split()}
    t = DATE_PAREN.sub(" ", REGION_TAG.sub(" ", title or "")).strip()
    keys: Set[str] = set(venue_keys)
    out: List[Named] = []
    seen: Set[str] = set()

    def add(name: str, basis: str) -> None:
        words = name.split()
        while len(words) > 1 and words[-1] in tags:      # '부활 장성 콘서트 [장성]' → 부활
            words.pop()
        name = " ".join(words)
        k = _squash(name)
        if k and k not in seen and not is_venue_name(name, venue, keys):
            seen.add(k)
            out.append((name, basis))

    for n in _list_names(t):
        add(n, "title_list")
    for seg in (s for s in SEGMENT_SEP.split(t) if s.strip()):
        pairs = _pair_names(seg)
        if pairs is None:
            continue
        if pairs:
            for n in pairs:
                add(n, "title_pair")
            continue
        for n in _concert_names(seg):
            add(n, "title_concert")
    return out

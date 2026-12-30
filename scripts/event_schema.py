"""공통 이벤트 형식 — 출처마다 수집기 하나, 결과는 같은 칸으로 (city-scrapers 방식, docs/events_schema.md).

    import event_schema as es
    m = es.VenueMatcher.load()              # data/raw/state/venue_xref.json (없으면 빈 표)
    m.match("언플러그드 라운지 (서울 …)")   # → ("카페 언플러그드 홍대점", True)

여기 있는 것
- FIELDS: 이벤트 한 줄 표(docs/data/events.parquet)의 칸 순서
- classify_kind / is_non_music: 공연·파티 나누기, 전시·워크숍 같은 음악 아닌 행사 거르기
- parse_price / norm_time: 본문의 가격·시간 정리
- VenueMatcher: 공연장 표기 → 우리 공연장 대표 이름(venue_xref 와 같은 규칙)
- make_event_id: 이벤트 번호
- write_raw_events / read_raw_events: 파티 수집기 원본 data/raw/raw_kr_event_<날짜>_<출처>.jsonl
  (CSV 가 아니라서 연구판 적재(load_pg)·형식 검사(validate_csv)에 섞이지 않는다)
"""
from __future__ import annotations

import glob
import hashlib
import json
import re
from pathlib import Path
from typing import Optional

import venue_xref as vx
from artist_xref import canonical_key

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
XREF_PATH = RAW_DIR / "state" / "venue_xref.json"
RAW_EVENT_GLOB = "raw_kr_event_*.jsonl"

FIELDS = ["event_id", "kind", "title", "date", "end_date", "start_time", "venue_key", "venue_name", "venue_known",
          "lineup", "ticket_url", "price", "sources", "source_urls", "first_seen", "updated", "merge_reasons"]
KIND_GIG, KIND_PARTY = "공연", "파티"

PARTY_WORDS = re.compile(
    r"파티|레이브|디제이|클럽\s*데이|댄스\s*플로어|"
    r"(?<![a-z])(?:dj|djs|party|parties|rave|b2b|club\s*night|techno|disco|footwork|dnb)(?![a-z])", re.I)
MUSIC_WORDS = re.compile(r"공연|라이브|콘서트|밴드|발매|쇼케이스|(?<![a-z])(?:live|gig|concert|band)(?![a-z])", re.I)
NON_MUSIC_WORDS = re.compile(
    r"전시|개인전|단체전|워크숍|만들기|클래스|마켓|상영|강연|북토크|토크\s*세션|세미나|요가|"
    r"(?<![a-z])(?:exhibition|workshop|market|screening|lecture)(?![a-z])", re.I)

WON = re.compile(r"₩\s*(\d{1,3}(?:,\d{3})+|\d+)|(\d{1,3}(?:,\d{3})+|\d{4,6})\s*원|(\d+(?:\.\d+)?)\s*만\s*원")
FREE = re.compile(r"무료|(?<![a-z])free(?![a-z])", re.I)
MAX_PRICES = 3
TIME = re.compile(r"^\s*(\d{1,2}):(\d{2})")


def classify_kind(title: str, text: str = "", default: str = KIND_GIG) -> str:
    """제목·본문에 파티 낱말(파티·DJ·레이브 …)이 있으면 '파티', 공연 낱말만 있으면 '공연', 둘 다 없으면 default."""
    blob = f"{title or ''}\n{text or ''}"
    if PARTY_WORDS.search(blob):
        return KIND_PARTY
    if MUSIC_WORDS.search(blob):
        return KIND_GIG
    return default


def is_non_music(title: str, text: str = "") -> bool:
    """전시·워크숍·마켓처럼 음악 행사가 아닌 것 (파티·공연 낱말이 같이 있으면 음악 행사로 본다)."""
    blob = f"{title or ''}\n{text or ''}"
    return bool(NON_MUSIC_WORDS.search(blob)) and not (PARTY_WORDS.search(blob) or MUSIC_WORDS.search(blob))


def parse_price(text: str) -> Optional[str]:
    """'39,000원 / 현장 55,000원' → '39,000원 / 55,000원', 금액이 없고 '무료'가 있으면 '무료', 없으면 None."""
    amounts: list = []
    for m in WON.finditer(text or ""):
        if m.group(3):
            won = int(round(float(m.group(3)) * 10000))
        else:
            won = int((m.group(1) or m.group(2)).replace(",", ""))
        label = f"{won:,}원"
        if won > 0 and label not in amounts:
            amounts.append(label)
    if amounts:
        return " / ".join(amounts[:MAX_PRICES])
    return "무료" if FREE.search(text or "") else None


def norm_time(value) -> Optional[str]:
    """'20:00:00'·'9:30'·'21:00-05:00' → 'HH:MM'. 시간이 아니면 None."""
    m = TIME.match(str(value or ""))
    if not m:
        return None
    hh, mm = int(m.group(1)), int(m.group(2))
    return f"{hh:02d}:{mm:02d}" if hh < 24 and mm < 60 else None


def team_key(name: str, index: Optional[dict]) -> str:
    """팀 이름 → 팀 대표 키 (artist_xref 연결표 규칙)."""
    return canonical_key(name, index)


AREA_PREFIX = re.compile(r"^(?:서울|부산|대구|대전|광주|인천|홍대|합정|신촌|이태원|해방촌|한남|망원|연남|상수|성수|문래|"
                         r"을지로|종로|강남|압구정|서교|연희|청주|전주|seoul|hongdae)\s+", re.I)
CITY_SUFFIX = re.compile(r"\s*[–—-]\s*(?:seoul|busan|서울|부산)\s*$", re.I)
TRAILING_CLUB = re.compile(r"(?:클럽|club)$")


def _read_json(path) -> Optional[dict]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


class VenueMatcher:
    """공연장 표기 → (대표 이름, 우리 표에 있나). venue_xref.json(표기 → 대표 이름)을 그대로 쓰고, 표에 없으면 차례로
    정규화 키(공백·기호·클럽/카페 접두·라이브홀 접미 무시) → 앞의 동네 이름·뒤의 '– SEOUL' 떼고 다시 →
    주소 키(도로명+건물번호, addresses = {표기: 주소}, 공연 원본 괄호 속 주소)로 찾는다."""

    def __init__(self, xref: dict, addresses: Optional[dict] = None, master: Optional[list] = None):
        self.exact = dict(xref)
        self.by_key: dict = {}
        for variant, rep in xref.items():
            self._add_key(rep, rep)
            self._add_key(variant, rep)
        self.by_addr: dict = {}
        for name, addr in (addresses or {}).items():
            k = vx.address_key(addr)
            rep = xref.get(name, name)
            if k and rep in set(xref.values()):
                self.by_addr.setdefault(k, rep)
        for v in master or []:
            self._add_master(v)

    def _add_key(self, name: str, rep: str) -> None:
        k = vx.venue_key(name)
        if k and not vx.is_generic(name):
            self.by_key.setdefault(k, rep)
            bare = TRAILING_CLUB.sub("", k)
            if len(bare) >= 2:
                self.by_key.setdefault(bare, rep)      # '인피니티클럽' ↔ '클럽 인피니티'

    def _add_master(self, venue: dict) -> None:
        """공연장 마스터(config/venues_kr.json) 한 곳: 대표 이름·별칭·주소. 우리 공연 데이터 대표 이름이 있으면 그 이름으로."""
        name = (venue.get("name") or "").strip()
        if not name:
            return
        names = [name] + [a.strip() for a in venue.get("aliases") or [] if a and a.strip()]
        rep = next((hit for hit in map(self._by_name, names) if hit), None) or name
        for n in names:
            self.exact.setdefault(n, rep)
            self._add_key(n, rep)
        k = vx.address_key(venue.get("address") or "")
        if k:
            self.by_addr.setdefault(k, rep)

    @classmethod
    def load(cls, path: Path = XREF_PATH, with_addresses: bool = True,
             master_path: Optional[Path] = vx.VENUES_KR_PATH) -> "VenueMatcher":
        data = _read_json(path)
        addresses = vx.collect_addresses(Path(path).parent.parent) if with_addresses else {}
        master = (_read_json(master_path) or {}).get("venues") if master_path else None
        return cls(data if isinstance(data, dict) else {}, addresses, master if isinstance(master, list) else None)

    def _by_name(self, name: str) -> Optional[str]:
        if name in self.exact:
            return self.exact[name]
        for cand in (name, CITY_SUFFIX.sub("", AREA_PREFIX.sub("", name)).strip()):
            k = vx.venue_key(cand)
            if k and not vx.is_generic(cand):
                hit = self.by_key.get(k) or self.by_key.get(TRAILING_CLUB.sub("", k))
                if hit:
                    return hit
        return None

    def match(self, text: str) -> tuple:
        name = vx.gig_detail(text or "")
        if not name:
            return "", False
        hit = self._by_name(name) or self.by_addr.get(vx.address_key(text or ""))
        return (hit, True) if hit else (name, False)


def make_event_id(date: str, venue_key: str, anchor: str) -> str:
    """'ev_' + (날짜|공연장|기준 출처 번호)의 해시 12자리. 합쳐지는 구성이 바뀌면(기준 출처가 바뀌면) 번호도 바뀔 수 있다."""
    return "ev_" + hashlib.sha1(f"{date}|{venue_key}|{anchor}".encode("utf-8")).hexdigest()[:12]


def write_raw_events(path: Path, rows: list) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def read_raw_events(raw_dir: Path = RAW_DIR) -> list:
    """data/raw/raw_kr_event_*.jsonl 전부 (깨진 줄은 건너뜀)."""
    rows: list = []
    for path in sorted(glob.glob(str(Path(raw_dir) / RAW_EVENT_GLOB))):
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    obj = json.loads(line)
                except ValueError:
                    continue
                if isinstance(obj, dict):
                    rows.append(obj)
    return rows

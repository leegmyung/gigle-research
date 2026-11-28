"""KOPIS(공연예술통합전산망) 대중음악 공연 수집기 → data/raw/raw_kr_gig_<날짜>_kopis.csv

    python3 scripts/collect_kopis.py               # 매일: 지난 7일 ~ 앞으로 60일
    python3 scripts/collect_kopis.py --backfill    # 처음 한 번: 최근 2년 되짚기 (오래 걸림, 끊겨도 이어서 받음)
    python3 scripts/collect_kopis.py --dry-run     # 파일은 안 쓰고 숫자만
    python3 scripts/collect_kopis.py --rebuild     # 이름 규칙을 바꾼 뒤: 인터넷 없이 상세 모음으로 원본을 다시 만듦

왜: 인디스트릿·인디고는 서울·홍대 위주라 지방 공연이 적다. KOPIS 는 예매처(인터파크·예스24 등)가 넘긴 공연이 전국에서
모이는 공공 전산망이라 지역 공연이 많이 잡힌다. 출처 표시 필요: kopis_api.ATTRIBUTION.

흐름: 공연목록(pblprfr, 장르 CCCD 대중음악, 지역 전체, 31일씩) → 공연상세(pblprfr/{ID}, 출연진 prfcast·공연장·시간)
     → 공연시설 상세(prfplc/{ID}, 객석 수 — '대형 공연장' 표시용) → 공연 원본 행.
받은 상세는 data/raw/state/kopis_performances.json 에 모아 두고 다시 받지 않는다(앞으로 열릴 공연만 7일마다 다시 받음).

출연진 → 팀 이름 (중요): KOPIS 출연진 칸은 팀 이름이 아니라 '멤버·세션 개인 이름'인 경우가 많다
(예: 신인류 단독 콘서트 → 출연진 '신온유, 문정환, 하형언'). 그대로 쓰면 개인 이름이 새 팀으로 들어가므로
  1) 출연진 이름 중 공연 제목에 낱말로 나오는 이름     → cast_in_title (예: '임정희 X 김보경 합동 콘서트')
  2) 출연진 이름 중 이미 아는 팀(팀 표·이름 연결표)  → cast_known — 출연진 3명 이하이거나 페스티벌일 때만
     (재즈·합창·문화재단 기획 공연은 개인 연주자 7명씩 나열되고, 흔한 사람 이름이 우연히 팀 키와 같음)
  3) 제목의 'X 단독 콘서트/공연/라이브'의 X           → title_solo
  4) 제목의 'A X B' 짝·'A 콘서트/쇼케이스/내한공연'·콜론 뒤 'A, B 합동 공연' → title_pair·title_concert·title_list
     (scripts/kopis_title_names.py, 정답지 tests/test_kopis_title_names.py — 공연장 이름·일반 낱말은 뺌)
만 행으로 쓴다. 나머지 이름은 상세 모음(state)에만 남긴다.
대형 기획(출연진 없음·트로트·팝페라·뮤지컬·투어·팬미팅·대형 공연장)은 상세 모음의 flags 에 표시만 하고 행은 그대로 쓴다 —
인디 여부는 기존 규칙(공연장 크기·후보 제외 규칙)에 맡긴다.

형식: scripts/csv_schema.py raw_kr_gig, source 'kopis'. 공연 1건 × 팀 1팀 = 1행, gig_date = 공연 시작일.
같은 (source, gig_url, artist_text) 는 한 번만 쓴다.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
import sys
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple

import kopis_api as ka
import kopis_title_names as ktn
import kopis_venue_link as kvl
import run_log
from csv_schema import TABLES
from normalize import artist_key

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
STATE_DIR = RAW_DIR / "state"
PERF_CACHE = STATE_DIR / "kopis_performances.json"
FAC_CACHE = STATE_DIR / "kopis_facilities.json"
TEAMS_CSV = ROOT / "docs" / "lab" / "data" / "teams.csv"
KST = timezone(timedelta(hours=9))
COLUMNS = [f.name for f in TABLES["raw_kr_gig"]["fields"]]
KEY = TABLES["raw_kr_gig"]["key"]
SOURCE = "kopis"           # csv_schema.GIG_SOURCES
FILE_TAG = "kopis"

DAILY_BACK_DAYS = 7
DAILY_AHEAD_DAYS = 60
BACKFILL_DAYS = 730        # 2년
REFRESH_DAYS = 7           # 앞으로 열릴 공연 상세를 다시 받는 간격
SAVE_EVERY = 200           # 상세 이만큼 받을 때마다 모음 저장 (끊겨도 이어서)
DEFAULT_MAX_DETAILS = 3000  # 한 번에 받을 상세 수 상한 (되짚기는 --max-details 로 늘림)
BIG_SEATS = 2000           # 이 이상 객석이면 '대형 공연장' 표시
SMALL_SEATS = 300          # 이 이하 객석이고 대형 표시가 없으면 gig_scale = small
BIG_FLAGS = frozenset({"대형 공연장", "투어·팬미팅", "트로트", "팝페라", "뮤지컬"})   # gig_scale = big
MIN_NAME_LEN = 2
KNOWN_CAST_MAX = 3         # 출연진이 이보다 많으면(재즈·합창·기획 공연의 개인 연주자 목록) 제목에 없는 이름은 페스티벌에서만 '아는 팀'으로 씀
FESTIVAL_TITLE = re.compile(r"페스티벌|페스타|festival|\bfest\b|뮤직\s*페어", re.I)

CAST_SEP = re.compile(r"[,，、\n]")
TAIL_OE = re.compile(r"\s*(?:외\s*(?:\d+\s*(?:명|팀|인)?|다수|여러\s*팀)?|등등?|및\s*기타)\s*$")
ROLE_PAREN = re.compile(r"\s*[\(（](?:보컬|기타|베이스|드럼|건반|키보드|피아노|게스트|객원|사회|MC|세션|"
                        r"vocal|guitar|bass|drums?|keys?|piano|guest)[^\)）]*[\)）]\s*$", re.I)
NOT_NAMES = {"미정", "추후공개", "추후 공개", "추후발표", "추후 발표", "-", "없음", "tba", "tbd"}
SEGMENT_SEP = re.compile(r"[,:|]")
SOLO = re.compile(r"^\s*[\[<〈《「『'\"‘“]*(?P<name>.+?)[\]>〉》」』'\"’”]*\s*(?:의\s*)?"
                  r"(?:(?:연말|송년|신년|새해|크리스마스|여름|겨울|봄|가을|앵콜|\d+\s*주년|첫\s*번째|첫|두\s*번째|"
                  r"(?:ep|정규|싱글)?\s*(?:앨범\s*)?발매\s*기념)\s*)*"
                  r"단독\s*(?:콘서트|공연|라이브|쇼케이스|LIVE|CONCERT)", re.I)   # '박소은 연말 단독 공연' → 박소은
GENERIC_SOLO = {"첫", "데뷔", "연말", "앵콜", "앙코르", "두번째", "정기", "기념"}
PARTICLE_AFTER = re.compile(r"^(?:의|와|과|랑|이랑|하고|\s|[xX×&,:!?.\-)\]>'\"’”]|$)")
TIME_HM = re.compile(r"\b([01]?\d|2[0-3]):([0-5]\d)\b")

FLAG_RULES: Tuple[Tuple[str, re.Pattern], ...] = (
    ("트로트", re.compile(r"트로트|트롯|현역가왕|가요무대", re.I)),
    ("팝페라", re.compile(r"팝페라|popera", re.I)),
    ("뮤지컬", re.compile(r"뮤지컬|musical", re.I)),
    ("투어·팬미팅", re.compile(r"\bTOUR\b|투어|팬\s*미팅|fan\s*-?\s*(?:meeting|con)|팬콘", re.I)),
)

Known = Callable[[str], bool]


# ---------- 출연진 → 이름 ----------

def _split_outside_parens(text: str) -> List[str]:
    parts, depth, cur = [], 0, ""
    for ch in text:
        if ch in "(（[":
            depth += 1
        elif ch in ")）]" and depth:
            depth -= 1
        if depth == 0 and CAST_SEP.match(ch):
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    return [*parts, cur]


def split_cast(text: str) -> List[str]:
    """'박현준, 신윤철, 장재원 등' → 3명 · '홍길동 외 3명' → ['홍길동'] · '홍길동(보컬)' → '홍길동'. 빈 칸·'미정' → []."""
    out = []
    for piece in _split_outside_parens(text or ""):
        name = " ".join(piece.split())
        name = TAIL_OE.sub("", name).strip() if name not in ("등",) else ""
        name = ROLE_PAREN.sub("", name).strip()
        if name and name.lower() not in NOT_NAMES:
            out.append(name)
    return out


def title_names(title: str) -> List[str]:
    """제목의 'X 단독 콘서트/공연/라이브' → [X]. '첫 단독 공연' 처럼 X 가 일반 낱말이면 뺀다."""
    out = []
    for seg in SEGMENT_SEP.split(title or ""):
        m = SOLO.match(seg)
        if not m:
            continue
        name = m.group("name").strip()
        if len(name) >= MIN_NAME_LEN and name.replace(" ", "") not in GENERIC_SOLO:
            out.append(name)
    return out


def in_title(name: str, title: str) -> bool:
    """이름이 제목에 '낱말로' 나오는가 ('이소' 는 '이소라의' 안에 있어도 아님). 영문은 대소문자 무시."""
    if len(name) < MIN_NAME_LEN:
        return False
    low_t, low_n = title.lower(), name.lower()
    start = low_t.find(low_n)
    while start >= 0:
        before = low_t[start - 1] if start else " "
        after = low_t[start + len(low_n):]
        if not before.isalnum() and PARTICLE_AFTER.match(after):
            return True
        start = low_t.find(low_n, start + 1)
    return False


def performers(d: Dict[str, str], known: Known) -> List[Tuple[str, str]]:
    """공연 상세 → [(팀 이름, 근거)] — 근거: cast_known · cast_in_title · title_solo (위 설명). 같은 팀은 한 번."""
    title = d.get("prfnm", "")
    out: List[Tuple[str, str]] = []
    seen = set()
    cast = split_cast(d.get("prfcast", ""))
    known_ok = len(cast) <= KNOWN_CAST_MAX or d.get("festival") == "Y" or bool(FESTIVAL_TITLE.search(title))
    for name in cast:
        basis = "cast_in_title" if in_title(name, title) else ("cast_known" if known_ok and known(name) else "")
        k = artist_key(name)
        if basis and k and k not in seen:
            seen.add(k)
            out.append((name, basis))
    extra = [(n, "title_solo") for n in title_names(title)]
    extra += ktn.title_team_names(title, venue_text(d.get("fcltynm", "")))
    for name, basis in extra:
        k = artist_key(name)
        if k and k not in seen:
            seen.add(k)
            out.append((name, basis))
    return out


def big_flags(d: Dict[str, str], seats: Optional[int]) -> List[str]:
    """대형 기획 표시 (행은 그대로 쓰고 상세 모음에만 남김)."""
    flags = [] if split_cast(d.get("prfcast", "")) else ["출연진 없음"]
    flags += [label for label, rx in FLAG_RULES if rx.search(d.get("prfnm", ""))]
    if seats and seats >= BIG_SEATS:
        flags.append("대형 공연장")
    if d.get("festival") == "Y":
        flags.append("페스티벌")
    return flags


# ---------- 행 ----------

def venue_text(fcltynm: str) -> str:
    """상세의 '시설 (공연장)' → 시설 이름 (맨 끝 괄호 묶음 하나만 뗌)."""
    t = " ".join((fcltynm or "").split())
    if not t.endswith(")"):
        return t
    depth = 0
    for i in range(len(t) - 1, -1, -1):
        depth += {")": 1, "(": -1}.get(t[i], 0)
        if depth == 0:
            head = t[:i].strip()
            return head or t
    return t


def _gig_time(dtguidance: str) -> str:
    times = {f"{int(h):02d}:{m}" for h, m in TIME_HM.findall(dtguidance or "")}
    return times.pop() if len(times) == 1 else ""


def gig_scale(flags: Sequence[str], seats: Optional[int]) -> str:
    """공연 규모 칸(csv_schema gig_scale): big = 대형 기획 표시, small = 객석 300 이하·대형 표시 없음, 그 밖 = 빈 값."""
    if set(flags) & BIG_FLAGS:
        return "big"
    return "small" if seats and seats <= SMALL_SEATS else ""


def rows_from_detail(d: Dict[str, str], names: Sequence[Tuple[str, str]], collected_at: str,
                     scale: str = "", venue: Optional[str] = None) -> List[Dict[str, str]]:
    rows = []
    for name, _basis in names:
        row = {c: "" for c in COLUMNS}
        row.update({"collected_at": collected_at, "source": SOURCE, "collector": "script", "source_id": d["mt20id"],
                    "gig_date": d.get("prfpdfrom", ""), "gig_time": _gig_time(d.get("dtguidance", "")),
                    "title": d.get("prfnm", ""), "venue_text": venue or venue_text(d.get("fcltynm", "")),
                    "artist_text": name, "gig_url": ka.performance_url(d["mt20id"]),
                    "lineup_size": str(len(names)), "gig_scale": scale})
        rows.append(row)
    return rows


def existing_keys(raw_dir: Path) -> set:
    keys = set()
    for path in sorted(raw_dir.glob(f"raw_kr_gig_*_{FILE_TAG}*.csv")):
        with open(path, encoding="utf-8", newline="") as fh:
            keys.update(tuple(r.get(c, "") for c in KEY) for r in csv.DictReader(fh))
    return keys


def only_new(rows: Iterable[Dict[str, str]], seen: set) -> List[Dict[str, str]]:
    out, local = [], set(seen)
    for r in rows:
        k = tuple(r[c] for c in KEY)
        if k not in local:
            local.add(k)
            out.append(r)
    return out


def write_csv(rows: Sequence[Dict[str, str]], out_dir: Path, day: str) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"raw_kr_gig_{day}_{FILE_TAG}.csv"
    if path.exists():  # 원본은 고치지 않는다
        path = out_dir / f"raw_kr_gig_{day}_{FILE_TAG}_{datetime.now(KST):%H%M%S}.csv"
    with open(path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    return path


# ---------- 기간·다시 받기 ----------

def daily_range(today: date) -> Tuple[date, date]:
    return today - timedelta(days=DAILY_BACK_DAYS), today + timedelta(days=DAILY_AHEAD_DAYS)


def backfill_range(today: date) -> Tuple[date, date]:
    return today - timedelta(days=BACKFILL_DAYS), today


def needs_detail(entry: Optional[dict], today: date) -> bool:
    if not entry or not entry.get("fetched"):
        return True
    if (entry.get("prfpdto") or "") < today.isoformat():
        return False
    return (today - date.fromisoformat(entry["fetched"][:10])).days >= REFRESH_DAYS


# ---------- 모음(state) ----------

def load_cache(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save_cache(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    tmp.replace(path)


# ---------- 받기 ----------

def list_window(client: ka.Client, a: date, b: date) -> List[Dict[str, str]]:
    items, page = [], 1
    while True:
        got = ka.parse_list(client.get("pblprfr", stdate=f"{a:%Y%m%d}", eddate=f"{b:%Y%m%d}", cpage=page,
                                       rows=ka.MAX_ROWS, shcate=ka.POP_MUSIC))
        items.extend(got)
        if len(got) < ka.MAX_ROWS:
            return items
        page += 1


def list_range(client: ka.Client, start: date, end: date, report: List[str], cache: dict,
               save: Callable[[dict], None]) -> Dict[str, Dict[str, str]]:
    """31일씩 공연목록을 받아 cache 에 합치고 기간마다 저장한다. 중간에 끊기면 거기까지 받은 것으로 계속한다."""
    items: Dict[str, Dict[str, str]] = {}
    for a, b in ka.windows(start, end):
        try:
            got = list_window(client, a, b)
        except ka.KopisError as e:
            report.append(f"  ⚠️ 공연목록 받기 멈춤 ({a}~{b}): {e} — 받은 기간까지로 계속")
            break
        for it in got:
            items[it["mt20id"]] = it
            cache[it["mt20id"]] = {**cache.get(it["mt20id"], {}), **it}
        save(cache)
    report.append(f"  공연목록 {start}~{end}: 대중음악 공연 {len(items)}건")
    return items


def fetch_details(client: ka.Client, ids: Sequence[str], cache: dict, items: Dict[str, dict], today: date,
                  max_details: int, report: List[str]) -> int:
    """상세를 받아 cache 에 넣는다. 오류가 나면 거기서 멈추고 받은 만큼 저장한다. 받은 수를 돌려준다."""
    todo = [i for i in ids if needs_detail(cache.get(i), today)][:max_details]
    done = 0
    try:
        for pid in todo:
            d = ka.parse_detail(client.get(f"pblprfr/{pid}"))
            if d:
                cache[pid] = {**items.get(pid, {}), **d, "fetched": today.isoformat()}
            done += 1
            if done % SAVE_EVERY == 0:
                save_cache(PERF_CACHE, cache)
    except ka.KopisError as e:
        report.append(f"  ⚠️ 상세 받기 멈춤 ({done}/{len(todo)}건 뒤): {e}")
    save_cache(PERF_CACHE, cache)
    left = sum(1 for i in ids if needs_detail(cache.get(i), today))
    report.append(f"  공연상세 {done}건 받음, 아직 못 받은 {left}건 (다음 실행에서 이어 받음)")
    return done


def fetch_facilities(client: ka.Client, ids: Iterable[str], fac: dict, report: List[str]) -> None:
    todo = sorted({i for i in ids if i and i not in fac})
    try:
        for fid in todo:
            f = ka.parse_facility(client.get(f"prfplc/{fid}"))
            fac[fid] = f or {"mt10id": fid}
    except ka.KopisError as e:
        report.append(f"  ⚠️ 공연시설 받기 멈춤: {e}")
    save_cache(FAC_CACHE, fac)
    report.append(f"  공연시설 상세 새로 {len(todo)}곳 (모두 {len(fac)}곳)")


def known_checker(teams_csv: Path = TEAMS_CSV) -> Known:
    """이미 아는 팀인가 — 팀 표(teams.csv)의 대표 키 + 이름 연결표(artist_xref)로 다른 표기도 대표 키로."""
    import artist_xref as ax
    index = ax.load_xref()
    try:
        with open(teams_csv, encoding="utf-8", newline="") as fh:
            keys = {r["team_key"] for r in csv.DictReader(fh)}
    except OSError:
        keys = set()
    return lambda name: ax.canonical_key(name, index) in keys


def venue_and_seats(d: Dict[str, str], fac: dict, names: Dict[str, str]) -> Tuple[str, Optional[int]]:
    """공연장 칸 이름과 객석: 우리 목록 짝(kopis_venue_link, 홀 ID → 시설 ID) → 없으면 [지역]을 앞으로 옮긴 KOPIS 이름.
    객석은 그 홀의 객석, 홀을 모르면 시설 전체 객석."""
    f = fac.get(d.get("mt10id", "")) or {}
    if not f.get("fcltynm"):
        return venue_text(d.get("fcltynm", "")), f.get("seatscale")
    s = kvl.site(f, kvl.split_hall(d.get("fcltynm", ""))[1])
    name = names.get(str(s["id"])) or names.get(str(f.get("mt10id", ""))) or str(s["name"])
    return name, s["seats"] or f.get("seatscale")


def build_rows(ids: Iterable[str], cache: dict, fac: dict, known: Known, collected_at: str,
               report: List[str], venue_names: Optional[Dict[str, str]] = None) -> List[Dict[str, str]]:
    rows: List[Dict[str, str]] = []
    basis, flags = Counter(), Counter()
    no_team = 0
    for pid in ids:
        d = cache.get(pid)
        if not d or not d.get("fetched"):
            continue
        venue, seats = venue_and_seats(d, fac, venue_names or {})
        names = performers(d, known)
        d["flags"] = big_flags(d, seats)
        d["performers"] = [list(p) for p in names]
        flags.update(d["flags"])
        basis.update(b for _, b in names)
        no_team += not names
        rows.extend(rows_from_detail(d, names, collected_at, gig_scale(d["flags"], seats), venue))
    report.append(f"  팀 이름 근거: {dict(basis)} · 팀을 못 찾은 공연 {no_team}건 · 표시: {dict(flags)}")
    return rows


def master_venue_names() -> Dict[str, str]:
    """config/venues_kr.json 의 kopis_ids → {KOPIS 시설·홀 ID: 공연장 이름} (kopis_venue_link --apply 가 채움)."""
    try:
        return kvl.venue_names(json.loads(kvl.CONFIG.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return {}


def rebuild_file(rows: Sequence[Dict[str, str]], raw_dir: Path, day: str) -> Path:
    """규칙을 바꾼 뒤 KOPIS 원본을 상세 모음에서 다시 만든다: 예전 kopis 파일은 data/raw/_replaced/ 로 옮기고 새 파일 하나를 쓴다."""
    old = sorted(raw_dir.glob(f"raw_kr_gig_*_{FILE_TAG}*.csv"))
    replaced = raw_dir / "_replaced"
    replaced.mkdir(parents=True, exist_ok=True)
    for path in old:
        shutil.move(str(path), str(replaced / path.name))
    return write_csv(rows, raw_dir, day)


def rebuild(now: datetime, report: List[str]) -> None:
    """인터넷 없이 상세 모음(state)만으로 행을 다시 만든다 (--rebuild)."""
    cache, fac = load_cache(PERF_CACHE), load_cache(FAC_CACHE)
    ids = sorted(i for i, d in cache.items() if d.get("fetched"))
    rows = build_rows(ids, cache, fac, known_checker(), now.isoformat(timespec="seconds"), report,
                      master_venue_names())
    save_cache(PERF_CACHE, cache)
    scale = Counter(r["gig_scale"] or "모름" for r in rows)
    report.append(f"  다시 만든 행 {len(rows)}개 (규모: {dict(scale)})")
    report.append(f"  → {rebuild_file(rows, RAW_DIR, now.date().isoformat()).relative_to(ROOT)} (예전 파일은 data/raw/_replaced/)")


def main(argv: Sequence[str]) -> int:
    ap = argparse.ArgumentParser(description="KOPIS 대중음악 공연 수집 (매일 지난 7일~앞으로 60일, --backfill 최근 2년)")
    ap.add_argument("--backfill", action="store_true", help="최근 2년 되짚기")
    ap.add_argument("--max-details", type=int, default=DEFAULT_MAX_DETAILS, help="한 번에 받을 공연상세 수 상한")
    ap.add_argument("--dry-run", action="store_true", help="CSV 를 쓰지 않음 (상세 모음은 저장)")
    ap.add_argument("--rebuild", action="store_true", help="인터넷 없이 상세 모음으로 KOPIS 원본을 다시 만듦 (규칙 바꾼 뒤)")
    args = ap.parse_args(argv)
    now = datetime.now(KST)
    today = now.date()
    if args.rebuild:
        report = ["KOPIS 원본 다시 만들기"]
        rebuild(now, report)
        print("\n".join(report))
        return 0
    report = [f"KOPIS 공연 수집 ({'최근 2년 되짚기' if args.backfill else '매일 갱신'})"]
    try:
        client = ka.Client(ka.load_key())
        start, end = backfill_range(today) if args.backfill else daily_range(today)
        cache = load_cache(PERF_CACHE)
        items = list_range(client, start, end, report, cache, lambda c: save_cache(PERF_CACHE, c))
        ids = sorted(items)
        fetch_details(client, ids, cache, items, today, args.max_details, report)
        fac = load_cache(FAC_CACHE)
        fetch_facilities(client, (cache[i].get("mt10id", "") for i in ids if cache[i].get("fetched")), fac, report)
    except ka.KopisError as e:
        report.append(f"  ❌ {e}")
        print("\n".join(report))
        return 1
    rows = build_rows(ids, cache, fac, known_checker(), now.isoformat(timespec="seconds"), report,
                      master_venue_names())
    save_cache(PERF_CACHE, cache)
    fresh = only_new(rows, existing_keys(RAW_DIR))
    report.append(f"  행 {len(rows)}개 중 새 행 {len(fresh)}개 · KOPIS 호출 {client.calls}번")
    if not args.dry_run and not any("⚠️" in line for line in report):
        run_log.record_run(SOURCE, "raw_kr_gig", len(fresh))   # 새 행 0개여도 '잘 돈 날' (data_checks 마지막 수집)
    if fresh and not args.dry_run:
        report.append(f"  → {write_csv(fresh, RAW_DIR, today.isoformat()).relative_to(ROOT)}")
    print("\n".join(report))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

"""KOPIS(공연예술통합전산망) Open API 호출·XML 읽기 — collect_kopis.py·kopis_venues.py 가 같이 쓴다.

출처 표시(이용 조건): "출처: (재)예술경영지원센터 공연예술통합전산망(www.kopis.or.kr)" — 앱 공연 화면 출처 줄에 표시.
인증키: 환경변수 또는 .env 의 KOPIS_API_KEY 로만 읽는다. 키 값은 화면·로그·오류 메시지에 절대 내보내지 않는다
(오류 글자는 redact() 로 지우고, 원래 예외는 붙이지 않는다 — 예외 안 주소에 키가 들어 있어서).
개발가이드(v5.0, 2026-04-23 배포) 기준: 공연목록 조회 기간 최대 31일, 한 쪽 최대 100건. 하루 호출 수는 숫자로 정해 두지
않고 '쿼리에 제한이 있을 수 있으며 초과하면 서비스가 중지' 라고만 적혀 있어, 호출 사이에 짧게 쉬고 오류가 나면 바로 멈춘다.
"""
from __future__ import annotations

import os
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from pathlib import Path
from typing import Callable, Dict, List, Mapping, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = ROOT / ".env"
KEY_NAME = "KOPIS_API_KEY"
BASE_URL = "http://www.kopis.or.kr/openApi/restful/"
USER_AGENT = "Mozilla/5.0 (compatible; crate-digger/0.1; +https://github.com/leegmyung/crate-digger)"  # 없으면 400
TIMEOUT_SEC = 30
PAUSE_SEC = 0.6           # 호출 사이 쉬는 시간 — 0.12초 간격은 15번쯤에서 방화벽이 막음, 0.6·1초 간격 60번씩은 통과 (2026-11-28 측정)
RETRIES = 2               # 네트워크 오류만 다시 시도 (API 오류 코드는 바로 멈춤)
BLOCK_WAIT_SEC = 60       # 방화벽 차단('Request Blocked')이면 이만큼 쉬고 다시
BLOCK_RETRIES = 5
MAX_WINDOW_DAYS = 31      # 공연목록 stdate~eddate 최대 기간
MAX_ROWS = 100            # 한 쪽 최대 건수
POP_MUSIC = "CCCD"        # 장르 코드: 대중음악
ATTRIBUTION = "출처: (재)예술경영지원센터 공연예술통합전산망(www.kopis.or.kr)"

LIST_FIELDS = ("mt20id", "prfnm", "prfpdfrom", "prfpdto", "fcltynm", "area", "genrenm", "openrun", "prfstate")
DETAIL_FIELDS = ("mt20id", "mt10id", "prfnm", "prfpdfrom", "prfpdto", "fcltynm", "prfcast", "prfcrew",
                 "prfruntime", "prfage", "entrpsnmP", "entrpsnmA", "entrpsnmH", "pcseguidance", "area",
                 "genrenm", "openrun", "festival", "visit", "prfstate", "dtguidance", "updatedate")
DATE_FIELDS = ("prfpdfrom", "prfpdto")

Opener = Callable[[str], bytes]


class KopisError(RuntimeError):
    """KOPIS 호출 실패 — 메시지에는 키가 없다."""


def load_key(environ: Optional[Mapping[str, str]] = None, env_path: Path = ENV_PATH) -> str:
    environ = os.environ if environ is None else environ
    value = (environ.get(KEY_NAME) or "").strip()
    if not value:
        try:
            lines = Path(env_path).read_text(encoding="utf-8").splitlines()
        except OSError:
            lines = []
        for line in lines:
            k, sep, v = line.strip().partition("=")
            if sep and k.strip() == KEY_NAME:
                value = v.strip().strip("'\"")
    if not value:
        raise KopisError(f"{KEY_NAME} 가 없습니다 — .env 에 {KEY_NAME}=… 한 줄을 넣어 주세요")
    return value


def redact(text: str, key: str) -> str:
    return text.replace(key, "***") if key else text


def _urllib_open(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=TIMEOUT_SEC) as res:
        return res.read()


def parse_xml(body: bytes) -> ET.Element:
    try:
        return ET.fromstring(body)
    except ET.ParseError as e:
        raise KopisError(f"XML 읽기 실패: {e}") from None


def _api_error(root: ET.Element) -> str:
    db = root.find("db")
    code = (db.findtext("returncode") or "").strip() if db is not None else ""
    if code and code != "00":
        return f"KOPIS 오류 코드 {code}: {(db.findtext('errmsg') or '').strip()}"
    return ""


def _is_block(e: urllib.error.HTTPError) -> bool:
    """KOPIS 앞단 방화벽이 너무 잦은 호출을 막을 때: HTTP 400 + 'Request Blocked' 페이지."""
    if e.code != 400:
        return False
    try:
        return b"Request Blocked" in (e.read() or b"")
    except (OSError, ValueError):
        return False


class Client:
    def __init__(self, key: str, opener: Opener = _urllib_open, pause_sec: float = PAUSE_SEC,
                 retries: int = RETRIES, sleep: Callable[[float], None] = time.sleep):
        self._key = key
        self._open = opener
        self._pause = pause_sec
        self._retries = retries
        self._sleep = sleep
        self.calls = 0
        self.blocks = 0

    def get(self, path: str, **params) -> ET.Element:
        query = urllib.parse.urlencode({"service": self._key, **params})
        url = f"{BASE_URL}{path}?{query}"
        body = self._fetch(url, path)
        root = parse_xml(body)
        problem = _api_error(root)
        if problem:
            raise KopisError(f"{path}: {problem}")
        return root

    def _fetch(self, url: str, path: str) -> bytes:
        last, attempt, blocked = "", 0, 0
        while attempt <= self._retries:
            if self._pause:
                self._sleep(self._pause * (1 + 4 * attempt))
            self.calls += 1
            try:
                return self._open(url)
            except urllib.error.HTTPError as e:
                if _is_block(e):
                    self.blocks += 1
                    blocked += 1
                    if blocked > BLOCK_RETRIES:
                        raise KopisError(f"{path}: KOPIS 방화벽 차단이 {BLOCK_RETRIES}번 계속됨 — 나중에 다시 실행") from None
                    self._sleep(BLOCK_WAIT_SEC)
                    continue
                last = f"HTTP {e.code}"
                if e.code < 500:
                    break
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                last = redact(f"{type(e).__name__}: {e}", self._key)
            attempt += 1
        raise KopisError(f"{path}: 읽기 실패 ({redact(last, self._key)})")


# ---------- XML → dict ----------

def _text(el: ET.Element, tag: str) -> str:
    return " ".join((el.findtext(tag) or "").split())


def _iso(d: str) -> str:
    return d.replace(".", "-") if d else ""


def _record(db: ET.Element, fields: Tuple[str, ...]) -> Dict[str, str]:
    rec = {f: _text(db, f) for f in fields}
    for f in DATE_FIELDS:
        if f in rec:
            rec[f] = _iso(rec[f])
    return rec


def parse_list(root: ET.Element) -> List[Dict[str, str]]:
    return [_record(db, LIST_FIELDS) for db in root.findall("db") if _text(db, "mt20id")]


def parse_detail(root: ET.Element) -> Optional[Dict[str, str]]:
    db = root.find("db")
    if db is None or not _text(db, "mt20id"):
        return None
    return _record(db, DETAIL_FIELDS)


def _int(text: str) -> Optional[int]:
    t = (text or "").replace(",", "").strip()
    return int(t) if t.isdigit() else None


def _float(text: str) -> Optional[float]:
    try:
        v = float((text or "").strip())
    except ValueError:
        return None
    return v or None


def parse_facility(root: ET.Element) -> Optional[dict]:
    db = root.find("db")
    if db is None or not _text(db, "mt10id"):
        return None
    halls = [{"name": _text(h, "prfplcnm"), "id": _text(h, "mt13id"), "seats": _int(h.findtext("seatscale") or "")}
             for h in db.findall("mt13s/mt13")]
    return {"mt10id": _text(db, "mt10id"), "fcltynm": _text(db, "fcltynm"), "fcltychartr": _text(db, "fcltychartr"),
            "seatscale": _int(db.findtext("seatscale") or ""), "mt13cnt": _int(db.findtext("mt13cnt") or ""),
            "adres": _text(db, "adres"), "la": _float(db.findtext("la") or ""), "lo": _float(db.findtext("lo") or ""),
            "relateurl": _text(db, "relateurl"), "halls": halls}


def parse_facility_list(root: ET.Element) -> List[Dict[str, str]]:
    return [{"mt10id": _text(db, "mt10id"), "fcltynm": _text(db, "fcltynm"), "sidonm": _text(db, "sidonm"),
             "gugunnm": _text(db, "gugunnm"), "mt13cnt": _text(db, "mt13cnt")}
            for db in root.findall("db") if _text(db, "mt10id")]


# ---------- 기간·주소 ----------

def windows(start: date, end: date, max_days: int = MAX_WINDOW_DAYS) -> List[Tuple[date, date]]:
    out, cur = [], start
    while cur <= end:
        stop = min(end, cur + timedelta(days=max_days - 1))
        out.append((cur, stop))
        cur = stop + timedelta(days=1)
    return out


def performance_url(mt20id: str) -> str:
    return f"https://kopis.or.kr/por/db/pblprfr/pblprfrView.do?menuId=MNU_00020&mt20Id={mt20id}"


def facility_url(mt10id: str) -> str:
    return f"https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id={mt10id}"

"""정답 공식 페이지 수집기 → data/raw/raw_outcome_<날짜>_pages.csv (한국힙합어워즈 신인 · 부산록페 본무대)

    .venv/bin/python scripts/collect_outcome_pages.py                 # 두 곳 (이미 넣은 행은 건너뜀)
    .venv/bin/python scripts/collect_outcome_pages.py --site khha     # 1~3월 (후보 1월·시상 2월)
    .venv/bin/python scripts/collect_outcome_pages.py --site burock   # 8~10월 (라인업 차수 발표)

- 왜: 정답은 대부분 수동인데(docs/outcome_calendar.md), 이 두 곳은 공식 페이지가 구조화돼 있어 발표 날 바로 받을 수 있다.
- 한국힙합어워즈 (khha_rookie): https://koreanhiphopawards.com/nominees.html · /winners.html (그해 것만 이 주소, 지난해는 /YYYY/).
  연도 = 페이지 제목 'KOREAN HIPHOP AWARDS YYYY'. 후보 = section#nom_title2 '올해의 신인 아티스트 후보'의 이름, 수상 = winners 의
  '올해의 신인 아티스트' 카드. robots.txt 에 막는 규칙 없음(안내 주석뿐, content-signal 지정 없음).
- 부산록페 (burock_main): https://busanrockfestival.com/LINEUP/ — 날짜 탭별 출연 팀 사진 설명(figcaption). robots 전부 허용.
  **히든스테이지 루키즈는 페이지로 가른다:** 같은 해 /ROOKIES/ 페이지(collect_selection.parse_busan)와 이미 받은 선정 원본
  (raw_kr_selection *burock_rookies*)의 같은 해 팀은 본무대가 아니라 신인 경연 출연이라 정답에서 뺀다(선정 신호로 이미 있음) →
  config/source_roles.json outcome_rules.excluded_rows 수동 목록이 더는 필요 없다(옛 해 행은 그대로 둠).
  해외 팀(config/foreign_teams.json, 또는 한글이 없고 우리 팀 표에 없는 이름)은 빼고 출력에 따로 보여 준다(사람이 확인).
- 발표일: 페이지에 날짜가 없어 '처음 본 날'(오늘)을 쓴다 — 발표 기간에 매일 돌리면 하루 안쪽으로 맞다.
- 등급·아이돌 제외는 적재 때 기존 규칙(source_roles.json outcomes·outcome_rules)이 그대로 적용된다.
"""
from __future__ import annotations

import argparse
import csv
import glob
import html
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable, List, Optional, Set, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from collect_year_end_rookies import drop_known, known_outcomes  # noqa: E402
from csv_schema import TABLES  # noqa: E402
from normalize import artist_key  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
LINEUPS = ROOT / "config" / "festival_lineups.json"
COLUMNS = [f.name for f in TABLES["raw_outcome"]["fields"]]
USER_AGENT = "gigle-research/0.1 (+https://github.com/leegmyung/gigle-research)"
KST = timezone(timedelta(hours=9))
KHHA_NOMINEES = "https://koreanhiphopawards.com/nominees.html"
KHHA_WINNERS = "https://koreanhiphopawards.com/winners.html"
BUROCK_LINEUP = "https://busanrockfestival.com/LINEUP/"
BUROCK_ROOKIES = "https://busanrockfestival.com/ROOKIES/"
DELAY_SEC = 1.0
TIMEOUT_SEC = 20

KHHA_YEAR = re.compile(r"KOREAN HIPHOP AWARDS\s*(\d{4})", re.I)
KHHA_ROOKIE_SECTION = re.compile(r'<section[^>]*id="nom_title2"[^>]*>(.*?)</section>', re.S)
H3 = re.compile(r"<h3[^>]*>(.*?)</h3>", re.S)
KHHA_WINNER = re.compile(r'class="category">\s*올해의 신인 아티스트\s*</h3>\s*<h2 class="winner-name">(.*?)</h2>', re.S)
CAPTION = re.compile(r'widget-image-caption wp-caption-text">(.*?)</figcaption>', re.S)
COPYRIGHT_YEAR = re.compile(r"(?:Copyright|ⓒ)\D{0,6}(\d{4})")
HANGUL = re.compile(r"[가-힣]")
TAG = re.compile(r"<[^>]+>")


def _clean(text: str) -> str:
    return unicodedata.normalize("NFC", re.sub(r"\s+", " ", html.unescape(TAG.sub(" ", text or ""))).strip())


def _row(program: str, source: str, year: str, result: str, name: str, url: str, day: str, collected_at: str, note: str) -> dict:
    return {"collected_at": collected_at, "source": source, "collector": "script", "program": program, "round": year,
            "announced_at": day, "result": result, "artist_text": name, "url": url, "note": note}


def _year(page: str, pattern: re.Pattern) -> str:
    m = pattern.search(page or "")
    return m.group(1) if m else ""


# ---------- 한국힙합어워즈 ----------

def parse_khha_nominees(page: str) -> Tuple[str, List[str]]:
    sec = KHHA_ROOKIE_SECTION.search(page or "")
    names = [_clean(n) for n in H3.findall(sec.group(1))] if sec else []
    return _year(page, KHHA_YEAR), [n for n in names if n]


def parse_khha_winner(page: str) -> Tuple[str, str]:
    m = KHHA_WINNER.search(page or "")
    return _year(page, KHHA_YEAR), (_clean(m.group(1)) if m else "")


def khha_rows(year: str, nominees: Iterable[str], winner: str, day: str, collected_at: str) -> List[dict]:
    note = f"한국힙합어워즈 {year} 올해의 신인 아티스트 — 공식 페이지, 발표일은 처음 본 날"
    rows = [_row("khha_rookie", "khha", year, "nominee", n, KHHA_NOMINEES, day, collected_at, note) for n in nominees]
    if winner:
        rows.append(_row("khha_rookie", "khha", year, "winner", winner, KHHA_WINNERS, day, collected_at, note))
    return rows


# ---------- 부산록페 ----------

def parse_burock_lineup(page: str) -> Tuple[str, List[str]]:
    names, seen = [], set()
    for c in CAPTION.findall(page or ""):
        n = _clean(c)
        k = artist_key(n)
        if n and k not in seen:
            seen.add(k)
            names.append(n)
    return _year(page, COPYRIGHT_YEAR), names


def split_burock(names: Iterable[str], rookie_keys: Set[str], korean_keys: Set[str], foreign_keys: Set[str]):
    """(본무대, 같은 해 루키즈=히든스테이지, 해외, 확인 필요). 국내 = 한글 이름 또는 국내로 확인된 키."""
    main, rookies, foreign, unsure = [], [], [], []
    for n in names:
        k = artist_key(n)
        if k in rookie_keys:
            rookies.append(n)
        elif k in foreign_keys and k not in korean_keys:
            foreign.append(n)
        elif k in korean_keys or HANGUL.search(n):
            main.append(n)
        else:
            unsure.append(n)
    return main, rookies, foreign, unsure


def lineup_flags(cfg: dict) -> Tuple[Set[str], Set[str]]:
    """config/festival_lineups.json 의 사람이 읽은 korean 표시 → (국내 키, 해외 키)."""
    kr, fr = set(), set()
    for fest in (cfg.get("festivals") or {}).values():
        for ed in (fest.get("editions") or {}).values():
            for a in ed.get("acts") or []:
                k = artist_key(_clean(a.get("name", "")))
                if k and a.get("korean") is True:
                    kr.add(k)
                elif k and a.get("korean") is False:
                    fr.add(k)
    return kr, fr - kr


def past_main_keys(raw_dir: Path = RAW) -> Set[str]:
    """지난해 사람이 넣은 부산록페 본무대 정답의 팀 키 (국내 팀으로 확인된 것)."""
    out = set()
    for p in glob.glob(str(raw_dir / "raw_outcome_*.csv")):
        with open(p, encoding="utf-8") as f:
            out |= {artist_key(_clean(r.get("artist_text", ""))) for r in csv.DictReader(f)
                    if r.get("program") == "burock_main" and r.get("source") == "manual"}
    return out


def burock_rows(year: str, names: Iterable[str], day: str, collected_at: str) -> List[dict]:
    note = f"부산국제록페스티벌 {year} 라인업(공식 LINEUP 페이지) — 같은 해 루키즈(히든스테이지)는 뺌, 발표일은 처음 본 날"
    return [_row("burock_main", "busanrock", year, "selected", n, BUROCK_LINEUP, day, collected_at, note) for n in names]


def rookie_keys_for(year: str, rookies_page: str, raw_dir: Path = RAW) -> Set[str]:
    import collect_selection as cs
    keys = {artist_key(_clean(r["artist_text"])) for r in cs.parse_busan(rookies_page, BUROCK_ROOKIES, "x") if r["round"] == year}
    for p in glob.glob(str(raw_dir / "raw_kr_selection_*.csv")):
        with open(p, encoding="utf-8") as f:
            keys |= {artist_key(_clean(r.get("artist_text", ""))) for r in csv.DictReader(f)
                     if r.get("program") == "burock_rookies" and str(r.get("round")) == year}
    return keys


# ---------- 받기 ----------

def http_get(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    time.sleep(DELAY_SEC)
    with urllib.request.urlopen(req, timeout=TIMEOUT_SEC) as res:
        return res.read().decode("utf-8", errors="replace")


def collect_khha(day: str, collected_at: str) -> Tuple[List[dict], str]:
    year, nominees = parse_khha_nominees(http_get(KHHA_NOMINEES))
    wyear, winner = parse_khha_winner(http_get(KHHA_WINNERS))
    if wyear != year:
        winner = ""          # 수상 페이지가 아직 지난해면 후보만
    return khha_rows(year, nominees, winner, day, collected_at), f"khha {year}: 후보 {len(nominees)} · 수상 {winner or '아직'}"


def collect_burock(day: str, collected_at: str) -> Tuple[List[dict], str]:
    import json
    import foreign_teams as ft
    year, names = parse_burock_lineup(http_get(BUROCK_LINEUP))
    rk = rookie_keys_for(year, http_get(BUROCK_ROOKIES))
    kr, fr = lineup_flags(json.loads(LINEUPS.read_text(encoding="utf-8")))
    main, rookies, foreign, unsure = split_burock(names, rk, kr | past_main_keys(), fr | set(ft.load_foreign()))
    msg = (f"burock {year}: 라인업 {len(names)} → 본무대 {len(main)} · 루키즈(히든스테이지, 뺌) {len(rookies)} · "
           f"해외(뺌) {len(foreign)} · 확인 필요(뺌 — 국내면 add_outcome.py 로 넣기) {len(unsure)}: {', '.join(unsure)}")
    return burock_rows(year, main, day, collected_at), msg


def write_csv(rows: List[dict], out_dir: Path, day: str) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"raw_outcome_{day}_pages.csv"
    if path.exists():   # 원본은 고치지 않는다
        path = out_dir / f"raw_outcome_{day}_pages_{datetime.now(KST):%H%M%S}.csv"
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    return path


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="정답 공식 페이지 (한국힙합어워즈·부산록페) → raw_outcome")
    ap.add_argument("--site", choices=("khha", "burock"), action="append")
    args = ap.parse_args(argv)
    now = datetime.now(KST).replace(microsecond=0)
    day = f"{now:%Y-%m-%d}"
    rows, report = [], []
    for site in args.site or ["khha", "burock"]:
        try:
            got, msg = (collect_khha if site == "khha" else collect_burock)(day, now.isoformat())
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
            report.append(f"⚠️ {site}: 실패 ({e})")
            continue
        rows.extend(got)
        report.append("  " + msg)
    fresh = drop_known(rows, known_outcomes())
    path = write_csv(fresh, RAW, day) if fresh else None
    print("\n".join(report + [f"✅ 새 정답 {len(fresh)}행 (이미 있는 {len(rows) - len(fresh)}행 뺌)" + (f" → {path}" if path else "")]))
    return 0


if __name__ == "__main__":
    sys.exit(main())

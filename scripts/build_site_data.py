"""data/raw/ 수집 파일 → 진행판 공개 데이터 docs/data/collect.json

    python3 scripts/build_site_data.py

공개 페이지에는 이름·제목·발매일·형태·소스·링크, 공연은 날짜·시간·공연장 이름·출연 팀·링크,
선정 명단은 프로그램·회차·단계·발표일·팀·링크, 갈래 겹침은 팀 이름·갈래만 내보낸다
(레이블·유통사·소개문·공연장 주소·인스타 계정 등 제외).
검사기를 통과하지 못한 파일은 '수집 현황'에 실패로만 표시하고 내용은 내보내지 않는다.
"""
import csv
import json
import statistics
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import run_log
import validate_csv
from normalize import artist_key
from venue_xref import gig_detail

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
OUT = ROOT / "docs" / "data" / "collect.json"
RECENT_LIMIT = 60
GIG_LIMIT = 300
SELECTION_LIMIT = 200
CROSS_LIMIT = 100
BRANCH = {"raw_kr_release": "발매", "raw_kr_gig": "공연", "raw_kr_selection": "선정·지원", "raw_press": "큐레이션"}
NAME_PRIORITY = ["선정·지원", "큐레이션", "발매", "공연"]   # 겹침 표에 보일 이름: 공식 명단 표기 우선
KST = timezone(timedelta(hours=9))
BASELINE_DAYS = 7                                          # 급감 비교 기준: 최근 7일 같은 수집기 하루치 중앙값
BACKFILL_TAGS = {"history", "backfill"}                    # 과거 기록을 한꺼번에 받은 파일 표시 (…_indistreet_history.csv)
SPIKE_FACTOR = 5                                           # 다른 날 중앙값의 이 배가 넘는 날 = 밀린 기간을 한꺼번에 받은 날 → 기준에서 뺌
# 새 글·새 행만 받는 수집기(이미 본 글·공연은 상태 파일로 건너뜀): 조용한 날엔 하루치가 확 줄어도 정상이라 급감 기준을 안 붙인다.
# 같은 기간을 매일 다시 읽는 수집기(indiego·indistreet 다가오는 공연)만 급감 비교. 새 수집기는 넣기 전까지 비교 대상(경고 쪽이 안전).
# 2026-12-01 확인: docs/collect_alert_2026-12-01.md (각 collect_*.py 설명·records/daily_run.log '새 행 n개')
NEW_ONLY_SOURCES = frozenset({
    "izm", "weiv", "visla", "rhythmer", "musicy", "overtone",        # collect_webzines.py (webzines_seen.json)
    "hiphople", "trackzero", "the", "instagram",                      # 힙합엘·트랙제로·웹진 인스타 (…_seen.json, insta_state.json)
    "kopis", "regional", "sangsangmadang", "festival",                # 공연: 새 행만 씀
    "poclanos", "muzeplatform", "bugs", "melon", "genie", "flo",      # 발매: 새 앨범만
})


def _file_meta(path):
    table = validate_csv.table_for(path)
    rest = path.stem[len(table) + 1:]                      # 2026-11-26_poclanos(_153000)
    day, _, source = rest.partition("_")
    return table, day, source.split("_")[0]


def _is_backfill(path):
    """파일 이름의 소스 뒤에 _history·_backfill 이 붙으면 평소 하루 수집이 아닌 과거 기록 일괄 수집."""
    table = validate_csv.table_for(path) or ""
    return bool(BACKFILL_TAGS & set(path.stem[len(table) + 1:].split("_")[2:]))


def _read(path):
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def _venue_name(venue_text):
    """'클럽 빵 (서울 마포구 …)' → '클럽 빵' (주소는 공개하지 않음).
    '라이브홀 (KT&G 상상마당 홍대)'처럼 괄호가 지점이면 'KT&G 상상마당 홍대 라이브홀' (venue_xref.gig_detail 과 같은 규칙)."""
    return gig_detail(venue_text or "")


def _add_gig_rows(gigs, rows):
    for r in rows:
        key = (r["source"], r["gig_url"])
        gig = gigs.setdefault(key, {
            "date": r["gig_date"], "time": r.get("gig_time", ""), "venue": _venue_name(r.get("venue_text")),
            "title": r.get("title", ""), "artists": [], "source": r["source"], "url": r["gig_url"],
        })
        if r["artist_text"] not in gig["artists"]:
            gig["artists"].append(r["artist_text"])


def _branch(table, row):
    """공연장·기획 계정의 인스타 라인업 글은 큐레이션이 아니라 공연 갈래로 센다 (이중 가점 방지)."""
    if table == "raw_press":
        if row.get("is_sponsored") == "1":
            return ""
        return "공연" if row.get("pick_label") == "venue_lineup" else "큐레이션"
    return BRANCH.get(table, "")


def _add_cross(cross, table, rows):
    for r in rows:
        branch, key = _branch(table, r), artist_key(r.get("artist_text", ""))
        if branch and key:
            cross.setdefault(key, {}).setdefault(branch, r["artist_text"].strip())


def _cross_summary(cross, limit):
    out = []
    for names in cross.values():
        if len(names) < 2:
            continue
        shown = next(names[b] for b in NAME_PRIORITY if b in names)
        out.append({"artist": shown, "branches": sorted(names)})
    out.sort(key=lambda x: (-len(x["branches"]), x["artist"]))
    return out[:limit]


def _without_spikes(values):
    """다른 날 중앙값의 SPIKE_FACTOR 배가 넘는 날(이름표 없는 백필·밀린 기간 몰아 받기)을 뺀다. 값이 하나면 그대로."""
    if len(values) < 2:
        return list(values)
    keep = [v for i, v in enumerate(values)
            if v <= SPIKE_FACTOR * statistics.median(values[:i] + values[i + 1:])]
    return keep or list(values)


def _baseline(history, day):
    """day 이전 BASELINE_DAYS 일 안의 평소 하루치 행 수 중앙값 (몰아 받은 날 빼고, 없으면 None)."""
    start = (datetime.fromisoformat(day) - timedelta(days=BASELINE_DAYS)).date().isoformat()
    window = _without_spikes([n for d, n in history if start <= d < day])
    return int(round(statistics.median(window))) if window else None


def _merge_runs(runs):
    """같은 날 다시 돌려 생긴 파일(…_201156.csv)은 (날짜, 표, 소스) 하나로 합친다.
    prev_rows(수집량 급감 감지 기준) = 최근 7일 같은 수집기 평소 하루치 중앙값.
    과거 기록 일괄 파일(_history·_backfill)과 수집기 첫 실행일(밀린 기간을 한꺼번에 받는 날)은 기준에서 뺀다.
    새 글만 받는 수집기(NEW_ONLY_SOURCES)는 줄어드는 게 정상이라 기준을 안 붙인다(None)."""
    merged, daily = {}, {}
    for r in runs:
        key = (r["date"], r["table"], r["source"])
        m = merged.setdefault(key, {k: v for k, v in r.items() if k != "backfill"} | {"rows": 0, "file_ok": True})
        m["rows"] += r["rows"]
        m["file_ok"] = m["file_ok"] and r["file_ok"]
        if r.get("ran"):                           # 수집기 성공 실행 기록(run_log, 새 줄 0개여도)
            m["ran"] = True
        if not r.get("backfill"):
            daily[key] = daily.get(key, 0) + r["rows"]
    history = {}                                 # (표, 소스) → [(날짜, 평소 하루치 행 수)]
    for key in sorted(merged):
        day, table, source = key
        first = (table, source) not in history
        past = history.setdefault((table, source), [])
        merged[key]["prev_rows"] = None if source in NEW_ONLY_SOURCES else _baseline(past, day)
        if key in daily and not first:
            past.append((day, daily[key]))
    return sorted(merged.values(), key=lambda x: (x["date"], x["source"]), reverse=True)


def build(raw_dir, recent_limit=RECENT_LIMIT, today=None, gig_limit=GIG_LIMIT, run_log_path=None):
    """today 를 주면 그날 이후 공연만 '다가오는 공연'에 넣는다. run_log_path 를 주면 수집기 성공 실행 기록(새 줄 0개 포함)도 넣는다."""
    runs, releases, gigs, selections, cross = [], {}, {}, {}, {}
    if run_log_path:
        runs.extend(run_log.load_runs(run_log_path))
    files = sorted(p for p in Path(raw_dir).glob("raw_*.csv") if validate_csv.table_for(p))
    for path in files:
        table, day, source = _file_meta(path)
        ok = not [i for i in validate_csv.validate_file(path) if i.level == "error"]
        rows = _read(path)
        runs.append({"date": day, "source": source, "table": table, "rows": len(rows), "file_ok": ok,
                     "backfill": _is_backfill(path)})
        if not ok:
            continue
        _add_cross(cross, table, rows)
        if table == "raw_kr_gig":
            _add_gig_rows(gigs, rows)
        elif table == "raw_kr_selection":
            for r in rows:
                selections[(r["program"], r["round"], r["stage"], r["artist_text"])] = {
                    "program": r["program"], "round": r["round"], "stage": r["stage"],
                    "announced_at": r["announced_at"], "artist": r["artist_text"], "url": r["url"]}
        elif table == "raw_kr_release":
            for r in rows:
                key = (r["source"], r["release_url"], r["artist_text"])
                releases[key] = {
                    "released_at": r["released_at"], "artist": r["artist_text"], "title": r["title"],
                    "type": r.get("release_type", ""), "source": r["source"], "url": r["release_url"],
                }
    recent = sorted(releases.values(), key=lambda x: x["released_at"], reverse=True)[:recent_limit]
    upcoming = sorted((g for g in gigs.values() if not today or g["date"] >= today),
                      key=lambda g: (g["date"], g["time"], g["venue"]))[:gig_limit]
    sel = sorted(selections.values(), key=lambda x: (x["round"], x["announced_at"]), reverse=True)[:SELECTION_LIMIT]
    return {"generated": datetime.now(KST).replace(microsecond=0).isoformat(), "runs": _merge_runs(runs),
            "recent_releases": recent, "upcoming_gigs": upcoming, "selections": sel,
            "cross_branch": _cross_summary(cross, CROSS_LIMIT)}


def main():
    data = build(RAW_DIR, today=f"{datetime.now(KST):%Y-%m-%d}", run_log_path=run_log.RUN_LOG)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    bad = [r for r in data["runs"] if not r["file_ok"]]
    print(f"✅ 수집 기록 {len(data['runs'])}개, 최근 발매 {len(data['recent_releases'])}건, "
          f"다가오는 공연 {len(data['upcoming_gigs'])}건, 선정 명단 {len(data['selections'])}건, "
          f"갈래 겹침 {len(data['cross_branch'])}팀 → {OUT.relative_to(ROOT)}"
          + (f" (검사 실패 파일 {len(bad)}개는 내용 제외)" if bad else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())

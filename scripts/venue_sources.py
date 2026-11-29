"""공연장별 공연 기록 출처 표 + 인스타 라인업 공지가 빠지는 경로 → docs/venue_sources_2026-11-29.md

사용자 피드백(2026-11-29) 'KOPIS에 너무 의존하지 마, 우리가 수집한 인스타에도 공연장 데이터 많잖아' 점검용.
- 출처 표: 공연장마다 공연 밤 수를 출처별로 (인디스트릿·인디고·인스타·KOPIS·지역·상상마당). 같은 날 여러 팀 = 1밤.
- 인스타 빠지는 경로: 글 단위로 ① 공연장 계정 + 마스터 연결됨 ② 공연장 계정인데 마스터에 연결 없음
  ③ 기획·행사·레이블 글에 공연장 계정 태그 있음 ④ 공연장 모름, 그리고 본문에서 공연 날짜를 읽은 글 수,
  인스타에만 나오는 팀 줄(팀 이름 연결 실패 의심).
- 인스타 계정이 있는 공연장인데 공연 0건인 곳, 공연장 계정인데 마스터에 없는 계정(공연장 아님 의심 따로).

입력(읽기만): docs/lab/data/signals.csv·venue_profiles.json, config/venues_kr.json·insta_accounts.json,
data/raw/raw_press_*instagram*.csv(없으면 그 절은 빈칸). 공개 숫자·공연장 이름·공개 계정 이름만 씀.

실행: python3 scripts/venue_sources.py [--out 경로]
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, Iterable, List, Sequence

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "docs" / "lab" / "data"
RAW = ROOT / "data" / "raw"
OUT = ROOT / "docs" / "venue_sources_2026-11-29.md"
SOURCES = ("indistreet", "indiego", "instagram", "kopis", "regional", "sangsangmadang")
LABELS = {"indistreet": "인디스트릿", "indiego": "인디고", "instagram": "인스타", "kopis": "KOPIS",
          "regional": "지역", "sangsangmadang": "상상마당"}
SKIP = {"", "공연장 미정", "-"}
TOP_N = 40
NOT_VENUE_WORDS = re.compile(r"record|레코드|레코즈|festival|페스티벌|페스타|festa|fest\b|music group|entertainment|"
                             r"agency|에이전시|뮤직위크|music week|협동조합|sound\b|싸운드|dj\b|디제이|매거진|label", re.I)


def _handle(h: str) -> str:
    return (h or "").strip().lstrip("@").rstrip(".").lower()


def _gigs(rows: Iterable[dict]) -> List[dict]:
    return [r for r in rows if r.get("branch") == "공연" and r.get("role") != "excluded"]


def source_table(rows: Iterable[dict]) -> Dict[str, Dict[str, int]]:
    """{공연장: {출처: 공연 밤 수}} — '@계정'(어느 공연장인지 모름)·빈칸은 뺀다."""
    nights = defaultdict(set)
    for r in _gigs(rows):
        v = (r.get("venue") or "").strip()
        if v in SKIP or v.startswith("@"):
            continue
        nights[(v, r["source"])].add(r["signal_date"][:10])
    out: Dict[str, Dict[str, int]] = defaultdict(dict)
    for (v, s), days in nights.items():
        out[v][s] = len(days)
    return dict(out)


def unresolved_counts(rows: Iterable[dict]) -> Dict[str, int]:
    """공연장 칸이 '@계정'으로 남은 공연 줄 수 (출처별)."""
    return dict(Counter(r["source"] for r in _gigs(rows) if (r.get("venue") or "").startswith("@")))


def source_mix(table: Dict[str, Dict[str, int]]) -> dict:
    by_source = Counter(s for srcs in table.values() for s in srcs)
    return {"venues": len(table), "by_source": dict(by_source),
            "only_kopis": sum(1 for s in table.values() if set(s) == {"kopis"}),
            "with_instagram": sum(1 for s in table.values() if "instagram" in s),
            "only_instagram": sum(1 for s in table.values() if set(s) == {"instagram"})}


def insta_loss(raw_rows: Iterable[dict], master_handles: frozenset, roles: Dict[str, str]) -> dict:
    """라인업 공지 글 단위 빠지는 경로."""
    posts: Dict[str, dict] = {}
    for r in raw_rows:
        if r.get("pick_label") == "venue_lineup":
            posts.setdefault(r.get("url", ""), r)
    c: Counter = Counter(posts=len(posts))
    for r in posts.values():
        own = _handle(r.get("outlet", ""))
        if own in master_handles:
            c["venue_linked"] += 1
        elif roles.get(own) == "venue_showcase":
            c["venue_account_unlinked"] += 1
        elif r.get("venue_text"):
            c["other_with_venue_tag"] += 1
        else:
            c["other_no_venue"] += 1
        c["with_event_date"] += bool(r.get("event_date"))
    return dict(c)


def insta_only_teams(rows: Sequence[dict]) -> dict:
    """인스타 공연 줄 중 그 팀이 인스타에서만 보이는 줄 (팀 이름이 다른 출처와 이어지지 않음 = 연결 실패 의심)."""
    srcs = defaultdict(set)
    for r in rows:
        srcs[r["team_key"]].add(r["source"])
    ig = [r for r in _gigs(rows) if r["source"] == "instagram"]
    only = [r for r in ig if srcs[r["team_key"]] == {"instagram"}]
    return {"rows": len(ig), "only_insta_rows": len(only), "only_insta_teams": len({r["team_key"] for r in only})}


def _zero_reason(h: str, last_checked: Dict[str, str], unparsed: Dict[str, int]) -> str:
    if unparsed.get(h):
        return f"글에 팀 태그 없음 {unparsed[h]}개"
    return "봤지만 읽은 글 없음" if last_checked.get(h) else "아직 한 번도 안 봄"


def zero_gig_venues(master: Sequence[dict], profiles: Dict[str, dict], collected: Iterable[str],
                    last_checked: Dict[str, str] | None = None, unparsed: Dict[str, int] | None = None) -> List[dict]:
    """인스타 계정이 있는데 공연 0건(프로필에 없거나 nights 0)인 공연장. collected = 수집 목록에 든 계정인지,
    reason = 왜 0건인지(아직 안 봄 / 봤지만 읽은 글 없음 / 글에 팀 태그 없음 → 검수 대기)."""
    got = {_handle(h) for h in collected}
    last_checked = {_handle(k): v for k, v in (last_checked or {}).items()}
    unparsed = {_handle(k): v for k, v in (unparsed or {}).items()}
    out = []
    for v in master:
        h = _handle(str(v.get("instagram") or ""))
        if not h:
            continue
        p = profiles.get(v.get("our_venue") or v["name"]) or profiles.get(v["name"]) or {}
        if int(p.get("nights") or 0) == 0:
            out.append({"name": v["name"], "instagram": h, "city": v.get("city", ""), "collected": h in got,
                        "reason": _zero_reason(h, last_checked, unparsed) if h in got else "수집 목록에 없음"})
    return sorted(out, key=lambda r: (r["collected"], r["city"], r["name"]))


def expected_after(raw_rows: Iterable[dict], handle_to_venue: Dict[str, str], data_end: str) -> dict:
    """적재 뒤 예상: 라인업 공지 줄이 이어질 공연장 수·공연장이 정해진 줄·다가오는 공연(기준일 뒤 공연 날짜) 줄."""
    venues, upcoming_venues = set(), set()
    rows_with_venue = upcoming = 0
    for r in raw_rows:
        if r.get("pick_label") != "venue_lineup":
            continue
        v = handle_to_venue.get(_handle(r.get("venue_text") or r.get("outlet", "")))
        if not v:
            continue
        venues.add(v)
        rows_with_venue += 1
        if (r.get("event_date") or "") > data_end:
            upcoming += 1
            upcoming_venues.add(v)
    return {"venues": len(venues), "rows_with_venue": rows_with_venue, "upcoming_rows": upcoming,
            "upcoming_venues": len(upcoming_venues)}


def unlinked_venue_accounts(accounts: Sequence[dict], master_handles: frozenset) -> dict:
    """공연장 계정(venue_showcase)인데 마스터에 연결이 없는 계정 → 공연장일 수도 / 공연장 아님 의심(이름 단서)."""
    maybe, nope = [], []
    for a in accounts:
        if a.get("role") != "venue_showcase" or _handle(a.get("handle", "")) in master_handles:
            continue
        (nope if NOT_VENUE_WORDS.search(a.get("name") or "") else maybe).append(a)
    return {"maybe_venue": maybe, "not_venue": nope}


def _cell(n: int) -> str:
    return str(n) if n else "·"


def render(d: dict) -> str:
    mix, loss, team = d["mix"], d["loss"], d["team"]
    posts = loss.get("posts", 0) or 1
    pct = lambda n: f"{n / posts:.0%}"   # noqa: E731
    L = [f"# 공연장별 공연 기록 출처 · 인스타 공지 점검 ({d['as_of']})", "",
         "사용자 피드백 'KOPIS에 너무 의존하지 마, 인스타 공연장 데이터도 충분히 활용' 점검. "
         "만든 스크립트: `scripts/venue_sources.py` (숫자는 랩 데이터 기준 — 전체 적재 전이면 아래 '고친 것'은 아직 안 반영).", "",
         "## 1. 출처 표", "",
         f"- 공연 기록이 있는 공연장 {mix['venues']}곳. 출처별 공연장 수: "
         + " · ".join(f"{LABELS.get(s, s)} {mix['by_source'].get(s, 0)}" for s in SOURCES),
         f"- KOPIS 에만 기록이 있는 공연장 {mix['only_kopis']}곳 · 인스타 기록이 있는 공연장 {mix['with_instagram']}곳"
         f"(인스타에만 {mix['only_instagram']}곳)",
         f"- 공연장 칸이 '@계정'으로 남아 어느 공연장인지 모르는 공연 줄: "
         + (" · ".join(f"{LABELS.get(s, s)} {n}" for s, n in sorted(d["unresolved"].items())) or "없음"), "",
         f"공연 밤이 많은 {len(d['top'])}곳 (같은 날 여러 팀 = 1밤):", "",
         "| 공연장 | " + " | ".join(LABELS[s] for s in SOURCES) + " |",
         "|---|" + "---:|" * len(SOURCES)]
    for name, srcs in d["top"]:
        L.append(f"| {name} | " + " | ".join(_cell(srcs.get(s, 0)) for s in SOURCES) + " |")
    L += ["", "## 2. 인스타 라인업 공지가 빠지는 경로", "",
          f"라인업 공지 글 {loss.get('posts', 0)}개 (원본 data/raw, 글 1개에 팀 여러 줄):", "",
          "| 경로 | 글 | 비율 | 결과 |", "|---|---:|---:|---|",
          f"| 공연장 계정 + 마스터 연결됨 | {loss.get('venue_linked', 0)} | {pct(loss.get('venue_linked', 0))} | 공연장 프로필·도시 숫자에 들어감 |",
          f"| 공연장 계정인데 마스터 연결 없음 | {loss.get('venue_account_unlinked', 0)} | {pct(loss.get('venue_account_unlinked', 0))} | '@계정'으로 남음 (계정↔공연장 연결 없음) |",
          f"| 기획·행사·레이블 글 + 공연장 계정 태그 | {loss.get('other_with_venue_tag', 0)} | {pct(loss.get('other_with_venue_tag', 0))} | 이번에 고침 — 태그된 공연장으로 |",
          f"| 기획·행사·레이블 글, 공연장 모름 | {loss.get('other_no_venue', 0)} | {pct(loss.get('other_no_venue', 0))} | 공연장 칸 '@기획사' — 공연장 계산에서 빠짐 |",
          "", f"- 본문에서 공연 날짜를 읽은 글: {loss.get('with_event_date', 0)} ({pct(loss.get('with_event_date', 0))}) — "
          "나머지는 '글 올린 날'이 공연 날짜(예전엔 전부 이랬음 → 다가오는 공연 0건). 옛 원본은 본문 앞 80자만 남아 이 정도이고, "
          "새로 모으는 글은 본문 전체에서 읽는다.",
          f"- 팀 이름 연결: 인스타 공연 줄 {team['rows']}개 중 {team['only_insta_rows']}개"
          f"({team['only_insta_rows'] / max(team['rows'], 1):.0%}, {team['only_insta_teams']}팀)가 인스타에서만 보이는 팀 "
          "— 대부분 인스타 계정 이름(@)만 있고 다른 출처의 팀 이름과 안 이어진 것 (연결 실패 의심).", ""]
    bf = d.get("backfill") or {}
    if bf:
        L += ["### 고친 것 (2026-11-29)", "",
              f"- `scripts/insta_lineup.py`: 본문에서 공연 날짜(event_date)·태그된 공연장 계정(venue_text)을 읽어 원본에 새 칸으로 "
              f"남김. 옛 원본 {bf.get('files', 0)}개 파일 다시 씀: 라인업 줄 {bf.get('lineup_rows', 0)} 중 날짜 {bf.get('event_date', 0)} · "
              f"공연장 {bf.get('venue_text', 0)} 채움, 공연장 계정을 팀으로 잘못 센 줄 {bf.get('dropped_venue_tags', 0)}개 뺌.",
              "- `core.v_signal_base`: 라인업 공지는 coalesce(event_date, 글 올린 날)·coalesce(venue_text, 올린 계정).",
              "- 마스터 instagram 칸 8곳 연결(블루아워 재즈클럽·EBS 스페이스 공감·천년동안도·올댓재즈·심심·Organ Bar·"
              "마포 뮤지스탕스·뮤지트), Club FF 두 번째 계정 @clubff_hongdae 묶기.", ""]
    ex = d.get("expected") or {}
    if ex:
        L += [f"적재 뒤 예상(원본 기준 계산): 인스타 라인업 줄이 이어지는 공연장 {ex['venues']}곳 "
              f"(지금 랩 데이터 {mix['with_instagram']}곳) · 공연장이 정해진 줄 {ex['rows_with_venue']} · "
              f"다가오는 공연 줄 {ex['upcoming_rows']} ({ex['upcoming_venues']}곳, 지금 0).", ""]
    L += ["## 3. 인스타 계정이 있는데 공연 0건인 공연장", "",
          f"{len(d['zero'])}곳. '수집 중' = 인스타 계정 목록(config/insta_accounts.json)에 들어 있어 매일 보는 계정.", "",
          "| 공연장 | 도시 | 계정 | 수집 중 | 0건인 까닭 |", "|---|---|---|---|---|"]
    L += [f"| {r['name']} | {r['city']} | @{r['instagram']} | {'예' if r['collected'] else '아니오'} | {r.get('reason', '')} |"
          for r in d["zero"]]
    why = Counter(re.sub(r"\s*\d+개$", "", r.get("reason", "")) for r in d["zero"])
    L += ["", "까닭별: " + " · ".join(f"{k} {n}곳" for k, n in why.most_common())]
    un = d["unlinked"]
    L += ["", "## 4. 공연장 계정(venue_showcase)인데 마스터에 없는 계정", "",
          f"- 공연장일 수도 {len(un['maybe_venue'])}개 — 마스터에 새로 넣거나(주소·좌표 필요) 역할을 기획·레이블로 고칠 후보:",
          "  " + ", ".join(f"@{a['handle']}({a.get('name', '')[:20]})" for a in un["maybe_venue"]),
          f"- 공연장 아님 의심 {len(un['not_venue'])}개 (이름에 레코드·페스티벌·에이전시 등) — 역할을 기획·레이블·행사로 바꾸면 "
          "글이 '공연장 모름'으로 바로 분류된다:",
          "  " + ", ".join(f"@{a['handle']}" for a in un["not_venue"]), ""]
    return "\n".join(L) + "\n"


def _load(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _read_csv(path: Path) -> List[dict]:
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def build(data_dir: Path = DATA, raw_dir: Path = RAW, backfill: dict | None = None) -> dict:
    rows = _read_csv(data_dir / "signals.csv")
    master = json.loads((ROOT / "config" / "venues_kr.json").read_text(encoding="utf-8"))["venues"]
    accounts = json.loads((ROOT / "config" / "insta_accounts.json").read_text(encoding="utf-8"))["accounts"]
    profiles = json.loads((data_dir / "venue_profiles.json").read_text(encoding="utf-8")).get("venues", {})
    master_handles = frozenset(_handle(str(v.get("instagram") or "")) for v in master if v.get("instagram"))
    raw_rows = [r for p in sorted(glob.glob(str(raw_dir / "raw_press_*instagram*.csv"))) for r in _read_csv(Path(p))]
    table = source_table(rows)
    top = sorted(table.items(), key=lambda kv: -sum(kv[1].values()))[:TOP_N]
    meta = json.loads((data_dir / "meta.json").read_text(encoding="utf-8")) if (data_dir / "meta.json").exists() else {}
    state = _load(raw_dir / "state" / "insta_state.json", {})
    unparsed: Counter = Counter()
    for p in glob.glob(str(raw_dir / "review" / "insta_unparsed_*.json")):
        unparsed.update(_handle(x.get("account", "")) for x in _load(Path(p), []))
    handle_to_venue = {_handle(str(v["instagram"])): v.get("our_venue") or v["name"] for v in master if v.get("instagram")}
    for a in _load(ROOT / "config" / "venue_aliases.json", {}).get("aliases", []):
        handle_to_venue.update({_handle(x): a["venue"] for x in a.get("variants", []) if x.startswith("@")})
    data_end = meta.get("data_end", "")
    return {"as_of": data_end, "mix": source_mix(table), "top": top, "unresolved": unresolved_counts(rows),
            "expected": expected_after(raw_rows, handle_to_venue, data_end),
            "loss": insta_loss(raw_rows, master_handles, {_handle(a["handle"]): a.get("role", "") for a in accounts}),
            "team": insta_only_teams(rows),
            "zero": zero_gig_venues(master, profiles, (a["handle"] for a in accounts), state.get("last_checked", {}), unparsed),
            "unlinked": unlinked_venue_accounts(accounts, master_handles), "backfill": backfill or {}}


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--backfill-json", default="", help="insta_lineup --backfill 결과 숫자(JSON 글자)")
    args = ap.parse_args(argv)
    d = build(backfill=json.loads(args.backfill_json) if args.backfill_json else None)
    args.out.write_text(render(d), encoding="utf-8")
    print(f"{args.out.name}: 공연장 {d['mix']['venues']} · 인스타 글 {d['loss'].get('posts', 0)} · 공연 0건 {len(d['zero'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

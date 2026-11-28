"""벅스에서 팀을 이름으로 찾아 장르·데뷔 받기 — 벅스 발매 기록에 없는 팀까지 (2026-11-29).

    .venv/bin/python scripts/collect_bugs_artists.py             # 상위 300 + 정답 팀 중 장르 미확인 또는 첫 발매 빈 팀
    .venv/bin/python scripts/collect_bugs_artists.py --max 50    # 이번에 찾을 팀 수 상한
    .venv/bin/python scripts/collect_bugs_artists.py --rows-only # 다시 읽지 않고 상태 파일로 원본 줄만 다시 만들기

왜: scripts/collect_bugs_genre.py 는 우리가 이미 아는 벅스 앨범만 읽는다. 남은 팀 대부분은 벅스 발매 기록 자체가 없어서
    벅스 아티스트 검색으로 찾아야 한다. 아티스트 화면에는 유형·데뷔 연도·국적·장르가, 앨범 목록에는 발매일이 있다.
어떻게: 팀 이름으로 검색 → **이름이 정확히 같은 결과가 하나뿐일 때만** 채택(우리가 아는 다른 표기 포함, 비슷한 이름·여럿이면 버림)
        → 아티스트 화면(table.info) + 발매 앨범 목록(가장 이른 발매일). 벅스 링크를 이미 아는 팀은 검색 없이 바로.
        벅스는 robots.txt 가 일반 수집을 막아 aside 브라우저로 읽는다(일부러 쉬지 않고 화면이 뜰 때까지만 기다림).
틀린 값보다 빈칸: 벅스 데뷔 연도가 우리 첫 포착보다 10년 넘게 이르면 동명 다른 팀으로 보고(suspect) 값을 쓰지 않는다.
결과:
  data/raw/raw_artist_profile_<날짜>_bugs.csv — 장르·유형·국적만 채운 프로필 줄. 데뷔·첫 발매·앨범 수 칸은 **일부러 비운다**
      (그 칸은 신인 판정에 바로 들어가서 — 벅스 데뷔는 힌트로만 쓴다는 2026-11-29 결정). 이름은 우리 표기 그대로 적어 새 별칭을 만들지 않는다.
  data/raw/state/bugs_artists.json — 팀 키 → {checked, match(linked·search·ambiguous·none·suspect), artist_id, name, type,
      debut, nationality, genre, first_album, albums}. scripts/debut_hints.py 가 debut·first_album 을 데뷔 힌트(press)로 읽는다.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import collect_platforms as cp  # noqa: E402
import quality_tags as qt  # noqa: E402
from csv_schema import TABLES  # noqa: E402

STATE_FILE = qt.STATE / "bugs_artists.json"
COLUMNS = [f.name for f in TABLES["raw_artist_profile"]["fields"]]
ARTIST_URL = "https://music.bugs.co.kr/artist/{}"
ARTIST_ID = re.compile(r"/artist/(\d+)")
ALBUM_DATE = re.compile(r"\b((?:19|20)\d{2})\.(\d{2})\.(\d{2})\b")
CONFIRMED = {"profile", "press"}
SUSPECT_YEARS = 10            # 벅스 데뷔가 우리 첫 포착보다 이만큼 넘게 이르면 동명 의심
BATCH = 10                    # aside 호출 1번에 처리할 팀 수 (너무 길면 연결이 끊긴다)
WAIT_MS = 250                 # 화면이 떴는지 다시 보는 간격
WAIT_TRIES = 24               # 최대 6초
MAX_TEAMS = 600
USEFUL = ("linked", "search")


# ---------- 순수 함수 (tests/test_collect_bugs_artists.py) ----------
def name_variants(name: str) -> List[str]:
    """'언더독(Underdog)' → ['언더독(Underdog)', '언더독', 'Underdog'] — 괄호 병기를 나눠 본다."""
    n = (name or "").strip()
    m = re.fullmatch(r"(.+?)\s*\(([^()]+)\)\s*", n)
    out = [n] + ([m.group(1).strip(), m.group(2).strip()] if m else [])
    return [x for i, x in enumerate(out) if x and x not in out[:i]]


def parse_search_item(item: Mapping) -> Optional[dict]:
    """검색 결과 한 줄(글자: '<이름> 아티스트 좋아 <유형> <장르, 장르> 기타 기능') → {artist_id, name, type, genre}."""
    m = ARTIST_ID.search(str(item.get("href") or ""))
    text = " ".join(str(item.get("text") or "").split())
    if not m or " 아티스트 좋아" not in text:
        return None
    name, rest = text.split(" 아티스트 좋아", 1)
    rest = re.sub(r"\s*기타 기능\s*$", "", rest).strip()
    t = re.match(r"((?:솔로|그룹|프로젝트|듀오)\s*(?:\([^)]*\))?)\s*", rest)
    kind = t.group(1).strip() if t else ""
    genre = "|".join(g.strip() for g in rest[len(t.group(0)) if t else 0:].split(",") if g.strip())
    return {"artist_id": m.group(1), "name": name.strip(), "type": kind, "genre": genre}


def pick_hit(team_keys: Set[str], results: Iterable[Optional[Mapping]], key_of: Callable[[str], str]) -> Tuple[Optional[Mapping], str]:
    """이름이 정확히 같은(우리가 아는 표기 중 하나와 이름 키가 같은) 결과가 하나뿐이면 (그 결과, 'search'),
    여럿이면 (None, 'ambiguous'), 없으면 (None, 'none')."""
    same = [r for r in results if r and any(key_of(v) in team_keys for v in name_variants(r["name"]))]
    if len(same) == 1:
        return same[0], "search"
    return None, "ambiguous" if same else "none"


def parse_artist_info(html: str) -> Dict[str, str]:
    """아티스트 화면 정보표(table.info) → {type, debut, nationality, genre('|' 구분)}."""
    rows = cp._table_pairs(html or "", r"<th[^>]*>(.*?)</th>\s*<td[^>]*>(.*?)</td>")
    genre = "|".join(cp.clean(g) for g in re.findall(r"<a[^>]*>(.*?)</a>", rows.get("장르", "")))
    debut = re.search(r"(?:19|20)\d{2}", cp.clean(rows.get("데뷔", "")))
    return {"type": cp.clean(rows.get("유형", "")), "debut": debut.group(0) if debut else "",
            "nationality": cp.clean(rows.get("국적", "")), "genre": genre}


def first_album(items: Iterable[str]) -> Tuple[str, int]:
    """발매 앨범 목록 글자들 → (가장 이른 발매일 YYYY-MM-DD 또는 '', 날짜가 읽힌 앨범 수)."""
    days = sorted("-".join(m.groups()) for m in (ALBUM_DATE.search(str(t)) for t in items) if m)
    return (days[0], len(days)) if days else ("", 0)


def is_suspect(debut: str, first_seen: str) -> bool:
    """벅스 데뷔 연도가 우리 첫 포착보다 10년 넘게 이르면 동명 다른 팀일 가능성이 크다."""
    if not re.fullmatch(r"\d{4}", debut or "") or not re.match(r"\d{4}", first_seen or ""):
        return False
    return int(first_seen[:4]) - int(debut) > SUSPECT_YEARS


def reclassify(state: Mapping[str, Mapping], teams: Mapping[str, Mapping]) -> Dict[str, dict]:
    """찾은 팀을 다시 본다 — 벅스 '데뷔' 칸이 비어도 가장 이른 앨범이 우리 첫 포착보다 10년 넘게 이르면 동명 의심."""
    out = {}
    for key, e in state.items():
        year = min([y for y in (str(e.get("debut") or ""), str(e.get("first_album") or "")[:4]) if y], default="")
        hit = e.get("match") in USEFUL and is_suspect(year, (teams.get(key) or {}).get("first_seen") or "")
        out[key] = {**e, "match": "suspect"} if hit else dict(e)
    return out


def targets(scope: Sequence[str], teams: Mapping[str, Mapping], state: Mapping[str, Mapping]) -> List[str]:
    """찾을 팀 — 장르가 미확인이거나 첫 발매가 빈 팀 중 아직 안 본 팀."""
    return [k for k in scope if k in teams and k not in state
            and (teams[k].get("genre_confidence") not in CONFIRMED or not (teams[k].get("first_release") or "").strip())]


def profile_rows(state: Mapping[str, Mapping], teams: Mapping[str, Mapping], collected_at: str) -> List[dict]:
    """상태 → 프로필 원본 줄(장르·유형·국적만). 동명 의심·장르 없음·못 찾은 팀은 줄을 만들지 않는다."""
    rows = []
    for key, e in sorted(state.items()):
        if e.get("match") not in USEFUL or not e.get("genre") or not e.get("artist_id"):
            continue
        row = {c: "" for c in COLUMNS}
        row.update({"collected_at": collected_at, "source": "bugs", "collector": "aside", "artist_source_id": str(e["artist_id"]),
                    "artist_text": (teams.get(key) or {}).get("display_name") or key, "activity_type": e.get("type", ""),
                    "genre": e["genre"], "nationality": e.get("nationality", ""), "url": ARTIST_URL.format(e["artist_id"]),
                    "artist_key": key})
        rows.append(row)
    return rows


# ---------- aside 브라우저 ----------
# 화면이 뜰 때까지만 기다린다(일부러 쉬지 않음). 탭을 비워 이동(goto)하면 시간 초과가 나는 곳이 있어 쪽마다 탭을 새로 연다.
_HELPERS = f"""const waitFor = async (t, sel) => {{ for (let i = 0; i < {WAIT_TRIES}; i++) {{
    if (await t.evaluate(s => !!document.querySelector(s), sel)) return true; await sleep({WAIT_MS}); }} return false; }};
  const albumTexts = t => t.evaluate(() => [...document.querySelectorAll('ul.albumList > li, .albumList li')].map(li => li.innerText.replace(/\\s+/g, ' ').slice(0, 160)));
  const infoHtml = t => t.evaluate(() => document.querySelector('table.info')?.outerHTML || '');"""


def _search_js(names: Mapping[str, str]) -> str:
    return f"""await (async () => {{
  {_HELPERS}
  const out = {{}};
  for (const [key, q] of Object.entries({json.dumps(dict(names), ensure_ascii=False)})) {{
    try {{
      const t = await openTab('https://music.bugs.co.kr/search/artist?q=' + encodeURIComponent(q));
      const ok = await waitFor(t, '#container');
      out[key] = ok ? await t.evaluate(() => [...document.querySelectorAll('#container li')].filter(li => li.querySelector('a[href*="/artist/"]'))
        .slice(0, 12).map(li => ({{ href: li.querySelector('a[href*="/artist/"]').href, text: li.innerText }}))) : null;
      await closeTab(t);
    }} catch (e) {{ out[key] = null; }}
  }}
  console.log('RESULT ' + JSON.stringify(out));
}})();"""


def _artist_js(ids: Mapping[str, str]) -> str:
    return f"""await (async () => {{
  {_HELPERS}
  const base = 'https://music.bugs.co.kr/artist/';
  const out = {{}};
  for (const [key, id] of Object.entries({json.dumps(dict(ids))})) {{
    try {{
      let t = await openTab(base + id + '/albums?type=RELEASE');
      const ok = await waitFor(t, '#container');
      let items = await albumTexts(t);
      let info = await infoHtml(t);
      const pages = await t.evaluate(() => [...document.querySelectorAll('.paging a')].map(a => parseInt(a.innerText, 10)).filter(n => n > 1));
      await closeTab(t);
      if (pages.length) {{                                   // 앨범이 여러 쪽이면 마지막 쪽(가장 오래된 앨범)도
        t = await openTab(base + id + '/albums?type=RELEASE&page=' + Math.max(...pages)); await waitFor(t, '#container');
        items = items.concat(await albumTexts(t)); await closeTab(t);
      }}
      if (!info) {{ t = await openTab(base + id); await waitFor(t, 'table.info'); info = await infoHtml(t); await closeTab(t); }}
      out[key] = ok ? {{ info, items }} : null;
    }} catch (e) {{ out[key] = null; }}
  }}
  console.log('RESULT ' + JSON.stringify(out));
}})();"""


def _batches(d: Mapping[str, str], run, js) -> Dict[str, object]:
    out: Dict[str, object] = {}
    keys = list(d)
    for i in range(0, len(keys), BATCH):
        part = {k: d[k] for k in keys[i:i + BATCH]}
        try:
            out.update(run(js(part)) or {})
        except Exception as e:  # noqa: BLE001 — aside 연결 끊김·시간 초과는 그 묶음만 건너뛴다
            print(f"⚠️ 읽기 실패({len(part)}팀, 다음 묶음으로): {e}", file=sys.stderr)
        print(f"   {min(i + BATCH, len(keys))}/{len(keys)} · 읽은 것 {sum(1 for v in out.values() if v is not None)}", flush=True)
    return out


def collect(todo: Sequence[str], teams: Mapping[str, Mapping], known_ids: Mapping[str, str], team_keys: Mapping[str, Set[str]],
            key_of: Callable[[str], str], today: str, run=cp.run_repl) -> Dict[str, dict]:
    """찾을 팀들 → 새 상태 항목. 화면을 못 읽은 팀(None)은 항목을 만들지 않아 다음에 다시 본다."""
    found: Dict[str, dict] = {}
    ids: Dict[str, str] = {k: known_ids[k] for k in todo if k in known_ids}
    how = {k: "linked" for k in ids}
    names = {k: teams[k].get("display_name") or k for k in todo if k not in ids}
    print(f"검색 {len(names)}팀 (벅스 링크를 이미 아는 팀 {len(ids)})", flush=True)
    for key, items in _batches(names, run, _search_js).items():
        if items is None:
            continue
        hit, status = pick_hit(team_keys.get(key, {key}), [parse_search_item(x) for x in items], key_of)
        if hit:
            ids[key], how[key] = hit["artist_id"], status
            found[key] = {"checked": today, "match": status, "artist_id": hit["artist_id"], "name": hit["name"]}
        else:
            found[key] = {"checked": today, "match": status}
    print(f"아티스트 화면 {len(ids)}팀", flush=True)
    pages = _batches(ids, run, _artist_js)
    for key in ids:
        page = pages.get(key)
        if not page:
            found.pop(key, None)                          # 화면을 못 읽음 → 항목을 남기지 않고 다음에 다시
            continue
        info = parse_artist_info(page.get("info") or "")
        day, n = first_album(page.get("items") or [])
        suspect = is_suspect(info["debut"], teams[key].get("first_seen") or "")
        found[key] = {**found.get(key, {"artist_id": ids[key]}), "checked": today, "match": "suspect" if suspect else how[key],
                      **info, "first_album": day, "albums": n}
    return found


# ---------- 실행 ----------
def _known_ids(link_rows: Iterable[Mapping]) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for r in link_rows:
        m = ARTIST_ID.search(r.get("url", "")) if r.get("platform") == "bugs" else None
        if m:
            out.setdefault(r["team_key"], m.group(1))
    return out


def _team_keys(teams: Mapping[str, Mapping], scope: Iterable[str], key_of: Callable[[str], str]) -> Dict[str, Set[str]]:
    """팀 → 우리가 아는 표기들의 이름 키 (팀 키 · 화면 이름과 그 괄호 병기 · 연결표의 다른 표기)."""
    aliases = {a.get("artist_key"): a.get("aliases") or [] for a in qt.read_json(qt.STATE / "artist_xref.json", [])}
    out: Dict[str, Set[str]] = {}
    for k in scope:
        names = [teams[k].get("display_name") or k, *aliases.get(k, [])] if k in teams else []
        out[k] = ({k} | {key_of(v) for n in names for v in name_variants(str(n))}) - {""}
    return out


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="벅스에서 팀을 이름으로 찾아 장르·데뷔 받기 (aside 브라우저)")
    ap.add_argument("--max", type=int, default=MAX_TEAMS, help="이번에 찾을 팀 수 상한")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--rows-only", action="store_true", help="다시 읽지 않고 상태 파일로 원본 줄만 다시 만들기")
    args = ap.parse_args(argv)
    import artist_xref as ax
    _as_of, _ranks, scope, _outcomes = qt.load_scope()
    teams = {r["team_key"]: r for r in qt.read_csv(qt.LAB / "teams.csv")}
    state = qt.read_json(STATE_FILE, {})
    todo = [] if args.rows_only else targets(scope, teams, state)[:args.max]
    print(f"대상 {len(scope)}팀 중 벅스에서 찾을 팀 {len(todo)}곳 (이미 본 팀 {len(state)})")
    if args.dry_run:
        return 0
    now = datetime.now(cp.KST)
    if todo:
        state = {**state, **collect(todo, teams, _known_ids(qt.read_csv(qt.LAB / "links.csv")),
                                    _team_keys(teams, todo, ax.name_key), ax.name_key, now.strftime("%Y-%m-%d"))}
        qt.write_json(state, STATE_FILE)
    state = reclassify(state, teams)
    qt.write_json(state, STATE_FILE)
    rows = profile_rows(state, teams, now.strftime("%Y-%m-%dT%H:%M:%S+09:00"))
    path = None
    if rows:
        path = qt.RAW / f"raw_artist_profile_{now:%Y-%m-%d}_bugs.csv"      # 같은 날 다시 돌리면 전체 상태로 다시 쓴다
        qt.write_csv(rows, path, COLUMNS)
    by: Dict[str, int] = {}
    for e in state.values():
        by[e.get("match", "")] = by.get(e.get("match", ""), 0) + 1
    print(f"✅ 벅스 아티스트 {len(state)}팀 ({', '.join(f'{k} {v}' for k, v in sorted(by.items()))}) · 장르 줄 {len(rows)}"
          + (f" → {path.relative_to(qt.ROOT)}" if path else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())

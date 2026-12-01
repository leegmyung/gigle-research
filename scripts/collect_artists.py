"""아티스트 메타데이터 수집기 (멜론 아티스트 페이지) → data/raw/raw_artist_profile_<날짜>_melon.csv

    python3 scripts/collect_artists.py            # 발매 수집에서 새로 본 멜론 아티스트만
    python3 scripts/collect_artists.py --limit 50
    python3 scripts/collect_artists.py --refresh   # 관찰 목록 팬 수 다시 받기 (마지막으로 받은 지 7일 지난 것만)

- 대상: data/raw/raw_kr_release_*_melon*.csv 의 artist_source_id 중 아직 프로필을 안 받은 아티스트.
  이미 받은 번호는 data/raw/state/artist_profile_seen.json.
- 읽는 것: 데뷔일·데뷔곡, 첫 발매일(앨범 목록의 가장 오래된 날짜 — 데뷔일이 비어 있는 팀이 많아서), 활동유형,
  소속사, 장르, 국적, 팬 수, 앨범 수, 유튜브 채널 주소(3단계 유튜브 지표용).
  1.5단계 신인 판별(첫 발매 2년 이내 & 발매 5개 이하)과 2단계 이름 맞추기(동명 팀 구분)의 기준 자료.
- 멜론은 robots.txt가 막아서 aside 브라우저로 읽는다. 페이지가 뜰 때까지만 기다린다.
- 다른 플랫폼에서만 보인 팀은 2단계 이름 맞추기에서 멜론 번호를 찾은 뒤 이어서 받는다.
- --refresh: 관찰 목록(후보 점검 b 팀 + 오늘 후보 상위 300 + 정답 팀) 중 이미 프로필을 받은 팀을, 마지막으로 받은 지
  REFRESH_DAYS(7일) 지난 것만 다시 받는다 → 팬 수가 날짜별로 쌓인다(scripts/fan_history.py, 기준일 시점 유명 판정 준비).
  artist_profile_seen.json 은 건드리지 않고 data/raw/state/profile_refreshed.json 에 {번호: 날짜}.
- 이름으로 찾기(--names-file·정답 명단): 검색 전에 이미 가진 멜론 번호(트랙제로 글의 연관 아티스트 번호, 링크 표의 멜론 주소)를
  이름 키가 정확히 같은 팀에 넣는다(확신 high, source 표시, 동명·차단 번호 제외). 못 찾으면 이유를
  data/raw/state/melon_search_misses.json 에 결과 0건(empty, 7일 뒤 재시도) / 이름 불일치(mismatch, 후보 목록 저장, 30일)로 남기고,
  불일치는 괄호·'/'로 나뉜 부분과 영문 별칭까지 본 느슨한 키로 한 번 더 맞춘다(loose=True). 영문으로 찾으면 한글 이름 기록도 채운다.
- 앨범 목록에서 앨범 아티스트 링크에 그 팀 번호가 있는 음반만 '본인 음반'으로 보고 first_release_own 에 따로 남긴다
  (참여·피처링·소속 밴드 음반이 첫 발매일을 앞당기는 문제, 2026-11-28). --ids-file 로 번호 목록을 다시 받을 수 있다.
- 받은 프로필에서 새 장르 태그를 처음 본 날을 data/raw/state/genre_first_seen.json 에 남긴다
  ({멜론 번호: {artist_text, genres: {태그: 처음 본 날}}} — '확인된 장르 = 사후 수집 편향' 대책, scripts/genre_seen.py 가 읽음).
- 형식: docs/csv_spec.md / scripts/csv_schema.py raw_artist_profile
"""
import argparse
import contextlib
import csv
import fcntl
import glob
import html
import json
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from collect_gigs import parse_repl_output
from melon_names import ATTEMPTS as ATTEMPTS_STATE  # {이름: 마지막 검색 날짜} — 명단(melon_names.py)과 같은 파일
from melon_names import MATCHES as MATCH_STATE
from melon_names import MISSES as MISSES_STATE     # {이름: {kind empty|mismatch, date, candidates}} — 못 찾은 이유
from melon_names import due_for_search             # 검색할 이름 고르기: 처음 보는 이름 + 못 찾고 RETRY_DAYS 지난 이름
from csv_schema import TABLES
from melon_fill import album_facts, card_facts, fill_from_card, rematch_misses as _rematch  # noqa: F401 — 상세가 '없음'일 때 빈칸 채우기
from genre_seen import merge_genre_seen               # 장르 처음 본 날 상태 갱신 (docs/methods.md '확인된 장르 = 사후 수집 편향')
from normalize import artist_key

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
STATE = RAW_DIR / "state" / "artist_profile_seen.json"
REFRESH_STATE = RAW_DIR / "state" / "profile_refreshed.json"   # --refresh 로 다시 받은 날 {멜론 번호: 날짜}
GENRE_SEEN_STATE = RAW_DIR / "state" / "genre_first_seen.json"   # 장르 태그를 처음 본 날 {멜론 번호: {artist_text, genres}}
REFRESH_DAYS = 7
REFRESH_LIMIT = 300         # 한 번 실행에 다시 받을 최대 팀 수 (7일 규칙이라 매일 돌리면 보통 하루 수십 팀)
LAB_DIR = ROOT / "docs" / "lab" / "data"
TRACKZERO_STATE = RAW_DIR / "state" / "trackzero_seen.json"   # 트랙제로 글의 '연관 아티스트' 멜론 번호 {이름: 번호}
EN_NAMES = RAW_DIR / "state" / "en_names.json"                # 한글 팀의 영문 활동명 (검색 전용, scripts/en_names.py)
ALIASES_CONFIG = ROOT / "config" / "artist_aliases.json"      # platform_ids not = 다른 아티스트로 확인된 번호
MELON_ID_IN_URL = re.compile(r"artistId=(\d+)")
KST = timezone(timedelta(hours=9))
COLUMNS = [f.name for f in TABLES["raw_artist_profile"]["fields"]]
ARTIST_URL = "https://www.melon.com/artist/detail.htm?artistId={id}"
# 2026-11-28부터 상세(detail.htm)가 '페이지를 찾을 수 없습니다'로 나와 정보 상자가 비면 아티스트 채널로 다시 읽는다
# (채널에는 이름·팬 수·활동유형·데뷔가 있고 소속사·장르·국적은 없음 → 그 칸은 빈칸)
ARTIST_FALLBACK_URL = "https://www.melon.com/artist/timeline.htm?artistId={id}"
ALBUM_URL = "https://www.melon.com/artist/album.htm?artistId={id}"
ALBUM_DETAIL_URL = "https://www.melon.com/album/detail.htm?albumId={id}"   # 상세가 '없음'일 때 소속사·장르 (2026-11-29)
BATCH = 10
DEFAULT_LIMIT = 200
SEARCH_SAVE_EVERY = 50     # 이름 검색 이만큼마다 검색 상태 저장 (하루 500팀 검색은 30분 넘게 걸림)
SAVE_EVERY = 20             # 프로필 이만큼 받을 때마다 저장·상태 갱신 (긴 수집이 끊겨도 받은 만큼 남게)
MAX_PROFILES_PER_RUN = 1000  # 프로필 페이지 읽기 상한 — 사용자 지시(2026-11-27)로 하루 100팀 한도를 없애고 밀린 것을 한 번에 받음
REPL_TIMEOUT_SEC = 300
PAGE_WAIT_MS = 2500
PROFILE_PARALLEL = 3        # 프로필 페이지를 동시에 여는 탭 수 (2026-11-29: 프로필 페이지는 막히지 않음, 검색 페이지는 하나씩)

TAG = re.compile(r"<[^>]+>")
DL_LABELS = ["데뷔", "활동년대", "유형", "장르", "소속사명", "소속그룹", "국적", "SNS", "본명", "생일", "멤버",
             "아티스트명", "팬맺기", "YouTube", "페이스북", "트위터", "인스타그램"]
YOUTUBE = re.compile(r"https?://(?:www\.)?youtube\.com/[^\s|,]+")


def clean(text):
    return re.sub(r"\s+", " ", html.unescape(TAG.sub(" ", text or ""))).strip()


def _date(text):
    m = re.search(r"(\d{4})(?:[.\-](\d{2}))?(?:[.\-](\d{2}))?", text or "")
    return "-".join(p for p in m.groups() if p) if m else ""


def _after(label, texts, stops):
    """'장르 인디음악, 발라드 소속사명 …' 같은 상세 칸에서 label 다음 값을 꺼낸다.
    칸(dl)마다 따로 보고, '음악장르'처럼 다른 낱말 안의 label은 무시한다 (멤버 목록이 섞이지 않게)."""
    pattern = re.compile(rf"(?<![가-힣]){label}\s+(.*?)(?=\s+(?:{'|'.join(stops)})(?:\s|$)|$)")
    for text in texts:
        m = pattern.search(text or "")
        if m:
            return m.group(1).strip()
    return ""


def parse_melon_artist(page):
    page = page or {}
    info, dl = page.get("info", ""), page.get("dl", []) or []
    pairs = {clean(k): v for k, v in re.findall(r"<dt>(.*?)</dt>\s*<dd[^>]*>(.*?)</dd>", info, re.S)}
    name = re.search(r'class="title_atist">(?:<strong[^>]*>.*?</strong>)?(.*?)</p>', info, re.S)
    debut = re.search(r'class="songname12">(.*?)</span>', pairs.get("데뷔", ""), re.S)
    genre = _after("장르", dl, DL_LABELS)
    albums = re.search(r"앨범\s*\(\s*(\d+)\s*\)", page.get("albums", "") or "")
    out = {
        "artist_text": clean(name.group(1)) if name else "",
        "debut_date": _date(clean(pairs.get("데뷔", ""))),
        "debut_title": clean(debut.group(1)) if debut else "",
        "activity_type": clean(pairs.get("활동유형", "")),
        "agency_text": clean(pairs.get("소속사", "")) or _after("소속사명", dl, DL_LABELS),
        "genre": "|".join(g.strip() for g in genre.split(",") if g.strip()),
        "nationality": (_after("국적", dl, DL_LABELS).split() or [""])[0],
        "fan_count": re.sub(r"\D", "", page.get("fan", "") or ""),
        "album_count": albums.group(1) if albums else "",
        "first_release_date": min((d for d in map(_date, page.get("album_dates") or []) if d), default=""),
        # 본인 음반만 — 앨범 아티스트 링크에 이 팀 번호가 있는 음반 (참여·피처링·소속 밴드 음반 제외, 옛 페이지면 빈칸)
        "first_release_own": min((d for d in map(_date, page.get("own_dates") or []) if d), default=""),
        "youtube_url": next((m.group(0) for t in dl if (m := YOUTUBE.search(t))), ""),
    }
    meta = album_facts(page.get("album_meta"))           # 상세가 '없음'이면 본인 최신 앨범의 장르·기획사로 빈칸만 채움
    return {**out, "genre": out["genre"] or meta["genre"], "agency_text": out["agency_text"] or meta["agency"]}


def name_keys(name):
    """이름 키 + 끝 괄호 속 별칭 키. '피치트럭 하이재커스(Peach Truck Hijackers)' → 한글·영문 둘 다."""
    keys = {artist_key(name)}
    m = re.search(r"[\(\[]([^\)\]]+)[\)\]]\s*$", name or "")
    if m:
        keys.add(artist_key(m.group(1)))
    return {k for k in keys if k}


INVALID_IDS = {"0", "1"}   # 멜론 공용 번호('여러 아티스트' 등) — 실제 팀이 아님
MIN_MELON_ID = 1_000       # 이보다 작은 번호는 실제 아티스트 번호가 아님 (이름 속 숫자를 잘못 읽은 경우: 12BH→12)
_DETAIL_ID = re.compile(r"goArtistDetail\(['\"]?(\d+)")


def valid_melon_id(mid) -> bool:
    s = str(mid or "")
    return s.isdigit() and s not in INVALID_IDS and int(s) >= MIN_MELON_ID


def melon_id_from_href(href: str) -> str:
    """검색 결과 링크에서 아티스트 번호 — goArtistDetail('번호') 안의 숫자만 (앞쪽 searchLog 의 이름 속 숫자 무시)."""
    m = _DETAIL_ID.search(href or "")
    return m.group(1) if m and valid_melon_id(m.group(1)) else ""


def match_candidate(name, candidates):
    """멜론 검색 결과 [[번호, 이름, 설명], ...] 중 이름 키가 같은 후보. 같은 키가 여럿이면 namesakes>1 (검수 대상)."""
    want = name_keys(name)
    hits = [c for c in candidates if valid_melon_id(c[0]) and name_keys(c[1]) & want]
    if not hits:
        return None
    return {"id": hits[0][0], "name": hits[0][1], "desc": hits[0][2] if len(hits[0]) > 2 else "", "namesakes": len(hits)}


def targets(release_rows, seen):
    ids = [r.get("artist_source_id", "") for r in release_rows if r.get("source") == "melon"]
    return [i for i in dict.fromkeys(ids) if i and i not in seen]


def to_row(artist_id, profile, collected_at):
    if not profile.get("artist_text"):
        return None
    return dict(profile, collected_at=collected_at, source="melon", collector="aside", artist_source_id=artist_id,
                url=ARTIST_URL.format(id=artist_id), artist_key=artist_key(profile["artist_text"]))


def write_csv(rows, out_dir, day, path=None):
    """path 를 주면 이번 실행이 만든 그 파일을 (지금까지 모은 행 전부로) 다시 쓴다 — 묶음마다 저장해도 파일은 하나."""
    out_dir.mkdir(parents=True, exist_ok=True)
    if path is None:
        path = out_dir / f"raw_artist_profile_{day}_melon.csv"
        if path.exists():  # 다른 실행이 만든 원본은 고치지 않는다
            path = out_dir / f"raw_artist_profile_{day}_melon_{datetime.now(KST):%H%M%S}.csv"
    with open(path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    return path


def _js(ids):
    return f"""await (async () => {{
  const out = {{}};
  let detailDown = false;   // 상세가 한 번 '없음'이면 이 묶음에선 채널부터 (한 쪽씩 버리지 않게)
  const one = async (id) => {{
    try {{
      const readInfo = (tab) => tab.evaluate(() => ({{
        info: document.querySelector('.wrap_atist_info')?.outerHTML || '',
        fan: document.querySelector('#d_like_count')?.innerText || '',
        dl: [...document.querySelectorAll('dl')].map(d => d.innerText.replace(/\\s+/g, ' ')).slice(0, 12)
      }}));
      let t = null;
      let p = {{info: ''}};
      if (!detailDown) {{
        t = await openTab({json.dumps(ARTIST_URL)}.replace('{{id}}', id)); await sleep({PAGE_WAIT_MS});
        p = await readInfo(t);
        await closeTab(t);
        if (!p.info) detailDown = true;
      }}
      if (!p.info) {{ t = await openTab({json.dumps(ARTIST_FALLBACK_URL)}.replace('{{id}}', id)); await sleep({PAGE_WAIT_MS}); p = await readInfo(t); await closeTab(t); p.from_channel = true; }}
      t = await openTab({json.dumps(ALBUM_URL)}.replace('{{id}}', id)); await sleep({PAGE_WAIT_MS});
      p.albums = (await t.evaluate(() => (document.body.innerText.match(/앨범\\s*\\(\\s*\\d+\\s*\\)/) || [''])[0]));
      // 앨범마다 [발매일, 이 팀 번호가 앨범 아티스트에 있나] — goArtistDetail('번호') 링크로 판단 (동명이 아니라 번호로)
      const items = () => t.evaluate((aid) => [...document.querySelectorAll('.cnt_view')].map(e => {{
        const li = e.closest('li'); const ids = li ? [...li.querySelectorAll('a[href*="goArtistDetail"]')].map(a => ((a.getAttribute('href') || '').match(/goArtistDetail\\(['"]?(\\d+)/) || [])[1]) : [];
        const al = li ? ((li.innerHTML.match(/goAlbumDetail\(['"]?(\d+)/) || [])[1] || '') : '';
        return [e.innerText.trim(), ids.includes(aid), al]; }}), id);
      let its = await items();
      const more = await t.evaluate(() => {{ const b = document.querySelector('.paginate a.btn_last'); if (b && !b.classList.contains('disabled')) {{ b.click(); return true; }} return false; }});
      if (more) {{ await sleep({PAGE_WAIT_MS}); its = its.concat(await items()); }}
      p.album_dates = its.map(x => x[0]);
      p.own_dates = its.filter(x => x[1]).map(x => x[0]);
      await closeTab(t);
      if (p.from_channel) {{   // 상세가 '없음' → 본인 최신 앨범(없으면 맨 위 앨범) 상세의 장르·기획사 칸 (목록은 최신순)
        const aid = ((its.find(x => x[1] && x[2]) || its.find(x => x[2])) || [])[2];
        if (aid) {{
          const ta = await openTab({json.dumps(ALBUM_DETAIL_URL)}.replace('{{id}}', aid)); await sleep({PAGE_WAIT_MS});
          p.album_meta = await ta.evaluate(() => (document.querySelector('.section_info dl, .meta dl, dl.list') || {{}}).outerHTML || '');
          await closeTab(ta);
        }}
      }}
      out[id] = p;
    }} catch (e) {{ out[id] = {{}}; }}
  }};
  const ids = {json.dumps(ids)};
  const PAR = {PROFILE_PARALLEL};   // 프로필 페이지는 막히지 않아 탭 여러 개를 동시에
  for (let i = 0; i < ids.length; i += PAR) await Promise.all(ids.slice(i, i + PAR).map(one));
  console.log('RESULT ' + JSON.stringify(out));
}})();"""


def miss_kind(candidates) -> str:
    """못 찾은 이유: 검색 결과 0건(empty — 로딩 실패·검색어 문제일 수 있어 7일 뒤 재시도) / 결과는 있는데 이름 불일치(mismatch)."""
    return "empty" if not candidates else "mismatch"


def _loose_keys(name: str) -> set:
    """느슨한 이름 키: 이름 키 + 괄호 속 별칭 + '/'·','로 나뉜 부분 각각 (띄어쓰기·대소문자는 artist_key 가 이미 무시)."""
    parts = [name] + [p for p in re.split(r"\s*[/,]\s*", name or "") if p]
    return {k for p in parts for k in name_keys(p)}


def loose_match(name, candidates, aliases=()):
    """이름 불일치 때 한 번 더: 우리 이름 + 영문 별칭(매체 표기 등)의 키와 후보 이름의 느슨한 키가 정확히 같은 후보.
    앞부분만 같은 이름('하즈' ↔ '하즈베리')은 안 맞춘다. 맞으면 loose=True 를 붙여 검수 때 구분한다."""
    want = name_keys(name) | {artist_key(a) for a in aliases if artist_key(a)}
    hits = [c for c in candidates if valid_melon_id(c[0]) and _loose_keys(c[1]) & want]
    if not hits:
        return None
    return {"id": hits[0][0], "name": hits[0][1], "desc": hits[0][2] if len(hits[0]) > 2 else "",
            "namesakes": len(hits), "loose": True}


def known_melon_ids(trackzero_state: dict, links: list, teams: list, blocked=()) -> dict:
    """이미 가진 멜론 번호 → {이름 키: {id, name, source}}. 트랙제로 글의 연관 아티스트 번호(멜론이 직접 붙인 번호)와
    우리 링크 표의 멜론 주소. 같은 이름 키에 번호가 둘 이상이면(동명 위험) 버리고, 다른 아티스트로 확인된 번호(blocked)는 뺀다."""
    found: dict = {}
    clash = set()

    def add(name, mid, source):
        k = artist_key(name)
        if not k or not valid_melon_id(mid) or str(mid) in blocked:
            return
        if k in found and found[k]["id"] != str(mid):
            clash.add(k)
        found.setdefault(k, {"id": str(mid), "name": name, "source": source})
    for name, mid in (trackzero_state.get("melon_ids") or {}).items():
        add(name, mid, "trackzero")
    display = {t["team_key"]: t.get("display_name") or t["team_key"] for t in teams}
    for r in links:
        m = MELON_ID_IN_URL.search(r.get("url", "")) if r.get("platform") == "melon" else None
        if m and r.get("team_key") in display:
            add(display[r["team_key"]], m.group(1), "links")
    return {k: v for k, v in found.items() if k not in clash}


def seed_known_ids(matches: dict, names, known: dict):
    """못 찾았거나(null) 아직 안 찾은 이름에 이미 가진 번호를 넣은 새 매칭 dict 와 넣은 이름 목록. 이미 찾은 매칭은 그대로.
    이름 키가 정확히 같을 때만 (트랙제로 연관 아티스트 이름 = 우리 팀 이름) — 확신 high, 출처 표시."""
    out = dict(matches)
    seeded = []
    for n in dict.fromkeys([*names, *[k for k, v in matches.items() if v is None]]):
        if out.get(n) is not None:
            continue
        hit = known.get(artist_key(n))
        if hit:
            out[n] = {"id": hit["id"], "name": hit["name"], "desc": f"{hit['source']} 번호", "namesakes": 1,
                      "confidence": "high", "source": hit["source"]}
            seeded.append(n)
    return out, seeded


def _blocked_ids() -> set:
    try:
        cfg = json.loads(ALIASES_CONFIG.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return set()
    return {str(x) for p in cfg.get("platform_ids", []) if p.get("platform") == "melon" for x in p.get("not", [])}


def _known_melon_ids() -> dict:
    def rows(path):
        try:
            with open(path, encoding="utf-8") as f:
                return list(csv.DictReader(f))
        except OSError:
            return []
    return known_melon_ids(_load_json(TRACKZERO_STATE, {}), rows(LAB_DIR / "links.csv"), rows(LAB_DIR / "teams.csv"),
                           _blocked_ids())


# 검색 페이지 두 종류. 2026-11-28 밤: 검색을 몇백 번 하면 멜론이 그 종류의 검색 페이지만 '페이지를 찾을 수 없습니다'로
# 막고(차트·프로필 페이지는 정상), 몇 시간 뒤 풀린다. 한 종류가 막히면 다른 종류로 넘어가고, 둘 다 막히면 검색을 멈춘다.
# 통합검색은 아티스트 칸(.section_atist)만, 아티스트 검색은 페이지 전체. 첫 결과의 유사·관련 아티스트·멤버 목록(dd 안 링크)은 뺀다.
SEARCH_URLS = {"total": "https://www.melon.com/search/total/index.htm?q=",
               "artist": "https://www.melon.com/search/artist/index.htm?q="}
SEARCH_ENDPOINTS = ("total", "artist")
SEARCH_LOG = RAW_DIR / "state" / "melon_search_log.jsonl"   # 검색 묶음·막힘·확인 기록 (막히는 조건 재기용)
LOCK_PATH = RAW_DIR / "state" / "melon.lock"                # 멜론 상태 파일을 쓰는 수집기는 한 번에 하나만
EXIT_BLOCKED = 3                                            # 검색이 막혀 멈췄을 때 종료 코드 (회차 스크립트가 봄)
PROBE_NAME = "장호일"                                        # 막힘 확인용 검색어 (멜론에 확실히 있는 이름)
# 덜 막히게 순서 바꾸기 (2026-12-01, docs/melon_block_2026-12-01.md — 일부러 쉬는 시간은 두지 않는다):
#  막힘은 '직전 10분 검색 150~190회'에서 오고 30분쯤 간다. 검색 한 묶음 ↔ 그 묶음 프로필을 번갈아 해 속도를 낮추고,
#  일부 오류·막힘 선 근처면 그 실행의 검색을 멈추고 프로필로, total 이 막혀도 실행 중엔 artist 로 갈아타지 않는다.
CANARY_BATCH = 3            # 막힘·확인 직후 실행의 첫 묶음 크기 (덜 풀렸으면 미뤄지는 이름이 적게)
PACE_WINDOW_MIN = 10
PACE_SOFT_LIMIT = 120       # 직전 10분 검색 수가 이만큼이면 아는 번호 프로필부터 (막힘 150~190 · 막히지 않은 최대 201)
PROFILE_FILL_PER_STEP = 5   # 검색 한 묶음마다 같이 받을 '번호만 있음'·이미 아는 번호 프로필 수
LOG_TAIL = 400              # 시작 계획·속도 확인에 읽는 검색 기록 끝 줄 수
_search_status = {"stop": "", "closed": set(), "endpoints": list(SEARCH_ENDPOINTS)}
# stop = 이 실행에서 검색을 멈춘 까닭(blocked·partial, 빈칸=계속), closed = 막힌 종류, endpoints = 이 실행에서 쓸 종류


class MelonBusy(RuntimeError):
    """다른 멜론 수집기가 잠금을 쥐고 있음."""


@contextlib.contextmanager
def melon_lock(wait: bool = True):
    """멜론 상태 파일(검색 짝·시도 날짜·받은 번호)을 쓰는 동안 잡는 잠금. 프로세스가 죽으면 저절로 풀린다(flock)."""
    LOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
    fh = open(LOCK_PATH, "a")
    try:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
        except BlockingIOError as e:
            raise MelonBusy("다른 멜론 수집기가 돌고 있음") from e
        yield
    finally:
        fh.close()


def log_search_event(event: str, **fields) -> None:
    """검색 기록 한 줄 (jsonl). 기록 실패는 수집을 멈추지 않는다."""
    row = {"t": datetime.now(KST).replace(microsecond=0).isoformat(), "event": event, **fields}
    try:
        SEARCH_LOG.parent.mkdir(parents=True, exist_ok=True)
        with open(SEARCH_LOG, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    except OSError as e:
        print(f"  ⚠️ 검색 기록 실패: {e}", file=sys.stderr)


def reset_search_status(endpoints=None) -> None:
    """새 수집 실행의 시작 — 멈춤·막힌 종류 기억을 지운다. endpoints = 이 실행에서 쓸 검색 종류(기본 total → artist)."""
    _search_status["stop"] = ""
    _search_status["closed"] = set()
    _search_status["endpoints"] = [e for e in (endpoints or SEARCH_ENDPOINTS) if e in SEARCH_ENDPOINTS] or list(SEARCH_ENDPOINTS)


def search_blocked() -> bool:
    """이 실행에서 검색을 멈췄나 (막힘·일부 오류). 멈췄으면 회차 스크립트에 종료 코드 3."""
    return bool(_search_status["stop"])


def search_stop_reason() -> str:
    return _search_status["stop"]


def _stop_search(reason: str) -> None:
    if not _search_status["stop"]:
        _search_status["stop"] = reason


def recent_events(limit: int = LOG_TAIL) -> list:
    """검색 기록 끝 limit 줄 (읽기 실패·깨진 줄은 건너뜀)."""
    try:
        lines = SEARCH_LOG.read_text(encoding="utf-8").splitlines()[-limit:]
    except OSError:
        return []
    out = []
    for line in lines:
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return out


def search_start_plan(events) -> tuple:
    """→ (이 실행에서 쓸 검색 종류, 첫 묶음 크기). 마지막 검색 기록이 막힘·확인이면 첫 묶음을 작게,
    확인(probe)에서 열린 종류만 쓴다(total 이 안 열렸을 때만 artist)."""
    last = next((e for e in reversed(list(events or [])) if e.get("event") in ("batch", "blocked", "probe")), None)
    if not last or last["event"] == "batch":
        return list(SEARCH_ENDPOINTS), BATCH
    open_eps = [e for e in SEARCH_ENDPOINTS if e in (last.get("open") or [])] if last["event"] == "probe" else []
    return (open_eps or list(SEARCH_ENDPOINTS)), min(CANARY_BATCH, BATCH)


def recent_search_count(events, now, minutes: int = PACE_WINDOW_MIN) -> int:
    """직전 minutes 분 동안 검색한 이름 수 (검색 종류 합 — 멜론이 합쳐 세는 것으로 보임)."""
    lo = now - timedelta(minutes=minutes)
    total = 0
    for e in events or []:
        if e.get("event") != "batch":
            continue
        try:
            t = datetime.fromisoformat(e["t"])
        except (KeyError, ValueError):
            continue
        if lo < t <= now:
            total += int(e.get("n") or 0)
    return total


def _search_js(names, endpoint=None):
    endpoint = endpoint or SEARCH_ENDPOINTS[0]
    root = "document.querySelector('.section_atist')" if endpoint == "total" else "document"
    return f"""await (async () => {{
  const out = {{}};
  for (const n of {json.dumps(names, ensure_ascii=False)}) {{
    try {{
      const t = await openTab({json.dumps(SEARCH_URLS[endpoint])} + encodeURIComponent(n)); await sleep({PAGE_WAIT_MS});
      out[n] = await t.evaluate(() => {{
        const seen = new Set(); const res = [];
        if ((document.body ? document.body.innerText : '').includes('페이지를 찾을 수 없습니다')) return null;   // 오류 페이지 = 검색 실패
        const root = {root}; if (!root) return [];
        for (const a of root.querySelectorAll('a[href*="goArtistDetail"]')) {{
          if (a.closest('dd')) continue;
          const mm = (a.getAttribute('href') || '').match(/goArtistDetail\\(['"]?(\\d+)/); const id = mm && Number(mm[1]) >= {MIN_MELON_ID} ? mm[1] : ''; const name = a.innerText.trim();
          if (!id || !name || seen.has(id)) continue; seen.add(id);
          const box = a.closest('li, div'); res.push([id, name, box ? box.innerText.replace(/\\s+/g, ' ').slice(0, 160) : '']);
        }}
        return res.slice(0, 8);
      }});
      await closeTab(t);
    }} catch (e) {{ out[n] = []; }}
  }}
  console.log('RESULT ' + JSON.stringify(out));
}})();"""


def _run_batch(js):
    proc = subprocess.run(["aside", "repl", "--json", js], capture_output=True, text=True, timeout=REPL_TIMEOUT_SEC)
    return parse_repl_output(proc.stdout)


def _search_batch(batch, ep):
    """묶음 하나를 한 종류로 검색. 묶음 전체가 오류 페이지면 그 종류를 막힘으로 적고 None
    (예전엔 다음 종류로 바로 다시 했지만, 합쳐 세는 것으로 보여 갈아타면 30초 안에 같이 막혔다 — 2026-12-01)."""
    got = _run_batch(_search_js(batch, ep))
    errors = sum(1 for n in batch if n in got and got[n] is None)
    log_search_event("batch", endpoint=ep, n=len(batch), errors=errors)
    if batch and errors == len(batch):
        log_search_event("blocked", endpoint=ep)
        _search_status["closed"].add(ep)
        print(f"  ⚠️ 멜론 검색 막힘: {ep} 검색 페이지가 '페이지를 찾을 수 없습니다' → 이번 실행은 검색 멈추고 프로필로", file=sys.stderr)
        return None
    return got


def search_artists(names):
    """→ (검색 결과, 실패한 이름). 묶음 하나가 실패해도(aside가 바쁠 때 등) 나머지는 계속한다.
    막힘(묶음 전체 오류)이나 일부 오류가 나오면 그 실행의 검색을 멈추고 남은 이름은 실패(시도로 안 침, 다음에 다시)."""
    out, failed = {}, []
    endpoints = [e for e in _search_status["endpoints"] if e not in _search_status["closed"]]
    if _search_status["stop"] or not endpoints:
        _stop_search("blocked")
        return {}, list(names)
    ep = endpoints[0]
    for i in range(0, len(names), BATCH):
        batch = names[i:i + BATCH]
        try:
            got = _search_batch(batch, ep)
        except (RuntimeError, subprocess.TimeoutExpired) as e:
            failed.extend(batch)
            print(f"  ⚠️ 검색 묶음 실패 ({len(batch)}팀, 다음 실행 때 다시): {str(e)[:80]}", file=sys.stderr)
            continue
        if got is None:
            _stop_search("blocked")
            failed.extend(names[i:])
            print(f"  ⚠️ 검색 페이지가 막혀 검색을 멈춤 (남은 {len(names) - i}팀은 다음에)", file=sys.stderr)
            break
        error_pages = [n for n in batch if n in got and got[n] is None]   # 멜론 오류 페이지 → 결과 0건이 아니라 실패
        out.update({n: v for n, v in got.items() if v is not None})
        if error_pages:   # 일부 오류 = 곧 막힘의 신호(18번 중 13번) → 이 실행의 검색은 여기까지
            failed.extend(error_pages + names[i + len(batch):])
            _stop_search("partial")
            print(f"  ⚠️ 멜론 '페이지를 찾을 수 없습니다' {len(error_pages)}팀 → 곧 막힐 신호라 이번 실행은 검색 멈추고 프로필로"
                  f" (남은 {len(names) - i - len(batch)}팀은 다음에)", file=sys.stderr)
            break
    return out, failed


def probe_search() -> list:
    """검색 페이지 종류마다 한 번씩 검색해 열린 종류 목록을 돌려준다 (aside 자체 실패는 RuntimeError 그대로)."""
    open_eps = []
    for ep in SEARCH_ENDPOINTS:
        got = _run_batch(_search_js([PROBE_NAME], ep))
        if got.get(PROBE_NAME) is not None:
            open_eps.append(ep)
    log_search_event("probe", open=open_eps)
    return open_eps


def record_genre_seen(rows, path=None):
    """받은 프로필 줄들의 장르 태그 중 처음 보는 것에 날짜(collected_at)를 남긴다. 새로 본 태그 수를 돌려준다."""
    path = Path(path or GENRE_SEEN_STATE)
    new, added = merge_genre_seen(_load_json(path, {}), rows)
    if added or not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(new, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    return added


def fetch_profiles(ids):
    out = {}
    for i in range(0, len(ids), BATCH):
        try:
            out.update(_run_batch(_js(ids[i:i + BATCH])))
        except (RuntimeError, subprocess.TimeoutExpired) as e:   # 못 받은 팀은 seen에 안 들어가 다음에 다시
            print(f"  ⚠️ 프로필 묶음 실패: {str(e)[:80]}", file=sys.stderr)
    return out


def _release_rows():
    rows = []
    for f in sorted(glob.glob(str(RAW_DIR / "raw_kr_release_*_melon*.csv"))):
        with open(f, encoding="utf-8") as fh:
            rows.extend(csv.DictReader(fh))
    return rows


def collect(limit):
    try:
        seen = json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        seen = []
    ids = targets(_release_rows(), set(seen))[:limit]
    if not ids:
        return None, 0, 0
    now = datetime.now(KST).replace(microsecond=0)
    pages = fetch_profiles(ids)
    rows = [r for r in (to_row(i, parse_melon_artist(pages.get(i, {})), now.isoformat()) for i in ids) if r]
    path = write_csv(rows, RAW_DIR, f"{now:%Y-%m-%d}") if rows else None
    record_genre_seen(rows)
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(seen + [r["artist_source_id"] for r in rows]), encoding="utf-8")  # 못 읽은 팀은 다음에 다시
    return path, len(ids), len(rows)


def _load_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def _save_search_state(matches: dict, attempts: dict, misses: dict) -> None:
    MATCH_STATE.parent.mkdir(parents=True, exist_ok=True)
    MATCH_STATE.write_text(json.dumps(matches, ensure_ascii=False, indent=1), encoding="utf-8")
    ATTEMPTS_STATE.write_text(json.dumps(attempts, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    MISSES_STATE.write_text(json.dumps(misses, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")


def _en_names() -> dict:
    """{한글 이름: [영문 활동명, ...]} — 멜론이 영문 이름으로만 올린 팀('쎄이' → 'SAAY')을 느슨하게 맞출 별칭."""
    return {n: [e["name"] for e in v if e.get("name")] for n, v in _load_json(EN_NAMES, {}).items()}


def rematch_misses(matches: dict, misses: dict, en: dict):
    """이름 불일치로 남은 이름을 저장된 후보 + 영문 활동명으로 다시 맞춤 (멜론 요청 없음, melon_fill.rematch_misses)."""
    return _rematch(matches, misses, en, loose_match)


def _search_and_match(todo, matches: dict, attempts: dict, misses: dict, today: str, en=None) -> None:
    """이름 묶음을 멜론에서 찾아 matches·attempts·misses 를 채운다 (그 자리에서 고침 — 큰 상태 사전이라 복사 안 함).
    1차: 괄호 앞 이름으로, 2차: 못 찾은 팀은 괄호 속 별칭으로 검색 ('피치트럭 하이재커스(Peach Truck Hijackers)')."""
    first = {n: re.sub(r"\s*[\(\[][^\)\]]*[\)\]]\s*$", "", n) or n for n in todo}
    found, failed = search_artists(sorted(set(first.values()))) if todo else ({}, [])
    failed = set(failed)
    for n in todo:
        if first[n] not in failed:               # 검색이 실패한 이름은 '못 찾음'으로 남기지 않음 → 다음에 다시
            cands = found.get(first[n], [])
            alias_m = re.search(r"[\(\[]([^\)\]]+)[\)\]]\s*$", n)
            aliases = ([alias_m.group(1)] if alias_m else []) + list((en or {}).get(n, []))
            matches[n] = match_candidate(n, cands) or loose_match(n, cands, aliases)
            attempts[n] = today
            if matches[n] is None:
                misses[n] = {"kind": miss_kind(cands), "date": today, "candidates": cands[:8]}
            else:
                misses.pop(n, None)
    alias = {n: m.group(1) for n in todo if n in matches and not matches[n]
             and (m := re.search(r"[\(\[]([^\)\]]+)[\)\]]\s*$", n))}
    if search_blocked():                         # 1차에서 다 막혔으면 별칭 검색은 다음에
        return
    found2, failed2 = search_artists(sorted(set(alias.values()))) if alias else ({}, [])
    for n, a in alias.items():
        if a not in failed2:
            cands2 = found2.get(a, [])
            matches[n] = match_candidate(n, cands2) or loose_match(n, cands2, [a])
            if matches[n] is None:
                prev = misses.get(n, {}).get("candidates", [])
                misses[n] = {"kind": "mismatch" if (prev or cands2) else "empty", "date": today, "candidates": (prev + cands2)[:8]}
            else:
                misses.pop(n, None)
                bare = re.sub(r"\s*[\(\[][^\)\]]*[\)\]]\s*$", "", n)
                if bare and bare != n and matches.get(bare, "") is None:   # 영문으로 찾으면 한글 이름 기록도 채움
                    matches[bare] = matches[n]
                    misses.pop(bare, None)


def collect_from_outcomes(limit, names=None, today=None):
    """팀 이름 목록 → 멜론 검색으로 번호 찾기 → 프로필. names가 없으면 정답(raw_outcome) 팀 (백테스트용).
    후보 팀의 유명도(팬 수·연차) 판별에도 쓴다 (--names-file).
    짝 맞춘 결과(동명 팀 수 포함)는 data/raw/state/outcome_melon_match.json 에 남겨 2단계 검수에서 확인한다.
    검색할 때마다 data/raw/state/melon_match_attempts.json 에 {이름: 마지막 시도 날짜}를 남기고, 못 찾은 이름(null)은
    melon_names.RETRY_DAYS(30일) 지나면 다시 검색한다 (멜론에 새로 등록됐을 수 있음). 검색 자체가 실패하면 시도로 안 침."""
    if names is None:
        names = []
        for f in sorted(glob.glob(str(RAW_DIR / "raw_outcome_*.csv"))):
            with open(f, encoding="utf-8") as fh:
                names.extend(r["artist_text"] for r in csv.DictReader(fh))
    today = today or f"{datetime.now(KST):%Y-%m-%d}"
    matches = _load_json(MATCH_STATE, {})
    attempts = _load_json(ATTEMPTS_STATE, {})
    misses = _load_json(MISSES_STATE, {})
    matches, seeded = seed_known_ids(matches, names, _known_melon_ids())   # 이미 가진 번호(트랙제로·링크) → 검색 없이
    if seeded:
        print(f"  이미 가진 멜론 번호로 매칭: {len(seeded)}팀 (트랙제로 연관 아티스트·링크)")
    for n, m in matches.items():          # 날짜 기록 전의 '못 찾음'은 오늘로만 적고 30일 뒤부터 재시도 (한꺼번에 몰리지 않게)
        if m is None and n not in attempts:
            attempts[n] = today
    todo = [n for n in dict.fromkeys(names) if n and due_for_search(n, matches, attempts, today, misses)][:limit]
    en = _en_names() if todo else {}
    _save_search_state(matches, attempts, misses)          # 이미 가진 번호 매칭·날짜 보정부터 남김
    try:
        seen = set(json.loads(STATE.read_text(encoding="utf-8")))
    except (OSError, json.JSONDecodeError):
        seen = set()
    out = {"path": None, "rows": [], "fetched": set(), "seen": seen}

    def want(ms):
        """아직 안 받은 유효한 번호 (이번 실행에서 이미 시도한 번호도 빼서 두 번 안 받음)."""
        return list(dict.fromkeys(m["id"] for m in ms if m and valid_melon_id(m["id"])
                                  and m["id"] not in out["seen"] and m["id"] not in out["fetched"]))

    listed = [matches.get(n) for n in dict.fromkeys(names)]     # 명단 순서가 먼저 (0순위 = 후보 점검 b 팀)
    filler = want([*listed, *matches.values()])                 # 검색 없이 받을 번호 — 검색 묶음 사이사이에 끼워 받음
    endpoints, first = search_start_plan(recent_events())
    reset_search_status(endpoints)
    if first < BATCH or endpoints != list(SEARCH_ENDPOINTS):
        print(f"  막힘·확인 직후 실행 → 첫 묶음 {first}개 · 검색 종류 {', '.join(endpoints)}", flush=True)
    steps = [todo[:first]] + [todo[k:k + BATCH] for k in range(first, len(todo), BATCH)] if todo else []
    done = 0
    for step in steps:   # 검색 한 묶음 → 그 묶음에서 찾은 번호 프로필 (+ 아는 번호 몇 개) — 쉬는 시간 없이 검색 속도가 내려감
        while filler and recent_search_count(recent_events(), datetime.now(KST)) >= PACE_SOFT_LIMIT:
            # 막힘 선(150~190) 근처 → 검색 대신 아는 번호 프로필부터 (쉬지 않음. 아는 번호가 없으면 검색은 그대로)
            fill, filler = filler[:SAVE_EVERY], filler[SAVE_EVERY:]
            print(f"  직전 {PACE_WINDOW_MIN}분 검색 {PACE_SOFT_LIMIT}회 넘음 → 아는 번호 프로필 {len(fill)}개 먼저", flush=True)
            _fetch_and_save(fill, matches, out)
        _search_and_match(step, matches, attempts, misses, today, en)
        done += len(step)
        if done % SEARCH_SAVE_EVERY < len(step) or search_blocked() or done == len(todo):
            _save_search_state(matches, attempts, misses)
            print(f"  검색 {done}/{len(todo)} ({datetime.now(KST):%H:%M:%S})", flush=True)
        fill, filler = filler[:PROFILE_FILL_PER_STEP], filler[PROFILE_FILL_PER_STEP:]
        _fetch_and_save(want([matches.get(n) for n in step]) + [i for i in fill if i not in out["fetched"]], matches, out)
        if search_blocked():
            break
    _save_search_state(matches, attempts, misses)
    rest = want([*listed, *matches.values()])                   # 남은 번호 (막혀서 멈췄으면 아는 번호만)
    room = max(0, MAX_PROFILES_PER_RUN - len(out["fetched"]))   # 한 번 실행이 너무 길어지지 않게 (남은 팀은 다음 실행에)
    for k in range(0, min(len(rest), room), SAVE_EVERY):
        _fetch_and_save(rest[k:min(k + SAVE_EVERY, room)], matches, out)
    return out["path"], len(todo), len(out["rows"])


def _fetch_and_save(ids, matches, out):
    """번호 묶음 프로필 받기 → 이번 실행 파일 하나에 모아 저장, 받은 번호 상태 갱신 (그 자리에서 out 을 고침)."""
    ids = [i for i in dict.fromkeys(ids) if i not in out["fetched"]]
    if not ids:
        return
    out["fetched"].update(ids)
    now = datetime.now(KST).replace(microsecond=0)
    pages = fetch_profiles(ids)
    cards = {str(m["id"]): m.get("desc", "") for m in matches.values() if isinstance(m, dict) and m.get("id")}
    rows = [fill_from_card(r, cards.get(r["artist_source_id"]))   # 빈 국적·장르는 검색 결과 카드 글로
            for r in (to_row(i, parse_melon_artist(pages.get(i, {})), now.isoformat()) for i in ids) if r]
    if not rows:
        return
    out["rows"].extend(rows)
    out["path"] = write_csv(out["rows"], RAW_DIR, f"{now:%Y-%m-%d}", path=out["path"])
    record_genre_seen(rows)
    out["seen"] |= {r["artist_source_id"] for r in rows}
    STATE.write_text(json.dumps(sorted(out["seen"])), encoding="utf-8")


# ---------- --refresh: 관찰 목록 팬 수 다시 받기 ----------

def watch_ids(audit_keys, top_keys, winner_keys, team_ids):
    """관찰 목록 팀 키 → 멜론 번호 (후보 점검 b → 오늘 후보 상위 → 정답 팀 순, 겹치지 않게)."""
    out = []
    for key in [*audit_keys, *top_keys, *winner_keys]:
        out.extend(team_ids.get(key, []))
    return list(dict.fromkeys(i for i in out if i))


def last_fetched(profile_rows, refreshed):
    """멜론 번호 → 마지막으로 받은 날 (원본 프로필 파일의 수집일과 profile_refreshed.json 중 늦은 날)."""
    last = {}
    for r in profile_rows:
        i, at = r.get("artist_source_id", ""), (r.get("collected_at") or "")[:10]
        if i and at and at > last.get(i, ""):
            last[i] = at
    for i, d in (refreshed or {}).items():
        if d > last.get(i, ""):
            last[i] = d
    return last


def due_for_refresh(ids, last, today, days=REFRESH_DAYS):
    """한 번이라도 받은 번호 중 마지막으로 받은 지 days 일 이상 지난 것 (한 번도 안 받은 번호는 일반 수집이 맡음)."""
    limit = (datetime.fromisoformat(today) - timedelta(days=days)).date().isoformat()
    return [i for i in ids if i in last and last[i] <= limit]


def refresh_profiles(ids, fetch=None, out_dir=RAW_DIR, state_path=REFRESH_STATE, today=None, now=None):
    """SAVE_EVERY 팀마다 저장하고 profile_refreshed.json 을 갱신한다 (끊겨도 받은 만큼 남게). 받은 팀 수를 돌려준다.
    장르 처음 본 날은 state_path 와 같은 폴더의 genre_first_seen.json 에 (기본값이면 GENRE_SEEN_STATE)."""
    fetch = fetch or fetch_profiles
    genre_path = GENRE_SEEN_STATE if Path(state_path) == REFRESH_STATE else Path(state_path).parent / GENRE_SEEN_STATE.name
    state = _load_json(state_path, {})
    total = 0
    for k in range(0, len(ids), SAVE_EVERY):
        chunk = ids[k:k + SAVE_EVERY]
        stamp = now or datetime.now(KST).replace(microsecond=0).isoformat()
        day = today or stamp[:10]
        pages = fetch(chunk)
        rows = [r for r in (to_row(i, parse_melon_artist(pages.get(i, {})), stamp) for i in chunk) if r]
        if not rows:
            continue
        write_csv(rows, out_dir, day)
        record_genre_seen(rows, genre_path)
        state.update({r["artist_source_id"]: day for r in rows})
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state_path.write_text(json.dumps(state, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
        total += len(rows)
    return total


def _profile_rows():
    rows = []
    for f in sorted(glob.glob(str(RAW_DIR / "raw_artist_profile_*_melon*.csv"))):
        with open(f, encoding="utf-8") as fh:
            rows.extend(csv.DictReader(fh))
    return rows


def _team_melon_ids():
    """팀 키 → 멜론 번호: 랩 데이터 links.csv 의 멜론 주소 + 이름 검색 결과(outcome_melon_match.json)."""
    import melon_names as mn
    out = {}
    for r in mn._csv(LAB_DIR / "links.csv"):
        m = MELON_ID_IN_URL.search(r.get("url", "")) if r.get("platform") == "melon" else None
        if m:
            out.setdefault(r["team_key"], []).append(m.group(1))
    matches = _load_json(MATCH_STATE, {})
    for t in mn._csv(LAB_DIR / "teams.csv"):
        m = matches.get((t.get("display_name") or "").strip())
        if isinstance(m, dict) and valid_melon_id(m.get("id", "")):
            out.setdefault(t["team_key"], []).append(str(m["id"]))
    return {k: list(dict.fromkeys(v)) for k, v in out.items()}


def collect_refresh(limit=REFRESH_LIMIT, days=REFRESH_DAYS, today=None):
    import melon_names as mn
    today = today or f"{datetime.now(KST):%Y-%m-%d}"
    snapshot = mn._csv(mn.latest_snapshot())
    top = [r["team_key"] for r in sorted(snapshot, key=lambda r: -float(r.get("score") or 0))[:mn.SNAPSHOT_TOP]]
    winners = [o["team_key"] for o in mn._csv(LAB_DIR / "outcomes.csv") if str(o.get("counted", "")).lower() == "true"]
    audit = mn.audit_priority(mn._csv(mn.latest_audit()))
    ids = watch_ids(audit, top, winners, _team_melon_ids())
    due = due_for_refresh(ids, last_fetched(_profile_rows(), _load_json(REFRESH_STATE, {})), today, days)[:limit]
    n = refresh_profiles(due) if due else 0
    return len(ids), len(due), n


def main(argv):
    ap = argparse.ArgumentParser(description="멜론 아티스트 메타데이터 수집 (aside 브라우저)")
    ap.add_argument("--refresh", action="store_true", help="관찰 목록 팬 수 다시 받기 (마지막으로 받은 지 --refresh-days 지난 것만)")
    ap.add_argument("--refresh-days", type=int, default=REFRESH_DAYS)
    ap.add_argument("--limit", type=int, default=DEFAULT_LIMIT)
    ap.add_argument("--from-outcomes", action="store_true", help="정답 명단 팀을 멜론에서 찾아 프로필 받기 (백테스트용)")
    ap.add_argument("--names-file", help="한 줄에 팀 이름 하나 — 멜론에서 찾아 프로필 받기 (후보 팀 유명도 판별용)")
    ap.add_argument("--ids-file", help="한 줄에 멜론 아티스트 번호 하나 — 그 프로필을 다시 받기 (예: 본인 음반 첫 발매일 재수집)")
    ap.add_argument("--rematch-misses", action="store_true", help="이름 불일치로 남은 이름을 저장된 후보 + 영문 활동명으로 다시 맞추기 (멜론 요청 없음)")
    ap.add_argument("--probe", action="store_true", help="검색 페이지가 막혔나 확인만 (열림 0 · 막힘 3 · aside 실패 1)")
    args = ap.parse_args(argv)
    if args.probe:
        try:
            open_eps = probe_search()
        except (RuntimeError, subprocess.TimeoutExpired, json.JSONDecodeError) as e:
            print(f"⚠️ 멜론 검색 확인 실패(aside): {str(e)[:80]}")
            return 1
        print(f"멜론 검색 페이지 열림: {', '.join(open_eps) or '없음(막힘)'}")
        return 0 if open_eps else EXIT_BLOCKED
    try:
        with melon_lock(wait=False):
            return _run(args)
    except MelonBusy:
        print("  다른 멜론 수집기가 돌고 있어 끝나길 기다림 (상태 파일을 서로 덮어쓰지 않게)", flush=True)
        with melon_lock():
            return _run(args)


def _run(args):
    if args.rematch_misses:
        matches, misses, fixed = rematch_misses(_load_json(MATCH_STATE, {}), _load_json(MISSES_STATE, {}), _en_names())
        _save_search_state(matches, _load_json(ATTEMPTS_STATE, {}), misses)
        print(f"✅ 영문 활동명으로 다시 맞춤: {len(fixed)}개 ({', '.join(fixed[:10])}{' …' if len(fixed) > 10 else ''})")
        return 0
    if args.ids_file:
        ids = [x.strip() for x in Path(args.ids_file).read_text(encoding="utf-8").splitlines() if x.strip().isdigit()]
        try:
            n_rows = refresh_profiles(ids)
        except (RuntimeError, subprocess.TimeoutExpired, json.JSONDecodeError) as e:
            print(f"⚠️ 번호 목록 프로필 다시 받기 실패: {e}")
            return 1
        print(f"✅ 번호 목록 프로필 다시 받기: {len(ids)}개 → {n_rows}행")
        return 0
    if args.refresh:
        try:
            n_watch, n_due, n_rows = collect_refresh(min(args.limit, REFRESH_LIMIT) if args.limit != DEFAULT_LIMIT else REFRESH_LIMIT,
                                                     args.refresh_days)
        except (RuntimeError, subprocess.TimeoutExpired, json.JSONDecodeError) as e:
            print(f"⚠️ 멜론 팬 수 다시 받기 실패: {e}")
            return 1
        print(f"✅ 멜론 팬 수 다시 받기: 관찰 목록 번호 {n_watch}개 · {args.refresh_days}일 지난 것 {n_due}개 → {n_rows}행")
        return 0
    try:
        if args.names_file:
            names = [n.strip() for n in Path(args.names_file).read_text(encoding="utf-8").splitlines() if n.strip()]
            path, n_ids, n_rows = collect_from_outcomes(args.limit, names)
        else:
            path, n_ids, n_rows = (collect_from_outcomes if args.from_outcomes else collect)(args.limit)
    except (RuntimeError, subprocess.TimeoutExpired, json.JSONDecodeError) as e:
        print(f"⚠️ 아티스트 프로필 수집 실패: {e}")
        return 1
    print(f"✅ 아티스트 프로필: 대상 {n_ids}명 → {n_rows}행" + (f" → {path}" if path else ""))
    if search_blocked():
        print("⚠️ 멜론 검색 페이지가 막혀 검색을 중간에 멈춤 (받은 번호의 프로필은 받음) — 종료 코드 3")
        return EXIT_BLOCKED
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

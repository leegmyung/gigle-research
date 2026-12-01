"""유튜브 채널 검색으로 팀 공식 채널 찾기 → data/raw/state/yt_search.json (비공개 상태)

    python3 scripts/yt_channel_search.py                  # 하루 최대 20번 검색 (2,000단위 + 확인 몇 단위)
    python3 scripts/yt_channel_search.py --max-searches 5

- 대상: 오늘 후보 상위 300(coverage_targets) 중 바로 듣기도 유튜브 링크도 없는 팀. 짧은 이름·흔한 낱말은 동명 위험이라 안 찾음.
  한 번 찾은 팀(찾았든 못 찾았든)은 RECHECK_DAYS 동안 다시 찾지 않는다.
- search.list(type=channel, 100단위)는 비싸서 하루 max_searches(기본 20)번까지만.
- 고르기(보수적, 2026-11-28 시험 10팀 정답지 = tests/test_yt_channel_search.py):
  채널 이름을 조각(괄호 안·한글/영문 덩어리, 'official'·'- Topic' 뗌)으로 나눠 팀 이름·별칭(연결표 영문 표기)과 키가 같으면 후보.
  공식(Topic 아닌) 후보가 하나면 그것. 여럿이면 최신 영상 5개 제목에 팀 이름이나 음악 낱말(MV·Live·Session…)이 있는
  채널이 딱 하나일 때만. 공식 후보가 없고 유튜브 자동 'Topic' 채널이 딱 하나이면서 그 채널 최신 영상 제목이 우리 발매 기록
  (raw_kr_release) 제목과 겹치면 그것(topic=true, verified=true). Topic 은 동명 위험이 커서(2026-11-28 '허재혁 - Topic') 겹침 필수.
- 결과는 collect_yt_channels 가 '채널 주소 후보'(출처 yt_search)로 받아 아바타·최신 영상을 받는다.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Set, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import collect_musicbrainz  # noqa: E402
import collect_videos as cv  # noqa: E402
import coverage_targets  # noqa: E402
from normalize import artist_key  # noqa: E402
from preview_match import name_keys, titles_overlap  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
STATE_FILE = ROOT / "data" / "raw" / "state" / "yt_search.json"
XREF_FILE = ROOT / "data" / "raw" / "state" / "artist_xref.json"
DATA_DIR = ROOT / "docs" / "lab" / "data"
COST_SEARCH = 100
RELEASE_KEY_MIN = 3          # 영상 제목 안에 든 발매곡 제목 키 최소 길이 (짧은 낱말 우연 겹침 막기)
BLOCKED_STATUS = (403, 429)   # 너무 많은 요청·하루 한도 — 그 회차는 멈추고 받은 데까지 저장 (쉬지 않음)
DEFAULT_MAX_SEARCHES = 20
MAX_RANK = 300
RECHECK_DAYS = 90
SEARCH_RESULTS = 5
VERIFY_LATEST = 5
TOPIC_SUFFIX = re.compile(r"\s*-\s*topic\s*$", re.I)
NOISE_WORDS = re.compile(r"\b(?:official|offical|channel|youtube)\b|오피셜|공식|채널", re.I)
PARENS = re.compile(r"[\(\[（【]([^\)\]）】]*)[\)\]）】]")
SCRIPT_RUN = re.compile(r"[가-힣ㄱ-ㅎㅏ-ㅣ][가-힣ㄱ-ㅎㅏ-ㅣ0-9\s]*|[A-Za-z][A-Za-z0-9\s.&'!-]*")
# 두 번째 근거용 음악 낱말 — 'live' 하나만으로는 안 됨('NOW LIVE'·'Long Live' 같은 오연결이 있었음, 2026-12-01)
STRICT_MUSIC_WORDS = re.compile(r"\bm/?v\b|music video|뮤직\s?비디오|official\s*(?:audio|video|mv|music|lyric|visuali[sz]er)|"
                                r"lyric video|가사|visuali[sz]er|live\s*(?:clip|session|ver|at |in |@)|라이브\s*클립|"
                                r"[\(\[]live[\)\]]|\bsession\b|세션|full\s*(?:ep|album)|\bteaser\b", re.I)
MUSIC_WORDS = re.compile(r"\bm/?v\b|music video|official (?:audio|video)|\blive\b|session|라이브|세션|lyric|visuali[sz]er", re.I)


def channel_name_keys(title: str) -> Tuple[Set[str], bool]:
    """채널 이름 → (이름 키 조각 집합, Topic 채널인지). 조각: 전체·괄호 밖·괄호 안·한글 덩어리·영문 덩어리."""
    topic = bool(TOPIC_SUFFIX.search(title or ""))
    base = NOISE_WORDS.sub(" ", TOPIC_SUFFIX.sub("", title or ""))
    pieces = [base, PARENS.sub(" ", base)] + PARENS.findall(base)
    pieces += [m.group(0) for p in list(pieces) for m in SCRIPT_RUN.finditer(p)]
    return {k for k in (artist_key(p) for p in pieces) if k}, topic


def _music_like(titles: List[str], keys: Set[str]) -> bool:
    return any(MUSIC_WORDS.search(t) or any(k in artist_key(t) for k in keys if len(k) >= 3) for t in titles)


def second_evidence(names: Iterable[str], refs: Optional[Dict[str, List[str]]], about: str, titles: Iterable[str],
                    our_titles: Iterable[str] = ()) -> str:
    """이름 같은 채널을 그 팀 채널로 받아들일 두 번째 근거 (없으면 ''). 틀린 값보다 빈칸 — 근거가 없으면 '연결 애매'로 보류.
    1) 채널 소개에 우리 연결표(links.csv)의 팀 인스타 계정·멜론·스포티파이·벅스 번호가 적힘
    2) 최신 영상 제목 하나에 팀 이름과 음악 낱말(MV·Official Audio·Live Clip·Session…)이 함께 있음
    3) 최신 영상 제목이 우리 발매 기록(raw_kr_release)의 그 팀 곡 제목과 겹침 (Topic 채널 확인과 같은 규칙)"""
    text = (about or "").lower()
    labels = {"instagram": "인스타", "melon": "멜론", "spotify": "스포티파이", "bugs": "벅스"}
    for kind, values in (refs or {}).items():
        for v in values or []:
            v = str(v).strip().lower().lstrip("@")
            if len(v) >= 4 and (re.search(rf"(?<![a-z0-9_.]){re.escape(v)}(?![a-z0-9_])", text) if kind == "instagram" else v in text):
                return f"채널 소개에 팀 {labels.get(kind, kind)} {'@' if kind == 'instagram' else ''}{v}"
    keys = {k for k in name_keys(list(names)) if len(k) >= 2}
    for title in titles or []:
        if STRICT_MUSIC_WORDS.search(title or "") and any(k in artist_key(title) for k in keys):
            return f"영상 제목에 팀 이름+음악 낱말: {title[:40]}"
    ours, titles = list(our_titles or []), list(titles or [])
    rel = {k for k in (artist_key(o) for o in ours) if len(k) >= RELEASE_KEY_MIN}
    if titles_overlap(ours, titles) or any(k in artist_key(vt) for vt in titles for k in rel):
        return "영상 제목이 우리 발매 기록 곡 제목과 겹침"
    return ""


def _about(client, channel_id: str) -> str:
    """채널 소개(설명) — channels.list snippet 1단위. 못 받으면 ''."""
    try:
        items = client.get("channels", {"part": "snippet", "id": channel_id}, cv.COST_LIST).get("items") or []
    except cv.YouTubeError:
        return ""
    return ((items[0].get("snippet") or {}).get("description") or "") if items else ""


def _judge(entry: dict, names: List[str], refs: Optional[Dict[str, List[str]]], about: str, titles: List[str],
           our_titles: Iterable[str] = ()) -> dict:
    """검색으로 고른 채널 항목에 근거(evidence) 또는 보류(pending·why)를 붙인 새 항목."""
    out = {k: v for k, v in entry.items() if k not in ("evidence", "pending", "why")}
    if entry.get("topic"):                                  # Topic 은 발매곡 제목 겹침(verified)이 이미 두 번째 근거
        return {**out, "evidence": "발매곡 제목 겹침(Topic)"} if entry.get("verified") else out
    ev = second_evidence(names, refs, about, titles, our_titles)
    if ev:
        return {**out, "evidence": ev}
    return {**out, "pending": True, "why": "이름만 같음 — 채널 소개에 팀 계정 없고, 팀 이름+음악 낱말이 함께 든 영상 제목 없음"}


def recheck(state: Dict[str, dict], names: Dict[str, List[str]], refs: Dict[str, Dict[str, List[str]]],
            about: Dict[str, str], titles: Dict[str, List[str]], blocked: Iterable[Tuple[str, str]] = (),
            releases: Optional[Dict[str, List[str]]] = None) -> Tuple[Dict[str, dict], dict]:
    """이미 붙인 검색 채널 전체를 같은 기준으로 다시 본다. 막은 채널(link_blocklist)은 '막음'으로만 센다.
    (새 상태, {checked, kept, pending, blocked})"""
    blocked = set(blocked)
    out, counts = dict(state), {"checked": 0, "kept": 0, "pending": 0, "blocked": 0}
    for team, e in state.items():
        cid = (e or {}).get("channel_id") or ""
        if not cid or ((e or {}).get("topic") and not (e or {}).get("verified")):
            continue
        counts["checked"] += 1
        if (team, cid) in blocked:
            counts["blocked"] += 1
            continue
        out[team] = _judge(e, names.get(team) or [e.get("title") or team], refs.get(team), about.get(cid, ""), titles.get(cid, []),
                           (releases or {}).get(team, []))
        counts["pending" if out[team].get("pending") else "kept"] += 1
    return out, counts


def choose_channel(names: List[str], results: List[dict], latest_titles: Callable[[str], List[str]],
                   our_titles: Iterable[str] = ()) -> Optional[dict]:
    """검색 결과 [{id, title}] → {id, title, topic[, verified]} 또는 None (규칙은 모듈 설명).
    Topic 채널은 동명 위험이 커서 우리 발매 기록 제목(our_titles)이 그 채널 최신 영상 제목과 겹칠 때만 (verified=True)."""
    want = name_keys(names)
    official, topic = [], []
    for r in results:
        keys, is_topic = channel_name_keys(r.get("title") or "")
        if keys & want:
            (topic if is_topic else official).append(r)
    if len(official) > 1:
        official = [r for r in official if _music_like(latest_titles(r["id"]), want)]
    if len(official) == 1:
        return {"id": official[0]["id"], "title": official[0]["title"], "topic": False}
    ours = list(our_titles)
    if not official and len(topic) == 1 and ours and titles_overlap(ours, latest_titles(topic[0]["id"])):
        return {"id": topic[0]["id"], "title": topic[0]["title"], "topic": True, "verified": True}
    return None


def _fresh(entry: Optional[dict], today: date) -> bool:
    try:
        return today - date.fromisoformat((entry or {}).get("checked") or "") < timedelta(days=RECHECK_DAYS)
    except ValueError:
        return False


def _latest_titles(client) -> Callable[[str], List[str]]:
    def fetch(channel_id: str) -> List[str]:
        uploads = "UU" + channel_id[2:]                     # 업로드 목록 = 채널 번호의 UC → UU (요청 0)
        try:
            body = client.get("playlistItems", {"part": "snippet", "playlistId": uploads,
                                                "maxResults": VERIFY_LATEST}, cv.COST_LIST)
        except cv.YouTubeError:
            return []
        return [(i.get("snippet") or {}).get("title") or "" for i in body.get("items") or []]
    return fetch


MAX_EN_TERMS = 1      # 한글 이름으로 못 찾으면 영문 활동명(en_names.py)으로 한 번 더 (하루 상한 안에서)


def _search(client, term: str) -> List[dict]:
    body = client.get("search", {"part": "snippet", "type": "channel", "q": term, "regionCode": "KR",
                                 "relevanceLanguage": "ko", "maxResults": SEARCH_RESULTS}, COST_SEARCH)
    return [{"id": (i.get("snippet") or {}).get("channelId") or "", "title": (i.get("snippet") or {}).get("channelTitle") or ""}
            for i in body.get("items") or []]


def _entry(picked: Optional[dict], today: date, terms: List[str]) -> dict:
    entry = {"checked": today.isoformat(), "channel_id": picked["id"] if picked else "", "terms": terms}
    if picked:
        entry.update(title=picked["title"], topic=picked["topic"])
        if picked.get("verified"):
            entry["verified"] = True
    return entry


def _terms(name: str, en: List[str], prev: Optional[dict], today: date) -> List[str]:
    """이번에 찾을 검색어(동명 위험이 적은 이름만). RECHECK_DAYS 안이면 못 찾은 팀의 아직 안 써 본 검색어만."""
    terms = ([name] if collect_musicbrainz.searchable(name) else [])
    terms += [e for e in en if e != name and collect_musicbrainz.searchable(e)][:MAX_EN_TERMS]
    if not _fresh(prev, today):
        return terms
    if (prev or {}).get("channel_id"):
        return []
    tried = (prev or {}).get("terms") or [name]
    return [t for t in terms if t not in tried]


def run(targets: List[dict], aliases: Dict[str, List[str]], state: Dict[str, dict], client, today: date,
        max_searches: int = DEFAULT_MAX_SEARCHES, max_rank: int = MAX_RANK, skip: Set[str] = frozenset(),
        releases: Optional[Dict[str, List[str]]] = None, en_names: Optional[Dict[str, List[str]]] = None,
        refs: Optional[Dict[str, Dict[str, List[str]]]] = None) -> Dict[str, dict]:
    out, searched, en_names = dict(state), 0, en_names or {}
    for t in targets:
        key, name, rank = t.get("team_key") or "", t.get("display_name") or "", t.get("rank")
        if not key or not rank or rank > max_rank or key in skip:
            continue
        en = en_names.get(key, [])
        prev = out.get(key)
        todo = _terms(name, en, prev, today)
        if not todo:
            continue
        names = [name] + [a for a in aliases.get(key, []) if a != name] + en
        tried = list((prev or {}).get("terms") or []) if _fresh(prev, today) else []
        picked, blocked = None, False
        for term in todo:
            if searched >= max_searches or not client.quota.can(COST_SEARCH):
                break
            try:
                results = _search(client, term)
            except cv.QuotaExceeded:
                break
            except cv.YouTubeError as e:
                if e.status not in BLOCKED_STATUS:
                    raise
                blocked = True                      # 429·403(한도): 이 팀은 '못 찾음'으로 적지 않고 회차를 멈춘다
                break
            searched += 1
            tried.append(term)
            try:
                picked = choose_channel(names, [r for r in results if r["id"]], _latest_titles(client),
                                        (releases or {}).get(key, []))
            except cv.QuotaExceeded:
                picked = None
            except cv.YouTubeError as e:
                if e.status not in BLOCKED_STATUS:
                    raise
                picked, blocked = None, True
            if picked or blocked:
                break
        if blocked:
            break
        if tried and tried != list((prev or {}).get("terms") or []):
            entry = _entry(picked, today, tried)
            if picked and not picked.get("topic"):
                try:
                    entry = _judge(entry, names, (refs or {}).get(key), _about(client, picked["id"]),
                                   _latest_titles(client)(picked["id"]), (releases or {}).get(key, []))
                except cv.QuotaExceeded:
                    entry = {**entry, "pending": True, "why": "한도에 닿아 두 번째 근거를 못 봄"}
            elif picked:
                entry = _judge(entry, names, None, "", [])
            out[key] = entry
        if searched >= max_searches:
            break
    return out


def _csv(path: Path) -> List[dict]:
    try:
        with open(path, encoding="utf-8") as f:
            return list(csv.DictReader(f))
    except OSError:
        return []


def _aliases(path: Path = XREF_FILE) -> Dict[str, List[str]]:
    try:
        return {a["artist_key"]: list(a.get("aliases") or []) for a in json.loads(path.read_text(encoding="utf-8"))}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


REF_PATTERNS = (("instagram", re.compile(r"instagram\.com/([A-Za-z0-9_.]+)")),
                ("melon", re.compile(r"melon\.com/artist/detail\.htm\?artistId=(\d+)")),
                ("spotify", re.compile(r"open\.spotify\.com/artist/([A-Za-z0-9]{22})")),
                ("bugs", re.compile(r"music\.bugs\.co\.kr/artist/(\d+)")))


def team_refs(links: Iterable[dict]) -> Dict[str, Dict[str, List[str]]]:
    """links.csv → 팀 → {instagram: [계정 소문자], melon: [번호], spotify: [번호], bugs: [번호]} (채널 소개 대조용)."""
    out: Dict[str, Dict[str, List[str]]] = {}
    for r in links:
        for kind, pat in REF_PATTERNS:
            m = pat.search(r.get("url") or "") if r.get("platform") == kind else None
            if m and r.get("team_key"):
                v = m.group(1).lower() if kind == "instagram" else m.group(1)
                vals = out.setdefault(r["team_key"], {}).setdefault(kind, [])
                if v not in vals:
                    vals.append(v)
    return out


def _abouts(client, channel_ids: List[str]) -> Dict[str, str]:
    """채널 소개를 50개씩 묶어 받기 (묶음마다 1단위)."""
    out: Dict[str, str] = {}
    for i in range(0, len(channel_ids), 50):
        body = client.get("channels", {"part": "snippet", "id": ",".join(channel_ids[i:i + 50]), "maxResults": 50}, cv.COST_LIST)
        for it in body.get("items") or []:
            out[it.get("id") or ""] = (it.get("snippet") or {}).get("description") or ""
    return out


def _stored_titles(raw_dir: Path) -> Dict[str, List[str]]:
    """collect_yt_channels 가 받아 둔 공식 채널 최신 영상 제목 (채널 번호 → 제목들)."""
    out: Dict[str, List[str]] = {}
    for path in sorted(raw_dir.glob("raw_video_*_channels.csv")):
        for r in _csv(path):
            t = r.get("title") or ""
            if r.get("channel_id") and t not in out.setdefault(r["channel_id"], []):
                out[r["channel_id"]].append(t)
    return out


def skip_keys(players: Iterable[dict], links: Iterable[dict], images: Iterable[dict] = (), photo_gaps: bool = False) -> Set[str]:
    """찾지 않을 팀. 기본 = 바로 듣기(players.csv)가 있거나 유튜브 링크가 있는 팀.
    photo_gaps = 사진(images.csv)이 있거나 유튜브 링크가 있는 팀 — 바로 듣기는 있지만 사진이 없는 팀도 채널 아바타를 찾는다."""
    have = {r["team_key"] for r in (images if photo_gaps else players)}
    return have | {r["team_key"] for r in links if r.get("platform") == "youtube"}


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="유튜브 채널 검색으로 팀 공식 채널 찾기 (하루 상한)")
    ap.add_argument("--max-searches", type=int, default=DEFAULT_MAX_SEARCHES)
    ap.add_argument("--photo-gaps", action="store_true", help="사진이 없는 팀 기준으로 찾기 (바로 듣기가 있어도)")
    ap.add_argument("--recheck", action="store_true", help="이미 붙인 검색 채널 전체를 두 번째 근거 기준으로 다시 보기 (검색 안 함)")
    args = ap.parse_args(argv)
    targets = coverage_targets.load_targets()
    if not targets:
        print("⏭ 대상 목록이 없어요 (먼저 .venv/bin/python scripts/coverage_targets.py)")
        return 0
    skip = skip_keys(_csv(DATA_DIR / "players.csv"), _csv(DATA_DIR / "links.csv"), _csv(DATA_DIR / "images.csv"),
                     photo_gaps=args.photo_gaps)
    env = cv.load_env(cv.ENV_FILE)
    budget = args.max_searches * (COST_SEARCH + 3 * cv.COST_LIST)
    try:
        client = cv.YouTubeClient(env.get("YOUTUBE_API_KEY"), quota=cv.Quota(budget))
    except cv.YouTubeError as e:
        print(f"❌ {e}", file=sys.stderr)
        return 1
    state = cv.load_state(STATE_FILE)
    before = len(state)
    links = _csv(DATA_DIR / "links.csv")
    if args.recheck:
        return _run_recheck(state, client, links, targets)
    import collect_itunes                                   # 발매 기록 제목 (Topic 채널 확인용)
    import en_names as en_mod                               # 영문 활동명 (검색 전용, scripts/en_names.py)
    en_state = en_mod.load()
    state = run(targets, _aliases(), state, client, date.today(), max_searches=args.max_searches, skip=skip,
                releases=collect_itunes._releases(), en_names={k: en_mod.names_for(en_state, k) for k in en_state},
                refs=team_refs(links))
    cv.save_state(STATE_FILE, state)
    found = sum(1 for v in state.values() if v.get("channel_id"))
    print(f"✅ 유튜브 채널 검색: 이번 {len(state) - before}팀 · 누적 {len(state)}팀 중 채널 찾음 {found} · 사용 {client.quota.used}/{budget}단위")
    return 0


def _run_recheck(state: Dict[str, dict], client, links: List[dict], targets: List[dict]) -> int:
    import en_names as en_mod
    en_state = en_mod.load()
    display = {t.get("team_key"): t.get("display_name") for t in targets}
    aliases = _aliases()
    names = {k: [display.get(k) or (e or {}).get("title") or k] + aliases.get(k, []) + en_mod.names_for(en_state, k)
             for k, e in state.items()}
    blocked = set()
    for b in json.loads((ROOT / "config" / "link_blocklist.json").read_text(encoding="utf-8")).get("blocked", []):
        m = re.search(r"channel/(UC[A-Za-z0-9_-]{22})", b.get("ref") or "") if b.get("platform") == "youtube" else None
        if m:
            blocked.add((b.get("team_key"), m.group(1)))
    ids = sorted({(e or {}).get("channel_id") for e in state.values() if (e or {}).get("channel_id")})
    try:
        about = _abouts(client, ids)
    except (cv.QuotaExceeded, cv.YouTubeError) as e:
        print(f"⏹ 채널 소개를 못 받아 다시 보기를 멈춤 ({e})")
        return 1
    import collect_itunes                                   # 발매 기록 제목
    new, counts = recheck(state, names, team_refs(links), about, _stored_titles(ROOT / "data" / "raw"), blocked,
                          releases=collect_itunes._releases())
    cv.save_state(STATE_FILE, new)
    print(f"✅ 검색 채널 다시 보기: 점검 {counts['checked']} · 유지 {counts['kept']} · 보류 {counts['pending']} · 막음 {counts['blocked']}"
          f" · 사용 {client.quota.used}단위")
    for k, e in sorted(new.items()):
        if e.get("pending"):
            print(f"  보류 {k}: {e.get('title')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

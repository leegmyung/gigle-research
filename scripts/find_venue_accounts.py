"""지방 공연장 인스타 계정 발굴 도우미 (손으로 돌림) → data/raw/review/venue_account_candidates_<날짜>.json (비공개)

    python3 scripts/find_venue_accounts.py --province 대전            # 그 시·도 도시들로 구글 검색 → 후보 확인
    python3 scripts/find_venue_accounts.py --province 전남 --check-only cafe_a,cafe_b   # 계정만 확인

- 왜: KOPIS·인디고는 등록 공연장·예매 공연 위주라 카페·라이브바·책방·복합문화공간의 작은 공연이 빠진다.
- 찾기(기본): 카카오맵 장소 검색('<도시> 라이브카페·라이브클럽·라이브바·재즈바·소극장·복합문화공간', 그 시·도 주소만)
  → 장소 상세에 걸린 인스타 계정. 주소·분류는 카카오맵 것을 그대로 남긴다.
- 찾기(--source search): aside 브라우저(aside repl)로 네이버(기본)·덕덕고에서 '<도시> 라이브 공연 site:instagram.com' 같은 검색 → 인스타 프로필 계정,
  게시물 주소만 나오면 그 게시물을 열어 주인 계정을 찾는다(구글은 여러 번 찾으면 로봇 확인 화면으로 막혀서 안 씀).
  인스타 안 검색은 로그인이 필요해서 쓰지 않는다(로그인·팔로우·좋아요 안 함).
- 확인: 로그인 없이 프로필(이름·소개글)과 최근 게시물 몇 개(og 캡션·날짜)를 읽어
  ① 공연장 같은 계정인지(venue_like) ② 최근 6개월 안에 공연 공지가 있는지(latest_show) 표시한다.
- 결과는 사람이 보고 config/insta_accounts.json(venue_showcase)·config/venues_kr.json 에 넣는다(자동으로 넣지 않음).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import date, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parent.parent
REVIEW_DIR = ROOT / "data" / "raw" / "review"
RECENT_DAYS = 183            # 최근 6개월
POSTS_TO_READ = 4
MAX_POSTS_PER_QUERY = 8      # 검색 한 번에 주인을 찾아볼 게시물 수
SEARCH_PAUSE_SEC = 8         # 검색 엔진이 로봇으로 보고 막지 않게 검색 사이 간격
NOT_PROFILE = {"p", "reel", "reels", "explore", "stories", "tv", "accounts", "about", "direct", "legal", "developer", "web"}
HANDLE = re.compile(r"^https?://(?:www\.)?instagram\.com/([A-Za-z0-9._]{2,30})(?:/|$|\?)")
SHOW_WORDS = re.compile(r"공연|라이브|\blive\b|티켓|예매|입장료|출연|라인업|line\s*-?up|버스킹|오픈\s*마이크|open\s*mic|콘서트|"
                        r"concert|연주회|음악회|gig|\bshow\b|쇼케이스", re.I)
VENUE_WORDS = re.compile(r"공연장|라이브\s*(?:바|카페|클럽|홀|하우스|펍)|카페|cafe|café|펍|\bpub\b|라운지|lounge|소극장|극장|"
                         r"theat(?:er|re)|책방|서점|book|문화\s*공간|복합\s*문화|아트\s*스페이스|홀\b|\bhall\b|클럽|\bclub\b|"
                         r"스테이지|\bstage\b|\bbar\b|재즈\s*바|live\s*house|라이브하우스|대관", re.I)
OG = re.compile(r"-\s*([A-Za-z0-9._]+)\s*-\s*([A-Z][a-z]+) (\d{1,2}), (\d{4}):\s*\"?(.*?)\"?\s*\.?$", re.S)
MONTHS = {m: i for i, m in enumerate(["January", "February", "March", "April", "May", "June", "July", "August",
                                      "September", "October", "November", "December"], start=1)}
CITIES = {
    "부산": ["부산"], "대구": ["대구"], "인천": ["인천"], "광주": ["광주광역시", "광주 동구", "광주 서구"], "대전": ["대전"], "울산": ["울산"], "세종": ["세종"],
    "경기": ["수원", "성남", "고양", "부천", "안양", "의정부", "파주"], "강원": ["춘천", "강릉", "원주", "속초"],
    "충북": ["청주", "충주", "제천"], "충남": ["천안", "아산", "공주", "홍성"], "전북": ["전주", "군산", "익산"],
    "전남": ["목포", "여수", "순천", "광양"], "경북": ["포항", "경주", "안동", "구미"], "경남": ["창원", "진주", "김해", "통영"],
    "제주": ["제주", "서귀포"],
}
KAKAO_QUERIES = ["{city} 라이브카페", "{city} 라이브클럽", "{city} 라이브바", "{city} 재즈바", "{city} 소극장",
                 "{city} 복합문화공간", "{city} 공연장"]
KAKAO_EXTRA_QUERIES = ["{city} 음악카페", "{city} 뮤직바", "{city} 펍", "{city} 북카페", "{city} LP바"]
QUERIES = ["{city} 라이브 공연 site:instagram.com", "{city} 라이브카페 site:instagram.com",
           "{city} 소극장 인디 공연 site:instagram.com", "{city} 복합문화공간 공연 site:instagram.com",
           "{city} 책방 공연 site:instagram.com", "{city} 라이브바 site:instagram.com"]
EXTRA_QUERIES = ["{city} 재즈바 라이브 site:instagram.com", "{city} 인디밴드 공연 카페 site:instagram.com",
                 "{city} 작은 공연 카페 site:instagram.com", "{city} 펍 밴드 공연 site:instagram.com",
                 "{city} 공연 라인업 site:instagram.com"]


def profile_handles(results: List[dict]) -> List[Tuple[str, str]]:
    """구글 결과 [{h: 주소, t: 글}] → [(계정, 글)] (프로필·게시물 주소의 계정, 처음 본 순서, 중복 없음)."""
    out, seen = [], set()
    for r in results:
        m = HANDLE.match(r.get("h") or "")
        if not m or m.group(1).lower() in NOT_PROFILE:
            continue
        h = m.group(1)
        if h.lower() not in seen:
            seen.add(h.lower())
            out.append((h, (r.get("t") or "").strip()))
    return out


POST = re.compile(r"^https?://(?:www\.)?instagram\.com/(?:p|reel|reels)/[A-Za-z0-9_-]+/?")


def post_links(results: List[dict]) -> List[str]:
    """검색 결과 중 주인 계정이 주소에 없는 게시물 주소(instagram.com/p/…, /reel/…) — 열어서 주인을 찾는다."""
    out = []
    for r in results:
        m = POST.match(r.get("h") or "")
        if m and m.group(0) not in out:
            out.append(m.group(0))
    return out


def owner_from_og(og: str) -> str:
    m = OG.search(og or "")
    return m.group(1) if m else ""


PROVINCE_ALIASES = {"서울특별시": "서울", "부산광역시": "부산", "대구광역시": "대구", "인천광역시": "인천", "광주광역시": "광주",
                    "대전광역시": "대전", "울산광역시": "울산", "세종특별자치시": "세종", "경기도": "경기", "강원특별자치도": "강원",
                    "강원도": "강원", "충청북도": "충북", "충청남도": "충남", "전북특별자치도": "전북", "전라북도": "전북",
                    "전라남도": "전남", "경상북도": "경북", "경상남도": "경남", "제주특별자치도": "제주"}
METRO = {"서울", "부산", "대구", "인천", "광주", "대전", "울산", "세종"}
MERGED_GJ_JN = "전남광주통합특별시"   # 카카오맵 주소 표기 (2026)


def province_of(address: str) -> Tuple[str, str]:
    """카카오맵 주소 → (시·도 줄임, 도시). 광역시·세종은 도시 = 시·도, 도는 다음 낱말의 '시·군'을 뗀 이름."""
    parts = (address or "").split()
    if not parts:
        return "", ""
    prov = PROVINCE_ALIASES.get(parts[0], parts[0])
    if prov == MERGED_GJ_JN and len(parts) >= 2:          # 새 표기: 구면 광주, 시·군이면 전남
        return ("광주", "광주") if parts[1].endswith("구") else ("전남", re.sub(r"(시|군)$", "", parts[1]))
    if prov in METRO or len(parts) < 2:
        return prov, prov
    return prov, re.sub(r"(시|군)$", "", parts[1])


def place_instagram(links: List[str]) -> str:
    """카카오맵 장소 상세의 링크들 → 인스타 계정 (프로필 주소만, 없으면 빈칸)."""
    hits = profile_handles([{"h": h} for h in links])
    return hits[0][0] if hits else ""


def is_show_post(caption: str) -> bool:
    return bool(SHOW_WORDS.search(caption or ""))


def latest_show(posts: List[dict], today: date, days: int = RECENT_DAYS) -> Optional[str]:
    """최근 days 일 안 공연 공지 글의 가장 최근 날짜 (없으면 None)."""
    since = (today - timedelta(days=days)).isoformat()
    dates = [p["date"] for p in posts if p.get("date") and p["date"] >= since and is_show_post(p.get("caption") or "")]
    return max(dates) if dates else None


def venue_like(name: str, bio: str) -> bool:
    """공연장(카페·바·책방·소극장·문화공간 포함) 계정으로 보이는지 — 이름·소개글에 공연장 낱말이 있어야 한다(밴드·사람 계정 거름)."""
    text = f"{name} {bio}"
    return bool(VENUE_WORDS.search(text))


def post_from_og(og: str) -> dict:
    m = OG.search(og or "")
    if not m or m.group(2) not in MONTHS:
        return {"date": "", "caption": ""}
    return {"date": f"{int(m.group(4)):04d}-{MONTHS[m.group(2)]:02d}-{int(m.group(3)):02d}", "caption": m.group(5).strip()}


SEARCH_JS = """
const t = await openTab('https://html.duckduckgo.com/html/?kl=kr-kr&q=' + encodeURIComponent(%(q)s)); await sleep(2500);
const r = await t.evaluate(() => [...document.querySelectorAll('a.result__a')].map(a => {
  let h = a.href; try { h = new URL(h).searchParams.get('uddg') || h; } catch (e) {}
  return { h, t: (a.closest('.result')?.innerText || a.innerText).slice(0, 240) }; }));
await closeTab(t);
console.log('RESULT ' + JSON.stringify(r));
"""

NAVER_JS = """
const t = await openTab('https://search.naver.com/search.naver?where=web&query=' + encodeURIComponent(%(q)s)); await sleep(2500);
const r = await t.evaluate(() => [...document.querySelectorAll('a[href*="instagram.com/"]')].map(a => ({
  h: a.href, t: (a.closest('li') || a.parentElement || a).innerText.slice(0, 240) })));
await closeTab(t);
console.log('RESULT ' + JSON.stringify(r));
"""

KAKAO_SEARCH_JS = """
const t = await openTab('https://map.kakao.com/?q=' + encodeURIComponent(%(q)s)); await sleep(3500);
const r = await t.evaluate(() => [...document.querySelectorAll('[id="info.search.place.list"] > li')].map(li => ({
  name: li.querySelector('.head_item .tit_name .link_name')?.innerText || '',
  cat: li.querySelector('.subcategory')?.innerText || '',
  addr: li.querySelector('.addr p')?.innerText || '',
  url: li.querySelector('a.moreview')?.href || '' })));
await closeTab(t);
console.log('RESULT ' + JSON.stringify(r));
"""

KAKAO_DETAIL_JS = """
const t = await openTab(%(url)s); await sleep(2500);
const links = await t.evaluate(() => [...document.querySelectorAll('a[href*="instagram.com"]')].map(a => a.href));
await closeTab(t);
console.log('RESULT ' + JSON.stringify({ links }));
"""

POST_JS = """
const t = await openTab(%(url)s); await sleep(2500);
const og = await t.evaluate(() => document.querySelector('meta[property="og:description"]')?.content || '');
await closeTab(t);
console.log('RESULT ' + JSON.stringify({ og }));
"""

PROFILE_JS = """
const t = await openTab('https://www.instagram.com/%(handle)s/'); await sleep(3500);
const prof = await t.evaluate(() => ({
  meta: document.querySelector('meta[name="description"]')?.content || '',
  title: document.title || '',
  gone: /isn't available|페이지를 사용할 수 없습니다/.test(document.body.innerText),
  links: [...new Set([...document.querySelectorAll('a[href*="/p/"],a[href*="/reel/"]')].map(a => a.getAttribute('href')))]
}));
const posts = [];
for (const h of prof.links.slice(0, %(n)d)) {
  await t.goto('https://www.instagram.com' + h); await sleep(2200);
  posts.push(await t.evaluate(() => document.querySelector('meta[property="og:description"]')?.content || ''));
}
await closeTab(t);
console.log('RESULT ' + JSON.stringify({...prof, posts}));
"""


def search(query: str, run, engine: str = "naver") -> List[dict]:
    """네이버(기본) 또는 덕덕고 검색. 구글·덕덕고는 연달아 수십 번 찾으면 로봇 확인 화면으로 막힘(2026-11-29) → 검색 사이 간격."""
    js = NAVER_JS if engine == "naver" else SEARCH_JS
    if engine == "naver":
        query = query.replace("site:instagram.com", "인스타그램")
    return run(js % {"q": json.dumps(query)}) or []


def resolve_post(url: str, run) -> Tuple[str, dict]:
    """게시물 주소 → (주인 계정, {date, caption})."""
    og = (run(POST_JS % {"url": json.dumps(url)}) or {}).get("og") or ""
    return owner_from_og(og), post_from_og(og)


def check_account(handle: str, run, today: date, n_posts: int = POSTS_TO_READ) -> dict:
    prof = run(PROFILE_JS % {"handle": handle, "n": n_posts}) or {}
    posts = [post_from_og(og) for og in prof.get("posts") or []]
    meta = prof.get("meta") or ""
    bio = meta.split("Instagram 계정:", 1)[-1] if "Instagram 계정:" in meta else meta
    name = (prof.get("title") or "").split("(@")[0].strip()
    return {"handle": handle, "name": name, "bio": bio.strip(" '\""), "gone": bool(prof.get("gone")),
            "followers": (re.search(r"팔로워 ([\d,.]+[천만]?)", meta) or [None, ""])[1],
            "posts": posts, "latest_show": latest_show(posts, today), "venue_like": venue_like(name, bio)}


def kakao_candidates(province: str, cities: List[str], known: set, run, pause: float,
                     queries: Optional[List[str]] = None) -> Dict[str, dict]:
    """카카오맵 장소 검색(그 시·도 주소만) → 장소 상세의 인스타 계정. 주소·분류·카카오맵 주소를 같이 남긴다."""
    places: Dict[str, dict] = {}
    for city in cities:
        for q in queries or KAKAO_QUERIES:
            time.sleep(pause)
            try:
                rows = run(KAKAO_SEARCH_JS % {"q": json.dumps(q.format(city=city))}) or []
            except RuntimeError as e:
                print(f"⚠️ 카카오맵 검색 실패: {q.format(city=city)} ({e})")
                continue
            for r in rows:
                prov, pcity = province_of(r.get("addr") or "")
                if prov == province and r.get("url"):
                    places.setdefault(r["url"], {**r, "province": prov, "city": pcity, "query": q.format(city=city)})
    found: Dict[str, dict] = {}
    for url, p in places.items():
        try:
            handle = place_instagram((run(KAKAO_DETAIL_JS % {"url": json.dumps(url)}) or {}).get("links") or [])
        except RuntimeError:
            continue
        if handle and handle.lower() not in known:
            found.setdefault(handle, {"query": p["query"], "snippet": f"{p['name']} · {p['cat']}",
                                      "kakao_name": p["name"], "kakao_category": p["cat"], "address": p["addr"],
                                      "province": p["province"], "city": p["city"], "kakao_url": url})
    print(f"  카카오맵 장소 {len(places)}곳 → 인스타 있는 곳 {len(found)}")
    return found


def main(argv: Optional[List[str]] = None) -> int:
    from collect_gigs import run_repl
    ap = argparse.ArgumentParser(description="지방 공연장 인스타 계정 발굴 (구글 → 프로필 확인)")
    ap.add_argument("--province", required=True, choices=sorted(CITIES))
    ap.add_argument("--check-only", help="쉼표로 나눈 계정만 확인")
    ap.add_argument("--skip", default="", help="이미 아는 계정(쉼표) — 확인 안 함")
    ap.add_argument("--posts", type=int, default=POSTS_TO_READ, help="계정마다 읽을 최근 게시물 수 (재확인은 10 안팎)")
    ap.add_argument("--tag", default="", help="결과 파일 이름 꼬리 (재확인 결과를 따로 저장)")
    ap.add_argument("--extra", action="store_true", help="기본 검색어 대신 추가 검색어(재즈바·버스킹·작은 공연…)로")
    ap.add_argument("--cities", help="쉼표로 나눈 도시 — 그 시·도 기본 도시 대신")
    ap.add_argument("--engine", choices=("naver", "ddg"), default="naver")
    ap.add_argument("--source", choices=("kakao", "search"), default="kakao",
                    help="kakao = 카카오맵 장소 검색 → 장소 상세의 인스타(기본) / search = 검색 엔진")
    ap.add_argument("--pause", type=float, default=SEARCH_PAUSE_SEC, help="검색 사이 쉬는 초 (로봇 확인 화면 방지)")
    args = ap.parse_args(argv)
    today = date.today()
    known = {h.strip().lower() for h in args.skip.split(",") if h.strip()}
    try:
        cfg = json.loads((ROOT / "config" / "insta_accounts.json").read_text(encoding="utf-8"))["accounts"]
        known |= {a["handle"].lower() for a in cfg}
    except (OSError, ValueError, KeyError):
        pass
    for prev in REVIEW_DIR.glob("venue_account_candidates_*.json"):     # 다른 시·도에서 이미 확인한 계정
        try:
            known |= {c["handle"].lower() for c in json.loads(prev.read_text(encoding="utf-8")) if c.get("handle")}
        except (OSError, ValueError, TypeError):
            pass
    found: Dict[str, dict] = {}
    if args.check_only:
        for h in args.check_only.split(","):
            found[h.strip()] = {"query": "", "snippet": ""}
    elif args.source == "kakao":
        cities = [c.strip() for c in args.cities.split(",")] if args.cities else CITIES[args.province]
        found = kakao_candidates(args.province, cities, known, run_repl, args.pause,
                                 KAKAO_EXTRA_QUERIES if args.extra else None)
    else:
        posts_seen = set()
        cities = [c.strip() for c in args.cities.split(",")] if args.cities else CITIES[args.province]
        for city in cities:
            for q in (EXTRA_QUERIES if args.extra else QUERIES):
                query = q.format(city=city)
                time.sleep(args.pause)
                try:
                    results = search(query, run_repl, args.engine)
                except RuntimeError as e:
                    print(f"⚠️ 검색 실패: {query} ({e})")
                    continue
                for h, snippet in profile_handles(results):
                    if h.lower() not in known:
                        found.setdefault(h, {"query": query, "snippet": snippet})
                for url in post_links(results)[:MAX_POSTS_PER_QUERY]:
                    if url in posts_seen:
                        continue
                    posts_seen.add(url)
                    try:
                        owner, post = resolve_post(url, run_repl)
                    except RuntimeError:
                        continue
                    if owner and owner.lower() not in known:
                        found.setdefault(owner, {"query": query, "snippet": f"{post['date']} {post['caption'][:120]}"})
    out = []
    for h, meta in found.items():
        try:
            out.append({**check_account(h, run_repl, today, args.posts), **meta})
        except RuntimeError as e:
            out.append({"handle": h, "error": str(e), **meta})
    path = REVIEW_DIR / f"venue_account_candidates_{today.isoformat()}_{args.province}{args.tag}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    ok = [c for c in out if c.get("venue_like") and c.get("latest_show")]
    print(f"✅ {args.province}: 후보 {len(out)}계정 · 공연장 같고 6개월 안 공연 공지 {len(ok)} → {path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

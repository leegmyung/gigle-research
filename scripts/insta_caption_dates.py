"""날짜 없는 공연장 인스타 라인업 글 보강 — 글을 다시 열어 캡션 전체에서 공연 날짜를 뽑는다
→ data/raw/state/insta_caption_dates.json (커밋 안 함). build_events.py 가 이 날짜로 빈 event_date 를 채운다.

    .venv/bin/python scripts/insta_caption_dates.py              # 하루 DAILY_LIMIT 개 (최근 글부터)
    .venv/bin/python scripts/insta_caption_dates.py --limit 10

왜: 공연장 라인업 글 9,114줄 중 4,714줄에 공연 날짜가 없다. 대부분 2026-11-27·28에 모은 줄로, 그때는 캡션 날짜 뽑기
(insta_lineup.gig_date, 11-29 추가)가 없어서 뒤에 80자로 잘린 제목으로만 채웠다. 캡션 전체는 원본에 남지 않아 글을 다시 연다.

- aside 브라우저(aside repl)로 글 주소를 열고 og:description(캡션)을 읽는다. 로그인·좋아요는 하지 않는다.
  페이지가 뜰 때까지만 기다리고 일부러 쉬지는 않는다(CLAUDE.md). 로그인 벽이 나오면 그날은 멈춘다.
- 날짜는 collect_insta 와 같은 규칙(insta_lineup.gig_date: 글 올린 날 30일 전~180일 뒤 안의 첫 날짜).
- 상태: {글 주소: {"event_date": "YYYY-MM-DD" 또는 "", "checked": 날짜}}, 캡션을 못 읽으면 {"missing": 횟수}
  (MAX_TRIES 번 못 읽으면 더 시도하지 않음 — 지워진 글 등).
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
STATE = RAW_DIR / "state" / "insta_caption_dates.json"
KST = timezone(timedelta(hours=9))
DAILY_LIMIT = 60
BATCH = 20                  # aside 한 번에 여는 글 수 (repl 제한 시간 150초 안)
MAX_TRIES = 2
PAGE_WAIT_MS = 8000         # og 태그가 뜰 때까지 기다리는 최대 시간 (뜨면 바로 다음 글)
INSTAGRAM = "https://www.instagram.com/"

JS = """
await (async () => {
  const urls = %(urls)s;
  const t = await openTab('about:blank');
  const posts = []; let wall = false;
  for (const u of urls) {
    await t.goto(u);
    let og = '';
    for (let waited = 0; waited < %(wait)d; waited += 250) {
      og = await t.evaluate(() => document.querySelector('meta[property="og:description"]')?.content || '');
      wall = await t.evaluate(() => location.pathname.startsWith('/accounts/login') || !!document.querySelector('input[name="username"]'));
      if (og || wall) break;
      await sleep(250);
    }
    if (wall) break;
    posts.push({ url: u, og });
  }
  await closeTab(t);
  console.log('RESULT ' + JSON.stringify({ login_wall: wall, posts }));
})();
"""


def _blank_lineup(r: dict) -> bool:
    return r.get("pick_label") == "venue_lineup" and not (r.get("event_date") or "").strip() and bool(r.get("url"))


def targets(rows: list, state: dict, limit: int = DAILY_LIMIT) -> list:
    """날짜 없는 라인업 글 중 아직 안 읽은 것 → [(주소, 글 날짜)] 최근 글부터 limit 개."""
    posts: dict = {}
    for r in rows:
        if not _blank_lineup(r):
            continue
        s = state.get(r["url"], {})
        if "event_date" in s or s.get("missing", 0) >= MAX_TRIES:
            continue
        posts.setdefault(r["url"], (r.get("published_at") or "")[:10])
    by_url = sorted(posts.items())
    return sorted(by_url, key=lambda x: x[1], reverse=True)[:limit]   # 최근 글부터, 같은 날이면 주소 순


def apply_result(state: dict, url: str, posted: str, og: str, today: str) -> dict:
    """캡션 하나를 읽은 결과를 넣은 새 상태 (원래 상태는 그대로)."""
    import insta_lineup
    from collect_insta import parse_og
    new = {**state}
    if not (og or "").strip():
        prev = state.get(url, {})
        new[url] = {"missing": prev.get("missing", 0) + 1, "checked": today}
        return new
    caption = parse_og(og)["caption"]
    try:
        posted_day = date.fromisoformat(posted)
    except ValueError:
        posted_day = date.fromisoformat(today)
    found = insta_lineup.gig_date(caption, posted_day)
    new[url] = {"event_date": found.isoformat() if found else "", "checked": today}
    return new


def fill_dates(rows: list, state: dict) -> list:
    """날짜 없는 라인업 행에 상태의 날짜를 채운 새 행 목록 (이미 날짜가 있는 행·다른 종류 행은 그대로)."""
    out = []
    for r in rows:
        found = (state.get(r.get("url", ""), {}) or {}).get("event_date") if _blank_lineup(r) else ""
        out.append({**r, "event_date": found} if found else r)
    return out


def batch_js(urls: list) -> str:
    bad = [u for u in urls if not u.startswith(INSTAGRAM)]
    if bad:
        raise ValueError(f"인스타 글 주소가 아님: {bad[:3]}")
    return JS % {"urls": json.dumps(urls, ensure_ascii=False), "wait": PAGE_WAIT_MS}


def load_state(path: Path = STATE) -> dict:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _press_rows(raw_dir: Path) -> list:
    rows: list = []
    for path in sorted(glob.glob(str(raw_dir / "raw_press_*.csv"))):
        with open(path, encoding="utf-8", newline="") as f:
            rows.extend(r for r in csv.DictReader(f) if r.get("pick_label") == "venue_lineup")
    return rows


def run(limit: int, raw_dir: Path = RAW_DIR, path: Path = STATE) -> dict:
    from collect_gigs import run_repl
    today = datetime.now(KST).date().isoformat()
    state = load_state(path)
    todo = targets(_press_rows(raw_dir), state, limit)
    counts = {"tried": 0, "dated": 0, "no_date": 0, "missing": 0, "login_wall": False}
    for start in range(0, len(todo), BATCH):
        chunk = dict(todo[start:start + BATCH])
        res = run_repl(batch_js(list(chunk)))
        for post in res.get("posts", []):
            state = apply_result(state, post["url"], chunk.get(post["url"], today), post.get("og", ""), today)
            s = state[post["url"]]
            counts["tried"] += 1
            key = "missing" if "missing" in s else ("dated" if s["event_date"] else "no_date")
            counts[key] += 1
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(state, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")   # 묶음마다 저장
        if res.get("login_wall"):
            counts["login_wall"] = True
            break
    counts["left"] = len(targets(_press_rows(raw_dir), state, 10 ** 6))
    return counts


def main(argv: Optional[list] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--limit", type=int, default=DAILY_LIMIT)
    args = ap.parse_args(argv)
    try:
        c = run(args.limit)
    except (RuntimeError, OSError) as err:
        print(f"⚠️ 인스타 캡션 날짜 보강 실패: {err}", file=sys.stderr)
        return 1
    print(f"인스타 캡션 날짜: 읽음 {c['tried']} · 날짜 찾음 {c['dated']} · 날짜 없음 {c['no_date']} · 못 읽음 {c['missing']}"
          f"{' · 로그인 벽으로 멈춤' if c['login_wall'] else ''} · 남은 글 {c['left']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

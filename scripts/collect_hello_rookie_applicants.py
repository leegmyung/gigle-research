"""EBS 헬로루키 '지난 응모작' 수집기 → data/raw/raw_kr_selection_<날짜>_hello_rookie_applicants.csv (후보 신호, 응모 단계)

- 왜: 놓친 정답 팀의 정답 전 흔적 중 하나가 헬로루키 응모였다(docs/early_traces_2026-11-29.md). 응모는 선정보다 앞선
  가장 이른 단계라 '선정·지원' 갈래의 약한 후보 신호(stage=applied)로 쓴다. 같은 프로그램 정답(hello_rookie·hello_rookie_year)은
  csv_schema.SAME_PROGRAM 으로 적중에서 뺀다.
- 어디서: https://www.ebs.co.kr/space/rookie/audition/lastlist (연도 selYear, 쪽 c.page, 쪽당 10개). robots.txt 가 전부 막아서
  aside 브라우저(aside repl)로 로그인 없이 보이는 목록만 읽는다(2026-11-29 사용자 승인 — 상업 용도 아님).
- 저장하는 것: 목록 카드에 보이는 팀 이름·곡 제목·응모일·장르·글 주소뿐. 음원·영상·썸네일·소개 글·연락처는 저장하지 않는다.
  공개 저장소에는 다른 출처처럼 팀 단위 신호(랩 데이터)만 올라간다 — 개인 이름 응모자도 다른 공연 출처의 솔로 음악가와 같게 다룬다.
- 발표일: 응모한 달(YYYY-MM) — 시점 규칙이 그달 마지막 날로 읽는다(목록이 공개되는 시점을 모르니 보수적으로).
- 갱신: 매달 1번 `.venv/bin/python scripts/collect_hello_rookie_applicants.py` (올해만, 이미 본 번호는 건너뜀).
  처음 한 번 `--all-years` 로 2008~올해 되짚기(목록이 있는 해만: 확인 2015·2018·2019·2022·2026).
"""
from __future__ import annotations

import argparse
import csv
import html
import json
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from collect_gigs import parse_repl_output  # noqa: E402
from csv_schema import TABLES  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
KST = timezone(timedelta(hours=9))
BASE = "https://www.ebs.co.kr"
LIST_PATH = "/space/rookie/audition/lastlist"
STATE = ROOT / "data" / "raw" / "state" / "hello_rookie_applicants.json"
COLUMNS = [f.name for f in TABLES["raw_kr_selection"]["fields"]]
BATCH = 25                 # aside 한 번에 넘길 쪽 수 (한 번 호출이 너무 길면 연결이 끊긴다)
MAX_PAGES = 400
REPL_TIMEOUT_SEC = 180
FIRST_YEAR = 2008

ITEM_ID = re.compile(r'href="/space/rookie/audition/lastlist/(\d+)"')
TIT = re.compile(r'class="tit">\s*(.*?)\s*</span>', re.S)
ARTIST = re.compile(r'class="artist">\s*(.*?)\s*</span>', re.S)
INFO = re.compile(r'class="add_info">\s*응모일\s*:\s*(\d{4})\.(\d{2})\.(\d{2})\s*(?:<br\s*/?>)?\s*(.*?)\s*</div>', re.S)
TAG = re.compile(r"<[^>]+>")


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(TAG.sub(" ", text or ""))).strip()


def parse_items(items):
    """목록 카드(li HTML) → [{id, artist, title, applied, genre, url}]. 팀 이름이나 응모일이 없으면 뺀다."""
    out = []
    for li in items:
        m_id, m_art, m_info = ITEM_ID.search(li), ARTIST.search(li), INFO.search(li)
        if not (m_id and m_art and m_info) or not _clean(m_art.group(1)):
            continue
        m_tit = TIT.search(li)
        y, mo, d, genre = m_info.groups()
        out.append({"id": m_id.group(1), "artist": _clean(m_art.group(1)), "title": _clean(m_tit.group(1)) if m_tit else "",
                    "applied": f"{y}-{mo}-{d}", "genre": _clean(genre),
                    "url": f"{BASE}{LIST_PATH}/{m_id.group(1)}"})
    return out


def to_rows(items, collected_at):
    """한 해에 같은 팀이 여러 번 응모하면 가장 이른 응모 한 행만 남기고 응모 횟수를 note 에 적는다(형식 검사: 같은 회차·팀 중복 금지)."""
    groups = {}
    for it in sorted(items, key=lambda x: x["applied"]):
        groups.setdefault((it["applied"][:4], re.sub(r"\s+", "", it["artist"]).lower()), []).append(it)
    rows = []
    for apps in groups.values():
        it = apps[0]
        note = f"응모일 {it['applied']}; 곡 '{it['title']}'" + (f"; 장르 {it['genre']}" if it["genre"] else "")
        if len(apps) > 1:
            note += f"; 그해 응모 {len(apps)}번"
        rows.append({"collected_at": collected_at, "source": "ebs", "collector": "aside",
                     "program": "hello_rookie_applicant", "round": it["applied"][:4], "stage": "applied",
                     "announced_at": it["applied"][:7], "artist_text": it["artist"], "url": it["url"], "note": note})
    return rows


def write_csv(rows, out_dir, day):
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"raw_kr_selection_{day}_hello_rookie_applicants.csv"
    if path.exists():   # 원본은 고치지 않는다
        path = out_dir / f"raw_kr_selection_{day}_hello_rookie_applicants_{datetime.now(KST):%H%M%S}.csv"
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    return path


def list_js(year, pages):
    """한 탭에서 그해 목록 여러 쪽을 fetch 로 받아 카드(li) HTML만 돌려준다."""
    return f"""await (async () => {{
  const pages = {json.dumps(list(pages))};
  const t = await openTab('{BASE}{LIST_PATH}'); await sleep(2500);
  const out = await t.evaluate(async (args) => {{
    const res = [];
    for (const p of args.pages) {{
      try {{
        const h = await (await fetch('{LIST_PATH}?c.page=' + p + '&initialYn=Y&searchCondition=artistName&selYear=' + args.year + '&status=1')).text();
        const d = new DOMParser().parseFromString(h, 'text/html');
        const items = [...d.querySelectorAll('a[href*="/audition/lastlist/"]')].map(a => (a.closest('li') || a).outerHTML);
        res.push({{page: p, items}});
      }} catch (e) {{ res.push({{page: p, error: String(e)}}); }}
    }}
    return res;
  }}, {{pages, year: {int(year)}}});
  await closeTab(t);
  console.log('RESULT ' + JSON.stringify(out));
}})();"""


def run_repl(code):
    proc = subprocess.run(["aside", "repl", "--json", code], capture_output=True, text=True, timeout=REPL_TIMEOUT_SEC)
    return parse_repl_output(proc.stdout)


def _load_state(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"seen": []}


def collect_year(year, state_path=STATE, batch=BATCH, max_pages=MAX_PAGES, run=None):
    """그해 목록을 1쪽부터 빈 쪽이 나올 때까지(또는 max_pages) 넘기며 아직 안 본 응모만 모은다. 상태(본 번호)를 저장한다."""
    run = run or run_repl
    state = _load_state(state_path)
    seen = set(state.get("seen", []))
    items, st, page, done, retried = [], {"pages": 0, "failed_pages": 0}, 1, False, set()
    while not done and page <= max_pages:
        nums = list(range(page, min(page + batch, max_pages + 1)))
        retry_from = None
        for res in sorted(run(list_js(year, nums)), key=lambda r: r["page"]):
            if res.get("error"):
                st["failed_pages"] += 1
                done = True
                break
            if not res.get("items"):          # 빠르게 여러 쪽을 받으면 가끔 빈 쪽이 온다 → 한 번 다시 읽고, 그래도 비면 끝
                if res["page"] in retried:
                    done = True
                else:
                    retried.add(res["page"])
                    retry_from = res["page"]
                break
            st["pages"] += 1
            for it in parse_items(res["items"]):
                if it["id"] not in seen:
                    seen.add(it["id"])
                    items.append(it)
        page = retry_from if retry_from is not None else nums[-1] + 1
    Path(state_path).parent.mkdir(parents=True, exist_ok=True)
    Path(state_path).write_text(json.dumps({**state, "seen": sorted(seen)}), encoding="utf-8")
    return items, st


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="EBS 헬로루키 지난 응모작 수집 (aside, 후보 신호)")
    ap.add_argument("--all-years", action="store_true", help=f"{FIRST_YEAR}~올해 전부 되짚기 (처음 한 번)")
    ap.add_argument("--year", type=int, action="append", help="이 해만 (여러 번 쓸 수 있음)")
    args = ap.parse_args(argv)
    now = datetime.now(KST).replace(microsecond=0)
    years = args.year or (list(range(FIRST_YEAR, now.year + 1)) if args.all_years else [now.year])
    all_items, report = [], []
    for y in years:
        try:
            items, st = collect_year(y)
        except (RuntimeError, subprocess.TimeoutExpired, ValueError, KeyError) as e:
            report.append(f"⚠️ {y}: 실패 ({e})")
            continue
        all_items.extend(items)
        if st["pages"]:
            report.append(f"  {y}: {st['pages']}쪽 · 새 응모 {len(items)}건" + (f" (실패 쪽 {st['failed_pages']})" if st["failed_pages"] else ""))
    path = write_csv(to_rows(all_items, now.isoformat()), ROOT / "data" / "raw", f"{now:%Y-%m-%d}") if all_items else None
    print("\n".join(report + [f"✅ 헬로루키 응모 {len(all_items)}건" + (f" → {path}" if path else " (새 것 없음)")]))
    return 0


if __name__ == "__main__":
    sys.exit(main())

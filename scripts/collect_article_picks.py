"""라이프스타일 매체 '주목할 뮤지션' 기사 되짚기 → data/raw/raw_press_<날짜>_the_edit.csv (큐레이션 신호, 검증 대기)

    python3 scripts/collect_article_picks.py

- 디에디트(the-edit.co.kr): robots.txt 는 /wp-admin/ 만 막는다. 사이트맵의 글 주소는 숫자뿐이라 제목을 알 수 없어서,
  워드프레스 공개 글 검색(/wp-json/wp/v2/posts?search=…)으로 '반드시 주목해야 할 뮤지션' 같은 연재를 찾는다(해마다 한 편).
- 본문의 '[번호] 팀 이름' 소제목만 팀으로 본다(소개·에디터의 말 같은 소제목은 뺌). 기사 1건 × 팀 1팀 = 1행.
- 역할: config/source_roles.json '큐레이션:the_edit' = pending (성적표로 평가 전 검증 대기).
"""
from __future__ import annotations

import csv
import html
import json
import re
import sys
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import List

sys.path.insert(0, str(Path(__file__).resolve().parent))
import csv_schema  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
API = "https://the-edit.co.kr/wp-json/wp/v2/posts"
SEARCH_TERMS = ["주목해야 할 뮤지션", "주목할 뮤지션", "주목해야 할 아티스트"]
USER_AGENT = "indie-scene-research/0.1 (research script)"
PICK_TITLE = re.compile(r"(주목해야\s*할|주목할|기대되는)\s*(뮤지션|아티스트|밴드|신인)")
HEADING = re.compile(r"<h[2-4][^>]*>(.*?)</h[2-4]>", re.S)
NUMBERED = re.compile(r"^\s*(?:\[\s*\d+\s*\]|\d+\s*\.)\s*(.+)$", re.S)   # '[1] 이름'(2026) · '1. 이름'(2025)
BR = re.compile(r"<br\s*/?>", re.I)
TAG = re.compile(r"<[^>]+>")


def is_pick_title(title: str) -> bool:
    return bool(PICK_TITLE.search(html.unescape(title or "")))


def _clean(fragment: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(TAG.sub(" ", fragment)).replace("\xa0", " ")).strip()


def heading_names(content: str) -> List[str]:
    """본문 소제목 → 팀 이름. '[번호] 이름'·'번호. 이름' 꼴만 쓰고, 번호 붙은 소제목이 하나도 없으면(2024) '한글<br>영문' 꼴을 쓴다."""
    heads = HEADING.findall(content or "")
    numbered = [m.group(1).strip() for m in (NUMBERED.match(_clean(BR.sub(" ", h))) for h in heads) if m]
    if numbered:
        return [n for n in numbered if n]
    out = []
    for h in heads:
        parts = [_clean(x) for x in BR.split(h)]
        if len(parts) == 2 and all(parts):
            out.append(f"{parts[0]} ({parts[1]})")
    return out


def to_rows(post: dict, collected_at: str) -> List[dict]:
    title = html.unescape(post["title"]["rendered"])
    return [{"collected_at": collected_at, "source": "the_edit", "collector": "script", "outlet": "디에디트",
             "published_at": post["date"][:10], "title": title, "url": post["link"], "artist_text": name,
             "release_title": "", "is_pick": "1", "pick_label": "rising_list", "artist_handle": "",
             "is_sponsored": "0", "genre": ""}
            for name in heading_names(post["content"]["rendered"])]


def _get(params: dict) -> list:
    req = urllib.request.Request(f"{API}?{urllib.parse.urlencode(params)}", headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> int:
    seen, rows = set(), []
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    for term in SEARCH_TERMS:
        for post in _get({"search": term, "per_page": 50, "_fields": "id,date,link,title,content"}):
            if post["id"] in seen or not is_pick_title(post["title"]["rendered"]):
                continue
            seen.add(post["id"])
            rows += to_rows(post, now)
    cols = [f.name for f in csv_schema.TABLES["raw_press"]["fields"]]
    path = RAW_DIR / f"raw_press_{now[:10]}_the_edit.csv"
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows({c: r.get(c, "") for c in cols} for r in rows)
    print(f"✅ 디에디트 '주목할 뮤지션' 기사 {len(seen)}편 → {len(rows)}행 → {path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

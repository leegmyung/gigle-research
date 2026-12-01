"""뮤즈플랫폼 신보 수집기(collect_muzeplatform) 테스트 — 가상 HTML로."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import collect_muzeplatform as cm  # noqa: E402

CARD = """
<div class="group"> <a href="/links/{upc}"> <div class="relative"><img src="/media/albums/{upc}/{upc}.png"/></div> </a>
 <div class="mt-3"> <h3 class="font-bold text-text-light truncate">{title}</h3>
 <p class="text-sm text-text-muted-light">{artist}</p> <p class="text-xs text-gray-400">{date}</p> </div> </div>
"""
PAGE = (CARD.format(upc="8800426345844", title="나만 아직 우리야", artist="AEFLO", date="2026-11-29")
        + CARD.format(upc="8800432811159", title="WONDERMAN &amp; Co", artist="stackhotpotato", date="2026-11-28")
        + '<a href="/albums/released/?genre=&q=&page=2">2</a><a href="/albums/released/?genre=&q=&page=29">29</a>')


class ParseTest(unittest.TestCase):
    def test_cards_become_items(self):
        items = cm.parse_page(PAGE)
        self.assertEqual([i["upc"] for i in items], ["8800426345844", "8800432811159"])
        self.assertEqual(items[1]["title"], "WONDERMAN & Co")
        self.assertEqual((items[0]["artist"], items[0]["date"]), ("AEFLO", "2026-11-29"))

    def test_last_page_number(self):
        self.assertEqual(cm.last_page(PAGE), 29)
        self.assertEqual(cm.last_page("<p>none</p>"), 1)

    def test_card_without_artist_or_date_is_skipped(self):
        broken = CARD.format(upc="1", title="t", artist="", date="2026-01-01") + CARD.format(upc="2", title="t", artist="a", date="")
        self.assertEqual(cm.parse_page(broken), [])


class RowTest(unittest.TestCase):
    def test_rows_follow_release_schema(self):
        items = cm.parse_page(PAGE)
        rows = cm.to_rows(items, {"8800426345844": "인디"}, "2026-11-29T03:00:00+09:00")
        r = rows[0]
        self.assertEqual((r["source"], r["collector"], r["source_id"]), ("muzeplatform", "script", "8800426345844"))
        self.assertEqual(r["release_url"], "https://www.muzeplatform.com/links/8800426345844")
        self.assertEqual((r["released_at"], r["genre"], r["distributor_text"]), ("2026-11-29", "인디", "뮤즈플랫폼"))
        self.assertEqual(r["artist_key"], "aeflo")
        self.assertEqual(set(r), set(cm.COLUMNS))

    def test_non_music_genres_dropped(self):
        items = cm.parse_page(PAGE)
        rows = cm.to_rows(items, {"8800426345844": "태교", "8800432811159": "록"}, "x")
        self.assertEqual([r["source_id"] for r in rows], ["8800432811159"])

    def test_seen_items_skipped(self):
        items = cm.parse_page(PAGE)
        self.assertEqual([i["upc"] for i in cm.drop_seen(items, {"8800426345844"})], ["8800432811159"])


class CollectTest(unittest.TestCase):
    def test_stops_at_page_with_only_seen_items(self):
        pages = {1: PAGE, 2: CARD.format(upc="9", title="old", artist="x", date="2026-11-01")}
        calls = []

        def fetch(url):
            calls.append(url)
            n = int(url.split("page=")[1].split("&")[0]) if "page=" in url else 1
            return pages.get(n, "")

        items = cm.collect_list(fetch, seen={"9"}, max_pages=29)
        self.assertEqual(len(items), 2)
        self.assertEqual(len(calls), 2)          # 2쪽이 전부 본 것이라 거기서 멈춤

    def test_same_album_on_two_pages_kept_once(self):
        # 넘기는 동안 새 앨범이 올라오면 앞 쪽 마지막 카드가 다음 쪽 첫 카드로 다시 나온다
        p2 = CARD.format(upc="8800432811159", title="WONDERMAN", artist="stackhotpotato", date="2026-11-28") \
            + CARD.format(upc="7", title="n", artist="y", date="2026-11-20")
        pages = {1: PAGE, 2: p2}
        items = cm.collect_list(lambda u: pages.get(int(u.split("page=")[1].split("&")[0]), ""), seen=set(),
                                max_pages=2, stop_on_seen=False)
        self.assertEqual([i["upc"] for i in items], ["8800426345844", "8800432811159", "7"])


if __name__ == "__main__":
    unittest.main()


class RunLogTest(unittest.TestCase):
    """새 앨범 0장인 조용한 날도 run_log 에 남기고, 목록 읽기 실패는 안 남긴다 (2026-12-01)."""

    def _main(self, collect_list):
        import json as _json
        import tempfile
        import run_log
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            log = d / "collect_runs.json"
            old = (cm.collect_list, cm.STATE, run_log.RUN_LOG)
            cm.collect_list, cm.STATE, run_log.RUN_LOG = collect_list, d / "seen.json", log
            try:
                code = cm.main([])
            finally:
                cm.collect_list, cm.STATE, run_log.RUN_LOG = old
            return code, (_json.loads(log.read_text(encoding="utf-8")) if log.exists() else {})

    def test_quiet_day_recorded(self):
        code, runs = self._main(lambda fetch, seen, stop_on_seen=True: [])
        self.assertEqual(code, 0)
        self.assertEqual(runs["muzeplatform(raw_kr_release)"]["last_rows"], 0)

    def test_failure_not_recorded(self):
        import urllib.error

        def broken(fetch, seen, stop_on_seen=True):
            raise urllib.error.URLError("연결 실패")

        code, runs = self._main(broken)
        self.assertEqual((code, runs), (1, {}))

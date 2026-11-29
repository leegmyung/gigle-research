"""collect_article_picks.py — 라이프스타일 매체 '주목할 뮤지션' 기사 되짚기 테스트. 네트워크 없이."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import collect_article_picks as ap  # noqa: E402
import csv_schema  # noqa: E402

HTML = ('<p>소개</p><h3><em>[1] <br>공원&nbsp;</em></h3><p>..</p><h3><em>[2]<br>Tokai 토카이&nbsp;</em></h3>'
        '<h2>에디터의 말</h2><h3><em>[3]<br>NOWIMYOUNG 나우아임영&nbsp;</em></h3>')


class TitleTest(unittest.TestCase):
    def test_pick_titles(self):
        self.assertTrue(ap.is_pick_title("2026년에 반드시 주목해야 할 뮤지션 9"))
        self.assertTrue(ap.is_pick_title("2024년 반드시 주목해야 할 뮤지션 10팀"))
        self.assertFalse(ap.is_pick_title("그 뮤지션의 작업실에서 훔치고 싶은 물건 12가지"))
        self.assertFalse(ap.is_pick_title("라이브클럽 오방가르드는 왜 문을 닫아야 했나"))


class NamesTest(unittest.TestCase):
    def test_numbered_headings_only(self):
        self.assertEqual(ap.heading_names(HTML), ["공원", "Tokai 토카이", "NOWIMYOUNG 나우아임영"])

    def test_dot_numbered_headings_2025(self):
        html = '<h3><em>1. 유령서점</em></h3><h3><strong>2. <em>Yves 이브</em></strong></h3><h2>마치며</h2>'
        self.assertEqual(ap.heading_names(html), ["유령서점", "Yves 이브"])

    def test_korean_br_english_headings_2024_when_no_numbers(self):
        html = '<h3>힙노시스 테라피<br><strong><em>HYPNOSIS THERAPY</em></strong></h3><h3>데이식스<br><em>DAY6</em></h3><h2>들어가며</h2>'
        self.assertEqual(ap.heading_names(html), ["힙노시스 테라피 (HYPNOSIS THERAPY)", "데이식스 (DAY6)"])

    def test_no_numbered_headings(self):
        self.assertEqual(ap.heading_names("<h2>그냥 제목</h2>"), [])


class RowsTest(unittest.TestCase):
    def test_rows_follow_raw_press_schema(self):
        post = {"date": "2026-01-27T09:00:00", "link": "https://the-edit.co.kr/83652",
                "title": {"rendered": "2026년에 반드시 주목해야 할 뮤지션 9"}, "content": {"rendered": HTML}}
        rows = ap.to_rows(post, "2026-11-29T10:00:00+09:00")
        self.assertEqual([r["artist_text"] for r in rows], ["공원", "Tokai 토카이", "NOWIMYOUNG 나우아임영"])
        cols = [f.name for f in csv_schema.TABLES["raw_press"]["fields"]]
        self.assertTrue(set(rows[0]) <= set(cols))
        self.assertEqual((rows[0]["source"], rows[0]["outlet"], rows[0]["published_at"], rows[0]["is_pick"]),
                         ("the_edit", "디에디트", "2026-01-27", "1"))
        self.assertEqual(rows[0]["pick_label"], "rising_list")
        self.assertIn("the_edit", csv_schema.PRESS_SOURCES)


if __name__ == "__main__":
    unittest.main()

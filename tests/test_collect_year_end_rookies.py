"""연말 결산 '올해의 신인' 수집기(collect_year_end_rookies) 테스트 — 가상 HTML·JSON으로."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import collect_year_end_rookies as yr  # noqa: E402

ITEM = """
<li><a href="?c=choice&s=1&cidx=5&gp=1&ob=idx&gbn=view&ix={ix}" class="y_image">
  <span class="y_thumb"><img src='/upload/x.jpg' alt='{album}' /></span>
  <span class="y_ranking"><strong>{rank}</strong>위</span></a>
 <dl class="desc_detail"><dt class="blind">음악 정보</dt>
  <dd class="y_title"><a href="?c=choice&s=1&cidx=5&gp=1&ob=idx&gbn=view&ix={ix}"><strong class="y_album">{album}</strong><span class="y_artist">{artist} </span></a></dd>
  <dd class="date"><span>2024.04</span> 발매</dd><dd class="by">by 차유정 <span>{pub}</span></dd></dl></li>
"""
PAGE = (ITEM.format(ix=8866, album="Where i come from ?", artist="김선빈", rank=1, pub="2025.01.30")
        + ITEM.format(ix=8865, album="Sailor Honeymoon", artist="세일러허니문  (Sailor Honeymoon)", rank=2, pub="2025.01.30")
        + ITEM.format(ix=8506, album="x", artist="민수홍", rank=1, pub="2023.12.29"))


class MusicyTest(unittest.TestCase):
    def test_parse_choice_list(self):
        items = yr.parse_musicy_choice(PAGE)
        self.assertEqual([i["ix"] for i in items], ["8866", "8865", "8506"])
        self.assertEqual(items[1]["artist"], "세일러허니문 (Sailor Honeymoon)")
        self.assertEqual((items[0]["rank"], items[0]["published"], items[0]["album"]), (1, "2025-01-30", "Where i come from ?"))

    def test_round_from_publish_date(self):
        self.assertEqual(yr.musicy_round("2025-01-30"), "2024")   # 해를 넘겨 1월에 올라온 결산
        self.assertEqual(yr.musicy_round("2023-12-29"), "2023")

    def test_rows(self):
        rows = yr.musicy_rows(yr.parse_musicy_choice(PAGE), "2026-11-29T04:00:00+09:00")
        r = rows[0]
        self.assertEqual((r["source"], r["collector"], r["program"], r["round"], r["result"]),
                         ("musicy", "script", "musicy_rookie", "2024", "winner"))
        self.assertEqual(rows[1]["result"], "shortlist")
        self.assertEqual(r["announced_at"], "2025-01-30")
        self.assertEqual(r["url"], "http://musicy.kr/?c=choice&s=1&cidx=5&gbn=view&ix=8866")
        self.assertIn("1위", r["note"])
        self.assertEqual(set(r), set(yr.COLUMNS))


class IzmTest(unittest.TestCase):
    def test_parse_rookie_post(self):
        item = {"id": 33756, "title": "2025 올해의 아티스트 & 신인", "created": "2025-12-21T14:00:56",
                "content": "<div><b>올해의 아티스트 - 엔믹스</b></div><div><b>올해의 신인 - 올데이 프로젝트</b></div><div>본문</div>"}
        self.assertEqual(yr.parse_izm_rookie(item), [{"round": "2025", "name": "올데이 프로젝트", "date": "2025-12-21",
                                                      "url": "https://www.izm.co.kr/posts?id=33756"}])

    def test_other_posts_ignored(self):
        self.assertEqual(yr.parse_izm_rookie({"id": 1, "title": "2025 올해의 국내 앨범", "created": "2025-12-13", "content": ""}), [])


class KnownTest(unittest.TestCase):
    def test_already_entered_rows_skipped_by_team_key(self):
        rows = yr.musicy_rows(yr.parse_musicy_choice(PAGE), "x")
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "raw_outcome_2026-11-28_manual_musicy_rookie.csv"
            p.write_text("collected_at,source,collector,program,round,announced_at,result,artist_text,url,note\n"
                         "x,manual,script,musicy_rookie,2023,2023-12-29,winner,민수홍,http://musicy.kr,\n"
                         "x,manual,script,musicy_rookie,2024,2025-01-30,shortlist,세일러허니문,http://musicy.kr,\n", encoding="utf-8")
            known = yr.known_outcomes(Path(d))
        fresh = yr.drop_known(rows, known)
        self.assertEqual([r["artist_text"] for r in fresh], ["김선빈"])


if __name__ == "__main__":
    unittest.main()

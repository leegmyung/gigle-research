"""정답 공개 페이지 수집기(collect_outcome_pages — 한국힙합어워즈·부산록페) 테스트."""
import sys
import unicodedata
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import collect_outcome_pages as op  # noqa: E402

NOMINEES = """<title>후보 소개: KOREAN HIPHOP AWARDS 2026</title>
<section class="nom" id="nom_title1"><h2>올해의 아티스트 후보</h2><h3>비프리 (B-Free)</h3></section>
<section class="nom" id="nom_title2"><h2 class="nom-list-category-title">올해의 신인 아티스트 후보</h2>
 <div class="nom_list"><h3>에피 (Effie)</h3></div><div class="nom_list"><h3>몰리얌 (Molly Yam)</h3></div></section>
<section class="nom" id="nom_title3"><h3>앨범</h3></section>"""
WINNERS = """<title>수상 결과: KOREAN HIPHOP AWARDS 2026</title>
<div class="winner-info"><h3 class="category">올해의 아티스트</h3><h2 class="winner-name">비프리</h2></div>
<div class="winner-info"><h3 class="category">올해의 신인 아티스트</h3><h2 class="winner-name">에피 (Effie)</h2></div>"""


class KhhaTest(unittest.TestCase):
    def test_nominees(self):
        self.assertEqual(op.parse_khha_nominees(NOMINEES), ("2026", ["에피 (Effie)", "몰리얌 (Molly Yam)"]))

    def test_winner(self):
        self.assertEqual(op.parse_khha_winner(WINNERS), ("2026", "에피 (Effie)"))
        self.assertEqual(op.parse_khha_winner("<title>KOREAN HIPHOP AWARDS 2027</title>"), ("2027", ""))

    def test_rows(self):
        rows = op.khha_rows("2026", ["에피 (Effie)"], "에피 (Effie)", "2026-11-29", "x")
        self.assertEqual([(r["result"], r["artist_text"]) for r in rows], [("nominee", "에피 (Effie)"), ("winner", "에피 (Effie)")])
        self.assertEqual((rows[0]["program"], rows[0]["source"], rows[1]["url"]), ("khha_rookie", "khha", op.KHHA_WINNERS))
        self.assertEqual(set(rows[0]), set(op.COLUMNS))


def _cap(name):
    return f'<figure class="wp-caption"><img/><figcaption class="widget-image-caption wp-caption-text">{name}</figcaption></figure>'


LINEUP = ("<div>Copyright ⓒ 2026 BUSAN INTERNATIONAL ROCK FESTIVAL</div>"
          + _cap(unicodedata.normalize("NFD", "브로콜리너마저")) + _cap("MEGADETH") + _cap("천둥오리") + _cap("KARDI")
          + _cap("브로콜리너마저"))


class BurockTest(unittest.TestCase):
    def test_lineup_parse_nfc_and_dedupe(self):
        year, names = op.parse_burock_lineup(LINEUP)
        self.assertEqual(year, "2026")
        self.assertEqual(names, ["브로콜리너마저", "MEGADETH", "천둥오리", "KARDI"])

    def test_main_stage_split(self):
        main, rookies, foreign, unsure = op.split_burock(["브로콜리너마저", "MEGADETH", "천둥오리", "KARDI", "Chivan"],
                                                        rookie_keys={"천둥오리"}, korean_keys={"kardi"}, foreign_keys={"megadeth"})
        self.assertEqual(main, ["브로콜리너마저", "KARDI"])   # 한글 이름 · 페스티벌 라인업에서 국내(korean=true)로 확인된 이름
        self.assertEqual(rookies, ["천둥오리"])        # 같은 해 루키즈 = 히든스테이지 → 정답 아님(선정 신호)
        self.assertEqual(foreign, ["MEGADETH"])        # 라인업 korean=false·해외 팀 목록
        self.assertEqual(unsure, ["Chivan"])           # 한글 없고 국내·해외 어느 쪽도 모름 → 사람이 확인

    def test_korean_flags_from_lineup_config(self):
        cfg = {"festivals": {"burock": {"editions": {"2022": {"acts": [{"name": "ADOY", "korean": True},
                                                                          {"name": "Oh Wonder", "korean": False}]}}}}}
        self.assertEqual(op.lineup_flags(cfg), ({"adoy"}, {"ohwonder"}))

    def test_rows(self):
        rows = op.burock_rows("2026", ["브로콜리너마저"], "2026-11-29", "x")
        r = rows[0]
        self.assertEqual((r["program"], r["result"], r["source"], r["round"]), ("burock_main", "selected", "busanrock", "2026"))
        self.assertEqual(r["url"], op.BUROCK_LINEUP)


if __name__ == "__main__":
    unittest.main()

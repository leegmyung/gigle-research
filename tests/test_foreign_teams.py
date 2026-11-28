"""foreign_teams: 해외 팀 목록 모으기 — 페스티벌 라인업 korean=false · KOPIS '내한' 공연 제목 · 후보 제외 목록의 '해외 팀'."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import foreign_teams as ft  # noqa: E402

LINEUPS = {"festivals": {"penta": {"label": "펜타포트", "editions": {
    "2025": {"source_url": "https://example.com/penta2025", "acts": [
        {"name": "Hard-Ons", "korean": False}, {"name": "실리카겔", "korean": True}, {"name": "이름없음"}]}}}}}
RULES = {"excluded_teams": {
    "upper": "해외 팀(일본 밴드) — 내한 투어 이틀 공연만 잡힘 (근거 https://example.com/upper)",
    "세일러허니문": "이미 주목받는 팀 — 정규 1집 해외 레이블(PIAS) 배급",          # 해외 '레이블' — 국내 팀
    "service": "팀 아님 — 인스타 행사 계정",
}}
KOPIS = [
    {"title": "포터 로빈슨 내한공연", "artist_text": "포터 로빈슨", "gig_url": "https://kopis.example/1"},
    {"title": "CIX Live in Seoul", "artist_text": "CIX", "gig_url": "https://kopis.example/2"},     # 국내 팀 — 'Live in Seoul' 만으로는 안 셈
    {"title": "잔나비 단독 공연", "artist_text": "잔나비", "gig_url": "https://kopis.example/3"},
    {"title": "SIRUP ASIA TOUR 내한", "artist_text": "", "gig_url": "https://kopis.example/4"},     # 팀 이름 없음
]


def key_of(name):
    return name.lower().replace(" ", "").replace("-", "")


class SourcesTest(unittest.TestCase):
    def test_lineup_acts_marked_not_korean(self):
        self.assertEqual(ft.from_lineups(LINEUPS), [("Hard-Ons", "페스티벌 라인업 해외 팀(펜타포트 2025)", "https://example.com/penta2025")])

    def test_rules_only_foreign_team_not_foreign_label(self):
        got = ft.from_rules(RULES)
        self.assertEqual([g[0] for g in got], ["upper"])
        self.assertEqual(got[0][2], "https://example.com/upper")

    def test_kopis_only_naeham_titles(self):
        self.assertEqual(ft.from_kopis(KOPIS), [("포터 로빈슨", "KOPIS 내한 공연 '포터 로빈슨 내한공연'", "https://kopis.example/1")])


class BuildTest(unittest.TestCase):
    def test_merge_by_team_key_with_reasons(self):
        teams = ft.build([("Hard-Ons", "라인업", "u1"), ("hardons", "KOPIS 내한", "u2"), ("upper", "제외 목록", "")], key_of)
        self.assertEqual(sorted(teams), ["hardons", "upper"])
        self.assertEqual(teams["hardons"]["reasons"], ["라인업", "KOPIS 내한"])
        self.assertEqual(teams["hardons"]["sources"], ["u1", "u2"])
        self.assertEqual(teams["upper"]["sources"], [])

    def test_korean_namesakes_are_not_foreign(self):
        # 라인업의 해외 'ALI'(일본 밴드)가 연결표로 국내 '알리'와 같은 키가 되는 경우 — 예외 목록으로 뺀다
        teams = ft.build([("ALI", "라인업", "u1"), ("TENDOUJI", "라인업", "u2")], lambda n: {"ALI": "알리"}.get(n, n.lower()))
        self.assertEqual(sorted(teams), ["tendouji"])
        self.assertIn("알리", ft.NOT_FOREIGN)

    def test_main_writes_config(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "lineups.json").write_text(json.dumps(LINEUPS), encoding="utf-8")
            (d / "roles.json").write_text(json.dumps({"candidate_rules": RULES}), encoding="utf-8")
            raw = d / "raw"
            raw.mkdir()
            (raw / "raw_kr_gig_2026-11-29_kopis.csv").write_text(
                "title,artist_text,gig_url\n포터 로빈슨 내한공연,포터 로빈슨,https://kopis.example/1\n", encoding="utf-8")
            out = d / "foreign_teams.json"
            ft.main(["--lineups", str(d / "lineups.json"), "--roles", str(d / "roles.json"), "--raw-dir", str(raw),
                     "--out", str(out), "--no-xref"])
            data = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(len(data["teams"]), 3)
            self.assertIn("_설명", data)


if __name__ == "__main__":
    unittest.main()

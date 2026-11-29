"""원본 줄 단위 이름 분리(config/artist_aliases.json record_splits) — 이름 키가 같은 다른 팀의 원본 한 줄만 다른 이름으로."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import record_splits as rs  # noqa: E402
from normalize import artist_key  # noqa: E402

ENTRY = {"url": "https://www.ebs.co.kr/space/rookie/audition/lastlist/6356", "artist_text": "아토(Atto)",
         "as": "아토 듀오 (Atto, 2016)", "reason": "동명 듀오", "evidence": ["https://example.com"], "checked": "2026-11-29"}


class RecordSplitsTest(unittest.TestCase):
    def test_matching_url_and_name_gets_new_name(self):
        splits = rs.index([ENTRY])
        row = {"url": ENTRY["url"], "artist_text": "아토(Atto)"}
        self.assertEqual(rs.apply(row, splits)["artist_text"], "아토 듀오 (Atto, 2016)")

    def test_new_name_has_different_key(self):
        self.assertNotEqual(artist_key(ENTRY["as"]), artist_key("아토 (ATO)"))

    def test_other_row_of_same_name_untouched(self):
        splits = rs.index([ENTRY])
        row = {"url": "https://www.ebs.co.kr/space/rookie/audition/lastlist/11617", "artist_text": "아토 (ATO)"}
        self.assertIs(rs.apply(row, splits), row)

    def test_same_url_but_different_name_untouched(self):
        """한 글에 여러 팀이 있어도 적힌 이름이 맞는 줄만 바꾼다."""
        splits = rs.index([ENTRY])
        row = {"url": ENTRY["url"], "artist_text": "다른 팀"}
        self.assertIs(rs.apply(row, splits), row)

    def test_apply_does_not_mutate_input(self):
        splits = rs.index([ENTRY])
        row = {"url": ENTRY["url"], "artist_text": "아토(Atto)"}
        rs.apply(row, splits)
        self.assertEqual(row["artist_text"], "아토(Atto)")

    def test_load_requires_reason_evidence_checked(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "a.json"
            bad = dict(ENTRY)
            del bad["evidence"]
            p.write_text(json.dumps({"record_splits": [bad]}, ensure_ascii=False), encoding="utf-8")
            with self.assertRaises(ValueError):
                rs.load(p)

    def test_load_missing_file_is_empty(self):
        self.assertEqual(rs.load(Path("/nonexistent/x.json")), {})

    def test_real_config_splits_ato_2018(self):
        splits = rs.load()
        row = {"url": ENTRY["url"], "artist_text": "아토(Atto)"}
        self.assertNotEqual(artist_key(rs.apply(row, splits)["artist_text"]), "아토")

    def test_new_name_not_alias_of_ato(self):
        """바꾼 이름의 끝 괄호 별칭(atto)이 연결표에서 '아토'로 다시 묶이지 않게 — 키가 달라야 함."""
        self.assertEqual(artist_key("아토 듀오 (Atto, 2016)"), "아토듀오")


if __name__ == "__main__":
    unittest.main()

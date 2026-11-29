"""데이터 글 용어 (scripts/term_labels.py) — 알림·사건 기록이 처음부터 '소형~초대형 · 최상위/주요/일반 상'을 쓰는지 (2026-11-29).

앱 화면 글자는 docs/app/easy_terms.js 한 곳에서 정하고, 스크립트도 같은 말을 써야 화면·일일 기록·알림 문서가 어긋나지 않는다.
"""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_alerts as ba  # noqa: E402
import event_stars as es  # noqa: E402
import term_labels as tl  # noqa: E402

OLD = re.compile(r"\b(?:S|M|L|XL)급|[SAB]등급|체급|\((?:S|A|B)\)")


class TermLabelsTest(unittest.TestCase):
    def test_labels(self):
        self.assertEqual([tl.size_label(k) for k in ("S", "M", "L", "XL", "", None)],
                         ["소형", "중형", "대형", "초대형", "크기 모름", "크기 모름"])
        self.assertEqual([tl.grade_label(k) for k in ("S", "A", "B", "", "Z")], ["최상위 상", "주요 상", "일반 상", "", ""])

    def test_same_words_as_app(self):
        """앱 easy_terms.js 의 VENUE_SIZE·OUTCOME_GRADE 와 글자가 같아야 한다"""
        js = (ROOT / "docs" / "app" / "easy_terms.js").read_text(encoding="utf-8")
        for code, label in tl.VENUE_SIZE.items():
            self.assertRegex(js, rf"\b{code}: \{{ label: '{label}'", code)
        for code, label in tl.OUTCOME_GRADE.items():
            self.assertRegex(js, rf"\b{code}: \{{ label: '{label}'", code)


class DataTextTest(unittest.TestCase):
    def test_big_venue_alert_uses_size_word(self):
        cap = {"venues": {"롤링홀": {"tier": "L"}}}
        new = [{"team_key": "a", "branch": "공연", "source": "x", "signal_date": "2026-11-25", "venue": "롤링홀"}]
        got = ba.detect_big_venue(new, new, cap, {"a": "에이"})
        self.assertEqual(got[0]["text"], "큰 공연장 첫 출연 — 롤링홀 (대형)")

    def test_outcome_alert_uses_grade_word(self):
        outs = [{"team_key": "w", "program": "kma_rookie", "program_label": "한대음 올해의 신인", "grade": "S",
                 "announced_date": "2026-11-26", "counted": True}]
        got = ba.detect_new_outcomes(outs, known=set(), teams={"w": "더블유"})
        self.assertEqual(got[0]["text"], "한대음 올해의 신인 (최상위 상)")

    def test_event_details_and_reasons_use_new_words(self):
        tiers = {"롤링홀": "L", "작은바": "S"}
        sigs = [{"team_key": "e", "branch": "공연", "source": "x", "signal_date": "2024-01-10", "venue": "작은바"},
                {"team_key": "e", "branch": "공연", "source": "x", "signal_date": "2024-05-10", "venue": "롤링홀"}]
        outs = [{"team_key": "e", "program": "cj_tuneup", "program_label": "CJ 튠업", "grade": "S",
                 "announced_date": "2024-06-01", "counted": True}]
        events = es.detect_events(sigs, outs, tiers, {}, "2024-12-31")
        big = next(e for e in events if e["kind"] == "big_venue_first")
        outcome = next(e for e in events if e["kind"] == "outcome")
        self.assertEqual(big["detail"], "롤링홀 (대형)")
        self.assertEqual(outcome["detail"], "CJ 튠업 (최상위 상)")
        _, reason = es.score_event(big, stage=2)
        self.assertNotRegex(reason, OLD)
        self.assertIn("소형", reason)   # '그 전엔 소형 무대뿐' 점프
        _, reason_first = es.score_event({"kind": "big_venue_first", "base": 4, "detail": "x", "no_history": True}, stage=0)
        self.assertNotRegex(reason_first, OLD)


if __name__ == "__main__":
    unittest.main()

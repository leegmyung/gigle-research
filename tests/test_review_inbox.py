"""검수 결과 이슈 받기 (scripts/review_inbox.py) — 이슈 본문 CSV 읽기·칸 검증·반영 후 댓글·닫기·세기. gh 는 가짜로."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import apply_review as ar  # noqa: E402
import review_inbox as ri  # noqa: E402

HEAD = "team_key,display_name,reason,reason_label,verdict,verdict_label,memo,detail,checked_at,key_hash,sub_keys"
BODY = ("검수 결과 2026-11-29 · 3줄\n\n```csv\n" + HEAD + "\n"
        "a,A,genre,장르 추정·빈칸,right,맞음,,대표 장르 빈칸,2026-11-29,abcd1234,\n"
        "b,B,genre,장르 추정·빈칸,wrong,틀림,\"재즈, 확실\",짐작,2026-11-29,,\n"
        "아토,아토,established,기성 의심,,,안 뜬 팀은 신인인가?,가장 이른 기록,2026-11-29,,\n"
        "```\n\n_#/review '검수 결과 올리기'로 만든 이슈예요._\n")


class FakeGh:
    def __init__(self, issues=None, labels=("bug",), fail=None):
        self.calls, self.issues, self.labels, self.fail = [], issues or [], list(labels), fail

    def __call__(self, args):
        self.calls.append(list(args))
        if self.fail:
            raise ri.GhError(self.fail)
        if args[:2] == ["issue", "list"]:
            return json.dumps(self.issues)
        if args[:2] == ["label", "list"]:
            return json.dumps([{"name": n} for n in self.labels])
        return ""


class ParseTest(unittest.TestCase):
    def test_extract_csv_from_fence(self):
        text = ri.extract_csv(BODY)
        self.assertTrue(text.startswith("team_key,"))
        self.assertNotIn("```", text)
        self.assertNotIn("올리기", text)

    def test_issue_rows_validates_cells(self):
        bad = BODY.replace("a,A,genre", "x,X,hack_reason").replace("b,B,genre,장르 추정·빈칸,wrong", "b,B,genre,장르 추정·빈칸,maybe")
        rows, problems = ri.issue_rows(bad)
        self.assertEqual([r["team_key"] for r in rows], ["아토"])
        self.assertEqual(len(problems), 2)
        self.assertTrue(any("알 수 없는 이유" in p for p in problems))
        self.assertTrue(any("알 수 없는 판정" in p for p in problems))

    def test_cells_are_trimmed_and_bad_hash_blanked(self):
        long_memo = "가" * 900
        body = f"```csv\n{HEAD}\nc,C,genre,장르,right,맞음,{long_memo},d,2026-11-29,NOTAHASH,[oops\n```"
        rows, problems = ri.issue_rows(body)
        self.assertEqual(len(rows[0]["memo"]), 500)
        self.assertEqual(rows[0]["key_hash"], "")
        self.assertEqual(rows[0]["sub_keys"], "")
        self.assertEqual(problems, [])

    def test_sample_reason_is_known(self):
        body = f"```csv\n{HEAD}\nc,C,sample_debut@2026-11,표본,right,맞음,,d,2026-11-29,,\n```"
        self.assertEqual(len(ri.issue_rows(body)[0]), 1)


class ProcessTest(unittest.TestCase):
    def test_process_applies_comments_and_closes(self):
        gh = FakeGh(issues=[{"number": 7, "title": "검수 결과 2026-11-29 3줄", "body": BODY}])
        with tempfile.TemporaryDirectory() as d:
            paths = ar.rehearsal_paths(Path(d))
            out = ri.process(ri.list_issues(gh), paths, "2026-11-29", gh)
            self.assertEqual(out[0]["number"], 7)
            self.assertEqual((out[0]["confirmed"], out[0]["suggestions"], out[0]["memos"]), (2, 1, 2))
            comment = next(c for c in gh.calls if c[:2] == ["issue", "comment"])
            self.assertIn("반영함: 확인 2 · 제안 1 · 메모 2", comment[-1])
            self.assertIn(["issue", "close", "7"], gh.calls)
            self.assertTrue((paths.store / "results.csv").exists())
            self.assertIn("안 뜬 팀은 신인인가?", (paths.store / "notes.csv").read_text(encoding="utf-8"))

    def test_list_issues_only_reads_my_open_review_issues(self):
        gh = FakeGh()
        ri.list_issues(gh)
        args = gh.calls[0]
        for want in ("--label", "review", "--state", "open", "--author", "@me"):
            self.assertIn(want, args)

    def test_dry_run_writes_nothing_and_does_not_touch_issues(self):
        gh = FakeGh(issues=[{"number": 7, "title": "t", "body": BODY}])
        with tempfile.TemporaryDirectory() as d:
            paths = ar.rehearsal_paths(Path(d))
            ri.process(ri.list_issues(gh), paths, "2026-11-29", gh, dry_run=True)
            self.assertFalse((paths.store / "results.csv").exists())
            self.assertFalse([c for c in gh.calls if c[:2] in (["issue", "comment"], ["issue", "close"])])

    def test_issue_without_rows_is_closed_with_note(self):
        gh = FakeGh(issues=[{"number": 9, "title": "t", "body": "안녕하세요"}])
        with tempfile.TemporaryDirectory() as d:
            out = ri.process(ri.list_issues(gh), ar.rehearsal_paths(Path(d)), "2026-11-29", gh)
        self.assertEqual(out[0]["confirmed"], 0)
        comment = next(c for c in gh.calls if c[:2] == ["issue", "comment"])
        self.assertIn("읽을 수 있는 검수 줄이 없어", comment[-1])

    def test_ensure_label_creates_once(self):
        gh = FakeGh(labels=("bug",))
        self.assertTrue(ri.ensure_label(gh))
        self.assertTrue(any(c[:3] == ["label", "create", "review"] for c in gh.calls))
        gh2 = FakeGh(labels=("review",))
        self.assertFalse(ri.ensure_label(gh2))
        self.assertFalse(any(c[:2] == ["label", "create"] for c in gh2.calls))


class CountTest(unittest.TestCase):
    def test_count_writes_open_number(self):
        gh = FakeGh(issues=[{"number": 1}, {"number": 2}])
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "review_inbox.json"
            self.assertEqual(ri.count_open(gh, path, "2026-11-29"), 2)
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual((data["open"], data["ok"], data["checked"]), (2, True, "2026-11-29"))

    def test_gh_failure_is_reported_quietly(self):
        gh = FakeGh(fail="gh 명령이 없어요")
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "review_inbox.json"
            path.write_text(json.dumps({"open": 3}), encoding="utf-8")
            self.assertIsNone(ri.count_open(gh, path, "2026-11-29"))
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual((data["open"], data["ok"]), (3, False))   # 지난번 수는 남기고 실패만 표시

    def test_main_without_gh_exits_softly(self):
        self.assertEqual(ri.main(["--dry-run"], runner=FakeGh(fail="gh 명령이 없어요")), 2)


if __name__ == "__main__":
    unittest.main()

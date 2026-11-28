"""first_paint: 앱 홈·발굴 첫 화면을 미리 떠 둔 lab/data/first_paint.json 만들기 — 검사·바꿔 끼우기 (크롬 실행은 가짜로)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import first_paint as fp  # noqa: E402

META = {"generated_at": "G1", "data_end": "2026-11-29"}
HTML = "<section class='home-brief'>" + "가" * 2000 + "</section>"


def good():
    return {"version": 1, "generated_at": "G1", "data_end": "2026-11-29", "made_at": "t",
            "screens": {"home": {"html": HTML, "signature": {"brief": ["a"], "picks": ["#/team/a|7점"]}},
                        "discover": {"html": HTML, "signature": {"presets": ["84"], "rows": ["a|1|7.00"]}}}}


class ValidateTest(unittest.TestCase):
    def test_ok(self):
        self.assertEqual(fp.validate(good(), META), [])

    def test_errors(self):
        self.assertTrue(fp.validate({**good(), "generated_at": "G0"}, META), "옛 랩 데이터")
        self.assertTrue(fp.validate({**good(), "version": 2}, META))
        bad = good()
        del bad["screens"]["discover"]
        self.assertTrue(fp.validate(bad, META), "화면 빠짐")
        bad = good()
        bad["screens"]["discover"]["signature"]["rows"] = []
        self.assertTrue(fp.validate(bad, META), "발굴 줄이 없음 — 화면이 덜 그려진 채 떠짐")
        bad = good()
        bad["screens"]["home"]["html"] = "x" * (fp.MAX_HTML + 1)
        self.assertTrue(fp.validate(bad, META), "너무 큼")
        bad = good()
        bad["screens"]["home"]["html"] = "<div class='skeleton-wrap'></div>" + HTML
        self.assertTrue(fp.validate(bad, META), "뼈대가 떠짐")


class MainTest(unittest.TestCase):
    def setup_dir(self, d: Path):
        (d / "meta.json").write_text(json.dumps(META), encoding="utf-8")
        (d / "first_paint.json").write_text('{"old": true}', encoding="utf-8")

    def test_success_replaces(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            self.setup_dir(d)

            def runner(out: Path) -> int:
                out.write_text(json.dumps(good()), encoding="utf-8")
                return 0

            self.assertEqual(fp.main(d, runner=runner), 0)
            self.assertEqual(json.loads((d / "first_paint.json").read_text(encoding="utf-8"))["generated_at"], "G1")
            self.assertEqual([p.name for p in d.iterdir() if p.name.startswith(".")], [], "임시 파일 남지 않음")

    def test_invalid_keeps_old(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            self.setup_dir(d)

            def runner(out: Path) -> int:
                out.write_text(json.dumps({**good(), "generated_at": "G0"}), encoding="utf-8")
                return 0

            self.assertEqual(fp.main(d, runner=runner), 1)
            self.assertEqual(json.loads((d / "first_paint.json").read_text(encoding="utf-8")), {"old": True})

    def test_runner_failure_keeps_old(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            self.setup_dir(d)
            self.assertEqual(fp.main(d, runner=lambda out: 127), 1)
            self.assertEqual(json.loads((d / "first_paint.json").read_text(encoding="utf-8")), {"old": True})

    def test_missing_meta(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(fp.main(Path(tmp), runner=lambda out: 0), 1)


if __name__ == "__main__":
    unittest.main()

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
        self.assertTrue(fp.validate({**good(), "extras_updated_at": "E0"}, {**META, "extras_updated_at": "E1"}),
                        "보조 데이터를 다시 만든 뒤의 meta 와 다름")
        self.assertEqual(fp.validate({**good(), "extras_updated_at": "E1"}, {**META, "extras_updated_at": "E1"}), [])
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

    def setup_listed(self, d: Path, old: dict):
        """meta.json 이 first_paint 를 목록에 올려 둔 상태 + 옛 파일."""
        (d / "meta.json").write_text(json.dumps({**META, "extras": ["team_cities", "first_paint"],
                                                 "extras_rows": {"first_paint.json": True, "team_cities.csv": 3}}), encoding="utf-8")
        (d / "first_paint.json").write_text(json.dumps(old), encoding="utf-8")

    def test_invalid_output_skips_quietly(self):
        """새로 뜬 것이 검사에 걸리면 조용히 건너뜀(코드 0) — 옛 파일도 지금 데이터와 안 맞으면 지우고 meta 목록에서 뺌(앱은 엔진으로)."""
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            self.setup_listed(d, {"old": True})

            def runner(out: Path) -> int:
                out.write_text(json.dumps({**good(), "generated_at": "G0"}), encoding="utf-8")
                return 0

            self.assertEqual(fp.main(d, runner=runner), 0)
            self.assertFalse((d / "first_paint.json").exists())
            meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
            self.assertEqual(meta["extras"], ["team_cities"])
            self.assertNotIn("first_paint.json", meta["extras_rows"])
            self.assertEqual(meta["generated_at"], "G1", "다른 칸은 그대로")
            self.assertEqual([p.name for p in d.iterdir() if p.name.startswith(".")], [], "임시 파일 남지 않음")

    def test_no_chrome_or_timeout_keeps_still_valid_old(self):
        """크롬 없음(127)·시간 초과(124): 옛 파일이 지금 데이터로 만든 것이면 그대로 쓴다."""
        for code in (127, 124, 1):
            with tempfile.TemporaryDirectory() as tmp:
                d = Path(tmp)
                self.setup_listed(d, good())
                self.assertEqual(fp.main(d, runner=lambda out, c=code: c), 0)
                self.assertTrue((d / "first_paint.json").exists())
                self.assertIn("first_paint", json.loads((d / "meta.json").read_text(encoding="utf-8"))["extras"])

    def test_no_chrome_drops_stale_old(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            self.setup_listed(d, {**good(), "generated_at": "G0"})
            self.assertEqual(fp.main(d, runner=lambda out: 127), 0)
            self.assertFalse((d / "first_paint.json").exists())
            self.assertNotIn("first_paint", json.loads((d / "meta.json").read_text(encoding="utf-8"))["extras"])


class RunCmdTest(unittest.TestCase):
    def test_timeout_kills_and_returns_124(self):
        """시간 상한을 넘으면 프로세스 묶음(크롬 포함)을 끄고 124."""
        import time
        t0 = time.monotonic()
        rc = fp.run_cmd([sys.executable, "-c", "import subprocess,sys,time; subprocess.Popen([sys.executable,'-c','import time; time.sleep(30)']); time.sleep(30)"], timeout_s=1)
        self.assertEqual(rc, 124)
        self.assertLess(time.monotonic() - t0, 10)

    def test_ok_and_missing(self):
        self.assertEqual(fp.run_cmd([sys.executable, "-c", "pass"], timeout_s=10), 0)
        self.assertEqual(fp.run_cmd(["/없는/명령"], timeout_s=10), 127)

    def test_limit_is_90s(self):
        self.assertLessEqual(fp.NODE_TIMEOUT_S, 90)

    def test_missing_meta(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(fp.main(Path(tmp), runner=lambda out: 0), 1)


if __name__ == "__main__":
    unittest.main()

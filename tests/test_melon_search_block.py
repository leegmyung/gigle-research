"""멜론 검색 막힘 대응 (2026-11-29): 검색 페이지 종류 바꾸기 · 둘 다 막히면 멈추고 종료 코드 3 · 막힘 기록 · 확인(--probe) · 잠금.
aside 없이 _run_batch 를 가짜로 바꿔서 본다."""
import fcntl
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import collect_artists as ca  # noqa: E402


class Env(unittest.TestCase):
    """상태·기록·잠금 파일을 임시 폴더로."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        self.log = d / "search_log.jsonl"
        self.patches = [mock.patch.object(ca, "SEARCH_LOG", self.log),
                        mock.patch.object(ca, "LOCK_PATH", d / "melon.lock"),
                        mock.patch.object(ca, "MATCH_STATE", d / "m.json"),
                        mock.patch.object(ca, "ATTEMPTS_STATE", d / "a.json"),
                        mock.patch.object(ca, "MISSES_STATE", d / "miss.json"),
                        mock.patch.object(ca, "STATE", d / "seen.json"),
                        mock.patch.object(ca, "GENRE_SEEN_STATE", d / "genre.json"),
                        mock.patch.object(ca, "_known_melon_ids", return_value={}),
                        mock.patch.object(ca, "BATCH", 2)]
        for p in self.patches:
            p.start()
        ca.reset_search_status()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def events(self):
        if not self.log.exists():
            return []
        return [json.loads(x) for x in self.log.read_text(encoding="utf-8").splitlines() if x.strip()]


def fake_runner(blocked_endpoints, calls):
    """endpoint 가 막혀 있으면 모든 이름에 None(오류 페이지), 아니면 이름 그대로 후보 하나."""
    def run(js):
        ep = "artist" if "/search/artist/" in js else "total"
        names = json.loads(js.split("for (const n of ", 1)[1].split(") {", 1)[0])
        calls.append((ep, names))
        if ep in blocked_endpoints():
            return {n: None for n in names}
        return {n: [["300000" + str(len(calls)), n, ""]] for n in names}
    return run


class SearchJsTest(unittest.TestCase):
    def test_endpoints(self):
        total = ca._search_js(["팀"], "total")
        artist = ca._search_js(["팀"], "artist")
        self.assertIn("/search/total/index.htm", total)
        self.assertIn(".section_atist", total)
        self.assertIn("/search/artist/index.htm", artist)
        self.assertNotIn("/search/total/", artist)
        for js in (total, artist):
            self.assertIn("페이지를 찾을 수 없습니다", js)   # 오류 페이지 → null
            self.assertIn("closest('dd')", js)

    def test_default_endpoint_is_first(self):
        self.assertEqual(ca._search_js(["팀"]), ca._search_js(["팀"], ca.SEARCH_ENDPOINTS[0]))


class SwitchTest(Env):
    def test_switches_to_next_endpoint_when_batch_all_error(self):
        calls = []
        with mock.patch.object(ca, "_run_batch", side_effect=fake_runner(lambda: {"total"}, calls)):
            found, failed = ca.search_artists(["가", "나", "다"])
        self.assertEqual(failed, [])
        self.assertEqual(sorted(found), ["가", "나", "다"])
        self.assertEqual([c[0] for c in calls], ["total", "artist", "artist"])   # 막힌 묶음은 다음 종류로 다시
        self.assertFalse(ca.search_blocked())
        ev = self.events()
        self.assertEqual([e["event"] for e in ev if e["event"] != "batch"], ["blocked"])
        self.assertEqual(ev[[e["event"] for e in ev].index("blocked")]["endpoint"], "total")

    def test_all_endpoints_blocked_stops_and_flags(self):
        calls = []
        with mock.patch.object(ca, "_run_batch", side_effect=fake_runner(lambda: {"total", "artist"}, calls)):
            found, failed = ca.search_artists(["가", "나", "다", "라", "마"])
        self.assertEqual(found, {})
        self.assertEqual(failed, ["가", "나", "다", "라", "마"])     # 남은 이름은 실패(시도로 안 침)
        self.assertEqual(len(calls), 2)                             # 둘 다 막힌 뒤엔 더 안 부름
        self.assertTrue(ca.search_blocked())

    def test_blocked_endpoint_stays_skipped_in_later_calls_until_reset(self):
        # 수집기는 50개마다 search_artists 를 다시 부른다 — 막힌 종류를 매번 다시 두드리지 않게
        calls = []
        with mock.patch.object(ca, "_run_batch", side_effect=fake_runner(lambda: {"total"}, calls)):
            ca.search_artists(["가", "나"])
            ca.search_artists(["다", "라"])
            self.assertEqual([c[0] for c in calls], ["total", "artist", "artist"])
            ca.reset_search_status()
            ca.search_artists(["마"])
        self.assertEqual(calls[-2][0], "total")          # 새 실행에선 다시 첫 종류부터

    def test_single_error_page_does_not_switch(self):
        def run(js):
            names = json.loads(js.split("for (const n of ", 1)[1].split(") {", 1)[0])
            return {n: (None if n == "나" else []) for n in names}
        with mock.patch.object(ca, "_run_batch", side_effect=run):
            found, failed = ca.search_artists(["가", "나"])
        self.assertEqual(failed, ["나"])
        self.assertFalse(ca.search_blocked())

    def test_batch_events_logged_with_counts(self):
        calls = []
        with mock.patch.object(ca, "_run_batch", side_effect=fake_runner(lambda: set(), calls)):
            ca.search_artists(["가", "나", "다"])
        batches = [e for e in self.events() if e["event"] == "batch"]
        self.assertEqual([(b["endpoint"], b["n"], b["errors"]) for b in batches], [("total", 2, 0), ("total", 1, 0)])
        self.assertTrue(all("t" in b for b in batches))


class CollectBlockedTest(Env):
    def test_collect_stops_searching_but_still_fetches_profiles_and_main_exits_3(self):
        calls = []
        Path(ca.MATCH_STATE).write_text(json.dumps({"알던팀": {"id": "3000099", "name": "알던팀"}}, ensure_ascii=False),
                                        encoding="utf-8")
        names = Path(self.tmp.name) / "names.txt"
        names.write_text("알던팀\n가\n나\n다\n라\n", encoding="utf-8")
        fetched = []
        with mock.patch.object(ca, "_run_batch", side_effect=fake_runner(lambda: {"total", "artist"}, calls)), \
                mock.patch.object(ca, "SEARCH_SAVE_EVERY", 2), \
                mock.patch.object(ca, "fetch_profiles", side_effect=lambda ids: fetched.extend(ids) or {}):
            rc = ca.main(["--names-file", str(names), "--limit", "10"])
        self.assertEqual(rc, 3)
        self.assertEqual(fetched, ["3000099"])          # 검색은 막혀도 번호 아는 팀 프로필은 받음
        self.assertEqual(len(calls), 2)                 # 첫 묶음에서 두 종류 다 막힘 → 다음 묶음 검색 안 함
        attempts = json.loads(Path(ca.ATTEMPTS_STATE).read_text(encoding="utf-8"))
        self.assertFalse({"가", "나", "다", "라"} & set(attempts))   # 막혀서 실패 → 시도로 안 침

    def test_main_exits_0_when_not_blocked(self):
        calls = []
        names = Path(self.tmp.name) / "names.txt"
        names.write_text("가\n", encoding="utf-8")
        with mock.patch.object(ca, "_run_batch", side_effect=fake_runner(lambda: set(), calls)), \
                mock.patch.object(ca, "fetch_profiles", return_value={}):
            self.assertEqual(ca.main(["--names-file", str(names), "--limit", "10"]), 0)


class ProbeTest(Env):
    def test_probe_ok_if_any_endpoint_open(self):
        calls = []
        with mock.patch.object(ca, "_run_batch", side_effect=fake_runner(lambda: {"total"}, calls)):
            self.assertEqual(ca.main(["--probe"]), 0)
        self.assertEqual([e["event"] for e in self.events()][-1], "probe")
        self.assertEqual(self.events()[-1]["open"], ["artist"])

    def test_probe_blocked_exit_3(self):
        calls = []
        with mock.patch.object(ca, "_run_batch", side_effect=fake_runner(lambda: {"total", "artist"}, calls)):
            self.assertEqual(ca.main(["--probe"]), 3)
        self.assertEqual(self.events()[-1]["open"], [])

    def test_probe_aside_failure_is_not_blocked_but_error(self):
        with mock.patch.object(ca, "_run_batch", side_effect=RuntimeError("aside 출력 해석 실패")):
            self.assertEqual(ca.main(["--probe"]), 1)


class LockTest(Env):
    def test_lock_excludes_second_holder(self):
        with ca.melon_lock(wait=False):
            fh = open(ca.LOCK_PATH, "a")
            with self.assertRaises(BlockingIOError):
                fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fh.close()
        fh = open(ca.LOCK_PATH, "a")
        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)   # 풀린 뒤엔 잡힘
        fh.close()

    def test_lock_busy_without_wait_raises(self):
        fh = open(ca.LOCK_PATH, "a")
        fcntl.flock(fh, fcntl.LOCK_EX)
        try:
            with self.assertRaises(ca.MelonBusy):
                with ca.melon_lock(wait=False):
                    pass
        finally:
            fh.close()


if __name__ == "__main__":
    unittest.main()

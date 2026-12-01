"""멜론 검색 막힘 대응 (2026-11-29, 12-01 순서 바꾸기): 막히면 그 실행의 검색을 멈추고 종료 코드 3 · 일부 오류도 멈춤 ·
total 이 막혀도 실행 중에 artist 로 바로 갈아타지 않음(다음 실행은 마지막 확인에서 열린 종류로) · 다시 열린 뒤 첫 묶음 작게 ·
직전 10분 검색 수가 막힘 선에 가까우면 검색을 멈추고 프로필로 · 검색 한 묶음 ↔ 그 묶음 프로필 번갈아 · 기록 · 확인 · 잠금.
근거: docs/melon_block_2026-12-01.md. aside 없이 _run_batch 를 가짜로 바꿔서 본다."""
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
    def test_total_blocked_stops_without_switching_to_artist(self):
        """두 종류를 합쳐 세는 것으로 보여 바로 갈아타면 artist 도 30초 안에 막혔다(11-29·30 세 번) → 이 실행은 멈춤."""
        calls = []
        with mock.patch.object(ca, "_run_batch", side_effect=fake_runner(lambda: {"total"}, calls)):
            found, failed = ca.search_artists(["가", "나", "다"])
        self.assertEqual(found, {})
        self.assertEqual(failed, ["가", "나", "다"])
        self.assertEqual([c[0] for c in calls], ["total"])
        self.assertTrue(ca.search_blocked())
        ev = self.events()
        self.assertEqual([e["event"] for e in ev if e["event"] != "batch"], ["blocked"])
        self.assertEqual(ev[[e["event"] for e in ev].index("blocked")]["endpoint"], "total")

    def test_all_endpoints_blocked_stops_and_flags(self):
        calls = []
        with mock.patch.object(ca, "_run_batch", side_effect=fake_runner(lambda: {"total", "artist"}, calls)):
            found, failed = ca.search_artists(["가", "나", "다", "라", "마"])
        self.assertEqual(found, {})
        self.assertEqual(failed, ["가", "나", "다", "라", "마"])     # 남은 이름은 실패(시도로 안 침)
        self.assertEqual(len(calls), 1)                             # 막히면 다른 종류로 갈아타지 않고 더 안 부름
        self.assertTrue(ca.search_blocked())

    def test_stopped_search_stays_stopped_in_later_calls_until_reset(self):
        # 수집기는 묶음마다 search_artists 를 다시 부른다 — 멈춘 뒤엔 다시 두드리지 않게
        calls = []
        with mock.patch.object(ca, "_run_batch", side_effect=fake_runner(lambda: {"total"}, calls)):
            ca.search_artists(["가", "나"])
            self.assertEqual(ca.search_artists(["다", "라"]), ({}, ["다", "라"]))
            self.assertEqual([c[0] for c in calls], ["total"])
            ca.reset_search_status()
            ca.search_artists(["마"])
        self.assertEqual(calls[-1][0], "total")          # 새 실행에선 다시 첫 종류부터

    def test_run_can_start_on_artist_when_last_probe_found_only_artist_open(self):
        calls = []
        with mock.patch.object(ca, "_run_batch", side_effect=fake_runner(lambda: {"total"}, calls)):
            ca.reset_search_status(endpoints=["artist"])
            found, failed = ca.search_artists(["가", "나"])
        self.assertEqual([c[0] for c in calls], ["artist"])
        self.assertEqual((sorted(found), failed), (["가", "나"], []))

    def test_partial_error_stops_search_for_this_run(self):
        """일부 오류 묶음 18개 중 13개가 곧 완전히 막혔다 → 그 실행의 검색을 멈추고 남은 이름은 다음에."""
        calls = []

        def run(js):
            names = json.loads(js.split("for (const n of ", 1)[1].split(") {", 1)[0])
            calls.append(names)
            return {n: (None if n == "나" else []) for n in names}
        with mock.patch.object(ca, "_run_batch", side_effect=run):
            found, failed = ca.search_artists(["가", "나", "다", "라"])
        self.assertEqual(found, {"가": []})
        self.assertEqual(failed, ["나", "다", "라"])
        self.assertEqual(len(calls), 1)
        self.assertTrue(ca.search_blocked())
        self.assertEqual(ca.search_stop_reason(), "partial")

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
        self.assertEqual(fetched, ["3000099"])          # 검색은 막혀도 번호 아는 팀 프로필은 받음 (한 번만)
        self.assertEqual(len(calls), 1)                 # 첫 묶음에서 막힘 → artist 로 갈아타지 않고 검색 멈춤
        attempts = json.loads(Path(ca.ATTEMPTS_STATE).read_text(encoding="utf-8"))
        self.assertFalse({"가", "나", "다", "라"} & set(attempts))   # 막혀서 실패 → 시도로 안 침

    def test_main_exits_0_when_not_blocked(self):
        calls = []
        names = Path(self.tmp.name) / "names.txt"
        names.write_text("가\n", encoding="utf-8")
        with mock.patch.object(ca, "_run_batch", side_effect=fake_runner(lambda: set(), calls)), \
                mock.patch.object(ca, "fetch_profiles", return_value={}):
            self.assertEqual(ca.main(["--names-file", str(names), "--limit", "10"]), 0)


def ev(minutes_ago, event="batch", n=10, **kw):
    from datetime import datetime, timedelta
    t = (datetime.now(ca.KST) - timedelta(minutes=minutes_ago)).replace(microsecond=0).isoformat()
    return {"t": t, "event": event, **({"endpoint": "total", "n": n, "errors": 0} if event == "batch" else {}), **kw}


class PlanTest(Env):
    def test_start_plan_after_block_uses_small_first_batch(self):
        self.assertEqual(ca.search_start_plan([ev(5), ev(1, "blocked", endpoint="total")]),
                         (list(ca.SEARCH_ENDPOINTS), min(ca.CANARY_BATCH, ca.BATCH)))

    def test_start_plan_after_probe_uses_open_endpoints(self):
        self.assertEqual(ca.search_start_plan([ev(30, "blocked"), ev(1, "probe", open=["artist"])]),
                         (["artist"], min(ca.CANARY_BATCH, ca.BATCH)))

    def test_start_plan_normal(self):
        self.assertEqual(ca.search_start_plan([ev(1)]), (list(ca.SEARCH_ENDPOINTS), ca.BATCH))
        self.assertEqual(ca.search_start_plan([]), (list(ca.SEARCH_ENDPOINTS), ca.BATCH))

    def test_recent_search_count_window(self):
        from datetime import datetime
        events = [ev(30, n=10), ev(9, n=10), ev(2, n=3), ev(1, "blocked")]
        self.assertEqual(ca.recent_search_count(events, datetime.now(ca.KST), 10), 13)


class InterleaveTest(Env):
    """검색 한 묶음 ↔ 그 묶음에서 찾은 번호의 프로필 — 쉬는 시간 없이 검색 속도가 분당 7~8회로 내려감."""

    def _run(self, names, log_events=(), known=None):
        order = []

        def fake_search(batch):
            order.append(("search", list(batch)))
            return {n: [[f"30000{i}{len(order)}", n, ""]] for i, n in enumerate(batch)}, []

        def fake_fetch(ids):
            order.append(("fetch", list(ids)))
            return {i: {} for i in ids}

        if log_events:
            self.log.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in log_events), encoding="utf-8")
        if known:
            Path(ca.MATCH_STATE).write_text(json.dumps(known, ensure_ascii=False), encoding="utf-8")
        with mock.patch.object(ca, "search_artists", side_effect=fake_search), \
                mock.patch.object(ca, "fetch_profiles", side_effect=fake_fetch), \
                mock.patch.object(ca, "parse_melon_artist", return_value={}), \
                mock.patch.object(ca, "to_row", side_effect=lambda i, prof, now: {"artist_source_id": i}), \
                mock.patch.object(ca, "fill_from_card", side_effect=lambda r, d: r), \
                mock.patch.object(ca, "write_csv", return_value=Path(self.tmp.name) / "out.csv"), \
                mock.patch.object(ca, "record_genre_seen", return_value=0), \
                mock.patch.object(ca, "match_candidate", side_effect=lambda n, c: {"id": c[0][0], "name": n} if c else None):
            out = ca.collect_from_outcomes(10, names, today="2026-12-01")
        return order, out

    def test_search_and_profile_alternate(self):
        order, (_, n_todo, n_rows) = self._run(["가", "나", "다", "라"])
        kinds = [k for k, _ in order]
        self.assertEqual(kinds, ["search", "fetch", "search", "fetch"])   # BATCH=2 → 묶음마다 바로 프로필
        self.assertEqual(order[0][1], ["가", "나"])
        self.assertEqual(len(order[1][1]), 2)
        self.assertEqual((n_todo, n_rows), (4, 4))

    def test_known_ids_fill_in_between_searches(self):
        known = {"알던팀": {"id": "3999999", "name": "알던팀"}}
        order, _ = self._run(["알던팀", "가", "나"], known=known)
        self.assertEqual(order[0][0], "search")
        self.assertIn("3999999", order[1][1])                              # 첫 묶음 프로필에 끼워 받음
        self.assertEqual(sum(ids.count("3999999") for k, ids in order if k == "fetch"), 1)

    def test_first_batch_small_after_block(self):
        with mock.patch.object(ca, "CANARY_BATCH", 1):
            order, _ = self._run(["가", "나", "다"], log_events=[ev(40), ev(35, "blocked"), ev(1, "probe", open=["total", "artist"])])
        searches = [ids for k, ids in order if k == "search"]
        self.assertEqual([len(s) for s in searches], [1, 2])

    def test_near_limit_does_known_profiles_first_without_stopping(self):
        """직전 10분 검색이 막힘 선 근처면 검색 대신 아는 번호 프로필부터 (쉬지 않음). 아는 번호가 없으면 검색은 그대로.
        (실행을 끝내면 회차 스크립트가 바로 확인 검색 2번을 하고, 새 실행도 곧장 멈춰 확인만 되풀이하게 됨)"""
        busy = [ev(m, n=10) for m in range(1, 10)] + [ev(0.5, n=40)]       # 직전 10분 130회
        known = {"알던팀": {"id": "3999999", "name": "알던팀"}}
        order, (_, _, n_rows) = self._run(["알던팀", "가", "나"], log_events=busy, known=known)
        self.assertEqual([k for k, _ in order], ["fetch", "search", "fetch"])
        self.assertEqual(order[0][1], ["3999999"])
        self.assertFalse(ca.search_blocked())
        self.assertEqual(n_rows, 3)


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

"""scripts/daily_run.sh 순서 점검 — 장르 처음 확인한 날(genre_seen.py)이 랩 데이터 내보내기 뒤에 돌고 자동 커밋에 실리는지."""
import re
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "daily_run.sh"


class DailyRunGenreSeenTest(unittest.TestCase):
    def setUp(self):
        self.lines = SCRIPT.read_text(encoding="utf-8").splitlines()

    def _index(self, needle: str) -> int:
        hits = [i for i, line in enumerate(self.lines) if needle in line and not line.lstrip().startswith("#")]
        self.assertEqual(len(hits), 1, f"{needle} 줄이 정확히 한 번 있어야 함")
        return hits[0]

    def test_genre_seen_runs_after_lab_export_and_before_app_extras(self):
        seen = self._index("scripts/genre_seen.py")
        self.assertLess(self._index("scripts/export_lab_data.py"), seen)     # teams.csv·signals.csv 를 읽으니 내보내기 뒤
        self.assertLess(seen, self._index("scripts/build_app_extras.sh"))

    def test_genre_seen_failure_does_not_stop_the_run(self):
        line = self.lines[self._index("scripts/genre_seen.py")]
        self.assertRegex(line, r'\|\| echo "⚠️ ')

    def test_key_aliases_after_export_before_snapshot(self):
        """팀 키가 바뀌면 옛 키→새 키 표를 만들고 지난 스냅샷 키를 고친 뒤에 오늘 스냅샷을 찍는다 (지난주 ▲▼ 비교가 '새로'로 깨지지 않게)."""
        k = self._index("scripts/key_aliases.py")
        self.assertLess(self._index("scripts/export_lab_data.py"), k)
        self.assertLess(k, self._index("scripts/lab_snapshot.py"))
        self.assertRegex(self.lines[k], r'\|\| echo "⚠️ ')

    def test_auto_commit_includes_lab_data_folder(self):
        add = next(line for line in self.lines if line.startswith("git add "))
        self.assertIn(" docs/lab/data ", f" {add} ")                         # docs/lab/data/genre_seen.csv 가 같이 실림
        self.assertIsNone(re.search(r"data/raw|records/", add))               # 원본·개인 기록은 커밋 안 함


class DailyRunCollectorsTest(unittest.TestCase):
    """수집 전수 점검(docs/source_coverage_2026-11-28.md 7절)에서 빠져 있던 수집기 3개가 매일 돌고, 실패해도 다음 단계로 넘어가는지."""

    def setUp(self):
        self.lines = SCRIPT.read_text(encoding="utf-8").splitlines()

    def _hits(self, pred):
        return [i for i, line in enumerate(self.lines) if pred(line) and not line.lstrip().startswith("#")]

    def _one(self, needle):
        hits = self._hits(lambda line: needle in line)
        self.assertEqual(len(hits), 1, f"{needle} 줄이 정확히 한 번 있어야 함")
        return hits[0]

    def test_webzines_and_ssm_shows_run_daily_without_aside_before_validation(self):
        aside_if = self._one("command -v aside")
        validate = self._one("scripts/validate_csv.py")
        for needle in ("scripts/collect_webzines.py", "scripts/collect_ssm_shows.py"):
            i = self._one(needle)
            self.assertLess(i, aside_if)                       # 공개 API·JSON이라 aside 묶음 밖(앞)
            self.assertLess(i, validate)                       # 이번 실행이 만든 원본은 형식 검사를 받는다
            self.assertFalse(self.lines[i].startswith(" "))    # 요일 조건 안이 아니라 매일
            self.assertRegex(self.lines[i], r'\|\| echo "⚠️ ')

    def test_ig_artists_new_tags_daily_after_insta_inside_aside_block(self):
        aside_if = self._one("command -v aside")
        aside_else = next(i for i in range(aside_if, len(self.lines)) if self.lines[i].strip() == "else")
        insta = self._one("scripts/collect_insta.py")
        plain = self._hits(lambda line: "scripts/collect_ig_artists.py" in line and "--handles-file" not in line)
        self.assertEqual(len(plain), 1, "새로 태그된 계정용 collect_ig_artists.py 줄이 한 번 있어야 함")
        i = plain[0]
        self.assertTrue(insta < i < aside_else)                # 그날 인스타 글의 새 태그를 읽고, aside 묶음 안
        self.assertIn("--limit", self.lines[i])                # 인스타 차단 위험 관리: 하루 상한
        self.assertRegex(self.lines[i], r'\|\| echo "⚠️ ')
        monday = self._one('date +%u)" = 1 ]; then   # 월요일: 팔로워')
        monday_end = next(j for j in range(monday, len(self.lines)) if self.lines[j].strip() == "fi")
        self.assertFalse(monday < i < monday_end)              # 월요일만이 아니라 매일


class DailyRunYtSearchTest(unittest.TestCase):
    """유튜브 채널 검색(하루 30번, search.list 100단위)은 횟수는 그대로, 홀수일은 사진 빈칸 팀(--photo-gaps)·짝수일은 바로 듣기 빈칸 팀 (2026-12-01)."""

    def test_yt_search_alternates_photo_gaps_on_odd_days(self):
        lines = [l for l in SCRIPT.read_text(encoding="utf-8").splitlines()
                 if "scripts/yt_channel_search.py" in l and not l.lstrip().startswith("#")]
        self.assertEqual(len(lines), 1)
        line = lines[0]
        self.assertIn("--max-searches 30", line)
        self.assertRegex(line, r'\[ "\$ODD" = 1 \] && echo --photo-gaps')
        self.assertRegex(line, r'\|\| echo "⚠️ ')


class DailyRunEventsTest(unittest.TestCase):
    """공연·파티 한 줄 표(계획 ②③): 모스·VISLA 파티 수집이 시간 제한 안에서 매일 돌고, 그 뒤 이벤트 표를 만든다."""

    def setUp(self):
        self.lines = SCRIPT.read_text(encoding="utf-8").splitlines()

    def _one(self, needle):
        hits = [i for i, line in enumerate(self.lines) if needle in line and not line.lstrip().startswith("#")]
        self.assertEqual(len(hits), 1, f"{needle} 줄이 정확히 한 번 있어야 함")
        return hits[0]

    def test_party_collectors_run_timed_outside_aside_and_failures_continue(self):
        aside_if = self._one("command -v aside")
        for needle in ("scripts/collect_moss.py", "scripts/collect_visla_parties.py"):
            i = self._one(needle)
            self.assertLess(i, aside_if)                                   # 공개 페이지·API라 aside 묶음 밖(앞)
            self.assertRegex(self.lines[i], r'\$T --limit \d+ ')            # run_timed 시간 제한
            self.assertRegex(self.lines[i], r'\|\| echo "⚠️ ')

    def test_ra_inside_aside_block_run_timed(self):
        aside_if, i = self._one("command -v aside"), self._one("scripts/collect_ra.py")
        else_i = next(j for j in range(aside_if, len(self.lines)) if self.lines[j].strip() == "else")
        self.assertTrue(aside_if < i < else_i)                             # aside 브라우저가 있어야 읽힘
        self.assertRegex(self.lines[i], r'\$T --limit \d+ ')
        self.assertRegex(self.lines[i], r'\|\| echo "⚠️ ')
        self.assertLess(i, self._one("scripts/build_events.py"))

    def test_ticket_links_after_kopis_and_gigs_before_build_events(self):
        t = self._one("scripts/ticket_links.py")
        self.assertLess(self._one("scripts/collect_kopis.py"), t)
        self.assertLess(self._one("scripts/collect_gigs.py"), t)
        self.assertLess(t, self._one("scripts/build_events.py"))
        self.assertRegex(self.lines[t], r'\$T --limit \d+ ')
        self.assertRegex(self.lines[t], r'\|\| echo "⚠️ ')

    def test_build_events_after_gig_collection_and_venue_xref(self):
        b = self._one("scripts/build_events.py")
        self.assertLess(self._one("scripts/collect_gigs.py"), b)           # 그날 공연 원본을 읽음
        self.assertLess(self._one("scripts/collect_moss.py"), b)
        self.assertLess(self._one("scripts/venue_xref.py"), b)             # 공연장 연결표를 새로 만든 뒤
        self.assertRegex(self.lines[b], r'\|\| echo "⚠️ ')



class DailyRunTasteTest(unittest.TestCase):
    """취향 추천 1차(계획 ⑤): 이벤트 표를 만든 뒤 '비슷한 팀'(ALS)을 시간 제한 안에서 다시 계산한다."""

    def setUp(self):
        self.lines = SCRIPT.read_text(encoding="utf-8").splitlines()

    def _one(self, needle):
        hits = [i for i, line in enumerate(self.lines) if needle in line and not line.lstrip().startswith("#")]
        self.assertEqual(len(hits), 1, f"{needle} 줄이 정확히 한 번 있어야 함")
        return hits[0]

    def test_insta_caption_dates_inside_aside_after_insta_before_build_events(self):
        i = self._one("scripts/insta_caption_dates.py")
        aside_if = self._one("command -v aside")
        aside_else = next(j for j in range(aside_if, len(self.lines)) if self.lines[j].strip() == "else")
        self.assertTrue(aside_if < i < aside_else)                         # aside 브라우저로 글을 연다
        self.assertLess(self._one("scripts/collect_insta.py"), i)
        self.assertLess(i, self._one("scripts/build_events.py"))           # 채운 날짜를 이벤트 표가 읽음
        self.assertRegex(self.lines[i], r'\$T --limit \d+ ')
        self.assertRegex(self.lines[i], r'\|\| echo "⚠️ ')

    def test_taste_als_after_build_events_timed_and_failure_continues(self):
        i = self._one("scripts/taste_als.py")
        self.assertLess(self._one("scripts/build_events.py"), i)          # events.parquet 를 읽음
        self.assertRegex(self.lines[i], r'\$T --limit \d+ ')
        self.assertRegex(self.lines[i], r'\|\| echo "⚠️ ')


if __name__ == "__main__":
    unittest.main()

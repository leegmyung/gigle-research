"""EBS 헬로루키 지난 응모작(응모 = 가장 이른 단계 후보 신호) 수집기 테스트 — aside 없이 가상 HTML로."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import collect_hello_rookie_applicants as hr  # noqa: E402
import validate_csv  # noqa: E402

ITEM = """<li><a href="/space/rookie/audition/lastlist/13085"><span class="thumb"><img class="thumb" src="x.png" alt="이파란"></span>
<div class="info"><span class="tit">험난한 길 (이파란)</span><span class="artist">이파란</span>
<div class="add_info">응모일 : 2026.07.06<br>프로그레시브 록 / 얼터너티브 록</div></div></a></li>"""
ITEM2 = ITEM.replace("13085", "13084").replace("이파란", "마이야르").replace("험난한 길 (마이야르)", "잭다니엘") \
    .replace("2026.07.06", "2026.06.30").replace("프로그레시브 록 / 얼터너티브 록", "indie rock")
NO_DATE = ITEM.replace("응모일 : 2026.07.06<br>", "")


class ParseTest(unittest.TestCase):
    def test_item_fields_only_public_list_info(self):
        [it] = hr.parse_items([ITEM])
        self.assertEqual(it, {"id": "13085", "artist": "이파란", "title": "험난한 길 (이파란)",
                              "applied": "2026-07-06", "genre": "프로그레시브 록 / 얼터너티브 록",
                              "url": "https://www.ebs.co.kr/space/rookie/audition/lastlist/13085"})

    def test_item_without_date_or_artist_skipped(self):
        self.assertEqual(hr.parse_items([NO_DATE]), [])

    def test_rows_are_applied_stage_with_month_date(self):
        [row] = hr.to_rows(hr.parse_items([ITEM]), "2026-11-29T10:00:00+09:00")
        self.assertEqual((row["program"], row["stage"], row["round"], row["source"]),
                         ("hello_rookie_applicant", "applied", "2026", "ebs"))
        self.assertEqual(row["announced_at"], "2026-07")       # 응모 달 — 시점 규칙이 그달 마지막 날로 읽음(공개 시점 보수적)
        self.assertEqual(row["artist_text"], "이파란")
        self.assertIn("험난한 길", row["note"])

    def test_written_file_passes_validator(self):
        rows = hr.to_rows(hr.parse_items([ITEM, ITEM2]), "2026-11-29T10:00:00+09:00")
        with tempfile.TemporaryDirectory() as d:
            path = hr.write_csv(rows, Path(d), "2026-11-29")
            errs = [i for i in validate_csv.validate_file(path) if i.level == "error"]
            self.assertTrue(path.name.startswith("raw_kr_selection_2026-11-29_hello_rookie_applicants"))
        self.assertEqual(errs, [])


class CollectTest(unittest.TestCase):
    def test_js_has_year_and_pages(self):
        js = hr.list_js(2022, [3, 4])
        self.assertIn("selYear=", js)
        self.assertIn("2022", js)
        self.assertIn("[3, 4]", js)

    def test_year_stops_at_empty_page_and_skips_seen(self):
        pages = {1: [ITEM], 2: [ITEM2], 3: []}
        calls = []

        def fake_run(code):
            import re
            nums = json.loads(re.search(r"const pages = (\[[^\]]*\])", code).group(1))
            calls.append(nums)
            return [{"page": n, "items": pages.get(n, [])} for n in nums]

        with tempfile.TemporaryDirectory() as d:
            state = Path(d) / "state.json"
            state.write_text(json.dumps({"seen": ["13084"]}), encoding="utf-8")
            items, st = hr.collect_year(2026, state, batch=2, run=fake_run)
            saved = json.loads(state.read_text(encoding="utf-8"))
        self.assertEqual([i["id"] for i in items], ["13085"])        # 이미 본 13084 는 뺌
        self.assertEqual(calls, [[1, 2], [3, 4], [3, 4]])      # 빈 쪽은 한 번 다시 읽고(일시적으로 빈 경우) 그래도 비면 끝
        self.assertEqual(st["pages"], 2)
        self.assertEqual(sorted(saved["seen"]), ["13084", "13085"])


if __name__ == "__main__":
    unittest.main()


class RetryAndDedupeTest(unittest.TestCase):
    def test_transient_empty_page_is_retried_once(self):
        served = {"n3": 0}

        def fake_run(code):
            import re
            nums = json.loads(re.search(r"const pages = (\[[^\]]*\])", code).group(1))
            out = []
            for n in nums:
                if n == 3:
                    served["n3"] += 1
                    out.append({"page": 3, "items": [] if served["n3"] == 1 else [ITEM2]})   # 첫 번째만 비어 옴
                elif n < 3:
                    out.append({"page": n, "items": [ITEM.replace("13085", str(13000 + n))]})
                else:
                    out.append({"page": n, "items": []})
            return out

        with tempfile.TemporaryDirectory() as d:
            items, st = hr.collect_year(2026, Path(d) / "s.json", batch=2, run=fake_run)
        self.assertEqual(st["pages"], 3)                     # 3쪽을 다시 읽어 채움
        self.assertIn("13084", [i["id"] for i in items])

    def test_one_row_per_artist_per_year_earliest(self):
        later = ITEM.replace("13085", "13999").replace("2026.07.06", "2026.09.01")
        rows = hr.to_rows(hr.parse_items([later, ITEM]), "2026-11-29T10:00:00+09:00")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["announced_at"], "2026-07")
        self.assertIn("응모 2번", rows[0]["note"])

import sys
import tempfile
import unittest
import urllib.error
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import kopis_api as ka  # noqa: E402

FAKE_KEY = "0123456789abcdef0123456789abcdef"

LIST_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?><dbs>
<db><mt20id>PF307386</mt20id><prfnm>문래재즈IN, 연중기획: 김병렬 &amp; Friends</prfnm><prfpdfrom>2026.11.28</prfpdfrom>
<prfpdto>2026.11.28</prfpdto><fcltynm>문래재즈IN</fcltynm><poster>http://www.kopis.or.kr/upload/p.jpg</poster>
<area>서울특별시</area><genrenm>대중음악</genrenm><openrun>N</openrun><prfstate>공연완료</prfstate></db>
<db><mt20id>PF1</mt20id><prfnm>B</prfnm><prfpdfrom>2026.11.01</prfpdfrom><prfpdto>2026.11.02</prfpdto>
<fcltynm>X</fcltynm><area>부산광역시</area></db></dbs>"""

ERROR_XML = """<?xml version="1.0" encoding="UTF-8"?><dbs><db><returncode>06</returncode>
<errmsg>최대 조회수는 100건까지 가능합니다.</errmsg></db></dbs>"""

DETAIL_XML = """<?xml version="1.0" encoding="UTF-8"?><dbs><db><mt20id>PF307386</mt20id><mt13id>FC002088-01</mt13id>
<prfnm>문래재즈IN, 연중기획: 김병렬 &amp; Friends</prfnm><prfpdfrom>2026.11.28</prfpdfrom><prfpdto>2026.11.28</prfpdto>
<fcltynm>문래재즈IN (문래재즈IN)</fcltynm><prfcast>김병렬, 박지용, 권혜리</prfcast><prfcrew> </prfcrew>
<entrpsnmP> </entrpsnmP><pcseguidance>전석 30,000원</pcseguidance><area>서울특별시</area><genrenm>대중음악</genrenm>
<festival>N</festival><prfstate>공연중</prfstate><mt10id>FC002088</mt10id><dtguidance>토요일(19:00)</dtguidance>
<updatedate>2026-11-27 18:00:03.195837</updatedate></db></dbs>"""

FACILITY_XML = """<?xml version="1.0" encoding="UTF-8"?><dbs><db><fcltynm>문래재즈IN</fcltynm><mt10id>FC002088</mt10id>
<mt13cnt>1</mt13cnt><fcltychartr>민간(대학로 외)</fcltychartr><seatscale>60</seatscale>
<adres>서울특별시 영등포구 도림로 475 (문래동4가)</adres><la>37.516133900000000</la><lo>126.89065950000000</lo>
<mt13s><mt13><prfplcnm>문래재즈IN</prfplcnm><mt13id>FC002088-01</mt13id><seatscale>60</seatscale></mt13></mt13s>
</db></dbs>"""

FACILITY_LIST_XML = """<?xml version="1.0" encoding="UTF-8"?><dbs>
<db><fcltynm> 네이버 아레나	</fcltynm><mt10id>FC003670</mt10id><mt13cnt>5</mt13cnt><sidonm>인천</sidonm>
<gugunnm>영종구</gugunnm></db></dbs>"""


class KeyTest(unittest.TestCase):
    def test_reads_key_from_environment_first(self):
        self.assertEqual(ka.load_key({"KOPIS_API_KEY": " k1 "}, env_path=Path("/nonexistent")), "k1")

    def test_reads_key_from_env_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / ".env"
            p.write_text("OTHER=1\nKOPIS_API_KEY='abc'\n", encoding="utf-8")
            self.assertEqual(ka.load_key({}, env_path=p), "abc")

    def test_missing_key_raises_without_value(self):
        with self.assertRaises(ka.KopisError) as cm:
            ka.load_key({}, env_path=Path("/nonexistent"))
        self.assertIn("KOPIS_API_KEY", str(cm.exception))


class RedactTest(unittest.TestCase):
    def test_hides_key_in_text(self):
        text = f"HTTP Error for http://x/?service={FAKE_KEY}&a=1"
        self.assertNotIn(FAKE_KEY, ka.redact(text, FAKE_KEY))
        self.assertIn("service=***", ka.redact(text, FAKE_KEY))

    def test_empty_key_leaves_text(self):
        self.assertEqual(ka.redact("abc", ""), "abc")


class ClientTest(unittest.TestCase):
    def test_get_builds_url_with_key_and_params(self):
        seen = []

        def opener(url):
            seen.append(url)
            return LIST_XML.encode("utf-8")

        c = ka.Client(FAKE_KEY, opener=opener, pause_sec=0)
        root = c.get("pblprfr", stdate="20261101", eddate="20261130", cpage=1, rows=100, shcate="CCCD")
        self.assertTrue(seen[0].startswith(ka.BASE_URL + "pblprfr?"))
        self.assertIn("service=" + FAKE_KEY, seen[0])
        self.assertIn("shcate=CCCD", seen[0])
        self.assertEqual(len(root.findall("db")), 2)
        self.assertEqual(c.calls, 1)

    def test_network_error_message_never_contains_key(self):
        def opener(url):
            raise urllib.error.URLError(f"timed out for {url}")

        c = ka.Client(FAKE_KEY, opener=opener, pause_sec=0, retries=0)
        with self.assertRaises(ka.KopisError) as cm:
            c.get("pblprfr/PF1")
        self.assertNotIn(FAKE_KEY, str(cm.exception))
        self.assertIsNone(cm.exception.__cause__)

    def test_firewall_block_waits_then_retries(self):
        import io
        calls, waits = [], []

        def opener(url):
            calls.append(url)
            if len(calls) == 1:
                raise urllib.error.HTTPError(url, 400, "Bad Request", {},
                                             io.BytesIO(b"<H1>Request Blocked</H1>"))
            return LIST_XML.encode("utf-8")

        c = ka.Client(FAKE_KEY, opener=opener, pause_sec=0, sleep=waits.append)
        c.get("pblprfr")
        self.assertEqual(len(calls), 2)
        self.assertIn(ka.BLOCK_WAIT_SEC, waits)
        self.assertEqual(c.blocks, 1)

    def test_firewall_block_gives_up_after_limit(self):
        import io

        def opener(url):
            raise urllib.error.HTTPError(url, 400, "Bad Request", {}, io.BytesIO(b"Request Blocked"))

        c = ka.Client(FAKE_KEY, opener=opener, pause_sec=0, sleep=lambda s: None)
        with self.assertRaises(ka.KopisError) as cm:
            c.get("pblprfr")
        self.assertIn("차단", str(cm.exception))
        self.assertNotIn(FAKE_KEY, str(cm.exception))

    def test_api_error_xml_raises(self):
        c = ka.Client(FAKE_KEY, opener=lambda url: ERROR_XML.encode("utf-8"), pause_sec=0)
        with self.assertRaises(ka.KopisError) as cm:
            c.get("pblprfr")
        self.assertIn("06", str(cm.exception))
        self.assertIn("100건", str(cm.exception))

    def test_broken_xml_raises(self):
        c = ka.Client(FAKE_KEY, opener=lambda url: b"<html>oops", pause_sec=0)
        with self.assertRaises(ka.KopisError):
            c.get("pblprfr")


class ParseTest(unittest.TestCase):
    def test_parse_list(self):
        items = ka.parse_list(ka.parse_xml(LIST_XML.encode("utf-8")))
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0]["mt20id"], "PF307386")
        self.assertEqual(items[0]["prfnm"], "문래재즈IN, 연중기획: 김병렬 & Friends")
        self.assertEqual(items[0]["prfpdfrom"], "2026-11-28")
        self.assertEqual(items[1]["area"], "부산광역시")

    def test_parse_detail(self):
        d = ka.parse_detail(ka.parse_xml(DETAIL_XML.encode("utf-8")))
        self.assertEqual(d["mt20id"], "PF307386")
        self.assertEqual(d["prfcast"], "김병렬, 박지용, 권혜리")
        self.assertEqual(d["prfcrew"], "")
        self.assertEqual(d["mt10id"], "FC002088")
        self.assertEqual(d["prfpdto"], "2026-11-28")
        self.assertEqual(d["dtguidance"], "토요일(19:00)")

    def test_parse_detail_empty_is_none(self):
        self.assertIsNone(ka.parse_detail(ka.parse_xml(b"<dbs></dbs>")))

    def test_parse_facility(self):
        f = ka.parse_facility(ka.parse_xml(FACILITY_XML.encode("utf-8")))
        self.assertEqual(f["mt10id"], "FC002088")
        self.assertEqual(f["seatscale"], 60)
        self.assertEqual(f["halls"], [{"name": "문래재즈IN", "id": "FC002088-01", "seats": 60}])
        self.assertAlmostEqual(f["la"], 37.5161339)
        self.assertAlmostEqual(f["lo"], 126.8906595)
        self.assertTrue(f["adres"].startswith("서울특별시 영등포구 도림로 475"))

    def test_parse_facility_list_strips_names(self):
        rows = ka.parse_facility_list(ka.parse_xml(FACILITY_LIST_XML.encode("utf-8")))
        self.assertEqual(rows, [{"mt10id": "FC003670", "fcltynm": "네이버 아레나", "sidonm": "인천",
                                 "gugunnm": "영종구", "mt13cnt": "5"}])


class WindowTest(unittest.TestCase):
    def test_windows_never_exceed_31_days(self):
        ws = ka.windows(date(2024, 11, 28), date(2026, 11, 28))
        self.assertEqual(ws[0][0], date(2024, 11, 28))
        self.assertEqual(ws[-1][1], date(2026, 11, 28))
        for a, b in ws:
            self.assertLessEqual((b - a).days + 1, 31)
        for (a1, b1), (a2, b2) in zip(ws, ws[1:]):
            self.assertEqual((a2 - b1).days, 1)

    def test_single_day(self):
        self.assertEqual(ka.windows(date(2026, 1, 1), date(2026, 1, 1)), [(date(2026, 1, 1), date(2026, 1, 1))])

    def test_page_url_for_people(self):
        self.assertEqual(ka.performance_url("PF1"),
                         "https://kopis.or.kr/por/db/pblprfr/pblprfrView.do?menuId=MNU_00020&mt20Id=PF1")
        self.assertIn("mt10Id=FC1", ka.facility_url("FC1"))


if __name__ == "__main__":
    unittest.main()

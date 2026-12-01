"""검수 결과 반영 (scripts/apply_review.py) — #/review 내보내기 CSV → 누적·적용 제안·확인 완료·표본 정확도."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import apply_review as ar  # noqa: E402
import review_queue as rq  # noqa: E402


def row(team, reason, verdict, memo="", detail="확인할 것", at="2026-11-29", label=""):
    return {"team_key": team, "display_name": team.upper(), "reason": reason, "reason_label": label or reason,
            "verdict": verdict, "verdict_label": "", "memo": memo, "detail": detail, "checked_at": at}


class ParseTest(unittest.TestCase):
    def test_parse_reason(self):
        self.assertEqual(ar.parse_reason("sample_debut@2026-11"), ("sample", "debut", "2026-11"))
        self.assertEqual(ar.parse_reason("link_mid"), ("queue", "link_mid", ""))

    def test_clean_rows_drops_broken_lines_and_fixes_dates(self):
        rows, dropped = ar.clean_rows([row("a", "genre", "wrong"), row("", "genre", "right"), row("b", "genre", "maybe"),
                                       row("c", "genre", "right", at="어제")], today="2026-11-30")
        self.assertEqual([r["team_key"] for r in rows], ["a", "c"])
        self.assertEqual(dropped, 2)
        self.assertEqual(rows[1]["checked_at"], "2026-11-30")

    def test_merge_keeps_latest_verdict_per_team_and_reason(self):
        old = [row("a", "genre", "unsure", at="2026-11-28"), row("b", "genre", "right", at="2026-11-28")]
        new = [row("a", "genre", "wrong", at="2026-11-29"), row("b", "genre", "wrong", at="2026-11-20")]
        merged = {r["team_key"]: r["verdict"] for r in ar.merge_results(old, new)}
        self.assertEqual(merged, {"a": "wrong", "b": "right"})      # 더 옛 날짜의 결과는 덮지 못함


class SuggestionTest(unittest.TestCase):
    def targets(self, rows):
        return [(s["team_key"], s["target"]) for s in ar.suggestions(rows)]

    def test_each_reason_maps_to_its_config_file(self):
        rows = [row("a", "newcomer_unverified", "wrong", memo="2019-03 데뷔"),
                row("b", "link_mid", "wrong", detail="인스타 @b_band 연결 확신 보통(mid)"),
                row("c", "duplicate", "right", detail="'씨'(c2)와 같은 팀일 수 있음 — 한영 병기"),
                row("d", "genre", "wrong", memo="재즈"),
                row("e", "established", "right", detail="가장 이른 기록 2015-04-01 (멜론 데뷔일) — 5년보다 이름, 출처 1곳"),
                row("f", "sample_link@2026-11", "wrong", detail="멜론 연결이 이 팀 것이 맞나요? — https://www.melon.com/artist/detail.htm?artistId=9")]
        self.assertEqual(self.targets(rows), [
            ("a", "config/debut_overrides.json"), ("b", "config/link_blocklist.json"),
            ("c", "config/artist_aliases.json#aliases"), ("d", "config/genre_overrides.json"),
            ("e", "config/debut_overrides.json"), ("f", "config/link_blocklist.json")])

    def test_drafts_carry_what_can_be_read_and_list_what_is_missing(self):
        s = ar.suggestions([row("a", "newcomer_unverified", "wrong", memo="2019-03 데뷔, 나무위키")])[0]
        self.assertEqual(s["draft"]["debut"], "2019-03-01")
        self.assertEqual(s["draft"]["checked"], "2026-11-29")
        self.assertIn("evidence", s["needs"])
        link = ar.suggestions([row("b", "link_mid", "wrong", detail="인스타 @b_band 연결 확신 보통(mid)")])[0]
        self.assertEqual((link["draft"]["platform"], link["draft"]["ref"]), ("instagram", "b_band"))
        dup = ar.suggestions([row("c", "duplicate", "right", detail="'씨'(c2)와 같은 팀일 수 있음 — 한영 병기")])[0]
        self.assertEqual(dup["draft"]["other_key"], "c2")

    def test_namesake_draft_names_the_wrong_profile_number(self):
        s = ar.suggestions([row("w", "namesake", "right", detail="대형 기획사 소속 프로필인데 인디 공연 신호가 있음 (Young K melon:895389 ((주)JYP엔터테인먼트))")])[0]
        self.assertEqual((s["draft"]["platform"], s["draft"]["not"]), ("melon", ["895389"]))      # 붙어 있던 번호 = 막을 번호
        self.assertEqual(s["needs"], ["id", "evidence"])                                          # 맞는 번호와 근거는 사람이
        two = ar.suggestions([row("r", "namesake", "right", detail="한 팀에 플랫폼 번호가 여러 개 (ROSIE melon 2190397, 5213636)")])[0]
        self.assertEqual(two["draft"]["not"], ["2190397", "5213636"])                             # 둘 중 맞는 것을 id 로, 나머지를 not 으로

    def test_no_suggestion_when_nothing_to_change(self):
        rows = [row("a", "genre", "right"), row("b", "link_mid", "unsure"), row("c", "sample_debut@2026-11", "right"),
                row("d", "duplicate", "wrong")]
        self.assertEqual(self.targets(rows), [("d", "config/artist_aliases.json#distinct")])   # 다른 팀 확인 → 다시 안 뜨게


class ConfirmedAndSampleTest(unittest.TestCase):
    def test_only_right_queue_rows_are_confirmed_without_memo(self):
        rows = [row("a", "genre", "right", memo="개인 메모"), row("b", "genre", "wrong"), row("c", "sample_debut@2026-11", "right")]
        conf = ar.confirmed_entries(rows)
        self.assertEqual(list(conf), ["a|genre"])
        self.assertEqual(conf["a|genre"], {"checked": "2026-11-29", "detail_hash": rq.detail_hash("확인할 것")})

    def test_confirmed_entries_use_key_hash_and_sub_keys_when_exported(self):
        r = {**row("a", "newcomer_unverified", "right"), "key_hash": "kn", "sub_keys": '[{"reason": "genre", "key_hash": "kg"}]'}
        old_export = row("b", "genre", "right")                                   # 옛 내보내기 파일(칸 없음)도 읽힌다
        conf = ar.confirmed_entries([r, old_export])
        self.assertEqual(conf["a|newcomer_unverified"], {"checked": "2026-11-29", "key_hash": "kn", "detail_hash": rq.detail_hash("확인할 것")})
        self.assertEqual(conf["a|genre"], {"checked": "2026-11-29", "key_hash": "kg"})
        self.assertEqual(conf["b|genre"], {"checked": "2026-11-29", "detail_hash": rq.detail_hash("확인할 것")})
        broken = {**row("c", "genre", "right"), "sub_keys": "깨진 글자"}
        self.assertEqual(list(ar.confirmed_entries([broken])), ["c|genre"])

    def test_sample_summary_counts_by_month_and_item(self):
        rows = [row("a", "sample_debut@2026-11", "right"), row("b", "sample_debut@2026-11", "wrong"),
                row("c", "sample_debut@2026-11", "unsure"), row("d", "sample_link@2026-12", "right"), row("e", "genre", "right")]
        self.assertEqual(ar.sample_summary(rows), {
            "2026-11": {"debut": {"right": 1, "wrong": 1, "unsure": 1}},
            "2026-12": {"link": {"right": 1, "wrong": 0, "unsure": 0}}})


HEAD = "team_key,display_name,reason,reason_label,verdict,verdict_label,memo,detail,checked_at,key_hash,sub_keys"


class PasteTest(unittest.TestCase):
    def test_plain_copy_with_commas_quotes_and_line_breaks_inside_cells(self):
        text = HEAD + '\na,A,genre,장르 추정·빈칸,wrong,틀림,"재즈, ""퓨전""\n둘째 줄",짐작,2026-11-29,kg,\n'
        rows = ar.parse_pasted(text)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["memo"], '재즈, "퓨전"\n둘째 줄')
        self.assertEqual(rows[0]["key_hash"], "kg")

    def test_chat_wrapping_is_tolerated(self):
        text = ("검수 결과 붙여요!\r\n```csv\r\n\ufeff" + HEAD + "\r\n"
                "a,A,genre,장르 추정·빈칸,right,맞음,,짐작,2026-11-29,kg,   \r\n"
                "b,B,link_mid,연결 애매,wrong,틀림,“동명이인, 다른 팀”,인스타 @b_band,2026-11-29,kb,\r\n```\r\n고마워요")
        rows = ar.parse_pasted(text)
        self.assertEqual([r["team_key"] for r in rows], ["a", "b"])           # 앞뒤 말·코드 울타리·BOM·CRLF 무시
        self.assertEqual(rows[1]["memo"], "동명이인, 다른 팀")                  # 둥근 따옴표로 바뀌어도 한 칸
        self.assertEqual(rows[0]["sub_keys"], "")

    def test_tab_separated_and_old_header_without_new_columns(self):
        old_head = "team_key\tdisplay_name\treason\treason_label\tverdict\tverdict_label\tmemo\tdetail\tchecked_at"
        rows = ar.parse_pasted(old_head + "\na\tA\tgenre\t장르\tright\t맞음\t\t짐작\t2026-11-29\n")
        self.assertEqual((rows[0]["team_key"], rows[0]["verdict"]), ("a", "right"))

    def test_no_header_means_nothing_readable(self):
        self.assertEqual(ar.parse_pasted("안녕하세요\n검수 다 했어요"), [])

    def test_sub_keys_json_survives_paste(self):
        text = HEAD + '\na,A,newcomer_unverified,신인 미확인,right,맞음,,문장,2026-11-29,kn,"[{""reason"": ""genre"", ""key_hash"": ""kg""}]"\n'
        conf = ar.confirmed_entries(ar.clean_rows(ar.parse_pasted(text), "2026-11-29")[0])
        self.assertEqual(sorted(conf), ["a|genre", "a|newcomer_unverified"])


class CliTest(unittest.TestCase):
    def test_paste_from_stdin_into_a_rehearsal_folder_leaves_real_files_alone(self):
        import io
        text = HEAD + ("\na,A,genre,장르 추정·빈칸,wrong,틀림,재즈,짐작,2026-11-29,kg,"
                       "\nb,B,genre,장르 추정·빈칸,right,맞음,,짐작,2026-11-29,kb,"
                       "\nc,C,sample_debut@2026-11,표본 · 데뷔일,right,맞음,,데뷔,2026-11-29,,\n")
        real = ar.Paths().confirmed.read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as d:
            old = sys.stdin
            sys.stdin = io.StringIO(text)
            try:
                code = ar.main(["--paste", "--out-dir", d])
            finally:
                sys.stdin = old
            self.assertEqual(code, 0)
            out = Path(d)
            self.assertIn("config/genre_overrides.json", (out / "review_results" / "apply_suggestions.md").read_text(encoding="utf-8"))
            self.assertEqual(list(json.loads((out / "review_confirmed.json").read_text(encoding="utf-8"))["confirmed"]), ["b|genre"])
            self.assertEqual(json.loads((out / "quality_sample_results.json").read_text(encoding="utf-8"))["months"]["2026-11"]["debut"]["right"], 1)
        self.assertEqual(ar.Paths().confirmed.read_text(encoding="utf-8"), real)    # 실제 확인 표는 그대로

    def test_needs_a_file_or_paste(self):
        self.assertEqual(ar.main([]), 1)


class DropConfirmedTest(unittest.TestCase):
    def test_review_queue_skips_confirmed_rows_until_detail_changes(self):
        rows = [{"team_key": "a", "reason": "genre", "detail": "대표 장르 빈칸"},
                {"team_key": "b", "reason": "genre", "detail": "새 근거"},
                {"team_key": "c", "reason": "genre", "detail": "x"}]
        confirmed = {"a|genre": {"checked": "2026-11-29", "detail_hash": rq.detail_hash("대표 장르 빈칸")},
                     "b|genre": {"checked": "2026-11-29", "detail_hash": rq.detail_hash("옛 근거")}}
        self.assertEqual([r["team_key"] for r in rq.drop_confirmed(rows, confirmed)], ["b", "c"])


class ApplyFilesTest(unittest.TestCase):
    def test_apply_writes_store_suggestions_confirmed_and_sample_results(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            src = d / "export.csv"
            src.write_text("﻿team_key,display_name,reason,reason_label,verdict,verdict_label,memo,detail,checked_at\n"
                           "a,A,genre,장르 추정·빈칸,right,맞음,,대표 장르 빈칸,2026-11-29\n"
                           "b,B,genre,장르 추정·빈칸,wrong,틀림,\"재즈, 확실\",짐작,2026-11-29\n"
                           "c,C,sample_debut@2026-11,표본 · 데뷔일,right,맞음,,데뷔,2026-11-29\n", encoding="utf-8")
            paths = ar.Paths(store=d / "records", confirmed=d / "confirmed.json", sample=d / "sample.json")
            summary = ar.apply(src, paths, today="2026-11-29")
            self.assertEqual((summary["rows"], summary["suggestions"], summary["confirmed"]), (3, 1, 1))
            self.assertEqual(json.loads(paths.confirmed.read_text(encoding="utf-8"))["confirmed"]["a|genre"]["checked"], "2026-11-29")
            self.assertEqual(json.loads(paths.sample.read_text(encoding="utf-8"))["months"]["2026-11"]["debut"]["right"], 1)
            sug = json.loads((paths.store / "apply_suggestions.json").read_text(encoding="utf-8"))
            self.assertEqual(sug["suggestions"][0]["memo"], "재즈, 확실")
            self.assertIn("config/genre_overrides.json", (paths.store / "apply_suggestions.md").read_text(encoding="utf-8"))
            (paths.store / "results.csv").unlink()                         # 누적본이 사라져도 예전 확인은 남는다
            src2 = d / "export2.csv"
            src2.write_text("team_key,display_name,reason,reason_label,verdict,verdict_label,memo,detail,checked_at\n"
                            "z,Z,genre,장르 추정·빈칸,right,맞음,,빈칸,2026-11-30\n", encoding="utf-8")
            ar.apply(src2, paths, today="2026-11-30")
            kept = json.loads(paths.confirmed.read_text(encoding="utf-8"))["confirmed"]
            self.assertEqual(sorted(kept), ["a|genre", "z|genre"])
            self.assertIn("2026-11", json.loads(paths.sample.read_text(encoding="utf-8"))["months"])
            (paths.store / "results.csv").unlink()
            ar.apply(src, paths, today="2026-11-29")
            ar.apply(src, paths, today="2026-11-29")                       # 같은 파일을 또 넣어도 늘지 않음
            self.assertEqual(len((paths.store / "results.csv").read_text(encoding="utf-8").strip().splitlines()), 4)


class NotesTest(unittest.TestCase):
    """판정 없이 메모만 남긴 줄(예: '데뷔는 됐지만 안 뜬 팀은 신인인가?')도 버리지 않고 notes.csv 에 쌓는다 (2026-11-29)."""
    def test_memo_only_rows_go_to_notes(self):
        with tempfile.TemporaryDirectory() as d:
            paths = ar.rehearsal_paths(Path(d))
            rows = [row("아토", "established", "", memo="안 뜬 팀은 신인인가?"), row("a", "genre", "right"), row("b", "genre", "")]
            s = ar.apply_rows(rows, paths, today="2026-11-29")
            self.assertEqual((s["rows"], s["notes"], s["memos"]), (1, 1, 1))
            notes = (paths.store / "notes.csv").read_text(encoding="utf-8")
            self.assertIn("안 뜬 팀은 신인인가?", notes)
            ar.apply_rows(rows, paths, today="2026-11-29")
            self.assertEqual(len((paths.store / "notes.csv").read_text(encoding="utf-8").strip().splitlines()), 2)
            self.assertEqual(ar.apply_rows([row("c", "genre", "", memo="x")], paths, today="2026-11-29", dry_run=True)["notes"], 1)


class YoutubeConfirmTest(unittest.TestCase):
    """'연결 애매' 유튜브 줄을 '맞음'으로 확인하면 review_confirmed 에 채널 번호(youtube 칸)도 — 다른 연결 애매와 한 줄로 합쳐져
    핵심 값 지문이 달라도 collect_yt_channels 가 그 채널을 다시 쓰게 (2026-12-01)."""
    cid = "UC" + "a" * 22
    pending = {"a": {"channel_id": cid, "title": "Ay Official", "pending": True},
               "b": {"channel_id": "UC" + "b" * 22, "title": "Bee", "evidence": "영상 제목"}}

    def yt_row(self, team, verdict, detail):
        return {**row(team, "link_mid", verdict), "detail": detail, "key_hash": "merged00"}

    def test_right_youtube_row_records_channel(self):
        r = self.yt_row("a", "right", "묶인 표기: 에이 · 유튜브 채널 'Ay Official' 연결 확신 낮음 — 검색으로만 찾음")
        self.assertEqual(ar.confirmed_entries([r], self.pending)["a|link_mid"]["youtube"], self.cid)

    def test_no_youtube_field_without_matching_pending_channel(self):
        plain = self.yt_row("a", "right", "여러 표기를 한 팀으로 묶은 확신이 보통(mid)")            # 유튜브 문장 없음
        other = self.yt_row("b", "right", "유튜브 채널 'Bee' 연결 확신 낮음")                    # 보류 아님
        renamed = self.yt_row("a", "right", "유튜브 채널 'Other Name' 연결 확신 낮음")           # 지금 보류 채널과 이름이 다름
        wrong = self.yt_row("a", "wrong", "유튜브 채널 'Ay Official' 연결 확신 낮음")
        conf = ar.confirmed_entries([plain, other, renamed, wrong], self.pending)
        self.assertNotIn("youtube", conf.get("a|link_mid", {}))
        self.assertNotIn("youtube", conf["b|link_mid"])
        self.assertEqual(ar.confirmed_entries([plain]), ar.confirmed_entries([plain], {}))   # 상태 없이도 그대로

    def test_apply_rows_reads_search_state(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "yt.json").write_text(__import__("json").dumps(self.pending), encoding="utf-8")
            paths = ar.Paths(store=d / "records", confirmed=d / "confirmed.json", sample=d / "sample.json", yt_search=d / "yt.json")
            ar.apply_rows([self.yt_row("a", "right", "유튜브 채널 'Ay Official' 연결 확신 낮음")], paths, "2026-12-01")
            conf = __import__("json").loads((d / "confirmed.json").read_text(encoding="utf-8"))["confirmed"]
            self.assertEqual(conf["a|link_mid"]["youtube"], self.cid)


if __name__ == "__main__":
    unittest.main()


class VenueTypeSuggestionTest(unittest.TestCase):
    """공연장 종류·크기 확인(venue_type) — '틀림' + 메모(종류·수용 인원)는 venues_kr.json·venue_capacity.json 고치기 제안으로."""

    def test_wrong_with_memo(self):
        s = ar.suggestions([row("venue_type:네스트나다", "venue_type", "wrong", memo="라이브클럽, 스탠딩 150")])[0]
        self.assertIn("venues_kr.json", s["target"])
        self.assertEqual(s["draft"]["venue"], "네스트나다")
        self.assertEqual(s["draft"]["memo"], "라이브클럽, 스탠딩 150")
        self.assertEqual(ar.suggestions([row("venue_type:x", "venue_type", "right")]), [])   # 맞음 = 고칠 것 없음

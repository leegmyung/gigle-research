"""쉬운 말 검사 (docs/ux_simplify_2026-11-28.md ⑥) — 앱 화면 글자에 안쪽 용어 8개가 남지 않았는지 훑는다.

- 검증 화면(정답·같은 집안 같은 말을 일부러 쓰는 곳), 주석, 데이터 파일은 뺀다.
- 화면 글자만 본다: 식별자는 영어라 한국어는 문자열·주석에만 나온다. 주석 줄과 줄 끝 ' // ' 주석은 지우고 본다.
- '정답'은 검증 화면으로 가는 링크 이름(같은 줄에 verify)·기술 표기(outcomeWithTech)에서만 허용.
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "docs" / "app"

# 안쪽 용어 → 바꿀 쉬운 말 (실패 메시지에 같이 보여 줌)
TERMS = {
    "백지": "언급 전",
    "갈래": "신호 종류",
    "맥락 매체": "큰 매거진",
    "발굴 매체": "신인 소개 매체",
    "같은 집안": "같은 주최 (검증 화면에서만)",
    "추정·약함": "추정",
    "체급": "공연장 크기",
    "정답": "수상·선정 (검증 화면에서만)",
}

# 등급·크기 옛 표기 (docs/terms_audit_2026-11-29.md) — 같은 개념은 한 가지 말: 소형·중형·대형·초대형 / 최상위 상·주요 상·일반 상
GRADE_TERMS = {
    r"\b(?:S|M|L|XL)급": "소형·중형·대형·초대형",
    r"[SAB]등급": "최상위 상·주요 상·일반 상",
    r"크기 (?:S|M|L|XL)\b|크기 \$\{[a-zA-Z_.?]*tier": "소형·중형·대형·초대형",
    r"특대형|아주 큰 곳|작은 곳 \(": "초대형·소형",
    r"\b(S|M|L|XL): '\1'|\['(S|M|L|XL)', '\2'\]|'(?:S|M|L|XL) ~\d": "소형·중형·대형·초대형 (easy_terms.VENUE_SIZE)",
    r"'맥락'": "'보조'",
    r"S만 \(|M 이하|L 이하": "소형만·중형 이하·대형 이하",
}
# 등급 옛 표기 검사에서 뺄 파일 (도시 화면은 2026-11-29 소형·중형… 말로 고쳐 이제 검사함)
GRADE_SKIP_PREFIX = ()
# 해요체 검사 대상 — 도시 화면(지도·목록 패널 포함). 화면 글은 '~어요/~해요'로 (docs/terms_audit_2026-11-29.md)
HAEYO_FILES = (
    "views/city.js", "views/city_page.js", "components/region_map.js", "components/district_layer.js",
    "components/place_panel.js", "city_trend.js",
)
FORMAL_ENDING = re.compile(r"[가-힣]니다(?![가-힣])")

# 검증 화면 · 데이터 품질 라벨 · 다른 작업자 파일(관계망·지도)
SKIP_FILES = {
    "views/verify.js", "views/backtest.js", "views/scorecard.js", "views/quality.js", "views/sql.js",
    "views/signals.js", "views/evidence.js", "views/forward.js", "db.js", "score_fairness.js",
    "verify_summary.js",   # 검증 첫 화면 '이 점수, 믿을 만한가' 요약 (2026-11-29)
    "components/region_map.js",
    "easy_terms.js",   # 옛 말 → 쉬운 말 바꾸기 표 자체
}
SKIP_PREFIX = ("views/graph", "data/")
# 검증 화면에서만 쓰는 함수 (ui.js) — 이 함수 안은 '정답' 허용
VERIFY_FUNCS = ("renderOutcomeGradeGuideHtml",)

COMMENT_LINE = re.compile(r"^\s*(//|\*|/\*)")
TRAIL_COMMENT = re.compile(r"\s//\s.*$")


def visible_lines(path: Path):
    """(줄 번호, 주석 뺀 줄) — 검증 전용 함수 안은 건너뜀"""
    in_verify_func = False
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if line.startswith("export function") or line.startswith("function "):
            in_verify_func = any(f"function {f}(" in line for f in VERIFY_FUNCS)
        if in_verify_func or COMMENT_LINE.match(line):
            continue
        yield i, TRAIL_COMMENT.sub("", line)


def allowed(term: str, line: str) -> bool:
    if term == "정답":
        return "verify" in line or "outcomeWithTech" in line
    return False


class UxTermsScanTest(unittest.TestCase):
    def test_no_inner_terms_on_screen(self):
        found = []
        for path in sorted(APP.rglob("*.js")):
            rel = path.relative_to(APP).as_posix()
            if rel in SKIP_FILES or rel.startswith(SKIP_PREFIX):
                continue
            for no, line in visible_lines(path):
                for term, easy in TERMS.items():
                    if term in line and not allowed(term, line):
                        found.append(f"{rel}:{no} '{term}' → '{easy}': {line.strip()[:120]}")
        self.assertEqual(found, [], "\n" + "\n".join(found))

    def test_scanner_skips_comments_and_verify_links(self):
        self.assertTrue(allowed("정답", "<a href=\"#/verify/grades\">정답 규칙 →</a>"))
        self.assertFalse(allowed("정답", "'새 정답'"))
        self.assertIsNotNone(COMMENT_LINE.match("  // 백지 단계"))
        self.assertEqual(TRAIL_COMMENT.sub("", "candTier: '', // 가장 큰 무대 체급"), "candTier: '',")
        self.assertEqual(TRAIL_COMMENT.sub("", "'https://x.y/정답'"), "'https://x.y/정답'")


    def test_no_old_grade_terms_on_screen(self):
        """S급·M급·S등급·'맥락' 같은 옛 등급 표기가 화면 글자에 다시 나오지 않게 (2026-11-29 용어 통일)"""
        found = []
        for path in sorted(APP.rglob("*.js")):
            rel = path.relative_to(APP).as_posix()
            if rel in SKIP_FILES or rel.startswith(SKIP_PREFIX) or (GRADE_SKIP_PREFIX and rel.startswith(GRADE_SKIP_PREFIX)):
                continue
            for no, line in visible_lines(path):
                for pat, easy in GRADE_TERMS.items():
                    if re.search(pat, line):
                        found.append(f"{rel}:{no} /{pat}/ → '{easy}': {line.strip()[:120]}")
        self.assertEqual(found, [], "\n" + "\n".join(found))

    def test_city_screens_use_haeyo(self):
        found = []
        for rel in HAEYO_FILES:
            for no, line in visible_lines(APP / rel):
                if FORMAL_ENDING.search(line):
                    found.append(f"{rel}:{no}: {line.strip()[:120]}")
        self.assertEqual(found, [], "\n" + "\n".join(found))

    def test_name_is_link_no_side_button(self):
        """목록 속 이름 = 링크 (docs/layout_rules.md 4절): 이름이 이미 링크인 줄 옆에 '상세 보기 →' 단추를 두지 않는다."""
        found = []
        for rel in ("views/venues.js", "components/place_panel.js", "home_brief.js"):
            for no, line in visible_lines(APP / rel):
                if re.search(r"상세 보기 →|>팀 보기 →", line):
                    found.append(f"{rel}:{no}: {line.strip()[:120]}")
        self.assertEqual(found, [], "\n" + "\n".join(found))

if __name__ == "__main__":
    unittest.main()

"""강조색은 한 곳에서만 (docs/design_tokens_audit_2026-11-29.md §1).
밝은 테마 --accent-light · 어두운 테마 --accent 두 줄을 바꾸면 앱 전체(그림·인쇄 포함)가 따라오게 —
CSS 어디에도 강조색 값을 직접 쓰지 않는지, 그림 주인공·인쇄가 토큰을 따라가는지 지킨다."""
import re
import unittest
from pathlib import Path

APP = Path(__file__).resolve().parent.parent / "docs" / "app"
CSS_FILES = [APP / "style.css", *sorted((APP / "css").glob("*.css"))]
ACCENT_VALUES = ("#a94b1c", "#f08a4b", "#b4501f")   # 지금·예전 강조색
TOKEN_BLOCK_END = 240   # style.css 맨 위 :root · [data-theme="dark"] 토큰 정의


def _code(text: str) -> str:
    return re.sub(r"/\*.*?\*/", "", text, flags=re.S)


class AccentSingleSourceTest(unittest.TestCase):
    def test_no_hardcoded_accent_outside_token_block(self):
        hits = []
        for f in CSS_FILES:
            lines = f.read_text(encoding="utf-8").split("\n")
            start = TOKEN_BLOCK_END if f.name == "style.css" else 0
            code = _code("\n".join(lines[start:])).lower()
            hits += [f"{f.name}: {v}" for v in ACCENT_VALUES if v in code]
        self.assertEqual(hits, [], "강조색 값은 --accent-light / --accent 토큰으로")

    def test_light_accent_points_at_accent_light(self):
        root = _code((APP / "style.css").read_text(encoding="utf-8")).split('[data-theme="dark"]', 1)[0]
        self.assertRegex(root, r"--accent-light:\s*#[0-9a-fA-F]{6}")
        self.assertIn("--accent: var(--accent-light)", root)

    def test_chart_focus_and_print_follow_accent(self):
        graph = _code((APP / "css" / "graph.css").read_text(encoding="utf-8"))
        self.assertRegex(graph, r":root\s*\{[^}]*--viz-focus:\s*var\(--accent\)")
        printing = _code((APP / "css" / "print.css").read_text(encoding="utf-8"))
        self.assertIn("var(--accent-light)", printing)


if __name__ == "__main__":
    unittest.main()

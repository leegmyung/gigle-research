"""취향 추천 1차(taste_als) 테스트 — 맥락(이벤트·페스티벌·기사·레이블·소속사) 모으기, 행렬, ALS·item2vec 이웃, 나눠 저장."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import taste_als as ta  # noqa: E402


def key_of(name):
    return name.strip().lower()


class ContextTest(unittest.TestCase):
    def test_event_contexts_drop_handles_and_festival_only(self):
        rows = [{"event_id": "ev_1", "date": "2026-05-01", "lineup": ["a", "b", "@x"], "sources": ["indiego"], "venue_key": "FF"},
                {"event_id": "ev_2", "date": "2026-05-02", "lineup": ["a", "c"], "sources": ["festival"], "venue_key": "공원"}]
        ctx = ta.event_contexts(rows)
        self.assertEqual(len(ctx), 1)
        self.assertEqual(ctx[0], {"id": "ev:ev_1", "kind": "event", "date": "2026-05-01", "teams": ["a", "b"], "venue": "FF"})

    def test_festival_contexts_korean_acts_only(self):
        data = {"festivals": {"penta": {"editions": {"2025": {"days": ["2025-08-01", "2025-08-03"],
                "acts": [{"name": "A", "korean": True}, {"name": "B", "korean": True}, {"name": "Foreign", "korean": False}]}}}}}
        ctx = ta.festival_contexts(data, key_of)
        self.assertEqual(ctx, [{"id": "fest:penta:2025", "kind": "festival", "date": "2025-08-01", "teams": ["a", "b"]}])

    def test_article_contexts_grouped_by_url_without_venue_lineup(self):
        rows = [{"url": "u1", "published_at": "2026-01-02", "artist_text": "A", "pick_label": "review"},
                {"url": "u1", "published_at": "2026-01-02", "artist_text": "B", "pick_label": "review"},
                {"url": "u2", "published_at": "2026-01-03", "artist_text": "C", "pick_label": "venue_lineup"}]
        self.assertEqual(ta.article_contexts(rows, key_of, {}),
                         [{"id": "art:u1", "kind": "article", "date": "2026-01-02", "teams": ["a", "b"]}])

    def test_label_contexts_first_release_date(self):
        rows = [{"label_text": "Mirrorball", "artist_text": "A", "released_at": "2025-03-01"},
                {"label_text": "mirrorball ", "artist_text": "B", "released_at": "2024-01-01"},
                {"label_text": "", "artist_text": "C", "released_at": "2024-01-01"}]
        ctx = ta.label_contexts(rows, key_of)
        self.assertEqual(len(ctx), 1)
        self.assertEqual(ctx[0]["teams"], ["a", "b"])
        self.assertEqual(ctx[0]["member_dates"], {"a": "2025-03-01", "b": "2024-01-01"})

    def test_agency_contexts_undated(self):
        ctx = ta.agency_contexts([{"team_key": "a", "agency": "X"}, {"team_key": "b", "agency": "X"}, {"team_key": "c", "agency": ""}])
        self.assertEqual(ctx, [{"id": "agency:X", "kind": "agency", "date": None, "teams": ["a", "b"]}])


class SelectTest(unittest.TestCase):
    def setUp(self):
        self.ctx = [{"id": "ev:1", "kind": "event", "date": "2026-01-01", "teams": ["a", "b"]},
                    {"id": "ev:2", "kind": "event", "date": "2026-08-01", "teams": ["a", "c"]},
                    {"id": "agency:X", "kind": "agency", "date": None, "teams": ["a", "d"]},
                    {"id": "label:L", "kind": "label", "date": "2024-01-01", "teams": ["a", "b", "c"],
                     "member_dates": {"a": "2024-01-01", "b": "2025-01-01", "c": "2026-09-01"}},
                    {"id": "ev:3", "kind": "event", "date": "2026-01-01", "teams": ["solo"]}]

    def test_cutoff_drops_future_and_undated_and_future_label_members(self):
        out = ta.select(self.ctx, cutoff="2026-07-01")
        self.assertEqual([c["id"] for c in out], ["ev:1", "label:L"])
        self.assertEqual(out[1]["teams"], ["a", "b"])                    # c 는 컷오프 뒤에 들어온 레이블 식구

    def test_no_cutoff_keeps_all_multi_team(self):
        self.assertEqual([c["id"] for c in ta.select(self.ctx)], ["ev:1", "ev:2", "agency:X", "label:L"])

    def test_oversized_dropped(self):
        big = [{"id": "label:big", "kind": "label", "date": "2024-01-01", "teams": [str(i) for i in range(10)]}]
        self.assertEqual(ta.select(big, max_size=5), [])


class MatrixTest(unittest.TestCase):
    def test_teams_by_contexts(self):
        teams, index, m = ta.build_matrix([{"teams": ["a", "b"]}, {"teams": ["b", "c"]}])
        self.assertEqual(teams, ["a", "b", "c"])
        self.assertEqual(m.shape, (3, 2))
        self.assertEqual(m[index["b"]].sum(), 2)


def clusters():
    ctx = []
    for i in range(12):
        ctx.append({"id": f"a{i}", "kind": "event", "date": "2026-01-01", "teams": ["a1", "a2", "a3", "a4"][i % 2:i % 2 + 3]})
        ctx.append({"id": f"b{i}", "kind": "event", "date": "2026-01-01", "teams": ["b1", "b2", "b3", "b4"][i % 2:i % 2 + 3]})
    return ctx


class ModelTest(unittest.TestCase):
    def test_als_neighbors_stay_in_cluster(self):
        ctx = clusters()
        teams, index, m = ta.build_matrix(ctx)
        vec = ta.fit_als(m, factors=4, iterations=15)
        nb = ta.top_neighbors(vec, teams, n=2)
        self.assertTrue(all(k.startswith("a") for k, _ in nb["a1"]))
        self.assertEqual(len(nb["a1"]), 2)
        self.assertNotIn("a1", [k for k, _ in nb["a1"]])

    def test_allowed_limits_rows_and_candidates(self):
        ctx = clusters()
        teams, index, m = ta.build_matrix(ctx)
        vec = ta.fit_als(m, factors=4, iterations=15)
        nb = ta.top_neighbors(vec, teams, n=5, allowed={"a1", "a2", "b1"})
        self.assertEqual(set(nb), {"a1", "a2", "b1"})
        self.assertTrue(all(k in {"a1", "a2", "b1"} for v in nb.values() for k, _ in v))

    def test_item2vec_neighbors_stay_in_cluster(self):
        ctx = clusters()
        teams, index, _ = ta.build_matrix(ctx)
        vec = ta.fit_item2vec(ctx, index, dim=8, epochs=60)
        nb = ta.top_neighbors(vec, teams, n=2)
        self.assertTrue(all(k.startswith("b") for k, _ in nb["b1"]))


class UnitTest(unittest.TestCase):
    def test_nan_and_inf_rows_become_zero(self):
        import numpy as np
        out = ta._unit(np.array([[3.0, 4.0], [np.nan, 1.0], [np.inf, 0.0]], dtype=np.float32))
        self.assertTrue(np.allclose(out[0], [0.6, 0.8]))
        self.assertTrue(np.all(out[1:] == 0))


class ShardTest(unittest.TestCase):
    def test_shard_is_two_hex(self):
        s = ta.shard_of("새소년")
        self.assertRegex(s, r"^[0-9a-f]{2}$")
        self.assertEqual(s, ta.shard_of("새소년"))

    def test_write_shards_and_remove_stale(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            (out / "zz.json").write_text("{}", encoding="utf-8")         # 지난 실행의 남은 조각
            ta.write_shards({"a": [("b", 0.91234)], "b": [("a", 0.9)]}, out, {"model": "als"})
            files = {p.name for p in out.glob("*.json")}
            self.assertNotIn("zz.json", files)
            self.assertIn("index.json", files)
            shard = json.loads((out / f"{ta.shard_of('a')}.json").read_text(encoding="utf-8"))
            self.assertEqual(shard["a"], [["b", 0.912]])
            meta = json.loads((out / "index.json").read_text(encoding="utf-8"))
            self.assertEqual(meta["model"], "als")
            self.assertEqual(meta["teams"], 2)


if __name__ == "__main__":
    unittest.main()

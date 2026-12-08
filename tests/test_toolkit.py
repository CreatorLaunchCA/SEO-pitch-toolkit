import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).parent))

from seo_toolkit import config, keywords, parse, report, snapshot  # noqa: E402
from seo_toolkit.client import result_of  # noqa: E402
from fake import FakeClient  # noqa: E402

CFG = config.load(ROOT / "pitches" / "example.json")


class Parse(unittest.TestCase):
    def test_domain_match_ignores_www_and_subdomains(self):
        self.assertTrue(parse.on_domain("https://www.example.com/x", "example.com"))
        self.assertTrue(parse.on_domain("https://blog.example.com/x", "example.com"))
        self.assertFalse(parse.on_domain("https://notexample.com/x", "example.com"))

    def test_result_of_accepts_raw_cache_and_alexandria_wrappers(self):
        raw = {"tasks": [{"status_code": 20000, "result": [{"a": 1}]}]}
        self.assertEqual(result_of(raw), [{"a": 1}])
        self.assertEqual(result_of({"request": {}, "answer": raw}), [{"a": 1}])
        self.assertEqual(result_of({"data": {"alexandria": [{"data": raw}]}}), [{"a": 1}])
        self.assertIsNone(result_of({"tasks": [{"status_code": 40501, "result": None}]}))

    def test_lastmod(self):
        self.assertEqual(parse.latest_lastmod("<lastmod>2026-01-02</lastmod><lastmod>2026-03-04T10:00Z</lastmod>"),
                         "2026-03-04")


class Snapshot(unittest.TestCase):
    def setUp(self):
        cfg = dict(CFG, sitemap_url=None)
        c = FakeClient()
        serps, domains, vols, _ = snapshot.collect(cfg, c)
        self.latest = snapshot.compute(cfg, serps, domains, vols, "2026-11-01", "2026-12-08")
        self.m = {k: v["value"] for k, v in self.latest["metrics"].items()}
        self.c = {k: v["comparison"] for k, v in self.latest["metrics"].items()}
        self.failures = c.failures

    def test_failed_keyword_is_not_checked_not_fatal(self):
        self.assertEqual(self.latest["detail"]["keywords_checked"], 4)
        self.assertEqual(len(self.failures), 1)

    def test_share_of_voice_weighted_by_volume(self):
        # checked volume 90+2400+880+320 = 3690; example.com top 10 in 90+2400+320 = 2810
        self.assertEqual(self.m["share_of_voice"], round(100 * 2810 / 3690, 1))
        self.assertEqual(self.c["share_of_voice"], round(100 * 3600 / 3690, 1))

    def test_core_numbers(self):
        self.assertEqual(self.m["brand_position"], 3)
        self.assertEqual(self.m["est_visits"], 140)
        self.assertEqual(self.m["top10_keywords"], 7)
        self.assertEqual(self.c["top10_keywords"], 103)
        self.assertEqual(self.m["map_pack_appearances"], 0)
        self.assertEqual(self.c["map_pack_appearances"], 2)
        self.assertEqual(self.m["days_since_content_update"], 37)
        self.assertEqual(self.m["market_demand"], 90 + 2400 + 880 + 590 + 320)

    def test_fix_next_order(self):
        actions = [f["action"] for f in self.latest["fix_next"]]
        self.assertEqual(actions, ["Rank #1 for the brand name", "Get into the Google map pack",
                                   "Build pages for the priority searches", "Restart publishing",
                                   "Earn better links"])

    def test_history_replaces_same_day(self):
        with tempfile.TemporaryDirectory() as d:
            snapshot.write(self.latest, Path(d))
            snapshot.write(self.latest, Path(d))
            with (Path(d) / "history.csv").open() as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), len(snapshot.METRICS))

    def test_report_renders(self):
        page = report.render(self.latest, [], "Test")
        self.assertIn("What to fix next", page)
        self.assertIn("#3", page)
        self.assertNotIn("<script", page)


class Keywords(unittest.TestCase):
    def test_universe(self):
        rows = keywords.build(CFG, FakeClient())
        by = {r["keyword"]: r for r in rows}
        self.assertNotIn("cheap car insurance", by)                    # relevance filter
        self.assertEqual(by["dentist north york"]["current_position"], 14)
        self.assertEqual(by["dentist north york"]["tier"], 1)          # push to top 3
        self.assertEqual(by["dentist north york"]["best_competitor"], "example.org")
        self.assertEqual(by["dentist near me open saturday"]["tier"], 1)
        self.assertEqual(by["dental implants cost ontario"]["action"], "Hold: already top 3")
        self.assertEqual(by["dental implants cost ontario"]["source"], "seed expansion")
        self.assertEqual(rows[0]["tier"], 1)


if __name__ == "__main__":
    unittest.main()

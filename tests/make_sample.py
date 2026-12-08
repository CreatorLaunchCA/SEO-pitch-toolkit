"""Regenerate examples/sample-report.html from synthetic data (no API calls)."""
import copy, datetime as dt, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(Path(__file__).parent)]
from seo_toolkit import config, report, snapshot  # noqa: E402
from fake import FakeClient  # noqa: E402
import csv

cfg = dict(config.load(ROOT / "pitches" / "example.json"), sitemap_url=None)
with tempfile.TemporaryDirectory() as d:
    for i in range(7):
        day = (dt.date(2026, 12, 2) + dt.timedelta(days=i)).isoformat()
        serps, domains, vols, _ = snapshot.collect(cfg, FakeClient())
        domains = copy.deepcopy(domains)
        domains["example.com"]["est_visits"] += 6 * i
        domains["example.com"]["referring_domains"] += i // 2
        latest = snapshot.compute(cfg, serps, domains, vols, "2026-11-01", day)
        latest["not_checked"] = [{"call": "serp", "request": "teeth whitening toronto", "error": "timeout"}]
        snapshot.write(latest, Path(d))
    with (Path(d) / "history.csv").open() as f:
        history = list(csv.DictReader(f))
    (ROOT / "examples" / "sample-report.html").write_text(report.render(latest, history, cfg["name"] + " (sample data)"))
print("wrote examples/sample-report.html")

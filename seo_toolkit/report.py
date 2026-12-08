"""Render a one-page pitch report from a snapshot.

    python -m seo_toolkit.report pitches/acme.json [--title "Acme search health"]

Reads data/<slug>/latest.json and history.csv; writes data/<slug>/report.html,
a single self-contained page (no scripts, prints cleanly).
"""
import argparse
import csv
import html
import json
from pathlib import Path

from . import config
from .snapshot import METRICS, slug

LABELS = {
    "share_of_voice": "Share of priority searches in the top 10",
    "est_visits": "Estimated monthly search visits",
    "brand_position": "Position for its own name",
    "top10_keywords": "Keywords in the top 10",
    "market_demand": "Monthly searches for the tracked terms",
    "map_pack_appearances": "Map-pack appearances",
    "referring_domains": "Sites linking in",
    "backlink_spam_score": "Backlink spam score",
    "avg_cpc_usd": "Avg. cost per click, buying searches",
    "days_since_content_update": "Days since content was updated",
}
HEADLINE = ["share_of_voice", "est_visits", "brand_position"]
UNIT = {k: u for k, u, _ in METRICS}
BETTER = {k: b for k, _, b in METRICS}


def fmt(v, metric):
    if v is None or v == "":
        return "not in top 10" if metric == "brand_position" else "not checked"
    v = float(v)
    if metric == "brand_position":
        return f"#{int(v)}"
    if metric in ("share_of_voice",):
        return f"{v:.1f}%"
    if metric == "avg_cpc_usd":
        return f"${v:.2f}"
    return f"{int(round(v)):,}"


def compare_text(metric, cmp, latest):
    if cmp is None:
        return ""
    leader = latest.get("leader") or "leader"
    if metric in ("brand_position", "days_since_content_update"):
        return f"Target {fmt(cmp, metric)}"
    if metric == "market_demand":
        return f"Latest month {int(cmp):,} ({latest['detail'].get('demand_latest_month')})"
    if metric == "map_pack_appearances":
        return f"{html.escape(leader)}: {fmt(cmp, metric)} of {latest['detail']['map_pack_searches']}"
    return f"{html.escape(leader)}: {fmt(cmp, metric)}"


def status(metric, v, cmp):
    b = BETTER.get(metric)
    if v is None or cmp is None or b is None or metric == "market_demand":
        return "neutral"
    return "good" if (v >= cmp if b else v <= cmp) else "behind"


def spark(points, invert=False, w=180, h=36):
    pts = [(i, float(v)) for i, v in enumerate(points) if v not in (None, "")]
    if len(pts) < 2:
        return '<div class="spark empty">trend appears after a second day</div>'
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    lo, hi = min(ys), max(ys)
    span = (hi - lo) or 1
    n = max(xs) or 1

    def xy(x, y):
        yy = (y - lo) / span
        yy = yy if invert else 1 - yy
        return f"{4 + (w - 8) * x / n:.1f},{4 + (h - 8) * yy:.1f}"
    line = " ".join(xy(x, y) for x, y in pts)
    last = xy(*pts[-1])
    return (f'<svg class="spark" viewBox="0 0 {w} {h}" width="{w}" height="{h}" aria-hidden="true">'
            f'<polyline points="{line}" fill="none" stroke="currentColor" stroke-width="2" '
            f'stroke-linejoin="round" stroke-linecap="round"/>'
            f'<circle cx="{last.split(",")[0]}" cy="{last.split(",")[1]}" r="3" fill="currentColor"/></svg>')


def card(metric, latest, history, big=False):
    m = latest["metrics"][metric]
    v, cmp = m["value"], m["comparison"]
    series = [r["value"] for r in history if r["metric"] == metric]
    return (f'<div class="card {status(metric, v, cmp)}{" big" if big else ""}">'
            f'<div class="label">{LABELS[metric]}</div>'
            f'<div class="value">{fmt(v, metric)}</div>'
            f'<div class="cmp">{compare_text(metric, cmp, latest)}</div>'
            f'{spark(series, invert=metric in ("brand_position", "days_since_content_update"))}'
            f'</div>')


CSS = """
:root{--ink:#1f2a33;--muted:#5d6b75;--bg:#f6f8f7;--card:#fff;--line:#dde4e2;--good:#2f7d62;--behind:#b0563a;--neutral:#4b6a85}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:1040px;margin:0 auto;padding:40px 24px 64px}
h1{font-size:30px;margin:0 0 4px}h2{font-size:18px;margin:36px 0 12px}
.sub{color:var(--muted);margin:0 0 28px}
.grid{display:grid;gap:14px;grid-template-columns:repeat(auto-fill,minmax(230px,1fr))}
.grid.head{grid-template-columns:repeat(3,1fr)}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px 18px;color:var(--neutral)}
.card.good{color:var(--good)}.card.behind{color:var(--behind)}
.label{color:var(--muted);font-size:13px}.value{font-size:26px;font-weight:700;color:var(--ink);margin:2px 0}
.big .value{font-size:40px}.cmp{color:var(--muted);font-size:13px;min-height:20px}
.spark{display:block;margin-top:8px}.spark.empty{font-size:12px;color:var(--muted)}
ol.fix{padding:0;list-style:none;counter-reset:s}ol.fix li{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 18px 14px 56px;margin-bottom:10px;position:relative;counter-increment:s}
ol.fix li:before{content:counter(s);position:absolute;left:18px;top:14px;width:26px;height:26px;border-radius:50%;background:var(--ink);color:#fff;font-weight:700;text-align:center;line-height:26px}
.why{color:var(--muted)}footer{margin-top:40px;color:var(--muted);font-size:13px}
@media(max-width:700px){.grid.head{grid-template-columns:1fr}}
@media print{body{background:#fff}.card,ol.fix li{break-inside:avoid}}
"""


def render(latest, history, title):
    others = [k for k, *_ in METRICS if k not in HEADLINE]
    fixes = "".join(f'<li><b>{html.escape(f["action"])}</b><div class="why">{html.escape(f["why"])}</div>'
                    f'<div>{html.escape(f["how"])}</div></li>' for f in latest["fix_next"])
    nc = latest.get("not_checked") or []
    d = latest["detail"]
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title><style>{CSS}</style></head>
<body><main>
<h1>{html.escape(title)}</h1>
<p class="sub">{html.escape(latest['domain'])} · {html.escape(latest['location'])} · numbers as of {latest['date']}
{f" · compared with {html.escape(latest['leader'])}" if latest.get('leader') else ""}</p>
<div class="grid head">{''.join(card(k, latest, history, big=True) for k in HEADLINE)}</div>
<h2>Supporting numbers</h2>
<div class="grid">{''.join(card(k, latest, history) for k in others)}</div>
<h2>What to fix next</h2>
{f'<ol class="fix">{fixes}</ol>' if fixes else '<p>Every number meets its comparison.</p>'}
<footer>Sources: DataForSEO live Google results ({d['keywords_checked']} of {d['keywords_tracked']} tracked searches checked),
DataForSEO Labs ranked keywords, Backlinks summary and Google Ads search volume; the site's sitemap for content dates.
Raw answers are saved next to this report.{f" {len(nc)} call(s) were not checked." if nc else ""}</footer>
</main></body></html>
"""


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("config")
    ap.add_argument("--title")
    ap.add_argument("--data", default="data")
    a = ap.parse_args(argv)
    cfg = config.load(a.config)
    folder = Path(a.data) / slug(cfg)
    latest = json.loads((folder / "latest.json").read_text())
    hist_path = folder / "history.csv"
    history = []
    if hist_path.exists():
        with hist_path.open() as f:
            history = list(csv.DictReader(f))
    out = folder / "report.html"
    out.write_text(render(latest, history, a.title or cfg.get("name") or f"{cfg['domain']}: search health"))
    print(f"wrote {out}")


if __name__ == "__main__":
    main()

"""Daily snapshot: the ten pitch numbers for one prospect, each with a comparison.

    python -m seo_toolkit.snapshot pitches/acme.json [--date YYYY-MM-DD] [--offline]

Writes data/<slug>/latest.json and adds today's rows to data/<slug>/history.csv,
so running it every morning builds the trend lines. A number whose call failed is
written blank ("not checked") instead of stopping the run.
"""
import argparse
import csv
import datetime as dt
import json
import re
import urllib.request
from pathlib import Path

from . import config, parse
from .client import Client

METRICS = [
    # metric, unit, higher_is_better
    ("share_of_voice", "%", True),
    ("est_visits", "visits/mo", True),
    ("brand_position", "position", False),
    ("top10_keywords", "keywords", True),
    ("market_demand", "searches/mo", True),
    ("map_pack_appearances", "map packs", True),
    ("referring_domains", "sites", True),
    ("backlink_spam_score", "score", False),
    ("avg_cpc_usd", "USD", None),
    ("days_since_content_update", "days", False),
]


def collect(cfg, client):
    d, leader = cfg["domain"], cfg.get("leader")
    lang, loc, serp_loc = cfg["language_code"], cfg["location_name"], cfg["serp_location_name"]

    serps = []
    for kw in cfg["tracked_keywords"]:          # one call per keyword: a timeout loses one row, not all
        r = client.call("serp", keyword=kw, location_name=serp_loc, language_code=lang, depth=10)
        serps.append(parse.serp(r, d, leader, cfg["brand_names"]) if r else {"keyword": kw, "checked": False})

    domains = {}
    for target in [d] + ([leader] if leader else []):
        e = domains.setdefault(target, {})
        r = client.call("ranked_keywords", target=target, location_name=loc, language_code=lang, limit=1)
        if r:
            e.update(parse.domain_overview(r))
        r = client.call("backlinks", target=target, internal_list_limit=1, backlinks_status_type="live")
        if r:
            e.update(parse.backlinks(r))

    vol_r = client.call("search_volume", keywords=cfg["tracked_keywords"], location_name=loc,
                        language_code=lang)
    vols = parse.volumes(vol_r) if vol_r else {}

    lastmod = None
    if cfg.get("sitemap_url"):
        try:
            with urllib.request.urlopen(cfg["sitemap_url"], timeout=30) as f:
                lastmod = parse.latest_lastmod(f.read().decode("utf-8", "replace"))
        except Exception as e:  # noqa: BLE001 - any fetch failure means "not checked"
            client.failures.append(("sitemap", cfg["sitemap_url"], str(e)))
    return serps, domains, vols, lastmod


def compute(cfg, serps, domains, vols, lastmod, date):
    d, leader, t = cfg["domain"], cfg.get("leader"), cfg["targets"]
    me, top = domains.get(d, {}), domains.get(leader, {}) if leader else {}
    checked = [s for s in serps if s.get("checked", True)]

    def sov(key):
        total = sum(vols.get(s["keyword"], {}).get("volume", 0) for s in checked)
        if not checked or not total:
            return None
        won = sum(vols.get(s["keyword"], {}).get("volume", 0) for s in checked
                  if s.get(key) is not None and s[key] <= 10)
        return round(100 * won / total, 1)

    brand = next((s for s in checked if s["keyword"] == cfg.get("brand_keyword")), None)
    packs = [s for s in checked if s.get("has_map_pack")]
    commercial = [v for k, v in vols.items()
                  if re.search(cfg["commercial_pattern"], k) and v["volume"] and v["cpc"] is not None]
    weight = sum(v["volume"] for v in commercial)

    def wavg(f):
        return round(sum(v["volume"] * (v[f] or 0) for v in commercial) / weight, 2) if weight else None

    days = (dt.date.fromisoformat(date) - dt.date.fromisoformat(lastmod)).days if lastmod else None
    months = {}
    for v in vols.values():
        for m, n in v["monthly"].items():
            months[m] = months.get(m, 0) + n
    last_month = max(months) if months else None

    values = {
        "share_of_voice": (sov("position"), sov("leader_position") if leader else None),
        "est_visits": (me.get("est_visits"), top.get("est_visits")),
        "brand_position": ((brand["position"] if brand else None), t["brand_position"]),
        "top10_keywords": (me.get("top10_keywords"), top.get("top10_keywords")),
        "market_demand": (sum(v["volume"] for v in vols.values()) if vols else None,
                          months.get(last_month)),
        "map_pack_appearances": (sum(s["in_map_pack"] for s in packs) if checked else None,
                                 sum(s["leader_in_map_pack"] for s in packs) if leader and checked else None),
        "referring_domains": (me.get("referring_domains"), top.get("referring_domains")),
        "backlink_spam_score": (me.get("spam_score"), top.get("spam_score")),
        "avg_cpc_usd": (wavg("cpc"), None),
        "days_since_content_update": (days, t["days_since_content_update"]),
    }
    latest = {
        "date": date, "domain": d, "leader": leader, "location": cfg["location_name"],
        "metrics": {k: {"value": v, "comparison": c} for k, (v, c) in values.items()},
        "detail": {
            "map_pack_searches": len(packs), "searches_with_ads": sum(1 for s in checked if s.get("ads")),
            "cpc_low_bid": wavg("low_bid"), "cpc_high_bid": wavg("high_bid"),
            "demand_latest_month": last_month, "content_last_updated": lastmod,
            "keywords_checked": len(checked), "keywords_tracked": len(serps),
        },
        "serps": serps,
    }
    latest["fix_next"] = fix_next(latest, cfg)
    return latest


def fix_next(latest, cfg):
    """Each number that misses its comparison becomes one action, in a fixed order of impact."""
    m = {k: v["value"] for k, v in latest["metrics"].items()}
    c = {k: v["comparison"] for k, v in latest["metrics"].items()}
    det, leader = latest["detail"], latest["leader"] or "the leader"
    f = lambda n: "—" if n is None else f"{n:,}"  # noqa: E731
    out = []
    if cfg.get("brand_keyword") and (m["brand_position"] is None or m["brand_position"] > c["brand_position"]):
        now = "not in the top 10" if m["brand_position"] is None else f"#{m['brand_position']}"
        out.append(("Rank #1 for the brand name", f"Now {now} for \"{cfg['brand_keyword']}\"; target #{c['brand_position']}.",
                    "Fix the site name and page titles, add a clear homepage H1, and check the business profile."))
    if c["map_pack_appearances"] is not None and (m["map_pack_appearances"] or 0) < c["map_pack_appearances"]:
        out.append(("Get into the Google map pack",
                    f"In {f(m['map_pack_appearances'])} of {f(det['map_pack_searches'])} map packs; {leader} is in {f(c['map_pack_appearances'])}.",
                    "Set up or complete a Google Business Profile, if the business qualifies, and keep its details consistent."))
    if c["share_of_voice"] is not None and (m["share_of_voice"] or 0) < c["share_of_voice"]:
        out.append(("Build pages for the priority searches",
                    f"Top 10 for {f(m['share_of_voice'])}% of priority searches vs {f(c['share_of_voice'])}%; "
                    f"{f(m['top10_keywords'])} top-10 keywords vs {f(c['top10_keywords'])}.",
                    "One focused page per priority search the site doesn't rank for yet."))
    if m["days_since_content_update"] is not None and m["days_since_content_update"] > c["days_since_content_update"]:
        out.append(("Restart publishing",
                    f"{f(m['days_since_content_update'])} days since the last content update; target {c['days_since_content_update']}.",
                    "A steady schedule of articles answering the questions customers search."))
    if c["referring_domains"] is not None and (
            (m["referring_domains"] or 0) < c["referring_domains"]
            or (m["backlink_spam_score"] or 0) > (c["backlink_spam_score"] or 0)):
        out.append(("Earn better links",
                    f"{f(m['referring_domains'])} linking sites vs {f(c['referring_domains'])}; "
                    f"spam score {f(m['backlink_spam_score'])} vs {f(c['backlink_spam_score'])}.",
                    "Ask partners, associations and local press to link; review spammy links."))
    return [{"step": i + 1, "action": a, "why": w, "how": h} for i, (a, w, h) in enumerate(out)]


def write(latest, folder):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "latest.json").write_text(json.dumps(latest, indent=2))
    hist = folder / "history.csv"
    rows = []
    if hist.exists():
        with hist.open() as f:
            rows = [r for r in csv.DictReader(f) if r["date"] != latest["date"]]
    for k, v in latest["metrics"].items():
        rows.append({"date": latest["date"], "metric": k,
                     "value": "" if v["value"] is None else v["value"],
                     "comparison": "" if v["comparison"] is None else v["comparison"]})
    rows.sort(key=lambda r: (r["date"], r["metric"]))
    with hist.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["date", "metric", "value", "comparison"])
        w.writeheader()
        w.writerows(rows)


def slug(cfg):
    return cfg["domain"].replace(".", "-")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("config")
    ap.add_argument("--date", default=dt.date.today().isoformat())
    ap.add_argument("--offline", action="store_true", help="use only saved answers in data/<slug>/raw")
    ap.add_argument("--data", default="data")
    a = ap.parse_args(argv)
    cfg = config.load(a.config)
    folder = Path(a.data) / slug(cfg)
    client = Client(cache_dir=folder / "raw", offline=a.offline)
    latest = compute(cfg, *collect(cfg, client), a.date)
    latest["not_checked"] = [{"call": n, "request": str(p), "error": e} for n, p, e in client.failures]
    write(latest, folder)
    for k, v in latest["metrics"].items():
        val = "not checked" if v["value"] is None else v["value"]
        print(f"{k:28} {val!s:>12}   vs {v['comparison']}")
    if client.failures:
        print(f"\n{len(client.failures)} call(s) not checked; see {folder / 'latest.json'}")


if __name__ == "__main__":
    main()

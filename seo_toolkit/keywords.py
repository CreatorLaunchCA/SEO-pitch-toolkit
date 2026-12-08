"""Keyword universe and priority list for a prospect.

    python -m seo_toolkit.keywords pitches/acme.json [--offline] [--top 70]

Builds the universe from two sources:
  1. competitor gap: keywords the competitors rank for, from ranked_keywords
  2. seed expansion: keyword_suggestions for each seed keyword
It keeps only terms containing one of `relevance_terms` (if set), joins in the prospect's
own rankings, then tiers each keyword and names an action for it.

Writes data/<slug>/keyword_universe.csv and data/<slug>/priority_keywords.csv.
"""
import argparse
import csv
from pathlib import Path

from . import config, parse
from .client import Client
from .snapshot import slug

FIELDS = ["tier", "action", "keyword", "volume", "difficulty", "intent", "current_position",
          "best_competitor", "competitor_position", "source"]


def build(cfg, client, competitor_limit=500, suggestion_limit=200):
    lang, loc = cfg["language_code"], cfg["location_name"]
    uni = {}

    def add(row, source, comp=None, comp_pos=None):
        k = (row["keyword"] or "").strip().lower()
        if not k:
            return
        e = uni.setdefault(k, {"keyword": k, "volume": 0, "difficulty": None, "intent": None,
                               "current_position": None, "best_competitor": None,
                               "competitor_position": None, "source": set()})
        e["volume"] = max(e["volume"], row.get("volume") or 0)
        e["difficulty"] = e["difficulty"] if e["difficulty"] is not None else row.get("difficulty")
        e["intent"] = e["intent"] or row.get("intent")
        e["source"].add(source)
        if comp and comp_pos and (e["competitor_position"] is None or comp_pos < e["competitor_position"]):
            e["best_competitor"], e["competitor_position"] = comp, comp_pos

    competitors = list(cfg["competitors"])
    if not competitors:
        r = client.call("competitors", target=cfg["domain"], location_name=loc, language_code=lang, limit=10)
        competitors = [c for c in (parse.competitor_domains(r) if r else []) if c != cfg["domain"]][:5]

    for comp in competitors:
        r = client.call("ranked_keywords", target=comp, location_name=loc, language_code=lang,
                        limit=competitor_limit)
        for row in parse.ranked_items(r) if r else []:
            add(row, "competitor gap", comp, row["position"])

    for seed in cfg["seed_keywords"]:
        r = client.call("suggestions", keyword=seed, location_name=loc, language_code=lang,
                        limit=suggestion_limit, include_seed_keyword=True)
        for row in parse.suggestion_items(r) if r else []:
            add(row, "seed expansion")

    terms = [t.lower() for t in cfg["relevance_terms"]]
    if terms:
        uni = {k: v for k, v in uni.items() if any(t in k for t in terms)}

    r = client.call("ranked_keywords", target=cfg["domain"], location_name=loc, language_code=lang, limit=1000)
    mine = {row["keyword"].lower(): row["position"] for row in (parse.ranked_items(r) if r else []) if row["keyword"]}
    for k, e in uni.items():
        e["current_position"] = mine.get(k)
        e["source"] = " + ".join(sorted(e["source"]))
        e["tier"], e["action"] = tier(e)
    return sorted(uni.values(), key=lambda e: (e["tier"], -e["volume"]))


def tier(e):
    """1 = act now, 2 = next, 3 = later. Rules are deliberately simple and visible."""
    pos, kd, vol = e["current_position"], e["difficulty"], e["volume"]
    easy = kd is not None and kd <= 30
    buying = e["intent"] in ("commercial", "transactional")
    if pos is not None and pos <= 3:
        return 3, "Hold: already top 3"
    if pos is not None and pos <= 20:
        return 1, "Push to top 3: improve the ranking page"
    if easy and buying and vol >= 50:
        return 1, "New page: easy buying search"
    if easy and vol >= 100:
        return 2, "New article: easy question with demand"
    if kd is not None and kd <= 50 and vol >= 50:
        return 2, "New page: medium difficulty"
    return 3, "Later: low volume or hard"


def write(rows, folder, top):
    folder.mkdir(parents=True, exist_ok=True)
    for name, data in (("keyword_universe.csv", rows), ("priority_keywords.csv", rows[:top])):
        with (folder / name).open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
            w.writeheader()
            w.writerows(data)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("config")
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--top", type=int, default=70)
    ap.add_argument("--data", default="data")
    a = ap.parse_args(argv)
    cfg = config.load(a.config)
    folder = Path(a.data) / slug(cfg)
    client = Client(cache_dir=folder / "raw", offline=a.offline)
    rows = build(cfg, client)
    write(rows, folder, a.top)
    counts = {t: sum(1 for r in rows if r["tier"] == t) for t in (1, 2, 3)}
    print(f"{len(rows)} keywords · tier 1: {counts[1]} · tier 2: {counts[2]} · tier 3: {counts[3]}")
    print(f"wrote {folder / 'keyword_universe.csv'} and {folder / 'priority_keywords.csv'}")
    if client.failures:
        print(f"{len(client.failures)} call(s) not checked")


if __name__ == "__main__":
    main()

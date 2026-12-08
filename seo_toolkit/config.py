"""Load and check a pitch config (one JSON file per prospect)."""
import json
from pathlib import Path

DEFAULTS = {
    "language_code": "en",
    "serp_location_name": None,        # defaults to location_name
    "brand_keyword": None,             # e.g. the prospect's name, used for brand_position
    "brand_names": [],                 # names to spot in map-pack listings
    "commercial_pattern": r"clinic|service|near me|cost|price|book|hire|agency|company",
    "sitemap_url": None,               # optional: used for days_since_content_update
    "targets": {"brand_position": 1, "days_since_content_update": 30},
    "seed_keywords": [],
    "relevance_terms": [],             # keyword universe keeps only terms containing one of these
}

REQUIRED = ["domain", "location_name", "tracked_keywords"]


def load(path):
    cfg = dict(DEFAULTS)
    cfg.update(json.loads(Path(path).read_text()))
    missing = [k for k in REQUIRED if not cfg.get(k)]
    if missing:
        raise SystemExit(f"config {path} is missing: {', '.join(missing)}")
    cfg["targets"] = {**DEFAULTS["targets"], **cfg.get("targets", {})}
    cfg["serp_location_name"] = cfg["serp_location_name"] or cfg["location_name"]
    cfg["domain"] = clean_domain(cfg["domain"])
    if cfg.get("leader"):
        cfg["leader"] = clean_domain(cfg["leader"])
    cfg["competitors"] = [clean_domain(d) for d in cfg.get("competitors", [])]
    return cfg


def clean_domain(d):
    d = d.lower().strip()
    for p in ("https://", "http://"):
        if d.startswith(p):
            d = d[len(p):]
    d = d.split("/")[0]
    return d[4:] if d.startswith("www.") else d

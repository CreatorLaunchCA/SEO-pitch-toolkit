# SEO Pitch Toolkit

Live, sourced SEO numbers for pitching a prospect, built on the [DataForSEO](https://dataforseo.com) API.

Point it at a prospect's domain, their strongest competitor and the searches that matter to their
business. It produces:

- **A one-page report.** It shows three headline numbers, seven supporting ones and a trend line for each.
  Every number sits next to a comparison (the competitor, or a target), and a **"What to fix next"** list is
  built from whichever numbers miss their comparison. See [`examples/sample-report.html`](examples/sample-report.html).
- **A keyword universe and priority list.** It combines a competitor gap with seed-keyword expansion,
  filters for relevance, then tiers each keyword and names an action for it.
- **A daily history file**, so a scheduled run builds the trend lines over time.

No numbers are estimated or assumed. Each one comes from a live API call, and the raw answers are saved.
If a call fails, its number shows as **"not checked"** and the rest of the run carries on.

Python 3.9+ standard library only, so there's nothing to install.

## The ten numbers

| Number | Compared with | Source |
|---|---|---|
| **Share of priority searches in the top 10** (volume-weighted) | competitor | live Google results + search volume |
| **Estimated monthly search visits** | competitor | DataForSEO Labs ranked keywords |
| **Position for its own name** | target (#1) | live Google results |
| Keywords in the top 10 | competitor | ranked keywords |
| Monthly searches for the tracked terms | latest month | Google Ads search volume |
| Map-pack appearances | competitor | live Google results |
| Sites linking in | competitor | Backlinks summary |
| Backlink spam score (lower is better) | competitor | Backlinks summary |
| Avg. cost per click on buying searches | — | Google Ads search volume |
| Days since content was updated | target (30) | the site's sitemap `<lastmod>` |

## Quick start

```bash
export DATAFORSEO_LOGIN=you@example.com
export DATAFORSEO_PASSWORD=your-api-password     # from app.dataforseo.com/api-access

cp pitches/example.json pitches/acme.json        # edit for your prospect
python3 -m seo_toolkit.snapshot pitches/acme.json
python3 -m seo_toolkit.keywords pitches/acme.json
python3 -m seo_toolkit.report   pitches/acme.json
open data/acme-example/report.html
```

Everything for a prospect is written to `data/<domain>/`:

```
latest.json              today's numbers, comparisons, fix-next list, failed calls
history.csv              one row per number per day (date, metric, value, comparison)
report.html              the pitch page
keyword_universe.csv     every relevant keyword, tiered
priority_keywords.csv    the top of that list (--top, default 70)
raw/                     every API answer, as received
```

`data/` is in `.gitignore`, so prospect data never gets committed.

## The pitch config

```jsonc
{
  "name": "Acme Plumbing: search health",   // report title
  "domain": "acme.example",                     // the prospect
  "leader": "rival.example",                    // the competitor every number is compared with
  "competitors": ["rival.example", "other.example"],// for the keyword gap; leave empty to discover them
  "location_name": "Canada",                // market for volumes and domain metrics
  "serp_location_name": "Toronto,Ontario,Canada", // where the live Google checks run
  "language_code": "en",
  "brand_keyword": "acme plumbing",         // searched to get "position for its own name"
  "brand_names": ["Acme Plumbing"],         // matched against map-pack listings
  "commercial_pattern": "plumber|near me|cost|emergency", // which searches count as "buying"
  "sitemap_url": "https://acme.example/sitemap.xml",
  "targets": { "brand_position": 1, "days_since_content_update": 30 },
  "tracked_keywords": ["acme plumbing", "plumber toronto", "emergency plumber toronto"],
  "seed_keywords": ["plumber", "drain cleaning"],
  "relevance_terms": ["plumb", "drain", "pipe", "water heater"]
}
```

Location names follow DataForSEO's format. Their `locations_and_languages` endpoints list them.

Keep `tracked_keywords` to the 5–15 searches that actually bring customers. Each one is a separate
live Google check, so if one times out you lose only that keyword, not the whole run.

## Keyword tiers

| Tier | Rule | Action |
|---|---|---|
| 1 | prospect ranks 4–20 | Push to top 3: improve the ranking page |
| 1 | difficulty ≤ 30, buying intent, volume ≥ 50 | New page: easy buying search |
| 2 | difficulty ≤ 30, volume ≥ 100 | New article: easy question with demand |
| 2 | difficulty ≤ 50, volume ≥ 50 | New page: medium difficulty |
| 3 | prospect already top 3 | Hold |
| 3 | everything else | Later |

The rules live in `seo_toolkit/keywords.py` → `tier()`. Change them to suit the client.

## Run it every morning

```cron
# 6:30 every day, Toronto time
CRON_TZ=America/Toronto
30 6 * * * cd /path/to/SEO-pitch-toolkit && python3 -m seo_toolkit.snapshot pitches/acme.json && python3 -m seo_toolkit.report pitches/acme.json
```

Running the snapshot twice on the same day replaces that day's rows instead of duplicating them.

## Working offline or from saved answers

`--offline` uses only the answers saved in `data/<domain>/raw/` and makes no API calls. That's useful for
re-rendering or changing the report without paying for calls again.

The parsers accept three shapes of answer: raw DataForSEO responses, this toolkit's cache files, and the
DataForSEO answers that come back from Firecrawl's Alexandria data library. So numbers pulled through an
AI assistant's connector can be fed in too.

## Cost

Every call is billed by DataForSEO. A snapshot makes about `tracked keywords + 5` calls, and
a keyword run makes about `competitors + seed keywords + 2`. Check current prices on their
[pricing page](https://dataforseo.com/pricing).

## Tests

```bash
python3 -m unittest discover -s tests
python3 tests/make_sample.py      # rebuilds examples/sample-report.html
```

The tests use synthetic answers (`tests/fake.py`) with reserved `example.*` domains and make no API calls.

## Before you pitch

The "how" lines in *What to fix next* are general starting points. Check them against the client's
industry rules. Some professions restrict testimonials and review requests in advertising, and
online-only businesses may not qualify for a Google Business Profile.

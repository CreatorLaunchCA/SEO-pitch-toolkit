"""Synthetic DataForSEO answers for tests. All domains are reserved example.* names."""

ME, LEADER, OTHER = "example.com", "example.net", "example.org"


def _serp(keyword, organic, pack=(), paid=0):
    items = [{"type": "organic", "rank_group": i + 1, "url": f"https://www.{d}/page"} for i, d in enumerate(organic)]
    items += [{"type": "local_pack", "title": t, "url": f"https://{d}/"} for t, d in pack]
    items += [{"type": "paid", "url": "https://ads.example/"}] * paid
    return [{"keyword": keyword, "items": items}]


SERPS = {
    "example dental": _serp("example dental", [OTHER, "directory.example", ME]),
    "dentist toronto": _serp("dentist toronto", [LEADER, OTHER, "a.example", ME],
                             pack=[("Big City Smiles", LEADER), ("Other Clinic", OTHER)], paid=2),
    "emergency dentist toronto": _serp("emergency dentist toronto", [LEADER, "b.example"],
                                       pack=[("Big City Smiles", LEADER)]),
    "teeth whitening toronto": None,   # simulated timeout -> "not checked"
    "dental implants cost ontario": _serp("dental implants cost ontario", [OTHER, ME, LEADER]),
}

VOLUMES = [
    {"keyword": "example dental", "search_volume": 90, "cpc": 1.2, "low_top_of_page_bid": 0.8,
     "high_top_of_page_bid": 2.0, "monthly_searches": [{"year": 2026, "month": 10, "search_volume": 80},
                                                       {"year": 2026, "month": 11, "search_volume": 100}]},
    {"keyword": "dentist toronto", "search_volume": 2400, "cpc": 6.5, "low_top_of_page_bid": 3.0,
     "high_top_of_page_bid": 9.0, "monthly_searches": [{"year": 2026, "month": 10, "search_volume": 2300},
                                                       {"year": 2026, "month": 11, "search_volume": 2500}]},
    {"keyword": "emergency dentist toronto", "search_volume": 880, "cpc": 8.0, "low_top_of_page_bid": 4.0,
     "high_top_of_page_bid": 12.0, "monthly_searches": [{"year": 2026, "month": 11, "search_volume": 900}]},
    {"keyword": "teeth whitening toronto", "search_volume": 590, "cpc": 3.1, "monthly_searches": []},
    {"keyword": "dental implants cost ontario", "search_volume": 320, "cpc": 4.4, "monthly_searches": []},
]


def _ranked(etv, p1, p23, p410, total, items=()):
    return [{"target": "", "total_count": total,
             "metrics": {"organic": {"etv": etv, "pos_1": p1, "pos_2_3": p23, "pos_4_10": p410}},
             "items": [{"keyword_data": {"keyword": k, "keyword_info": {"search_volume": v},
                                         "keyword_properties": {"keyword_difficulty": kd},
                                         "search_intent_info": {"main_intent": intent}},
                        "ranked_serp_element": {"serp_item": {"rank_group": pos}}}
                       for k, v, kd, intent, pos in items]}]


RANKED = {
    ME: _ranked(140.4, 1, 2, 4, 38, [("example dental", 90, 5, "navigational", 3),
                                     ("dental implants cost ontario", 320, 22, "commercial", 2),
                                     ("dentist north york", 210, 25, "commercial", 14)]),
    LEADER: _ranked(5210.0, 12, 30, 61, 940, [("dentist toronto", 2400, 45, "commercial", 1),
                                              ("emergency dentist toronto", 880, 28, "transactional", 1),
                                              ("how long do dental implants last", 1300, 18, "informational", 4),
                                              ("cheap car insurance", 9000, 60, "commercial", 8)]),
    OTHER: _ranked(900.0, 2, 5, 9, 210, [("teeth whitening cost", 720, 12, "commercial", 3),
                                         ("dentist north york", 210, 25, "commercial", 2)]),
}

BACKLINKS = {ME: [{"referring_main_domains": 41, "backlinks_spam_score": 22}],
             LEADER: [{"referring_main_domains": 380, "backlinks_spam_score": 4}]}

SUGGESTIONS = {
    "dentist": [{"items": [{"keyword": "dentist near me open saturday", "keyword_info": {"search_volume": 260},
                            "keyword_properties": {"keyword_difficulty": 15},
                            "search_intent_info": {"main_intent": "transactional"}}]}],
    "dental implants": [{"items": [{"keyword": "dental implants cost ontario", "keyword_info": {"search_volume": 320},
                                    "keyword_properties": {"keyword_difficulty": 22},
                                    "search_intent_info": {"main_intent": "commercial"}}]}],
    "teeth whitening": None,
}


class FakeClient:
    def __init__(self):
        self.failures, self.calls = [], []

    def call(self, name, **p):
        self.calls.append((name, p))
        if name == "serp":
            r = SERPS.get(p["keyword"])
        elif name == "ranked_keywords":
            r = RANKED.get(p["target"])
            if r and p.get("limit") == 1:
                r = [{**r[0], "items": r[0]["items"][:1]}]
        elif name == "backlinks":
            r = BACKLINKS.get(p["target"])
        elif name == "search_volume":
            r = VOLUMES
        elif name == "suggestions":
            r = SUGGESTIONS.get(p["keyword"])
        elif name == "competitors":
            r = [{"items": [{"domain": ME}, {"domain": LEADER}, {"domain": OTHER}]}]
        else:
            r = None
        if r is None:
            self.failures.append((name, p, "simulated failure"))
        return r

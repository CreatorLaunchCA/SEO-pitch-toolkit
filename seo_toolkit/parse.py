"""Pure functions that turn DataForSEO `result` lists into plain numbers."""
import re


def host(url):
    m = re.match(r"https?://([^/ ›]+)", url or "")
    h = m.group(1).lower() if m else ""
    return h[4:] if h.startswith("www.") else h


def on_domain(url, domain):
    h = host(url)
    return h == domain or h.endswith("." + domain)


def serp(result, domain, leader=None, brand_names=()):
    """One keyword's live Google results -> positions, map pack and ads."""
    res = result[0]
    items = res.get("items") or []
    organic = [i for i in items if i.get("type") == "organic"]
    pack = [i for i in items if i.get("type") == "local_pack"]

    def pos(d):
        if not d:
            return None
        hits = [i["rank_group"] for i in organic if on_domain(i.get("url") or i.get("breadcrumb"), d)]
        return min(hits) if hits else None

    def in_pack(d, names):
        names = [n.lower() for n in names]
        return any(on_domain(i.get("url"), d) or any(n in (i.get("title") or "").lower() for n in names)
                   for i in pack) if d else False

    return {
        "keyword": res.get("keyword"),
        "position": pos(domain),
        "leader_position": pos(leader),
        "has_map_pack": bool(pack),
        "in_map_pack": in_pack(domain, brand_names),
        "leader_in_map_pack": in_pack(leader, ()),
        "ads": sum(1 for i in items if i.get("type") == "paid"),
    }


def domain_overview(result):
    """ranked_keywords (limit 1 is enough) -> estimated visits and keyword counts."""
    res = result[0]
    m = (res.get("metrics") or {}).get("organic") or {}
    return {
        "est_visits": round(m.get("etv") or 0),
        "top10_keywords": (m.get("pos_1") or 0) + (m.get("pos_2_3") or 0) + (m.get("pos_4_10") or 0),
        "ranked_keywords": res.get("total_count") or 0,
    }


def ranked_items(result):
    """ranked_keywords -> [{keyword, volume, position, difficulty, intent}]."""
    out = []
    for i in (result[0].get("items") or []):
        kd = i.get("keyword_data") or {}
        info = kd.get("keyword_info") or {}
        out.append({
            "keyword": kd.get("keyword"),
            "volume": info.get("search_volume") or 0,
            "position": ((i.get("ranked_serp_element") or {}).get("serp_item") or {}).get("rank_group"),
            "difficulty": (kd.get("keyword_properties") or {}).get("keyword_difficulty"),
            "intent": (kd.get("search_intent_info") or {}).get("main_intent"),
        })
    return out


def suggestion_items(result):
    """keyword_suggestions -> [{keyword, volume, difficulty, intent}]."""
    out = []
    for i in (result[0].get("items") or []):
        info = i.get("keyword_info") or {}
        out.append({
            "keyword": i.get("keyword"),
            "volume": info.get("search_volume") or 0,
            "difficulty": (i.get("keyword_properties") or {}).get("keyword_difficulty"),
            "intent": (i.get("search_intent_info") or {}).get("main_intent"),
        })
    return out


def competitor_domains(result):
    return [i["domain"] for i in (result[0].get("items") or []) if i.get("domain")]


def backlinks(result):
    res = result[0]
    return {"referring_domains": res.get("referring_main_domains"),
            "spam_score": res.get("backlinks_spam_score")}


def volumes(result):
    """google_ads search_volume -> {keyword: {...}}."""
    out = {}
    for k in result or []:
        out[k["keyword"]] = {
            "volume": k.get("search_volume") or 0,
            "cpc": k.get("cpc"),
            "low_bid": k.get("low_top_of_page_bid"),
            "high_bid": k.get("high_top_of_page_bid"),
            "monthly": {f"{m['year']}-{m['month']:02d}": m.get("search_volume") or 0
                        for m in (k.get("monthly_searches") or [])},
        }
    return out


def latest_lastmod(xml):
    dates = re.findall(r"<lastmod>\s*([0-9]{4}-[0-9]{2}-[0-9]{2})", xml or "")
    return max(dates) if dates else None

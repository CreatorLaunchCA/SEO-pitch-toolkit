"""Minimal DataForSEO client.

Every call is one request for one target or keyword. A call that fails returns None,
so callers can record the number as "not checked" instead of stopping the whole run.
Raw answers are saved to a cache folder, which doubles as a record of where every
number came from.
"""
import base64
import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

API = "https://api.dataforseo.com/v3/"

ENDPOINTS = {
    "serp": "serp/google/organic/live/advanced",
    "ranked_keywords": "dataforseo_labs/google/ranked_keywords/live",
    "competitors": "dataforseo_labs/google/competitors_domain/live",
    "suggestions": "dataforseo_labs/google/keyword_suggestions/live",
    "difficulty": "dataforseo_labs/google/bulk_keyword_difficulty/live",
    "search_volume": "keywords_data/google_ads/search_volume/live",
    "backlinks": "backlinks/summary/live",
}


class Client:
    def __init__(self, cache_dir="data/raw", login=None, password=None, offline=False,
                 timeout=120, retries=1):
        self.cache = Path(cache_dir)
        self.cache.mkdir(parents=True, exist_ok=True)
        self.offline = offline
        self.timeout, self.retries = timeout, retries
        login = login or os.environ.get("DATAFORSEO_LOGIN")
        password = password or os.environ.get("DATAFORSEO_PASSWORD")
        if not offline and not (login and password):
            raise SystemExit("Set DATAFORSEO_LOGIN and DATAFORSEO_PASSWORD, or run with --offline.")
        self.auth = base64.b64encode(f"{login}:{password}".encode()).decode() if login else None
        self.failures = []

    def _key(self, name, payload):
        h = hashlib.sha1(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:12]
        return self.cache / f"{name}-{h}.json"

    def call(self, name, **payload):
        """Return the task's `result` list, or None if the call failed."""
        path = self._key(name, payload)
        if self.offline:
            if not path.exists():
                self.failures.append((name, payload, "no saved answer"))
                return None
            return result_of(json.loads(path.read_text()))
        body = json.dumps([payload]).encode()
        req = urllib.request.Request(API + ENDPOINTS[name], data=body, method="POST", headers={
            "Authorization": f"Basic {self.auth}", "Content-Type": "application/json"})
        err = None
        for attempt in range(self.retries + 1):
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    answer = json.loads(r.read())
                res = result_of(answer)
                if res is not None:
                    path.write_text(json.dumps({"request": payload, "answer": answer}))
                    return res
                err = task_error(answer)
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
                err = str(e)
            time.sleep(2 * (attempt + 1))
        self.failures.append((name, payload, err))
        return None


def result_of(answer):
    """Pull the `result` list out of a DataForSEO answer.

    Accepts a raw API answer, a cache file ({"request", "answer"}), or a Firecrawl
    Alexandria answer (data.alexandria[0].data), so saved files from any of them work.
    """
    if "answer" in answer:
        answer = answer["answer"]
    if "data" in answer and isinstance(answer["data"], dict) and "alexandria" in answer["data"]:
        answer = answer["data"]["alexandria"][0].get("data") or {}
    tasks = answer.get("tasks") or []
    if not tasks or tasks[0].get("status_code") not in (20000, None):
        return None
    return tasks[0].get("result")


def task_error(answer):
    tasks = answer.get("tasks") or [{}]
    return f"{tasks[0].get('status_code')} {tasks[0].get('status_message')}"

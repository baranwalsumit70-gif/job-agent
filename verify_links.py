#!/usr/bin/env python3
"""
Link checker for the job portal.

Opens every listing in docs/jobs.json (live, not a cached copy) and removes it when:
  - the page returns 404 / 410, or the site redirects away to a generic page
  - the page says the job is closed ("no longer accepting", "job not found", "position closed" ...)
  - its last date has passed (handled by site_builder.still_open)
Listings that can't be checked automatically (site blocks bots: 401/403/429/5xx/timeout)
are kept but marked "unverified" so the portal shows a warning on the card.

Runs in GitHub Actions before every deploy and every morning.
"""
import datetime as dt
import json
import re
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import yaml

from site_builder import JOBS_FILE, update_site

# Sumit's rule: only show listings that were actually opened and confirmed live.
KEEP_UNVERIFIED = bool(yaml.safe_load(open(Path(__file__).parent / "config.yaml")).get("keep_unverified_links", False))

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")

DEAD_PHRASES = [
    "no longer accepting", "not accepting applications", "job not found", "job posting not found",
    "position closed", "position has been filled", "this job has expired", "job has expired",
    "job is expired", "this job is no longer available", "job is no longer available",
    "posting has expired", "listing has expired", "applications are closed", "application closed",
    "this position is no longer", "the job you are looking for", "page not found", "404 not found",
    "job you're looking for", "job may have been removed", "vacancy has been closed",
]


def fetch(url, timeout=25):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA, "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
        "Accept-Language": "en-IN,en;q=0.9"})
    ctx = ssl.create_default_context()
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
        body = r.read(600_000).decode(r.headers.get_content_charset() or "utf-8", "replace")
        return r.status, r.geturl(), body


def visible_text(html):
    html = re.sub(r"(?is)<(script|style|noscript|svg)[^>]*>.*?</\1>", " ", html)
    m = re.search(r"(?is)<title[^>]*>(.*?)</title>", html)
    title = m.group(1) if m else ""
    text = re.sub(r"(?s)<[^>]+>", " ", html)
    return (title + " " + re.sub(r"\s+", " ", text)).lower()


def check(job):
    """Return ('ok'|'dead'|'unverified', reason)."""
    url = job.get("url", "")
    if not url.startswith("http"):
        return "dead", "no valid link"
    try:
        status, final, body = fetch(url)
    except urllib.error.HTTPError as e:
        if e.code in (404, 410):
            return "dead", f"HTTP {e.code}"
        return "unverified", f"HTTP {e.code} (site blocks automatic checks)"
    except Exception as e:  # timeouts, DNS, TLS
        return "unverified", f"could not open ({type(e).__name__})"

    text = visible_text(body)
    for p in DEAD_PHRASES:
        if p in text:
            return "dead", f'page says "{p}"'

    # Redirected to a generic jobs/home page instead of the listing
    a, b = urllib.parse.urlparse(url), urllib.parse.urlparse(final)
    if a.netloc == b.netloc and len(b.path.strip("/")) < len(a.path.strip("/")) // 2 and a.path.strip("/"):
        return "dead", f"redirected to {b.path or '/'}"
    return "ok", f"HTTP {status}"


def main():
    today = dt.date.today().isoformat()
    jobs = json.loads(JOBS_FILE.read_text(encoding="utf-8")) if JOBS_FILE.exists() else []
    kept, removed = [], []
    for j in jobs:
        state, why = check(j)
        print(f"[{state:10}] {j.get('title','')[:55]:55} {why}")
        if state == "dead" or (state == "unverified" and not KEEP_UNVERIFIED):
            removed.append((j, why))
            continue
        j["verified"] = today if state == "ok" else "unverified"
        j["verify_note"] = why
        kept.append(j)

    JOBS_FILE.write_text(json.dumps(kept, indent=1, ensure_ascii=False), encoding="utf-8")
    total = update_site([], today)  # rebuild page; also drops expired deadlines
    print(f"\nChecked {len(jobs)} · removed {len(removed)} dead · {total} on the portal")
    for j, why in removed:
        print(f"  removed: {j.get('title')} — {why}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""
Job Hunter Agent
----------------
Every run, an AI agent (Claude + live web search) looks for fresh job openings
that match your profile. It scores each one for fit, drops anything you've
already seen, and sends you a ranked shortlist by email and/or Telegram.

Usage:
    python agent.py              # real run (needs ANTHROPIC_API_KEY)
    python agent.py --mock       # test run with fake jobs, no API calls
    python agent.py --no-send    # build the digest but don't email/Telegram it
"""

import argparse
import datetime as dt
import hashlib
import html
import json
import os
import re
import smtplib
import sys
import urllib.parse
import urllib.request
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

import yaml

ROOT = Path(__file__).parent
CONFIG_PATH = ROOT / "config.yaml"
PROFILE_PATH = ROOT / "profile.md"
SEEN_PATH = ROOT / "data" / "seen.json"
OUTPUT_DIR = ROOT / "output"

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))


# ----------------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------------

def load_config():
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_profile():
    return PROFILE_PATH.read_text(encoding="utf-8")


def load_seen():
    if SEEN_PATH.exists():
        return json.loads(SEEN_PATH.read_text(encoding="utf-8"))
    return {}


def save_seen(seen, keep_days):
    """Keep only recent entries so the file doesn't grow forever."""
    cutoff = (dt.date.today() - dt.timedelta(days=keep_days)).isoformat()
    seen = {k: v for k, v in seen.items() if v >= cutoff}
    SEEN_PATH.parent.mkdir(parents=True, exist_ok=True)
    SEEN_PATH.write_text(json.dumps(seen, indent=1, sort_keys=True), encoding="utf-8")


def normalize_url(url):
    """Strip tracking params so the same job isn't counted twice."""
    try:
        p = urllib.parse.urlparse(url.strip())
        q = [(k, v) for k, v in urllib.parse.parse_qsl(p.query)
             if not k.lower().startswith(("utm_", "ref", "src", "trk"))]
        return urllib.parse.urlunparse(
            (p.scheme, p.netloc.lower(), p.path.rstrip("/"), "", urllib.parse.urlencode(q), "")
        )
    except Exception:
        return url.strip()


def job_key(job):
    """Same company + same title = same job, even if posted on two sites."""
    base = f"{job.get('company', '').lower().strip()}|{re.sub(r'[^a-z0-9]', '', job.get('title', '').lower())}"
    return hashlib.sha1(base.encode()).hexdigest()[:16]


def extract_jobs_json(text):
    """Pull the JSON list out of the <jobs>...</jobs> block in Claude's reply."""
    m = re.search(r"<jobs>\s*(.*?)\s*</jobs>", text, re.S)
    raw = m.group(1) if m else text
    raw = re.sub(r"^```(?:json)?|```$", "", raw.strip(), flags=re.M).strip()
    try:
        data = json.loads(raw)
        return data if isinstance(data, list) else []
    except json.JSONDecodeError:
        # last resort: find the first [...] block
        m2 = re.search(r"\[.*\]", raw, re.S)
        if m2:
            try:
                return json.loads(m2.group(0))
            except json.JSONDecodeError:
                pass
    return []


# ----------------------------------------------------------------------------
# The agent: Claude + web search
# ----------------------------------------------------------------------------

def build_prompt(search, profile, cfg):
    today = dt.datetime.now(IST).strftime("%d %B %Y")
    sources = "\n".join(f"- {s}" for s in cfg["preferred_sources"])
    avoid = ", ".join(cfg.get("avoid_keywords", [])) or "none"
    return f"""You are my personal job-search agent. Today is {today}.

## About me
{profile}

## What to find now
Category: **{search['name']}**
{search['instructions']}

Search terms you can use (mix and vary them): {', '.join(search['queries'])}
Locations: {', '.join(search.get('locations', cfg['default_locations']))}
Preferred region (rank higher): {cfg.get('preferred_region', 'any')}

## Where to look
Search the OPEN WEB, not just one job board. Good sources:
{sources}
Prefer the company's own careers page or the official notification when you can find it.

## Rules
- ONLY openings I can still apply to today. If a last date is shown it must be today or later (write it as 'DD Mon YYYY'). Skip expired, closed or 'upcoming' items. Without a deadline, only include if posted in the last {cfg['max_age_days']} days.
- Skip senior/lead/manager/principal roles needing 5+ years unless the listing clearly accepts less.
- Skip anything containing: {avoid}
- Do not invent jobs, URLs or details. If you're unsure a field is right, leave it empty.
- Find up to {cfg['max_jobs_per_search']} of the BEST matches, not every result.

## Output
After searching, reply with ONLY a JSON list inside <jobs></jobs> tags. Each item:
{{
  "title": "",
  "company": "",
  "location": "",          // city, or "Remote", or "Remote (Global)"
  "url": "",               // direct link to the listing or notification
  "source": "",            // e.g. company site, Wellfound, LinkedIn, UPSC
  "posted": "",            // date or "x days ago" if shown, else ""
  "deadline": "",          // last date to apply, if shown
  "salary": "",            // if shown
  "experience": "",        // required experience, if shown
  "fit_score": 0,          // 1-10: how well this matches ME
  "why": "",               // one short line: why it fits (or a key risk)
  "next_step": ""          // e.g. "Apply on site", "Ask IITG alumni for referral"
}}
If you find nothing good, return <jobs>[]</jobs>."""


def run_search(client, search, profile, cfg):
    tool = {
        "type": cfg["api"]["web_search_tool"],
        "name": "web_search",
        "max_uses": cfg["api"]["max_searches_per_category"],
        "user_location": {
            "type": "approximate",
            "city": "New Delhi",
            "country": "IN",
            "timezone": "Asia/Kolkata",
        },
    }
    if cfg.get("blocked_domains"):
        tool["blocked_domains"] = cfg["blocked_domains"]

    messages = [{"role": "user", "content": build_prompt(search, profile, cfg)}]
    text_parts = []

    # Long searches can pause; send the paused turn back to let it continue.
    for _ in range(4):
        resp = client.messages.create(
            model=cfg["api"]["model"],
            max_tokens=8000,
            messages=messages,
            tools=[tool],
        )
        text_parts += [b.text for b in resp.content if getattr(b, "type", "") == "text"]
        if resp.stop_reason == "pause_turn":
            messages.append({"role": "assistant", "content": resp.content})
            continue
        break

    jobs = extract_jobs_json("\n".join(text_parts))
    for j in jobs:
        j["category"] = search["name"]
    return jobs


def mock_jobs():
    return [
        {"title": "Junior AI Product Designer", "company": "Example AI Labs", "location": "Remote (India)",
         "url": "https://example.com/careers/ai-designer?utm_source=x", "source": "Company site",
         "posted": "2 days ago", "deadline": "", "salary": "12-16 LPA", "experience": "1-3 yrs",
         "fit_score": 9, "why": "AI-first product, junior level, remote", "next_step": "Apply on site",
         "category": "AI / Product / UI-UX Designer"},
        {"title": "Assistant Professor - Communication Design", "company": "Example Institute of Design",
         "location": "Delhi", "url": "https://example.edu/recruitment", "source": "Official notification",
         "posted": "", "deadline": "15 Jan 2027", "salary": "", "experience": "M.Des",
         "fit_score": 7, "why": "M.Des qualifies; check teaching-experience clause", "next_step": "Apply before deadline",
         "category": "Teaching / Design Faculty"},
        {"title": "OSP Fiber Design Engineer", "company": "Example Telecom", "location": "Remote",
         "url": "https://example.com/jobs/osp", "source": "LinkedIn", "posted": "1 week ago",
         "deadline": "", "salary": "", "experience": "2+ yrs", "fit_score": 8,
         "why": "Matches redline/QC experience", "next_step": "Ask for referral",
         "category": "OSP Fiber / Redline Engineer"},
    ]


# ----------------------------------------------------------------------------
# Digest + delivery
# ----------------------------------------------------------------------------

def build_html(jobs, date_str):
    by_cat = {}
    for j in jobs:
        by_cat.setdefault(j.get("category", "Other"), []).append(j)

    def e(s):
        return html.escape(str(s or ""))

    rows = []
    for cat, items in by_cat.items():
        rows.append(f'<h2 style="font:600 17px Arial;margin:26px 0 8px;color:#222">{e(cat)} '
                    f'<span style="color:#888;font-weight:400">({len(items)})</span></h2>')
        for j in items:
            score = int(j.get("fit_score") or 0)
            color = "#1a7f37" if score >= 8 else "#9a6700" if score >= 6 else "#777"
            meta = " · ".join(x for x in [j.get("location"), j.get("salary"), j.get("experience"),
                                         j.get("posted") and f"Posted {j['posted']}",
                                         j.get("deadline") and f"Apply by {j['deadline']}"] if x)
            rows.append(f"""
<div style="border:1px solid #e3e3e3;border-radius:8px;padding:12px 14px;margin:8px 0;font:14px Arial;color:#222">
  <div><span style="background:{color};color:#fff;border-radius:4px;padding:1px 7px;font-weight:700">{score}/10</span>
  &nbsp;<a href="{e(j.get('url'))}" style="font-weight:700;color:#0b57d0;text-decoration:none">{e(j.get('title'))}</a>
  &nbsp;<span style="color:#555">at {e(j.get('company'))}</span></div>
  <div style="color:#666;margin-top:4px">{e(meta)}</div>
  <div style="margin-top:6px">{e(j.get('why'))}</div>
  <div style="margin-top:4px;color:#555"><b>Next:</b> {e(j.get('next_step'))} &nbsp;·&nbsp; <i>{e(j.get('source'))}</i></div>
</div>""")

    body = "\n".join(rows) if rows else "<p>No new matching jobs today. I'll look again tomorrow.</p>"
    return f"""<html><body style="max-width:720px;margin:auto;padding:16px">
<h1 style="font:700 22px Arial;margin:0">Your job shortlist: {e(date_str)}</h1>
<p style="font:14px Arial;color:#666">{len(jobs)} new openings, ranked by fit. Jobs you've already seen are hidden.</p>
{body}
</body></html>"""


def build_text(jobs, date_str):
    lines = [f"Job shortlist: {date_str} ({len(jobs)} new)\n"]
    for j in jobs:
        lines.append(f"[{j.get('fit_score')}/10] {j.get('title')} at {j.get('company')} ({j.get('location')})\n"
                     f"  {j.get('why')}\n  {j.get('url')}\n")
    return "\n".join(lines)


def send_email(subject, html_body, text_body):
    user, pwd, to = (os.getenv("GMAIL_USER"), os.getenv("GMAIL_APP_PASSWORD"), os.getenv("EMAIL_TO"))
    if not (user and pwd and to):
        print("Email: skipped (GMAIL_USER / GMAIL_APP_PASSWORD / EMAIL_TO not set)")
        return
    msg = MIMEMultipart("alternative")
    msg["Subject"], msg["From"], msg["To"] = subject, user, to
    msg.attach(MIMEText(text_body, "plain", "utf-8"))
    msg.attach(MIMEText(html_body, "html", "utf-8"))
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as s:
        s.login(user, pwd)
        s.sendmail(user, [a.strip() for a in to.split(",")], msg.as_string())
    print(f"Email: sent to {to}")


def send_telegram(jobs, date_str):
    token, chat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if not (token and chat):
        print("Telegram: skipped (TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID not set)")
        return
    top = jobs[:10]
    lines = [f"<b>Job shortlist: {html.escape(date_str)}</b> ({len(jobs)} new)"]
    for j in top:
        lines.append(f"\n<b>{j.get('fit_score')}/10</b> <a href=\"{html.escape(j.get('url') or '')}\">"
                     f"{html.escape(j.get('title') or '')}</a> at {html.escape(j.get('company') or '')}\n"
                     f"{html.escape(j.get('why') or '')}")
    if len(jobs) > len(top):
        lines.append(f"\n…and {len(jobs) - len(top)} more in your email.")
    data = urllib.parse.urlencode({"chat_id": chat, "text": "\n".join(lines)[:4000],
                                   "parse_mode": "HTML", "disable_web_page_preview": "true"}).encode()
    urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", data=data, timeout=30)
    print("Telegram: sent")


# ----------------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mock", action="store_true", help="use fake jobs, no API calls")
    ap.add_argument("--no-send", action="store_true", help="don't email / Telegram")
    ap.add_argument("--only", help="run just one category (name contains this text)")
    ap.add_argument("--import-file", help="use jobs from this JSON file instead of calling the API "
                                          "(used by the Claude scheduled task, no API key needed)")
    args = ap.parse_args()

    cfg = load_config()
    profile = load_profile()
    seen = load_seen()
    today = dt.date.today().isoformat()
    date_str = dt.datetime.now(IST).strftime("%a, %d %b %Y")

    searches = [s for s in cfg["searches"] if s.get("enabled", True)]
    if args.only:
        searches = [s for s in searches if args.only.lower() in s["name"].lower()]

    all_jobs = []
    if args.mock:
        all_jobs = mock_jobs()
    elif args.import_file:
        all_jobs = json.loads(Path(args.import_file).read_text(encoding="utf-8"))
        print(f"Imported {len(all_jobs)} jobs from {args.import_file}")
    else:
        if not os.getenv("ANTHROPIC_API_KEY"):
            sys.exit("ANTHROPIC_API_KEY is not set. Add it as an environment variable or GitHub secret.")
        import anthropic
        client = anthropic.Anthropic()
        for s in searches:
            print(f"Searching: {s['name']} …")
            try:
                found = run_search(client, s, profile, cfg)
                print(f"  found {len(found)}")
                all_jobs += found
            except Exception as ex:  # keep going if one category fails
                print(f"  ERROR in {s['name']}: {ex}")

    # Clean, de-duplicate, drop already-seen, filter by score
    fresh, keys_today = [], set()
    for j in all_jobs:
        if not j.get("url") or not j.get("title"):
            continue
        text = " ".join(str(j.get(k, "")) for k in ("title", "company", "why")).lower()
        if any(w.lower() in text for w in cfg.get("avoid_keywords", [])):
            continue
        j["url"] = normalize_url(j["url"])
        try:
            j["fit_score"] = int(float(j.get("fit_score") or 0))
        except ValueError:
            j["fit_score"] = 0
        k = job_key(j)
        if k in seen or k in keys_today or j["fit_score"] < cfg["min_fit_score"]:
            continue
        keys_today.add(k)
        fresh.append(j)

    fresh.sort(key=lambda j: j["fit_score"], reverse=True)
    print(f"\n{len(fresh)} new jobs after filtering (min score {cfg['min_fit_score']}).")

    # Save digest
    OUTPUT_DIR.mkdir(exist_ok=True)
    html_body = build_html(fresh, date_str)
    text_body = build_text(fresh, date_str)
    (OUTPUT_DIR / f"{today}.html").write_text(html_body, encoding="utf-8")
    (OUTPUT_DIR / f"{today}.json").write_text(json.dumps(fresh, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved output/{today}.html")

    # Update the web page (docs/index.html, served by GitHub Pages)
    if not args.mock or os.getenv("MOCK_SITE"):
        from site_builder import update_site
        total = update_site([dict(j) for j in fresh], today, cfg.get("site_keep_days", 30))
        print(f"Web page updated: docs/index.html ({total} jobs from the last {cfg.get('site_keep_days', 30)} days)")

    # Deliver
    if not args.no_send and (fresh or cfg.get("send_when_empty", False)):
        subject = f"🎯 {len(fresh)} new jobs for you: {date_str}"
        try:
            send_email(subject, html_body, text_body)
        except Exception as ex:
            print(f"Email ERROR: {ex}")
        try:
            send_telegram(fresh, date_str)
        except Exception as ex:
            print(f"Telegram ERROR: {ex}")

    # Remember what was shown (not in mock mode)
    if not args.mock:
        for j in fresh:
            seen[job_key(j)] = today
        save_seen(seen, cfg.get("remember_days", 60))


if __name__ == "__main__":
    main()

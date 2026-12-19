# 🎯 Job Hunter Agent

An AI agent that searches the open web for jobs every morning. It uses Claude with live web search to check career pages, Wellfound, LinkedIn, design boards and official government sites. It then scores each opening against your profile, hides jobs you've already seen, and emails you (or sends you on Telegram) a ranked shortlist.

```
GitHub Actions (7:43 AM IST daily)
   └─ agent.py
        ├─ for each category in config.yaml
        │     Claude + web_search → finds openings → returns JSON with a fit score
        ├─ clean URLs → de-duplicate → drop already-seen → drop low scores
        ├─ save output/DATE.html + .json
        ├─ send by Gmail and/or Telegram
        └─ remember shown jobs in data/seen.json
```

## 🌐 Web page
Every run also updates `docs/index.html`: a job board styled with the shadcn/ui design system (neutral theme, light/dark toggle), with a sidebar to jump between segments, filters, fit badges, "Closing soon" alerts and an "Applied" checkbox. It meets WCAG 2.2 AA (checked with axe). Openings whose last date has passed are removed automatically.
To turn it on: go to **Settings → Pages**, set **Source: Deploy from a branch**, then **Branch: main / docs**, and click **Save**.
Your link will be: https://baranwalsumit70-gif.github.io/job-agent/

## Files
| File | What it is |
|---|---|
| `agent.py` | The agent |
| `config.yaml` | **What to search**: categories, keywords, sources, minimum score, model |
| `profile.md` | **About you**: the agent uses this to score fit, so keep it updated |
| `.github/workflows/daily-job-search.yml` | Runs the agent every morning, free |

## Setup (about 15 minutes)

**1. Get an Anthropic API key**
Go to console.anthropic.com, open API Keys, and create a key. Add about $5–10 in credits.

**2. Put the code on GitHub (use a PRIVATE repo, because your profile is in it)**
```bash
cd job-agent
git init && git add . && git commit -m "Job agent"
gh repo create job-agent --private --source=. --push
```

**3. Add secrets** (repo, then Settings → Secrets and variables → Actions → New repository secret)
| Secret | Value |
|---|---|
| `ANTHROPIC_API_KEY` | your key |
| `GMAIL_USER` | your Gmail address |
| `GMAIL_APP_PASSWORD` | a Gmail **App Password**, not your normal password (Google Account → Security → 2-Step Verification → App passwords) |
| `EMAIL_TO` | where to send the shortlist (can be the same Gmail address) |
| `TELEGRAM_BOT_TOKEN` *(optional)* | from @BotFather on Telegram |
| `TELEGRAM_CHAT_ID` *(optional)* | message your bot, then open `https://api.telegram.org/bot<TOKEN>/getUpdates` and copy `chat.id` |

**4. Test it.** Go to Actions → Daily job search → **Run workflow**. Within a few minutes you should get the email. After that it runs by itself every morning.

## Run on your laptop instead
```bash
pip install -r requirements.txt
python agent.py --mock --no-send     # free test with fake data
export ANTHROPIC_API_KEY=sk-ant-...  # Windows: set ANTHROPIC_API_KEY=...
python agent.py --only "AI"          # run one category
python agent.py                      # full run + send
```
Then open `output/<today>.html` in a browser.

## Cost
Each category uses up to 5 web searches (about $0.01 each) plus tokens. With 4 categories on Sonnet, expect roughly **$0.30–0.60 per day (about ₹750–1,500 a month)**.
To cut costs, switch `model` to `claude-haiku-5-5`, lower `max_searches_per_category`, or change the cron to run on weekdays only (`13 2 * * 1-5`).

## Tuning
- Too many weak matches? Raise `min_fit_score` to 7.
- Missing a type of job? Add a new block under `searches:`.
- Changing direction? Update `profile.md`. The scoring follows it.

## Ideas for v2 (good portfolio material)
- Auto-draft a tailored resume summary and a LinkedIn referral note for each 9/10 job
- A small dashboard (Streamlit/Next.js) to mark jobs as Applied / Rejected / Interview
- Look up IIT Guwahati alumni at each company for referrals
- A weekly analytics email: which roles and sources produce the best matches

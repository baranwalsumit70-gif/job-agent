"""Builds docs/index.html: a searchable web page of all jobs found in the last N days.
GitHub Pages serves the docs/ folder as a website."""

import datetime as dt
import html
import json
import re
from pathlib import Path

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def parse_deadline(text):
    """'25 Dec 2026', '31 December 2026, 5 PM', '2027-01-15' -> date, else None."""
    t = str(text or "")
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", t)
    if m:
        return dt.date(int(m[1]), int(m[2]), int(m[3]))
    m = re.search(r"(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]{3,9})\.?,?\s+(\d{4})", t)
    if m and m[2][:3].lower() in MONTHS:
        try:
            return dt.date(int(m[3]), MONTHS[m[2][:3].lower()], int(m[1]))
        except ValueError:
            return None
    return None


def still_open(job, today):
    """Only keep openings Sumit can still apply to."""
    title, deadline = str(job.get("title", "")), str(job.get("deadline", ""))
    if "[TRACKER]" in title or re.search(r"not open|closed|expired", deadline, re.I):
        return False
    d = parse_deadline(deadline)
    if d and d < today:
        return False
    posted = str(job.get("posted", "")).lower()
    if re.search(r"month|year", posted) and not d:
        return False
    m = re.search(r"(\d+)\s*week", posted)
    if m and int(m.group(1)) >= 4 and not d:
        return False
    return True

DOCS = Path(__file__).parent / "docs"
JOBS_FILE = DOCS / "jobs.json"


def update_site(new_jobs, today, keep_days=30):
    DOCS.mkdir(exist_ok=True)
    (DOCS / ".nojekyll").touch()

    old = json.loads(JOBS_FILE.read_text(encoding="utf-8")) if JOBS_FILE.exists() else []
    for j in new_jobs:
        j.setdefault("found", today)
    cutoff = (dt.date.fromisoformat(today) - dt.timedelta(days=keep_days)).isoformat()
    urls = {j["url"] for j in new_jobs}
    jobs = new_jobs + [j for j in old if j.get("url") not in urls and j.get("found", today) >= cutoff]
    t = dt.date.fromisoformat(today)
    jobs = [j for j in jobs if still_open(j, t)]
    jobs.sort(key=lambda j: (j.get("found", ""), j.get("fit_score", 0)), reverse=True)

    JOBS_FILE.write_text(json.dumps(jobs, indent=1, ensure_ascii=False), encoding="utf-8")
    data = json.dumps(jobs, ensure_ascii=False).replace("</", "<\\/")
    (DOCS / "index.html").write_text(PAGE.replace("__DATA__", data).replace("__TODAY__", html.escape(today)),
                                     encoding="utf-8")
    return len(jobs)


PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>Job Board · Sumit Baranwal</title>
<script>
/* Apply saved / system theme before paint to avoid a flash */
(function(){var t=null;try{t=localStorage.getItem("theme")}catch(e){}
if(!t){t=window.matchMedia&&matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light"}
document.documentElement.setAttribute("data-theme",t)})();
</script>
<style>
/* shadcn/ui design tokens — "neutral" base color (light + dark), radius 0.625rem */
:root{
  --radius:0.625rem;
  --background:oklch(1 0 0); --foreground:oklch(0.145 0 0);
  --card:oklch(1 0 0); --card-foreground:oklch(0.145 0 0);
  --primary:oklch(0.205 0 0); --primary-foreground:oklch(0.985 0 0);
  --secondary:oklch(0.97 0 0); --secondary-foreground:oklch(0.205 0 0);
  --muted:oklch(0.97 0 0); --muted-foreground:oklch(0.50 0 0);
  --accent:oklch(0.97 0 0); --accent-foreground:oklch(0.205 0 0);
  --destructive:oklch(0.577 0.245 27.325);
  --border:oklch(0.922 0 0); --input:oklch(0.922 0 0); --ring:oklch(0.708 0 0);
  --sidebar:oklch(0.985 0 0); --sidebar-border:oklch(0.922 0 0);
  --success:oklch(0.45 0.12 150); --warning:oklch(0.50 0.13 60); --link:oklch(0.45 0.2 260);
}
[data-theme="dark"]{
  --background:oklch(0.145 0 0); --foreground:oklch(0.985 0 0);
  --card:oklch(0.205 0 0); --card-foreground:oklch(0.985 0 0);
  --primary:oklch(0.922 0 0); --primary-foreground:oklch(0.205 0 0);
  --secondary:oklch(0.269 0 0); --secondary-foreground:oklch(0.985 0 0);
  --muted:oklch(0.269 0 0); --muted-foreground:oklch(0.708 0 0);
  --accent:oklch(0.269 0 0); --accent-foreground:oklch(0.985 0 0);
  --destructive:oklch(0.704 0.191 22.216);
  --border:oklch(1 0 0 / 10%); --input:oklch(1 0 0 / 15%); --ring:oklch(0.556 0 0);
  --sidebar:oklch(0.205 0 0); --sidebar-border:oklch(1 0 0 / 10%);
  --success:oklch(0.78 0.15 150); --warning:oklch(0.82 0.14 75); --link:oklch(0.78 0.12 255);
}
*{box-sizing:border-box;border-color:var(--border)}
html{scroll-behavior:smooth;scroll-padding-top:72px}
@media (prefers-reduced-motion:reduce){html{scroll-behavior:auto}*{transition:none!important}}
body{margin:0;background:var(--background);color:var(--foreground);
  font:14px/1.5 "Geist","Inter",ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;-webkit-font-smoothing:antialiased}
a{color:inherit}
:focus-visible{outline:none;box-shadow:0 0 0 3px color-mix(in oklch,var(--ring) 50%,transparent);border-color:var(--ring)!important;border-radius:calc(var(--radius) - 2px)}
.sr-only{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}
.skip{position:absolute;left:12px;top:-60px;z-index:50;background:var(--primary);color:var(--primary-foreground);padding:8px 12px;border-radius:calc(var(--radius) - 2px);font-weight:500;text-decoration:none}
.skip:focus{top:12px}

/* App shell: sidebar + inset */
.shell{display:grid;grid-template-columns:256px minmax(0,1fr);min-height:100vh}
aside.sidebar{background:var(--sidebar);border-right:1px solid var(--sidebar-border);position:sticky;top:0;height:100vh;overflow-y:auto;display:flex;flex-direction:column}
.sb-head{padding:16px 16px 8px;display:flex;align-items:center;gap:10px}
.logo{width:32px;height:32px;border-radius:calc(var(--radius) - 2px);background:var(--primary);color:var(--primary-foreground);display:grid;place-items:center;font-weight:700;font-size:13px}
.sb-head b{display:block;font-size:14px;font-weight:600;line-height:1.2}
.sb-head small{color:var(--muted-foreground);font-size:12px}
nav.side{padding:8px}
nav.side h2{font-size:12px;font-weight:500;color:var(--muted-foreground);margin:12px 8px 4px;letter-spacing:0}
nav.side ul{list-style:none;margin:0;padding:0;display:grid;gap:2px}
nav.side a{display:flex;align-items:center;justify-content:space-between;gap:8px;height:36px;padding:0 8px;border-radius:calc(var(--radius) - 2px);text-decoration:none;color:var(--foreground);font-size:14px}
nav.side a:hover{background:var(--accent);color:var(--accent-foreground)}
nav.side a[aria-current="true"]{background:var(--accent);font-weight:500}
.count{font-size:12px;font-variant-numeric:tabular-nums;color:var(--muted-foreground)}
.sb-foot{margin-top:auto;padding:12px 16px;border-top:1px solid var(--sidebar-border);color:var(--muted-foreground);font-size:12px}

.inset{min-width:0}
.shell>*,aside.sidebar,nav.side,nav.side .groups{min-width:0}
nav.side .groups,nav.side a,.job,.score{position:relative}
header.bar{position:sticky;top:0;z-index:10;height:56px;display:flex;align-items:center;gap:12px;padding:0 24px;border-bottom:1px solid var(--border);
  background:color-mix(in oklch,var(--background) 85%,transparent);backdrop-filter:blur(8px)}
header.bar h1{font-size:16px;font-weight:600;margin:0}
.crumb{color:var(--muted-foreground);font-size:14px}
.bar-actions{margin-left:auto;display:flex;gap:8px}
main.content{padding:24px;max-width:1100px}

/* Button (variant: outline, size: default) */
.btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;height:36px;padding:0 14px;border-radius:calc(var(--radius) - 2px);
  font:inherit;font-size:14px;font-weight:500;color:var(--foreground);background:var(--background);border:1px solid var(--border);
  box-shadow:0 1px 2px rgb(0 0 0 / .05);cursor:pointer;white-space:nowrap;text-decoration:none}
.btn:hover{background:var(--accent);color:var(--accent-foreground)}
[data-theme="dark"] .btn{background:color-mix(in oklch,var(--input) 30%,transparent);border-color:var(--input)}
.btn.sm{height:32px;padding:0 10px;font-size:13px}
.btn svg{width:16px;height:16px}

/* Card */
.card{background:var(--card);color:var(--card-foreground);border:1px solid var(--border);border-radius:calc(var(--radius) + 4px);box-shadow:0 1px 2px rgb(0 0 0 / .05)}

/* Filters */
.toolbar{display:grid;grid-template-columns:minmax(0,2fr) minmax(0,1fr) minmax(0,1fr) auto;gap:12px;align-items:end;padding:16px}
.field label{display:block;font-size:14px;font-weight:500;margin-bottom:6px}
.input,.select{width:100%;height:36px;padding:0 12px;font:inherit;font-size:14px;color:var(--foreground);background:transparent;border:1px solid var(--input);
  border-radius:calc(var(--radius) - 2px);box-shadow:0 1px 2px rgb(0 0 0 / .05)}
[data-theme="dark"] .input,[data-theme="dark"] .select{background:color-mix(in oklch,var(--input) 30%,transparent)}
.select{appearance:none;padding-right:32px;cursor:pointer;
  background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='16' height='16' viewBox='0 0 24 24' fill='none' stroke='%23888' stroke-width='2'%3E%3Cpath d='m6 9 6 6 6-6'/%3E%3C/svg%3E");
  background-repeat:no-repeat;background-position:right 10px center}
.select option{background:var(--card);color:var(--foreground)}
.input::placeholder{color:var(--muted-foreground)}
.check{display:inline-flex;align-items:center;gap:8px;font-size:14px;font-weight:500;cursor:pointer;height:36px}
.check input{appearance:none;width:16px;height:16px;margin:0;border:1px solid var(--input);border-radius:4px;background:transparent;display:grid;place-items:center;cursor:pointer;box-shadow:0 1px 2px rgb(0 0 0 / .05)}
.check input:checked{background:var(--primary);border-color:var(--primary)}
.check input:checked::after{content:"";width:9px;height:5px;border:2px solid var(--primary-foreground);border-top:0;border-right:0;transform:rotate(-45deg) translate(1px,-1px)}
.status{margin:12px 0 0;color:var(--muted-foreground);font-size:13px}

/* Stats */
.overview{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin-top:16px}
.stat{padding:16px}
.stat span{display:block;color:var(--muted-foreground);font-size:13px}
.stat b{display:block;font-size:24px;font-weight:600;margin-top:4px;font-variant-numeric:tabular-nums}

/* Sections */
.group-title{font-size:12px;font-weight:500;color:var(--muted-foreground);margin:40px 0 0;text-transform:uppercase;letter-spacing:.04em}
main section{margin-top:16px}
.sec-head{display:flex;align-items:baseline;justify-content:space-between;gap:12px;margin:0 0 12px}
.sec-head h2{margin:0;font-size:18px;font-weight:600;letter-spacing:-.01em}
.sec-head p{margin:0;color:var(--muted-foreground);font-size:13px}
.empty{padding:16px;color:var(--muted-foreground);font-size:14px;border-style:dashed}

/* Job card */
.job{margin:0 0 12px;overflow:hidden}
.job.is-applied{opacity:.55}
.job-head{padding:16px 20px 0;display:flex;gap:16px;justify-content:space-between;align-items:flex-start}
.job h3{margin:0;font-size:16px;font-weight:600;line-height:1.35}
.job h3 a{text-decoration:none}
.job h3 a:hover{text-decoration:underline;text-underline-offset:4px}
.company{color:var(--muted-foreground);font-size:14px;margin-top:2px}
.score{flex:none;text-align:right}
.score b{font-size:20px;font-weight:600;font-variant-numeric:tabular-nums}
.score small{color:var(--muted-foreground);font-size:12px}
.badges{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}
/* Badge variants */
.badge{display:inline-flex;align-items:center;gap:4px;height:22px;padding:0 8px;border-radius:calc(var(--radius) - 4px);font-size:12px;font-weight:500;border:1px solid transparent;white-space:nowrap}
.badge.default{background:var(--primary);color:var(--primary-foreground)}
.badge.secondary{background:var(--secondary);color:var(--secondary-foreground)}
.badge.outline{border-color:var(--border);color:var(--foreground)}
.badge.destructive{background:var(--destructive);color:#fff}
.dot{width:6px;height:6px;border-radius:50%;background:currentColor}
.badge.fit-hi{color:var(--success);border-color:color-mix(in oklch,var(--success) 35%,transparent)}
.badge.fit-mid{color:var(--warning);border-color:color-mix(in oklch,var(--warning) 35%,transparent)}
.badge.soon{color:var(--destructive);border-color:color-mix(in oklch,var(--destructive) 40%,transparent)}
dl.facts{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px 24px;margin:16px 20px 0;padding-top:16px;border-top:1px solid var(--border)}
dl.facts dt{font-size:12px;color:var(--muted-foreground)}
dl.facts dd{margin:2px 0 0;font-size:14px;font-weight:500;overflow-wrap:anywhere}
.deadline-soon dd{color:var(--destructive)}
.why{margin:14px 20px 0;font-size:14px;color:var(--foreground)}
.job-foot{display:flex;flex-wrap:wrap;align-items:center;gap:8px 16px;margin-top:16px;padding:12px 20px;background:color-mix(in oklch,var(--muted) 50%,transparent);border-top:1px solid var(--border);font-size:13px}
.next{color:var(--foreground)}
.src{color:var(--muted-foreground)}
.foot-actions{margin-left:auto;display:flex;align-items:center;gap:12px}
footer.note{color:var(--muted-foreground);font-size:12px;margin:40px 0 8px}

/* Mobile: sidebar becomes a top scroller */
@media (max-width:900px){
  .shell{grid-template-columns:minmax(0,1fr)}
  aside.sidebar{position:static;height:auto;border-right:0;border-bottom:1px solid var(--sidebar-border)}
  .sb-foot{display:none}
  nav.side{padding:0 12px 12px}
  nav.side .groups{display:flex;gap:6px;overflow-x:auto;padding-bottom:4px}
  nav.side h2{display:none}
  nav.side ul{display:contents}
  nav.side a{border:1px solid var(--border);white-space:nowrap;flex:none}
  nav.side .count{margin-left:6px}
  header.bar{padding:0 16px}
  .crumb{display:none}
  aside.sidebar{overflow:hidden}
  main.content{padding:16px}
  .toolbar{grid-template-columns:repeat(2,minmax(0,1fr))}
  .toolbar .search,.toolbar .check{grid-column:1/-1}
  .overview{grid-template-columns:repeat(2,minmax(0,1fr))}
  .foot-actions{margin-left:0;width:100%;justify-content:space-between}
}
</style>
</head>
<body>
<a class="skip" href="#results">Skip to job listings</a>
<div class="shell">
  <aside class="sidebar">
    <div class="sb-head"><div class="logo" aria-hidden="true">SB</div><div><b>Job Board</b><small>Sumit Baranwal</small></div></div>
    <nav class="side" aria-label="Job categories"><div class="groups" id="navGroups"></div></nav>
    <div class="sb-foot">Updated <time datetime="__TODAY__">__TODAY__</time> · refreshes daily 7:43 AM</div>
  </aside>

  <div class="inset">
    <header class="bar">
      <h1>Open opportunities</h1>
      <span class="crumb" aria-hidden="true">/</span><span class="crumb">Only roles you can still apply to</span>
      <div class="bar-actions">
        <button class="btn" id="themeBtn" type="button" aria-pressed="false">
          <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" id="themeIcon"></svg>
          <span id="themeLabel">Dark</span>
        </button>
      </div>
    </header>

    <main class="content" id="main">
      <form class="card toolbar" role="search" onsubmit="return false" aria-label="Filter jobs">
        <div class="field search"><label for="q">Search</label>
          <input class="input" type="search" id="q" placeholder="Title, company, city…" autocomplete="off"></div>
        <div class="field"><label for="min">Minimum fit</label>
          <select class="select" id="min"><option value="0">Any</option><option value="7">7 and above</option><option value="8">8 and above</option><option value="9">9 and above</option></select></div>
        <div class="field"><label for="sort">Sort by</label>
          <select class="select" id="sort"><option value="fit">Best fit</option><option value="new">Newest found</option><option value="deadline">Deadline (soonest)</option></select></div>
        <label class="check"><input type="checkbox" id="hideApplied"> Hide applied</label>
      </form>
      <p class="status" id="status" role="status" aria-live="polite"></p>
      <div class="overview" id="overview"></div>
      <div id="results" tabindex="-1"></div>
      <footer class="note">Fit score = how well an opening matches your profile (1–10). Openings disappear automatically after their last date. "Applied" ticks are saved in this browser only.</footer>
    </main>
  </div>
</div>

<script>
const JOBS = __DATA__;
const TODAY = "__TODAY__";
const NOW = (()=>{const d=new Date();return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,"0")}-${String(d.getDate()).padStart(2,"0")}`})();

/* Information architecture: groups → segments */
const IA = [
  {group:"Industry jobs", items:[
    {cat:"AI / Product / UI-UX Designer", id:"ai-product", label:"AI & Product Design", desc:"Product, UX and AI product designer roles"},
    {cat:"OSP Fiber / Redline Engineer", id:"osp-fiber", label:"OSP Fiber Design", desc:"FTTH / OSP design, redlines and QC"}]},
  {group:"Public sector & research", items:[
    {cat:"Public Sector UI/UX", id:"public-ux", label:"Public Sector UI/UX", desc:"Government & PSU design roles"},
    {cat:"Project Associate / Research", id:"research", label:"Research & Project Posts", desc:"Project Associate, JRF, RA posts"},
    {cat:"Government Recruitment", id:"govt", label:"Government Exams & Posts", desc:"UPSC, PSU and central government posts"}]},
  {group:"Academia", items:[
    {cat:"Teaching / Design Faculty", id:"teaching", label:"Teaching & Faculty", desc:"Design faculty and instructor posts"},
    {cat:"PhD Admissions", id:"phd", label:"PhD Admissions", desc:"Open calls and upcoming cycles to watch"}]}
];
const known = new Set(IA.flatMap(g=>g.items.map(i=>i.cat)));
const others = [...new Set(JOBS.map(j=>j.category).filter(c=>c && !known.has(c)))];
if (others.length) IA.push({group:"Other", items:others.map((c,i)=>({cat:c,id:"other-"+i,label:c,desc:""}))});

/* Safe storage + helpers */
const store={get(k,d){try{const v=localStorage.getItem(k);return v===null?d:JSON.parse(v)}catch(e){return d}},
             set(k,v){try{localStorage.setItem(k,JSON.stringify(v))}catch(e){}}};
let applied = store.get("applied",{});
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const safeUrl=u=>/^https?:\/\//i.test(u||"")?u:"#";
const dayDiff=(a,b)=>Math.round((new Date(a)-new Date(b))/864e5);
const isNew=j=>j.found && dayDiff(NOW,j.found)<=1;
function deadlineDate(j){ // parses "25 Dec 2026", "15 January 2027", "2027-01-15"; else null
  const m=String(j.deadline||"").match(/(\d{1,2})\s*(?:st|nd|rd|th)?\s+([A-Za-z]{3,9})\s+(\d{4})|(\d{4}-\d{2}-\d{2})/);
  if(!m) return null; const d=new Date(m[4]||`${m[1]} ${m[2]} ${m[3]}`); return isNaN(d)?null:d;
}
const daysLeft=j=>{const d=deadlineDate(j);return d?dayDiff(d,NOW):null};
const fitClass=s=>s>=8?"hi":s>=6?"mid":"lo";
const fitWord=s=>s>=8?"Strong":s>=6?"Good":"Low";

/* Theme toggle */
const themeBtn=document.getElementById("themeBtn");
function paintTheme(){const dark=document.documentElement.getAttribute("data-theme")==="dark";
  themeBtn.setAttribute("aria-pressed",String(dark));
  themeBtn.setAttribute("aria-label",dark?"Switch to light mode":"Switch to dark mode");
  document.getElementById("themeLabel").textContent=dark?"Light":"Dark";
  document.getElementById("themeIcon").innerHTML=dark
   ?'<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>'
   :'<path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/>';}
themeBtn.addEventListener("click",()=>{const next=document.documentElement.getAttribute("data-theme")==="dark"?"light":"dark";
  document.documentElement.setAttribute("data-theme",next);try{localStorage.setItem("theme",next)}catch(e){};paintTheme();});
paintTheme();

/* Card */
function card(j){
  const s=j.fit_score||0, dl=daysLeft(j), soon=dl!==null&&dl>=0&&dl<=10;
  const title=String(j.title||"").replace(/\s*\[TRACKER\]/,"");
  const hid="t-"+btoa(unescape(encodeURIComponent(j.url))).replace(/[^a-z0-9]/gi,"").slice(-12);
  const facts=[["Location",j.location],["Experience",j.experience],["Salary / stipend",j.salary],
    ["Last date",j.deadline?(j.deadline+(soon?` · ${dl===0?"today":dl+" day"+(dl===1?"":"s")+" left"}`:"")):""],["Posted",j.posted]]
    .filter(f=>f[1]).map(f=>`<div class="${f[0]==="Last date"&&soon?"deadline-soon":""}"><dt>${f[0]}</dt><dd>${esc(f[1])}</dd></div>`).join("");
  const done=!!applied[j.url];
  const fitBadge=s>=8?'<span class="badge outline fit-hi"><span class="dot" aria-hidden="true"></span>Strong match</span>'
                :s>=6?'<span class="badge outline fit-mid"><span class="dot" aria-hidden="true"></span>Good match</span>'
                     :'<span class="badge outline">Low match</span>';
  return `<article class="card job${done?" is-applied":""}" aria-labelledby="${hid}">
    <div class="job-head">
      <div style="min-width:0">
        <h3 id="${hid}"><a href="${esc(safeUrl(j.url))}" target="_blank" rel="noopener">${esc(title)}<span class="sr-only"> (opens in new tab)</span></a></h3>
        <div class="company">${esc(j.company)}</div>
        <div class="badges">${fitBadge}${isNew(j)?'<span class="badge default">New</span>':""}${soon?'<span class="badge outline soon">Closing soon</span>':""}${
          j.verified && j.verified!=="unverified" ? `<span class="badge outline fit-hi" title="Listing page opened and checked automatically">✓ Link checked ${esc(j.verified)}</span>`
          : j.verified==="unverified" ? '<span class="badge outline fit-mid" title="This site blocks automatic checks — open it to confirm">Link not auto-checked</span>' : ""}</div>
      </div>
      <div class="score"><b>${s}</b><small>/10</small><span class="sr-only"> fit score</span></div>
    </div>
    ${facts?`<dl class="facts">${facts}</dl>`:""}
    ${j.why?`<p class="why">${esc(j.why)}</p>`:""}
    <div class="job-foot">
      ${j.next_step?`<span class="next"><strong>Next:</strong> ${esc(j.next_step)}</span>`:""}
      ${j.source?`<span class="src">${esc(j.source)}</span>`:""}
      <div class="foot-actions">
        <label class="check"><input type="checkbox" data-u="${esc(j.url)}" ${done?"checked":""}> Applied</label>
        <a class="btn sm" href="${esc(safeUrl(j.url))}" target="_blank" rel="noopener">View listing<span class="sr-only"> for ${esc(title)} (opens in new tab)</span>
          <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M7 17 17 7M7 7h10v10"/></svg></a>
      </div>
    </div>
  </article>`;
}

/* Render */
const $=id=>document.getElementById(id);
function filtered(){
  const q=$("q").value.trim().toLowerCase(), min=+$("min").value, hide=$("hideApplied").checked;
  return JOBS.filter(j=>{const d=daysLeft(j);return d===null||d>=0}).filter(j=>(j.fit_score||0)>=min && (!hide||!applied[j.url]) &&
    (!q||[j.title,j.company,j.location,j.why,j.category].join(" ").toLowerCase().includes(q)));
}
function sorted(list){
  const by=$("sort").value;
  return [...list].sort((a,b)=>{
    if(by==="new") return String(b.found).localeCompare(String(a.found))||(b.fit_score-a.fit_score);
    if(by==="deadline"){const da=daysLeft(a),db=daysLeft(b);return (da??1e9)-(db??1e9)||(b.fit_score-a.fit_score);}
    return (b.fit_score||0)-(a.fit_score||0);
  });
}
function render(){
  const list=filtered();
  /* nav */
  $("navGroups").innerHTML=IA.map(g=>`<h2>${esc(g.group)}</h2><ul>${g.items.map(i=>{
    const n=list.filter(j=>j.category===i.cat).length;
    return `<li><a href="#${i.id}" data-sec="${i.id}"><span>${esc(i.label)}</span><span class="count">${n}<span class="sr-only"> openings</span></span></a></li>`;}).join("")}</ul>`).join("");
  /* overview */
  const open=list.filter(j=>!/\[TRACKER\]/.test(j.title||""));
  const strong=open.filter(j=>(j.fit_score||0)>=8).length;
  const soon=open.filter(j=>{const d=daysLeft(j);return d!==null&&d>=0&&d<=10}).length;
  const fresh=list.filter(isNew).length;
  $("overview").innerHTML=[[list.length,"Total shown"],[strong,"Strong matches"],[fresh,"New today"],[soon,"Closing in 10 days"]]
    .map(([n,l])=>`<div class="card stat"><span>${l}</span><b>${n}</b></div>`).join("");
  /* sections */
  $("results").innerHTML=IA.map(g=>`<p class="group-title">${esc(g.group)}</p>`+g.items.map(i=>{
    const items=sorted(list.filter(j=>j.category===i.cat));
    return `<section id="${i.id}" aria-labelledby="h-${i.id}">
      <div class="sec-head"><h2 id="h-${i.id}">${esc(i.label)}</h2><p>${items.length} · ${esc(i.desc)}</p></div>
      ${items.length?items.map(card).join(""):`<p class="card empty">No open roles here right now. The agent checks again every morning.</p>`}
    </section>`;}).join("")).join("");
  $("status").textContent=`Showing ${list.length} of ${JOBS.length} listings`;
  observe();
}
document.addEventListener("change",e=>{const u=e.target.dataset&&e.target.dataset.u; if(!u) return;
  if(e.target.checked) applied[u]=1; else delete applied[u]; store.set("applied",applied);
  e.target.closest(".job").classList.toggle("is-applied",e.target.checked);
  if($("hideApplied").checked) render();});
["q","min","sort","hideApplied"].forEach(id=>$(id).addEventListener("input",render));

/* Highlight the section in view in the sidebar */
let io;
function observe(){
  if(!("IntersectionObserver" in window)) return;
  if(io) io.disconnect();
  io=new IntersectionObserver(es=>{es.forEach(e=>{if(e.isIntersecting){
    document.querySelectorAll("nav.side a").forEach(a=>a.setAttribute("aria-current",String(a.dataset.sec===e.target.id)));}})},
    {rootMargin:"-20% 0px -70% 0px"});
  document.querySelectorAll("main section").forEach(s=>io.observe(s));
}
render();
</script>
</body>
</html>"""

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
:root{
  --bg:#f6f6f3; --surface:#ffffff; --surface-2:#efefea; --text:#17181a; --muted:#4f535a;
  --line:#d9d9d2; --accent:#1d4ed8; --accent-text:#ffffff; --focus:#b45309;
  --hi:#166534; --mid:#92400e; --lo:#4b5563; --new:#b91c1c; --warn-bg:#fff4e5; --warn:#8a3b00;
  --radius:10px; --shadow:0 1px 2px rgba(0,0,0,.05);
}
[data-theme="dark"]{
  --bg:#0f1115; --surface:#181b21; --surface-2:#22262e; --text:#e8eaee; --muted:#aab0bb;
  --line:#2f343e; --accent:#8ab4ff; --accent-text:#0b1530; --focus:#fbbf24;
  --hi:#166534; --mid:#92400e; --lo:#4b5563; --new:#b91c1c; --warn-bg:#2b2112; --warn:#fcd34d;
  --shadow:none;
}
*{box-sizing:border-box}
html{scroll-behavior:smooth;scroll-padding-top:16px}
@media (prefers-reduced-motion:reduce){html{scroll-behavior:auto}*{transition:none!important}}
body{margin:0;background:var(--bg);color:var(--text);font:16px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,"Noto Sans",sans-serif}
a{color:var(--accent)}
:focus-visible{outline:3px solid var(--focus);outline-offset:2px;border-radius:4px}
.sr-only{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}
.skip{position:absolute;left:12px;top:-60px;background:var(--accent);color:var(--accent-text);padding:10px 14px;border-radius:8px;z-index:50;font-weight:600}
.skip:focus{top:12px}

/* Header */
header.top{background:var(--surface);border-bottom:1px solid var(--line)}
.top-in{max-width:1200px;margin:auto;padding:18px 20px;display:flex;align-items:center;gap:16px;flex-wrap:wrap}
.brand h1{margin:0;font-size:1.35rem;letter-spacing:-.01em}
.brand p{margin:2px 0 0;color:var(--muted);font-size:.9rem}
.top-actions{margin-left:auto;display:flex;gap:8px;align-items:center}
.btn{font:inherit;font-size:.9rem;font-weight:600;color:var(--text);background:var(--surface-2);border:1px solid var(--line);border-radius:8px;padding:9px 14px;cursor:pointer;min-height:44px;display:inline-flex;align-items:center;gap:6px}
.btn:hover{border-color:var(--muted)}

/* Layout */
.wrap{max-width:1200px;margin:auto;padding:20px;display:grid;grid-template-columns:250px 1fr;gap:28px;align-items:start}
@media (max-width:860px){.wrap{grid-template-columns:minmax(0,1fr);gap:16px;padding:14px}}
.wrap>*{min-width:0}

/* Sidebar navigation */
nav.side{position:sticky;top:16px}
nav.side h2{font-size:.78rem;text-transform:uppercase;letter-spacing:.08em;color:var(--muted);margin:18px 0 6px;font-weight:700}
nav.side h2:first-child{margin-top:0}
nav.side ul{list-style:none;margin:0;padding:0}
nav.side a{display:flex;justify-content:space-between;align-items:center;gap:8px;padding:9px 10px;border-radius:8px;color:var(--text);text-decoration:none;font-size:.95rem;min-height:40px}
nav.side a:hover{background:var(--surface-2)}
nav.side a[aria-current="true"]{background:var(--surface);box-shadow:inset 3px 0 0 var(--accent);font-weight:600}
.count{font-size:.8rem;color:var(--muted);background:var(--surface-2);border-radius:999px;padding:1px 8px;min-width:26px;text-align:center}
.count.zero{opacity:.7}
@media (max-width:860px){
  nav.side{position:static;background:var(--surface);border:1px solid var(--line);border-radius:var(--radius);padding:12px}
  nav.side .groups{display:flex;gap:6px;overflow-x:auto;padding-bottom:4px}
  nav.side h2{display:none}
  nav.side ul{display:contents}
  nav.side a{white-space:nowrap;border:1px solid var(--line)}
}

/* Toolbar */
.toolbar{background:var(--surface);border:1px solid var(--line);border-radius:var(--radius);padding:14px;display:grid;grid-template-columns:2fr 1fr 1fr auto;gap:12px;align-items:end;box-shadow:var(--shadow)}
@media (max-width:700px){.toolbar{grid-template-columns:repeat(2,minmax(0,1fr))}.toolbar .search,.toolbar .check{grid-column:1/-1}}
.field label{display:block;font-size:.82rem;font-weight:600;margin-bottom:4px;color:var(--muted)}
.field input[type=search],.field select{width:100%;font:inherit;font-size:.95rem;color:var(--text);background:var(--bg);border:1px solid var(--line);border-radius:8px;padding:9px 10px;min-height:44px}
.check{display:flex;align-items:center;gap:8px;font-size:.92rem;min-height:44px;cursor:pointer}
.check input{width:20px;height:20px;accent-color:var(--accent)}
.status{margin:12px 2px 0;color:var(--muted);font-size:.9rem}

/* Overview */
.overview{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-top:18px}
@media (max-width:700px){.overview{grid-template-columns:repeat(2,minmax(0,1fr))}.job-foot .check{margin-left:0}}
.stat{background:var(--surface);border:1px solid var(--line);border-radius:var(--radius);padding:14px}
.stat b{display:block;font-size:1.6rem;line-height:1.1}
.stat span{color:var(--muted);font-size:.85rem}

/* Sections */
main section{margin-top:30px}
.sec-head{display:flex;align-items:baseline;gap:10px;border-bottom:1px solid var(--line);padding-bottom:8px;margin-bottom:12px}
.sec-head h2{margin:0;font-size:1.2rem}
.sec-head p{margin:0;color:var(--muted);font-size:.9rem}
.group-title{font-size:.8rem;text-transform:uppercase;letter-spacing:.08em;color:var(--muted);margin:36px 0 -16px;font-weight:700}
.empty{color:var(--muted);background:var(--surface);border:1px dashed var(--line);border-radius:var(--radius);padding:14px;font-size:.92rem}

/* Job card */
.job{background:var(--surface);border:1px solid var(--line);border-radius:var(--radius);padding:16px 18px;margin:10px 0;box-shadow:var(--shadow)}
.job.is-applied{opacity:.62}
.job-top{display:flex;gap:12px;align-items:flex-start}
.fit{flex:none;border-radius:8px;color:#fff;font-weight:700;font-size:.82rem;padding:5px 8px;text-align:center;line-height:1.15;min-width:58px}
.fit b{display:block;font-size:1.15rem}
.fit.hi{background:var(--hi)}.fit.mid{background:var(--mid)}.fit.lo{background:var(--lo)}
.job h3{margin:0;font-size:1.05rem;line-height:1.35}
.job h3 a{color:var(--text);text-decoration:none}
.job h3 a:hover{color:var(--accent);text-decoration:underline}
.company{color:var(--muted);font-size:.95rem;margin-top:2px}
.tags{display:flex;flex-wrap:wrap;gap:6px;margin-top:6px}
.tag{font-size:.75rem;font-weight:700;border-radius:5px;padding:2px 7px;background:var(--surface-2);color:var(--text)}
.tag.new{background:var(--new);color:#fff}
.tag.track{background:var(--accent);color:var(--accent-text)}
dl.facts{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:8px 16px;margin:12px 0 0}
dl.facts div{min-width:0}
dl.facts dt{font-size:.75rem;color:var(--muted);text-transform:uppercase;letter-spacing:.05em;font-weight:600}
dl.facts dd{margin:1px 0 0;font-size:.93rem;overflow-wrap:anywhere}
.deadline-soon dd{color:var(--warn);font-weight:700}
.why{margin:12px 0 0;font-size:.95rem}
.job-foot{display:flex;flex-wrap:wrap;align-items:center;gap:10px 16px;margin-top:12px;padding-top:10px;border-top:1px solid var(--line);font-size:.9rem}
.next{color:var(--text)}
.src{color:var(--muted)}
.job-foot .check{margin-left:auto;min-height:36px}
.apply{font-weight:600}
footer{max-width:1200px;margin:40px auto;padding:0 20px;color:var(--muted);font-size:.85rem}
</style>
</head>
<body>
<a class="skip" href="#results">Skip to job listings</a>

<header class="top">
  <div class="top-in">
    <div class="brand">
      <h1>Job Board</h1>
      <p>Found by my AI job agent · Updated <time datetime="__TODAY__">__TODAY__</time></p>
    </div>
    <div class="top-actions">
      <button class="btn" id="themeBtn" type="button" aria-pressed="false">
        <span aria-hidden="true" id="themeIcon">🌙</span><span id="themeLabel">Dark mode</span>
      </button>
    </div>
  </div>
</header>

<div class="wrap">
  <nav class="side" aria-label="Job categories">
    <div class="groups" id="navGroups"></div>
  </nav>

  <main id="main">
    <form class="toolbar" role="search" onsubmit="return false" aria-label="Filter jobs">
      <div class="field search">
        <label for="q">Search</label>
        <input type="search" id="q" placeholder="Title, company, city…" autocomplete="off">
      </div>
      <div class="field">
        <label for="min">Minimum fit</label>
        <select id="min">
          <option value="0">Any</option><option value="7">7 and above</option>
          <option value="8">8 and above</option><option value="9">9 and above</option>
        </select>
      </div>
      <div class="field">
        <label for="sort">Sort by</label>
        <select id="sort">
          <option value="fit">Best fit</option><option value="new">Newest found</option>
          <option value="deadline">Deadline (soonest)</option>
        </select>
      </div>
      <label class="check"><input type="checkbox" id="hideApplied"> Hide applied</label>
    </form>
    <p class="status" id="status" role="status" aria-live="polite"></p>

    <div class="overview" id="overview" aria-label="Summary"></div>

    <div id="results" tabindex="-1"></div>
  </main>
</div>

<footer>Fit score = how well a job matches my profile (1–10). Links open the original listing in a new tab. “Applied” ticks are saved in this browser only.</footer>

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
  document.getElementById("themeLabel").textContent=dark?"Light mode":"Dark mode";
  document.getElementById("themeIcon").textContent=dark?"☀️":"🌙";}
themeBtn.addEventListener("click",()=>{const next=document.documentElement.getAttribute("data-theme")==="dark"?"light":"dark";
  document.documentElement.setAttribute("data-theme",next);try{localStorage.setItem("theme",next)}catch(e){};paintTheme();});
paintTheme();

/* Card */
function card(j){
  const s=j.fit_score||0, dl=daysLeft(j), soon=dl!==null&&dl>=0&&dl<=10;
  const tracker=/\[TRACKER\]/.test(j.title||"");
  const title=String(j.title||"").replace(/\s*\[TRACKER\]/,"");
  const facts=[["Location",j.location],["Experience",j.experience],["Salary / stipend",j.salary],
    ["Deadline",j.deadline?(j.deadline+(soon?` — ${dl} day${dl===1?"":"s"} left`:"")):""],["Posted",j.posted]]
    .filter(f=>f[1]).map(f=>`<div class="${f[0]==="Deadline"&&soon?"deadline-soon":""}"><dt>${f[0]}</dt><dd>${esc(f[1])}</dd></div>`).join("");
  const done=!!applied[j.url];
  return `<article class="job${done?" is-applied":""}" aria-labelledby="t-${esc(btoa(unescape(encodeURIComponent(j.url))).slice(-12))}">
    <div class="job-top">
      <div class="fit ${fitClass(s)}"><b aria-hidden="true">${s}</b><span aria-hidden="true">/10</span><span class="sr-only">Fit score ${s} out of 10, ${fitWord(s)} match</span></div>
      <div>
        <h3 id="t-${esc(btoa(unescape(encodeURIComponent(j.url))).slice(-12))}"><a href="${esc(safeUrl(j.url))}" target="_blank" rel="noopener">${esc(title)}<span class="sr-only"> (opens in new tab)</span></a></h3>
        <div class="company">${esc(j.company)}</div>
        <div class="tags">${isNew(j)?'<span class="tag new">New</span>':""}${tracker?'<span class="tag track">Watch: not open yet</span>':""}${soon?'<span class="tag" style="background:var(--warn-bg);color:var(--warn)">Closing soon</span>':""}</div>
      </div>
    </div>
    ${facts?`<dl class="facts">${facts}</dl>`:""}
    ${j.why?`<p class="why">${esc(j.why)}</p>`:""}
    <div class="job-foot">
      ${j.next_step?`<span class="next"><strong>Next step:</strong> ${esc(j.next_step)}</span>`:""}
      ${j.source?`<span class="src">Source: ${esc(j.source)}</span>`:""}
      <a class="apply" href="${esc(safeUrl(j.url))}" target="_blank" rel="noopener">View listing<span class="sr-only"> for ${esc(title)} (opens in new tab)</span> ↗</a>
      <label class="check"><input type="checkbox" data-u="${esc(j.url)}" ${done?"checked":""}> Applied</label>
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
    return `<li><a href="#${i.id}" data-sec="${i.id}"><span>${esc(i.label)}</span><span class="count${n?"":" zero"}">${n}<span class="sr-only"> jobs</span></span></a></li>`;}).join("")}</ul>`).join("");
  /* overview */
  const open=list.filter(j=>!/\[TRACKER\]/.test(j.title||""));
  const strong=open.filter(j=>(j.fit_score||0)>=8).length;
  const soon=open.filter(j=>{const d=daysLeft(j);return d!==null&&d>=0&&d<=10}).length;
  const fresh=list.filter(isNew).length;
  $("overview").innerHTML=[[list.length,"Total shown"],[strong,"Strong matches (8+)"],[fresh,"New today"],[soon,"Closing in 10 days"]]
    .map(([n,l])=>`<div class="stat"><b>${n}</b><span>${l}</span></div>`).join("");
  /* sections */
  $("results").innerHTML=IA.map(g=>`<p class="group-title">${esc(g.group)}</p>`+g.items.map(i=>{
    const items=sorted(list.filter(j=>j.category===i.cat));
    return `<section id="${i.id}" aria-labelledby="h-${i.id}">
      <div class="sec-head"><h2 id="h-${i.id}">${esc(i.label)}</h2><p>${items.length} · ${esc(i.desc)}</p></div>
      ${items.length?items.map(card).join(""):`<p class="empty">No matching openings right now. The agent checks again every morning.</p>`}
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

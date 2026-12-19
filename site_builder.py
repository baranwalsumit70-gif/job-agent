"""Builds docs/index.html: a searchable web page of all jobs found in the last N days.
GitHub Pages serves the docs/ folder as a website."""

import datetime as dt
import html
import json
from pathlib import Path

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
    jobs.sort(key=lambda j: (j.get("found", ""), j.get("fit_score", 0)), reverse=True)

    JOBS_FILE.write_text(json.dumps(jobs, indent=1, ensure_ascii=False), encoding="utf-8")
    data = json.dumps(jobs, ensure_ascii=False).replace("</", "<\\/")
    (DOCS / "index.html").write_text(PAGE.replace("__DATA__", data).replace("__TODAY__", html.escape(today)),
                                     encoding="utf-8")
    return len(jobs)


PAGE = r"""<!DOCTYPE html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>My Job Shortlist</title>
<style>
:root{--bg:#f6f7f9;--card:#fff;--text:#16181d;--muted:#6b7280;--line:#e5e7eb;--accent:#2457d6;--good:#15803d;--mid:#b45309}
@media(prefers-color-scheme:dark){:root{--bg:#0f1115;--card:#171a21;--text:#e8eaf0;--muted:#9aa1ad;--line:#272b35;--accent:#7aa2ff;--good:#4ade80;--mid:#fbbf24}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:15px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
header{padding:28px 20px 12px;max-width:960px;margin:auto}h1{margin:0;font-size:26px}
.sub{color:var(--muted);margin-top:4px}
.bar{position:sticky;top:0;z-index:5;background:var(--bg);border-bottom:1px solid var(--line)}
.bar>div{max-width:960px;margin:auto;padding:10px 20px;display:flex;flex-wrap:wrap;gap:8px;align-items:center}
input,select{font:inherit;color:var(--text);background:var(--card);border:1px solid var(--line);border-radius:8px;padding:8px 10px}
input[type=search]{flex:1;min-width:180px}
.chips{display:flex;flex-wrap:wrap;gap:6px;width:100%}
.chip{border:1px solid var(--line);background:var(--card);border-radius:999px;padding:5px 12px;cursor:pointer;font-size:13px;color:var(--text)}
.chip.on{background:var(--accent);border-color:var(--accent);color:#fff}
main{max-width:960px;margin:auto;padding:12px 20px 60px}
.count{color:var(--muted);font-size:13px;margin:6px 0 10px}
.job{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px;margin:10px 0;display:grid;grid-template-columns:54px 1fr;gap:12px}
.score{width:54px;height:54px;border-radius:10px;display:grid;place-items:center;font-weight:800;font-size:20px;color:#fff;background:var(--muted)}
.s-hi{background:var(--good)}.s-mid{background:var(--mid)}
.t{font-weight:700;font-size:16px;color:var(--accent);text-decoration:none}.t:hover{text-decoration:underline}
.co{color:var(--text)}.meta{color:var(--muted);font-size:13px;margin-top:2px}
.why{margin-top:6px}.foot{margin-top:6px;font-size:13px;color:var(--muted);display:flex;flex-wrap:wrap;gap:10px;align-items:center}
.tag{font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.04em;padding:2px 7px;border-radius:5px;background:var(--line);color:var(--text)}
.new{background:#dc2626;color:#fff}
.applied{opacity:.5}
label.ap{cursor:pointer;user-select:none}
.empty{text-align:center;color:var(--muted);padding:60px 0}
</style></head><body>
<header><h1>🎯 My Job Shortlist</h1>
<div class="sub">Found by my AI job agent · updated <b>__TODAY__</b> · ranked by fit</div></header>
<div class="bar"><div>
<input type="search" id="q" placeholder="Search title, company, location…">
<select id="min"><option value="0">Any score</option><option value="7">7+</option><option value="8" >8+</option><option value="9">9+</option></select>
<select id="when"><option value="all">Last 30 days</option><option value="1">Today</option><option value="7">Last 7 days</option></select>
<label class="ap"><input type="checkbox" id="hideApplied"> Hide applied</label>
<div class="chips" id="chips"></div>
</div></div>
<main><div class="count" id="count"></div><div id="list"></div></main>
<script>
const JOBS = __DATA__;
const TODAY = "__TODAY__";
let cat = "All";
const store = { get(){ try{return JSON.parse(localStorage.getItem("applied")||"{}")}catch(e){return {}} },
                set(v){ try{localStorage.setItem("applied",JSON.stringify(v))}catch(e){} } };
let applied = store.get();
const esc = s => String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const safeUrl = u => /^https?:\/\//i.test(u||"") ? u : "#";
const daysAgo = d => Math.round((new Date(TODAY) - new Date(d))/864e5);

const cats = ["All", ...new Set(JOBS.map(j=>j.category||"Other"))];
document.getElementById("chips").innerHTML = cats.map(c=>`<button class="chip${c==="All"?" on":""}" data-c="${esc(c)}">${esc(c)}</button>`).join("");
document.getElementById("chips").onclick = e => { const b=e.target.closest(".chip"); if(!b) return;
  cat=b.dataset.c; document.querySelectorAll(".chip").forEach(x=>x.classList.toggle("on",x===b)); render(); };
["q","min","when","hideApplied"].forEach(id=>document.getElementById(id).addEventListener("input",render));

function render(){
  const q=document.getElementById("q").value.toLowerCase(), min=+document.getElementById("min").value,
        when=document.getElementById("when").value, hide=document.getElementById("hideApplied").checked;
  const rows = JOBS.filter(j => (cat==="All"||j.category===cat) && (j.fit_score||0)>=min
      && (when==="all" || daysAgo(j.found)<+when)
      && (!hide || !applied[j.url])
      && (!q || [j.title,j.company,j.location,j.why].join(" ").toLowerCase().includes(q)));
  document.getElementById("count").textContent = rows.length + " jobs";
  document.getElementById("list").innerHTML = rows.length ? rows.map(j => {
    const s=j.fit_score||0, cls=s>=8?"s-hi":s>=6?"s-mid":"";
    const meta=[j.location,j.salary,j.experience,j.posted&&("Posted "+j.posted),j.deadline&&("Apply by "+j.deadline)].filter(Boolean).map(esc).join(" · ");
    return `<div class="job${applied[j.url]?" applied":""}">
      <div class="score ${cls}">${s}</div>
      <div><a class="t" href="${esc(safeUrl(j.url))}" target="_blank" rel="noopener">${esc(j.title)}</a> <span class="co">at ${esc(j.company)}</span>
      <div class="meta">${meta}</div>
      <div class="why">${esc(j.why)}</div>
      <div class="foot">${daysAgo(j.found)===0?'<span class="tag new">New</span>':""}<span class="tag">${esc(j.category)}</span>
        <span>${esc(j.source)}</span>${j.next_step?`<span>→ ${esc(j.next_step)}</span>`:""}
        <label class="ap"><input type="checkbox" data-u="${esc(j.url)}" ${applied[j.url]?"checked":""}> Applied</label></div></div></div>`;
  }).join("") : `<div class="empty">No jobs match these filters.</div>`;
}
document.getElementById("list").addEventListener("change", e => { const u=e.target.dataset.u; if(!u) return;
  if(e.target.checked) applied[u]=1; else delete applied[u]; store.set(applied); render(); });
render();
</script></body></html>"""

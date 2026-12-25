/* WHAT RECRUITERS WANT: skills, experience and other requirements counted over every job that fit your search (jobkite/jobs/insights.py).
   Numbers come from code; the few lines of words come from the AI and never carry a number the counts don't have. */
(() => {
  const { $, esc, I, n, api, when, toast } = FP;
  let root, timer = null, data = null, all = false;

  const DEGREE = { none: "Not stated", school: "10th / 12th", diploma: "Diploma", any: "Any degree", bachelor: "Bachelor's", master: "Master's", phd: "PhD" };
  const day = (iso) => { const t = Date.parse(iso || ""); return isNaN(t) ? "" : new Date(t).toLocaleDateString([], { day: "numeric", month: "short" }); };
  const safe = (u) => (/^https?:\/\//i.test(u || "") ? u : "");
  const job = (x) => { const t = esc([x.company, x.title].filter(Boolean).join(" · ")); return safe(x.url) ? `<a class="link" href="${esc(x.url)}" target="_blank" rel="noopener">${t}</a>` : t; };
  const pct = (x) => `<span class="ipct">${x.pct}%</span>`;
  /* the dark part of a bar = posts that require it, the light part = posts that would like it */
  const bar = (x, mustShare = 1) => `<span class="ibar" aria-hidden="true"><i style="width:${Math.max(2, x.pct)}%"><b style="width:${Math.round(mustShare * 100)}%"></b></i></span>`;
  const rows = (list, label = (x) => esc(x.name)) => list.length ? list.map((x) => `<div class="irow"><span class="ellipsis">${label(x)}</span>${bar(x)}${pct(x)}</div>`).join("") : `<p class="small muted">None asked for yet.</p>`;
  const card = (title, sub, body) => `<section class="card"><div class="card-head"><div><h2>${title}</h2>${sub ? `<p class="sub">${sub}</p>` : ""}</div></div>${body}</section>`;

  function skills(r) {
    const list = all ? r.skills : r.skills.slice(0, 20);
    const row = (s) => `<div class="irow" title="${esc(`${s.jobs} posts: ${s.must} require it, ${s.nice} would like it`)}"><span class="ellipsis">${esc(s.name)}${s.have ? ` <span class="ihave" title="In your resume" aria-label="in your resume">${I("check", "sm")}</span>` : ""}</span>${bar(s, s.jobs ? s.must / s.jobs : 1)}${pct(s)}</div>`;
    const more = r.skills.length > 20 ? `<button class="btn sm ghost" id="iMore" style="margin-top:10px">${all ? "Show fewer" : `Show all ${r.skills.length}`}</button>` : "";
    return card("Skills they ask for", `Share of the ${n(r.jobs)} posts. Dark: required, light: nice to have. ${I("check", "sm")} = in your resume.`, list.map(row).join("") + more);
  }

  function niche(r) {
    const w = r.words || {}, notes = (w.notable || []).length ? `<ul class="ilist">${w.notable.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : "";
    const rare = r.niche.length ? `<h3 class="ih3">Rare skills</h3>${r.niche.map((s) => `<div class="iniche"><b>${esc(s.name)}</b> <span class="chip ${s.must ? "outline" : ""}">${s.must ? "required" : "nice to have"}</span><div class="small muted">${s.asked_by.map(job).join("<br>")}</div></div>`).join("")}`
      : r.jobs < 15 ? `<p class="small muted">Rare skills show up once ${n(15)} posts have been read.</p>` : "";
    const odd = r.unusual.length ? `<h3 class="ih3">Unusual requirements</h3>${r.unusual.slice(0, 15).map((u) => `<div class="iniche"><b>${esc(u.what)}</b>${u.quote ? `<blockquote class="iquote">“${esc(u.quote)}”</blockquote>` : ""}<div class="small muted">${job(u)}${u.first_seen ? ` · ${day(u.first_seen)}` : ""}</div></div>`).join("")}` : "";
    if (!notes && !rare && !odd) return "";
    return card("Niche and interesting", "Skills very few posts ask for, and requirements that stand out.", notes + rare + odd);
  }

  function trend(r) {
    const t = r.trend || {}, line = (m) => `<div class="irow"><span class="ellipsis">${esc(m.name)}</span><span class="small muted">${m.before}% → ${m.now}%</span><span class="ipct">${m.change > 0 ? "+" : ""}${m.change}</span></div>`;
    if (!(t.rising || []).length && !(t.falling || []).length) return "";
    return card("Changing this week", `Share of posts in the last ${t.days} days (${n(t.recent_jobs)} posts) against the ones before (${n(t.older_jobs)}).`,
      `<div class="grid-2"><div><h3 class="ih3">More often</h3>${(t.rising || []).map(line).join("") || `<p class="small muted">Nothing.</p>`}</div><div><h3 class="ih3">Less often</h3>${(t.falling || []).map(line).join("") || `<p class="small muted">Nothing.</p>`}</div></div>`);
  }

  function state(s) {
    if (s.running) return `<div class="notice info"><span class="spinner"></span><div class="grow">${esc(s.step || "Updating")}…</div></div>`;
    if (s.error) return `<div class="notice warn">${I("alert")}<div class="grow">${esc(s.error)}</div></div>`;
    return s.waiting ? `<p class="small muted">${n(s.waiting)} more post${s.waiting === 1 ? "" : "s"} to read. A few are read every hour, so the free AI limit stays free for checking new jobs.</p>` : "";
  }

  function render() {
    const r = data?.report, s = data?.status || {}, demo = (FP.data.me || {}).demo;
    const head = `<div class="page-head"><div><h1>What recruiters want</h1><p>${r && r.jobs ? `From ${n(r.jobs)} posts at ${n(r.companies)} companies that fit your search, ${day(r.since)} to ${day(r.until)}. Updated ${when(r.updated_at)}.`
      : "Skills, experience and other requirements, counted over every job that fits your search."}</p></div><button class="btn" id="iUpdate" ${s.running || demo ? "disabled" : ""}>${I("refresh", "sm")} Update now</button></div>`;
    if (!r || !r.jobs) {
      const why = demo ? "The demo has no AI, so nothing is read here. Start JobKite normally to see it." : s.running ? "Reading the first posts. This takes a minute." : s.waiting ? `${n(s.waiting)} posts are waiting to be read. Press <i>Update now</i>, or wait: a few are read every hour.` : "Once the AI has kept some jobs for you, press <i>Update now</i>. It then updates by itself every day.";
      root.innerHTML = head + state(s) + `<div class="empty"><div class="art">${I("activity")}</div><h3>Nothing counted yet</h3><p>${why}</p></div>`;
      return;
    }
    const w = r.words || {}, words = w.summary || (w.points || []).length ? card("In short", w.summary ? esc(w.summary) : "", (w.points || []).length ? `<ul class="ilist">${w.points.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : "") : "";
    const gaps = r.gaps.length ? card("Asked often, not in your resume", "Add one only if you really have it, in the words the posts use. If you don't, it is something to learn next.",
      `<div class="row">${r.gaps.map((g) => `<span class="chip outline">${esc(g.name)} · ${g.pct}%</span>`).join("")}</div>`) : "";
    const years = rows(r.years, (x) => esc(x.name === "not stated" ? "Not stated" : `${x.name} years`)) + (r.years_median != null ?`<p class="small muted" style="margin-top:8px">Middle of the stated minimums: ${r.years_median} years.</p>` : "");
    const degree = rows(r.degree, (x) => esc(DEGREE[x.name] || x.name)) + (r.fields.length ? `<p class="small muted" style="margin-top:8px">Subjects named: ${r.fields.map((f) => esc(f.name)).join(", ")}</p>` : "");
    root.innerHTML = head + state(s) + `<div class="icol">${words}
      <div class="grid-2 itop">${skills(r)}<div class="icol">${card("Experience asked", "Minimum years in the post.", years)}${card("Degree", "The lowest one accepted.", degree)}${r.certs.length ? card("Certificates", "", rows(r.certs)) : ""}</div></div>
      ${gaps}
      <div class="grid-2">${card("Other requirements", "Work mode, notice, shifts, languages, domain…", rows(r.other))}${card("Soft skills", "", rows(r.soft))}</div>
      ${trend(r)}${niche(r)}</div>`;
  }

  async function load() {
    try { data = await api("/api/insights", { quiet: true }); } catch (e) { data = data || { status: { error: e.message } }; }
    if (!root) return;
    render();
    clearInterval(timer); timer = data?.status?.running ? setInterval(() => !document.hidden && load(), 4000) : null;
  }

  FP.views.insights = {
    async mount(el) {
      root = document.createElement("div"); el.innerHTML = ""; el.appendChild(root); root.innerHTML = `<div class="sk block" style="height:90px"></div><div class="sk block" style="height:300px;margin-top:14px"></div>`;
      root.onclick = async (e) => {
        if (e.target.closest("#iMore")) { all = !all; return render(); }
        if (e.target.closest("#iUpdate")) {
          try { data = { ...data, status: (await api("/api/insights/refresh", { json: {} })).status }; render(); load(); }
          catch (x) { toast("Couldn't update: " + x.message, { kind: "bad" }); }
        }
      };
      await load();
    },
    unmount() { clearInterval(timer); timer = null; root = null; },
  };
})();

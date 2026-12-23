/* JOBS: a plain list on the left, one job on the right. Four views (New / Shortlist / Applied / All), a search box, and a small Filters panel for the rest.
   Keys: j / k move, o open, s shortlist, a applied, v not for me, / search. */
(() => {
  const { $, $$, esc, I, n, store, bus, api, toast, safeUrl, postedLabel, avatar, company } = FP;
  const O = () => FP.outreach;
  const PAGE = 50;
  let root, offs = [], S, listEl, detEl, kits = {}, tab = "desc", shown = [], pageN = PAGE, lastAt = 0;

  const days = (j) => (j.posted_days === null || j.posted_days === undefined || j.posted_days === "" ? 999 : +j.posted_days);
  const isNew = (j) => FP.isFresh(j);   // same rule as Telegram and the Now page: unopened and posted in the last 30 h
  const unseen = (j) => j.status !== "reject" && !j.visited_at && !j.application;
  const wide = () => matchMedia("(min-width: 861px)").matches;
  const defaults = () => ({ q: "", view: store.get("jobs.view", "new"), sources: [], easy: false, strong: false, sort: store.get("jobs.sort", "newest"), days: store.get("jobs.days", ""), pending: false, rejected: false, sel: null });
  const VIEWS = [["new", "New"], ["shortlist", "Shortlist"], ["applied", "Applied"], ["all", "All"]];
  const inView = { new: isNew, shortlist: (j) => !!j.saved_at && !j.application, applied: (j) => !!j.application, all: () => true, dropped: (j) => j.status === "reject" };
  const NAMED = new Set([...VIEWS.map(([k]) => k), "dropped"]);

  function visible() {
    const q = S.q.trim().toLowerCase(), src = new Set(S.sources), maxd = S.days ? +S.days : null, ok = inView[S.view] || inView.all;
    const out = FP.data.jobs.filter((j) => {
      if (j.status === "reject" && !S.rejected) return false; if (j.status === "unchecked" && !S.pending) return false;
      if (src.size && !src.has(j.source)) return false; if (maxd !== null && days(j) > maxd) return false; if (S.easy && j.apply_mode !== "easy") return false; if (S.strong && j.ai_fit !== "strong") return false;
      if (!ok(j)) return false;
      if (q) { const hay = `${j.title} ${j.employer || ""} ${j.company || ""} ${j.location || ""} ${(j.skills || []).join(" ")} ${(j.ai_stack || []).join(" ")}`.toLowerCase(); if (!q.split(/\s+/).every((w) => hay.includes(w))) return false; }
      return true;
    });
    const rank = (j) => (j.status === "keep" ? 0 : j.status === "unchecked" ? 1 : 2), seen = (j) => (j.visited_at ? 1 : 0), fit = (j) => (j.ai_fit === "strong" ? 0 : j.ai_fit === "partial" ? 1 : 2), found = (j) => -Date.parse(j.first_seen || 0) || 0;
    if (S.view === "shortlist") return out.sort((a, b) => Date.parse(b.saved_at) - Date.parse(a.saved_at));
    if (S.view === "applied") return out.sort((a, b) => Date.parse(b.application.applied_at || 0) - Date.parse(a.application.applied_at || 0));
    out.sort(S.sort === "fit" ? (a, b) => rank(a) - rank(b) || fit(a) - fit(b) || days(a) - days(b) : S.sort === "found" ? (a, b) => rank(a) - rank(b) || found(a) - found(b) : (a, b) => rank(a) - rank(b) || days(a) - days(b) || seen(a) - seen(b));
    return out;
  }

  /* ---------------------------------------------------------------- list */
  function row(j) {
    const app = j.application, st = app ? (app.status === "applied" ? "" : `<span class="chip ${{ interview: "good", offer: "good", rejected: "" }[app.status] ?? ""}">${esc(FP.STATUS[app.status] || app.status)}</span>`)
      : j.status === "unchecked" ? '<span class="chip warn">Being checked</span>' : j.status === "reject" ? `<span class="chip">${esc(FP.CATEGORY[j.ai_category] || "Dropped")}</span>` : j.saved_at && S.view !== "shortlist" ? `<span title="On your shortlist" style="color:var(--pop)">${I("keep", "sm")}</span>` : j.ai_fit === "strong" ? '<span class="fit strong">Strong fit</span>' : "";
    return `<div class="job${S.sel === j.uid ? " sel" : ""}${j.visited_at && !app && !j.saved_at ? " seen" : ""}" data-uid="${esc(j.uid)}" role="button" tabindex="-1">${avatar(company(j))}
      <div class="grow"><div class="t">${unseen(j) && !j.saved_at ? '<span class="new" title="New"></span>' : ""}<span class="ellipsis">${esc(j.title)}</span></div><div class="c ellipsis">${esc(company(j))}${j.location ? " · " + esc(j.location) : ""}</div></div>
      <div class="side"><span>${esc(app ? FP.when(app.applied_at) : postedLabel(j))}</span>${st}</div></div>`;
  }
  function counts() {
    const base = FP.data.jobs.filter((j) => j.status !== "reject"); const c = Object.fromEntries(VIEWS.map(([k]) => [k, base.filter(inView[k]).length]));
    $("#views", root).innerHTML = VIEWS.map(([k, l]) => `<button class="${S.view === k ? "on" : ""}" data-view="${k}">${l} <span class="n">${n(c[k])}</span></button>`).join("");
    const sc = {}; for (const j of base) sc[j.source] = (sc[j.source] || 0) + 1;
    $("#srcs", root).innerHTML = Object.entries(sc).sort((a, b) => b[1] - a[1]).map(([s, c2]) => `<button class="chip ${S.sources.includes(s) ? "on" : ""}" data-src="${esc(s)}">${esc(s)} <span style="opacity:.6">${n(c2)}</span></button>`).join("");
    const active = S.sources.length + (S.easy ? 1 : 0) + (S.strong ? 1 : 0) + (S.days ? 1 : 0) + (S.pending ? 1 : 0) + (S.rejected ? 1 : 0);
    $("#fcount", root).textContent = active ? active : ""; $("#fcount", root).hidden = !active;
  }
  function renderList(keep) {
    shown = visible(); const sc = listEl.scrollTop;
    const back = S.view === "dropped" ? '<span>Jobs that didn\'t fit, and why. <button class="link" data-view="new">Back to New</button></span>' : `<span>${n(shown.length)} job${shown.length === 1 ? "" : "s"}</span>`;
    $("#meta", root).innerHTML = `${back}${S.view === "new" && shown.length > 1 ? '<a class="link" href="#/review">Review one by one</a>' : FP.jobsLoading ? "<span>loading…</span>" : ""}`;
    if (!shown.length) listEl.innerHTML = FP.jobsLoading ? Array.from({ length: 7 }, () => '<div class="job"><div class="sk" style="width:40px;height:40px"></div><div class="grow"><div class="sk line" style="width:70%"></div><div class="sk line" style="width:45%"></div></div></div>').join("")
      : `<div class="empty">${FP.kiteSvg("empty " + S.view)}${(() => { const [h, p] = S.q ? ["No job matches that", "Try another word or clear the filters."] : { new: ["You've seen every new match", "The next ones appear here as they arrive."], shortlist: ["Your shortlist is empty", "Press Keep on a job and it waits here until you apply."], applied: ["No applications yet", "Jobs you apply to are listed here, with what happened."] }[S.view] || ["No jobs here", "Try another view or clear the filters."]; return `<h3>${h}</h3><p>${p}</p>`; })()}${S.q || S.sources.length || S.easy || S.strong || S.days ? '<button class="btn sm" data-reset style="margin-top:12px">Clear filters</button>' : ""}</div>`;
    else listEl.innerHTML = shown.slice(0, pageN).map(row).join("") + (shown.length > pageN ? `<div style="padding:14px;text-align:center"><button class="btn sm" data-more>Show more (${n(shown.length - pageN)})</button></div>` : "");
    if (keep) listEl.scrollTop = sc;
  }
  const rerender = () => { counts(); renderList(false); };

  /* ---------------------------------------------------------------- detail */
  const KIT = [["cover_letter", "Cover letter"], ["why_hire_me", "Why should we hire you?"], ["about_me", "Tell us about yourself"], ["relevant_project", "Most relevant project"], ["why_this_company", "Why this company?"], ["linkedin_note", "LinkedIn connection note"], ["email_subject", "E-mail: subject"], ["email_body", "E-mail: text"]];
  function why(j) {
    if (j.status === "unchecked") return `<div class="notice info">${I("clock")}<div><b>The AI hasn't read this one yet.</b> It does that by itself. The reasons appear here when it's done.</div></div>`;
    if (j.status === "reject") return `<div class="why"><h3>Why it was dropped</h3><p>${esc(FP.CATEGORY[j.ai_category] || "Not relevant")}${j.ai_reason ? ": " + esc(j.ai_reason) : ""}</p><p class="small muted" style="margin-top:8px">Not right? <a class="link" href="#/settings">Change what I look for</a>.</p></div>`;
    return `<div class="why"><div class="row between"><h3>Why it fits you</h3>${j.ai_fit === "strong" ? '<span class="chip good">Strong fit</span>' : j.ai_fit === "partial" ? '<span class="chip">Partial fit</span>' : ""}</div><p>${esc(FP.whyLine(j))}</p>${j.open_to_skilled ? '<p class="small muted" style="margin-top:4px">It lists years, but says beginners with the skills are welcome.</p>' : ""}${FP.asks(j)}</div>`;
  }
  function kitHtml(j) {
    if (j.status === "reject") return `<div class="empty"><p>No letters for jobs that were dropped.</p></div>`;
    const k = kits[j.uid] || {};
    const btn = `<button class="btn sm ${k.data ? "" : "primary"}" data-kit="${esc(j.uid)}" ${k.loading ? "disabled" : ""}>${I("sparkle", "sm")} ${k.data ? "Write again" : "Write it for this job"}</button>`;
    let body;
    if (k.loading) body = `<div class="col"><div class="row"><span class="spinner"></span><span class="muted">Writing your cover letter and answers… (10–30 s)</span></div><div class="sk block"></div></div>`;
    else if (k.error) body = `<div class="notice bad">${I("alert")}<div>${esc(k.error)}</div></div>`;
    else if (!k.data) body = `<p class="muted">A cover letter, "why should we hire you?", "about yourself" and outreach messages, written from your resume for this exact job.</p>`;
    else body = KIT.filter(([x]) => k.data[x]).map(([x, t]) => `<details class="kit-item" ${x === "cover_letter" ? "open" : ""}><summary>${t}</summary><div class="txt">${esc(k.data[x])}</div><div style="padding:0 14px 14px"><button class="btn sm" data-copy="${esc(k.data[x])}">${I("copy", "sm")} Copy</button></div></details>`).join("");
    return `<div class="card"><div class="card-head"><h3>Letter and answers</h3>${btn}</div>${body}</div>`;
  }
  async function loadKit(uid, gen) {
    const j = FP.job(uid); if (!j || j.status === "reject") return; const cur = kits[uid]; if (cur && (cur.loading || (cur.data && !gen))) return;
    kits[uid] = { ...(cur || {}), loading: !!gen, error: null }; if (S.sel === uid) renderDetail();
    try { const r = await api(`/api/applykit?uid=${encodeURIComponent(uid)}${gen ? (cur?.data ? "&refresh=true" : "") : "&generate=false"}`, { quiet: true }); kits[uid] = { loading: false, data: r.kit }; }
    catch (e) { kits[uid] = { loading: false, data: cur?.data, error: e.message }; }
    if (S.sel === uid) renderDetail();
  }
  async function loadDesc(uid) {
    const j = FP.job(uid); if (!(await FP.loadPost(j))) return;
    const el = $(`[data-desc="${CSS.escape(uid)}"]`, detEl); if (el) el.innerHTML = FP.postHtml(j);
  }
  function renderDetail() {
    const j = S.sel && FP.job(S.sel); document.body.classList.toggle("show-detail", !!j);
    if (!j) { detEl.innerHTML = `<div class="placeholder"><div>${FP.kiteSvg("pick a job")}<p class="big">Pick a job</p><p style="margin-top:4px">You'll see why it fits and what to do next.</p></div></div>`; return; }
    const url = FP.tagUrl(safeUrl(j.url), j.uid), rej = j.status === "reject", app = j.application, can = url && j.status === "keep" && !app && (FP.hasExtension() || (FP.data.me || {}).demo);
    if (j.lazy_description) setTimeout(() => loadDesc(j.uid), 0);
    const also = j.also_on?.length ? `<div class="faint small">Also on ${j.also_on.map((a) => (safeUrl(a.url) ? `<a class="link" href="${esc(a.url)}" target="_blank" rel="noopener">${esc(a.source)}</a>` : esc(a.source))).join(", ")}</div>` : "";
    const keep = rej || app ? "" : `<button class="btn lg ${j.saved_at ? "on" : ""}" data-save="${esc(j.uid)}" aria-pressed="${!!j.saved_at}">${I("keep")} ${j.saved_at ? "Kept" : "Keep"}</button>`;
    detEl.innerHTML = `<div class="in"><button class="btn sm back-btn" data-back>${I("back", "sm")} All jobs</button>
      <div class="jhead">${avatar(company(j), "lg")}<div class="grow"><h2>${esc(j.title)}</h2><div class="co">${esc(company(j))}</div><div class="jmetaline">${FP.metaLine(j)}</div></div></div>
      ${j.blog_url && safeUrl(j.blog_url) && j.blog_url !== j.url ? `<div class="faint small">Found in a Telegram post: <a class="link" href="${esc(j.blog_url)}" target="_blank" rel="noopener">read it</a></div>` : ""}${also}${FP.instrHtml(j)}
      <div class="row" style="gap:8px">${app ? `<div class="reach-bar done grow"><span><b>${esc(FP.STATUS[app.status] || "Applied")}</b> · you applied ${esc(FP.when(app.applied_at))}</span><label class="row" style="gap:8px"><span class="small muted">What happened?</span><select class="select sm" data-status="${esc(j.uid)}" style="width:150px">${["applied", "interview", "offer", "rejected"].map((v) => `<option value="${v}" ${v === app.status ? "selected" : ""}>${{ applied: "No answer yet", interview: "Interview", offer: "Offer", rejected: "Not selected" }[v]}</option>`).join("")}</select></label></div>` : ""}
        ${url ? `<a class="btn ${app ? "" : "primary"} lg" href="${esc(url)}" target="_blank" rel="noopener" data-open="${esc(j.uid)}">Open the job ${I("external")}</a>` : ""}${can ? `<button class="btn lg" data-autoapply="${esc(j.uid)}">${I("bolt")} Apply for me</button>` : ""}${keep}
        <div class="menu"><button class="btn lg icon-only" data-more-menu aria-label="More" aria-haspopup="true" style="width:52px">${I("more")}</button><div class="menu-panel" hidden>
          ${rej ? "" : app ? `<button class="mi" data-notapplied="${esc(j.uid)}">${I("undo")} I didn't apply</button>` : `<button class="mi" data-applied="${esc(j.uid)}">${I("check")} I applied to this</button>`}
          ${rej ? "" : `<a href="/api/resume/tailored?uid=${encodeURIComponent(j.uid)}" target="_blank" rel="noopener">${I("download")} Resume for this job</a>`}
          <button class="mi" data-visit="${esc(j.uid)}">${I(j.visited_at ? "undo" : "cut")} ${j.visited_at ? "Put back under New" : "Not for me"}</button></div></div></div>
      ${why(j)}
      <div><div class="seg" role="tablist">${[["desc", "The post"], ["reach", "Reach a person"], ["kit", "Letter and answers"]].map(([k, l]) => `<button role="tab" aria-selected="${tab === k}" class="${tab === k ? "on" : ""}" data-tab="${k}">${l}</button>`).join("")}</div></div>
      <div id="tabBody">${tab === "desc" ? `<div class="desc" data-desc="${esc(j.uid)}">${FP.postHtml(j)}</div>` : tab === "reach" ? (rej ? "" : O().bar(j)) + O().html(j) : kitHtml(j)}</div></div>`;
  }
  function select(uid, scroll = true) {
    S.sel = uid; tab = "desc"; store.set("sel", uid); lastAt = Math.max(0, shown.findIndex((j) => j.uid === uid));
    $$(".job.sel", listEl).forEach((e) => e.classList.remove("sel")); $(`.job[data-uid="${CSS.escape(uid)}"]`, listEl)?.classList.add("sel");
    if (location.hash !== "#/jobs/" + encodeURIComponent(uid)) history.replaceState(null, "", "#/jobs/" + encodeURIComponent(uid));
    renderDetail(); detEl.scrollTop = 0; if (scroll) $(`.job[data-uid="${CSS.escape(uid)}"]`, listEl)?.scrollIntoView({ block: "nearest" });
  }
  function setTab(t) { tab = t; const j = FP.job(S.sel); if (!j) return; if (t === "reach") O().loadContacts(j.uid); if (t === "kit") loadKit(j.uid, false); renderDetail(); }
  const markApplied = (uid) => { FP.setStatus(uid, "applied"); FP.sound.play("applied"); toast("Marked as applied", { kind: "good", action: { label: "Undo", run: () => undo(uid) } }); };
  const save = (uid) => { const j = FP.job(uid), on = !j.saved_at; FP.setSaved([uid], on); FP.sound.play(on ? "keep" : "flip"); if (on) toast("On your shortlist", { kind: "good", ms: 1800 }); };
  const pass = (uid) => { const j = FP.job(uid), was = !!j.visited_at; FP.setVisited([uid], !was); if (!was) { FP.sound.play("cut"); if (j.saved_at) FP.setSaved([uid], false); toast("Gone from New", { action: { label: "Undo", run: () => FP.setVisited([uid], false) } }); if (wide() && S.view === "new") step(uid); } };
  /* after a job leaves the list, the next one opens by itself */
  function step(uid) { const i = shown.findIndex((j) => j.uid === uid); if (i >= 0) return; const next = shown[Math.min(Math.max(0, lastAt), shown.length - 1)]; if (next) select(next.uid, false); else { S.sel = null; renderDetail(); } }
  const undo = async (uid) => { if (FP.job(uid)?.application) await FP.setStatus(uid, ""); if (!FP.job(uid)?.visited_at) await FP.setVisited([uid], true); };

  /* #/jobs/<view> or #/jobs/<job>. On a wide screen the first job opens by itself (looking at it does not mark it as seen). */
  function first() { if (!wide() || !shown.length) return renderDetail(); S.sel = shown[0].uid; lastAt = 0; $(`.job[data-uid="${CSS.escape(S.sel)}"]`, listEl)?.classList.add("sel"); renderDetail(); }
  function open(params) {
    const p = params?.[0]; pageN = PAGE;
    if (p && FP.job(p)) { const j = FP.job(p); if (!inView[S.view]?.(j)) S.view = j.application ? "applied" : j.saved_at ? "shortlist" : isNew(j) ? "new" : "all"; if (S.sel === p && listEl.childElementCount) return; S.sel = p; rerender(); select(p, false); $(`.job[data-uid="${CSS.escape(p)}"]`, listEl)?.scrollIntoView({ block: "nearest" }); return; }
    if (NAMED.has(p)) S.view = p; if (S.view === "new" && !p && !FP.newCount() && FP.savedJobs().length) S.view = "shortlist";
    if (S.view !== "dropped") store.set("jobs.view", S.view); S.rejected = S.view === "dropped"; S.sel = null; rerender(); first(); listEl.scrollTop = 0;
    if (S.view === "dropped" && !FP.data.rejected) FP.loadRejected().then(() => { rerender(); first(); }).catch((x) => toast(x.message, { kind: "bad" }));
  }

  /* ---------------------------------------------------------------- mount */
  FP.views.jobs = {
    full: true,
    async mount(el, params) {
      root = el; S = defaults(); pageN = PAGE;
      root.innerHTML = `<div class="jobs"><section class="jlist"><div class="jtop">
        <div class="row nowrap"><div class="search grow"><svg class="icon" viewBox="0 0 24 24"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg><input class="input" id="q" placeholder="Search title, company, skill" autocomplete="off" spellcheck="false"><span class="kbd">/</span></div>
          <div class="menu"><button class="btn sm" id="fbtn">${I("filter", "sm")} Filters <span class="count chip on" id="fcount" hidden style="height:18px;padding:0 6px"></span></button>
            <div class="menu-panel" id="fmenu" hidden style="width:300px;padding:16px;right:0"><div class="col" style="gap:14px">
              <div><div class="up" style="margin-bottom:8px">Job site</div><div class="row" id="srcs" style="gap:6px"></div></div>
              <label class="check"><input type="checkbox" id="fs"><span>Strong fits only</span></label><label class="check"><input type="checkbox" id="fe"><span>Quick apply only (no company site)</span></label>
              <label class="field"><span>Posted within</span><select class="select sm" id="daysSel"><option value="">Any time</option><option value="1">Last 24 hours</option><option value="3">Last 3 days</option><option value="7">Last 7 days</option></select></label>
              <label class="field"><span>Sort by</span><select class="select sm" id="sortSel"><option value="newest">Newest posting</option><option value="found">Recently found</option><option value="fit">Best fit</option></select></label>
              <label class="check"><input type="checkbox" id="hp"><span>Show jobs the AI hasn't read yet</span></label><label class="check"><input type="checkbox" id="hr"><span>Show dropped jobs <span class="faint" id="rc"></span></span></label>
              <div class="row"><button class="btn sm" id="markAll">Clear New</button><button class="btn ghost sm" data-reset>Clear</button></div></div></div></div></div>
        <div class="seg" id="views"></div></div>
        <div class="jmeta" id="meta"></div><div class="jscroll" id="list"></div></section><section class="jdetail" id="detail"></section></div>`;
      listEl = $("#list", root); detEl = $("#detail", root);
      open(params);
      $("#sortSel", root).value = S.sort; $("#daysSel", root).value = S.days; const rc = FP.data.meta.total_rejected; $("#rc", root).textContent = rc ? `(${n(rc)})` : "";
      $("#q", root).oninput = (e) => { S.q = e.target.value; pageN = PAGE; rerender(); };
      $("#fbtn", root).onclick = (e) => { e.stopPropagation(); $("#fmenu", root).hidden = !$("#fmenu", root).hidden; };
      const closeMenu = (e) => { if (!e.target.closest(".menu")) $$(".menu-panel", root).forEach((m) => (m.hidden = true)); }; document.addEventListener("click", closeMenu); offs.push(() => document.removeEventListener("click", closeMenu));
      const chg = (id, fn) => ($(id, root).onchange = (e) => { fn(e.target); pageN = PAGE; rerender(); });
      chg("#sortSel", (t) => { S.sort = t.value; store.set("jobs.sort", S.sort); }); chg("#daysSel", (t) => { S.days = t.value; store.set("jobs.days", S.days); });
      chg("#fe", (t) => (S.easy = t.checked)); chg("#fs", (t) => (S.strong = t.checked)); chg("#hp", (t) => (S.pending = t.checked));
      $("#hr", root).onchange = async (e) => { S.rejected = e.target.checked; if (S.rejected && !FP.data.rejected) { toast("Loading filtered-out jobs…", { ms: 2500 }); try { await FP.loadRejected(); } catch (x) { toast(x.message, { kind: "bad" }); } } rerender(); };
      $("#markAll", root).onclick = () => { const u = shown.filter(isNew).map((j) => j.uid); if (!u.length) return toast("Nothing to move."); FP.setVisited(u, true); toast(`Moved ${n(u.length)} out of New`, { kind: "good", action: { label: "Undo", run: () => FP.setVisited(u, false) } }); };
      root.addEventListener("click", (e) => { const b = e.target.closest("[data-view]"); if (b) FP.go("jobs/" + b.dataset.view); });
      $("#srcs", root).onclick = (e) => { const b = e.target.closest("[data-src]"); if (!b) return; const s = b.dataset.src; S.sources = S.sources.includes(s) ? S.sources.filter((x) => x !== s) : [...S.sources, s]; rerender(); };
      root.addEventListener("click", (e) => { if (e.target.closest("[data-reset]")) { S = { ...defaults(), sel: S.sel, view: S.view === "dropped" ? "all" : S.view, days: "", sort: "newest" }; $("#q", root).value = ""; ["fe", "fs", "hp", "hr"].forEach((i) => ($("#" + i, root).checked = false)); $("#daysSel", root).value = ""; rerender(); } });
      listEl.onclick = (e) => { if (e.target.closest("[data-more]")) { pageN += PAGE; return renderList(true); } const it = e.target.closest("[data-uid]"); if (it) select(it.dataset.uid, false); };
      listEl.onscroll = () => { if (shown.length > pageN && listEl.scrollTop + listEl.clientHeight > listEl.scrollHeight - 500) { pageN += PAGE; renderList(true); } };
      detEl.onclick = async (e) => {
        const t = (s) => e.target.closest(s);
        if (t("[data-back]")) { S.sel = null; document.body.classList.remove("show-detail"); renderList(true); history.replaceState(null, "", "#/jobs"); return; }
        const op = t("[data-open]"); if (op) { const j = FP.job(op.dataset.open); if (j && !j.visited_at) setTimeout(() => FP.setVisited([j.uid], true), 0); return; }
        const a = t("[data-applied]"); if (a) return markApplied(a.dataset.applied); const u = t("[data-notapplied]"); if (u) return undo(u.dataset.notapplied);
        const mm = t("[data-more-menu]"), pan = $(".menu-panel", detEl); if (mm) { e.stopPropagation(); pan.hidden = !pan.hidden; return; } if (pan) pan.hidden = true;
        const sv = t("[data-save]"); if (sv) return save(sv.dataset.save); const v = t("[data-visit]"); if (v) return pass(v.dataset.visit);
        const tb = t("[data-tab]"); if (tb) return setTab(tb.dataset.tab);
        const rf = t("[data-refresh]"); if (rf) return O().loadContacts(rf.dataset.refresh, true);
        const kb = t("[data-kit]"); if (kb) return loadKit(kb.dataset.kit, true);
        const aa = t("[data-autoapply]"); if (aa) return FP.startAutoApply([aa.dataset.autoapply]);
      };
      detEl.onchange = (e) => { const s = e.target.closest("[data-status]"); if (s) FP.setStatus(s.dataset.status, s.value); };
      offs.push(bus.on("jobs", (d) => { if (!root.isConnected) return; counts(); renderList(true); if ((S.sel && d?.uids?.includes?.(S.sel)) || d?.reason === "outreach") renderDetail(); else if (!S.sel && d?.reason === "load") first(); }));
      offs.push(bus.on("detail-refresh", (uid) => { if (root.isConnected && S.sel === uid) { const sc = detEl.scrollTop; renderDetail(); detEl.scrollTop = sc; } }));
      const key = (e) => {
        if (!root.isConnected || e.ctrlKey || e.metaKey || e.altKey || document.querySelector("dialog[open]")) return; const typing = e.target.matches("input, select, textarea");
        if (e.key === "/" && !typing) { e.preventDefault(); $("#q", root).focus(); return; } if (typing) { if (e.key === "Escape") e.target.blur(); return; }
        if (e.key === "Escape" && S.sel) { S.sel = null; renderList(true); renderDetail(); return; }
        const i = shown.findIndex((j) => j.uid === S.sel);
        if (e.key === "j" || e.key === "k") { const nx = shown[Math.max(0, Math.min(shown.length - 1, i + (e.key === "j" ? 1 : -1)))]; if (nx) { if (shown.indexOf(nx) >= pageN - 2) { pageN += PAGE; renderList(true); } select(nx.uid); } }
        else if (S.sel && e.key === "o") $("[data-open]", detEl)?.click(); else if (S.sel && e.key === "a") markApplied(S.sel); else if (S.sel && e.key === "s") save(S.sel); else if (S.sel && e.key === "v") pass(S.sel);
      };
      document.addEventListener("keydown", key); offs.push(() => document.removeEventListener("keydown", key));
    },
    update(params) { open(params); },
    unmount() { offs.forEach((f) => f()); offs = []; document.body.classList.remove("show-detail"); },
  };
})();

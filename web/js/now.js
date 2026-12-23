/* HOME: your sky. Every kite is a new job that fits you. One sentence says what is going on, four numbers show where every job went, and what needs you comes next. */
(() => {
  const { $, $$, esc, I, n, bus, api, when, clock, avatar, store, toast, BOARD } = FP;
  const L = FP.live;
  let root, sky = null, today = null, li = null, timer = null, offs = [], open = store.get("now.open", null), away = null;

  /* "New" = approved, not opened or shortlisted yet, posted in the last 30 h: the same rule as the Telegram alerts */
  const ageH = (j) => {
    const p = Date.parse(j.posted || "");
    if (String(j.posted || "").includes("T") && !isNaN(p)) return (Date.now() - p) / 3.6e6;
    const d = j.posted_days === null || j.posted_days === undefined || j.posted_days === "" ? null : +j.posted_days;
    if (d !== null && d >= 1) return d * 24;
    const f = Date.parse(j.first_seen || ""); return isNaN(f) ? 999 : (Date.now() - f) / 3.6e6;
  };
  const found = (j) => Date.parse(j.first_seen || 0) || 0;
  FP.isFresh = (j) => j.status === "keep" && !j.visited_at && !j.application && !j.saved_at && ageH(j) <= 30;
  FP.freshJobs = () => FP.data.jobs.filter(FP.isFresh).sort((a, b) => found(b) - found(a));
  FP.savedJobs = () => FP.data.jobs.filter((j) => j.saved_at && !j.application).sort((a, b) => Date.parse(b.saved_at) - Date.parse(a.saved_at));
  FP.newCount = () => FP.freshJobs().length;
  /* [read, kept, dropped] in the last h hours */
  const read = (h) => (FP.data.meta.recent || []).slice(0, Math.max(1, Math.ceil(h))).reduce((s, r) => [s[0] + r[0], s[1] + r[1], s[2] + r[2]], [0, 0, 0]);

  const appliedToday = () => { const d = new Date().toDateString(); return FP.data.jobs.filter((j) => j.application && j.application.status === "applied" && new Date(j.application.applied_at).toDateString() === d).length; };
  const ago = (iso) => (iso ? when(iso) : "never");
  const hhmm = (sec) => new Date(sec * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  const jobs = (k) => `${n(k)} job${k === 1 ? "" : "s"}`;

  /* ---------------------------------------------------------------- what is true right now */
  function facts() {
    const s = L.status || {}, p = L.pipeline || {}, a = L.apply || {}, site = a.site || {}, t = today || {};
    const boards = (s.live || {}).boards || {}, busy = (s.live || {}).busy || [], rate = p.rate || {}, chk = s.check || {};
    const lastRead = Math.max(0, ...Object.values(boards).map((b) => Date.parse(b.at || 0) || 0));
    const bad = Object.entries(boards).filter(([, b]) => b.error).map(([k]) => BOARD[k] || k);
    const paused = (rate.paused_until || chk.paused_until || 0) * 1000 > Date.now() ? Math.max(rate.paused_until || 0, chk.paused_until || 0) : 0;
    const err = rate.error || chk.error || "";
    const applying = !!a.running || !!site.running, cur = a.running ? a.current : site.current;
    const needs = t.needs_you || [], failed = t.failed || [], live = a.live || {};
    const extOk = a.ext_poll_s !== null && a.ext_poll_s !== undefined && a.ext_poll_s <= 90;   // the extension asks the app for work every ~30 s
    return { s, p, a, site, boards, busy, rate, chk, lastRead, bad, paused, err, applying, cur, needs, failed, live, extOk, fetching: FP.isBusy(), fresh: FP.newCount(), t };
  }

  function headline(f) {
    const J = (b, h, sub, acts = "") => `<span class="badge"><span class="dot ${{ ok: "ok", work: "busy", wait: "warn", bad: "bad" }[b]}"></span>${esc({ ok: "Everything is running", work: "Working right now", wait: "Needs a look", bad: "Stuck" }[b])}</span><h1>${h}</h1><p>${sub}</p><div class="acts">${acts}</div>`;
    const kept = FP.savedJobs().length, k = f.fresh, [r24] = read(24), list = `<a class="btn lg" href="#/jobs">See the list</a>`;
    const main = k ? `<a class="btn primary lg" href="#/review">Review ${k === 1 ? "it" : k > 10 ? "the first 10" : `all ${n(k)}`}</a>${list}` : kept ? `<a class="btn primary lg" href="#/jobs/shortlist">Open your shortlist</a>${list}` : list;
    const pw = (L.system || {}).power, title = k ? `${jobs(k)} worth your time` : "";
    if (pw && !pw.on) return J("wait", "Paused", `Nothing is read, checked or applied to since ${hhmm(pw.since)}. Press <b>Turn on</b> at the top to carry on.`, main);
    if (L.ok === false) return J("bad", "I can't reach the app", "The program on this computer stopped answering. This page keeps trying. If it doesn't come back, start JobKite again.", `<button class="btn lg" onclick="location.reload()">Reload</button>`);
    if (FP.jobsLoading && !FP.data.loaded) return J("work", "Letting the kites up", "Loading your jobs. This takes a moment after a start.");
    if (f.needs.length) return J("wait", `${f.needs.length} application${f.needs.length === 1 ? " needs" : "s need"} you`, "It got to a step only you can do: a code, a question or a sign-in.", `<a class="btn primary lg" href="#needs">Show me</a>${k ? `<a class="btn lg" href="#/review">Review ${jobs(k)}</a>` : list}`);
    if (f.applying) return J("work", `Applying: ${esc(f.cur?.title || "a job")}`, `${esc(f.cur?.company || "")}${f.cur?.company ? " · " : ""}${f.a.running ? "in your browser" : "on the company's site"}${f.a.total && f.a.running ? ` · ${Math.min(f.a.index || 0, f.a.total)} of ${f.a.total}` : ""}`, `<a class="btn primary lg" href="#/apply">Watch it</a>${k ? `<a class="btn lg" href="#/review">Review ${jobs(k)}</a>` : ""}`);
    if (f.err && !k) return J("bad", "The AI check has a problem", esc(String(f.err).slice(0, 160)) + ". New jobs wait until it works again.", `<button class="btn lg" data-open="check">What happened</button>`);
    if (f.paused && !k) return J("wait", "The AI rests until " + hhmm(f.paused), "Its free daily limit ran out. Jobs keep arriving and are checked after that. Nothing is lost.", list);
    if (f.live.on && !f.extOk && !k) return J("wait", "Chrome isn't connected", "Automatic applying is on, but it needs Chrome open with the JobKite extension.", main);
    const parts = (L.system || {}).parts || [], cloud = parts.find((x) => x.name === "cloud"), cov = parts.find((x) => x.name === "coverage");
    const state = f.fetching || f.rate.running ? "work" : (cov && cov.state === "late") || (cloud && cloud.state === "down") || f.paused || f.err ? "wait" : "ok";
    const note = cov && cov.state === "late" ? " " + esc(cov.detail) + "." : cloud && cloud.state === "down" ? " " + esc(cloud.detail) + "." : "";
    const [ra, ka] = away ? read(away) : [0, 0];
    if (k) return J(state, title, (ra > ka && ka ? `While you were away it read ${jobs(ra)} and kept ${n(ka)}.` : r24 > k ? `Picked from ${jobs(r24)} read in the last 24 hours.` : "They passed every point of your search.") + " Each kite is one of them. The bigger it flies, the better it fits." + note, main);
    if (f.fetching) return J("work", "Looking for new jobs", f.busy.length ? "Reading " + esc(f.busy.map((b) => BOARD[b] || b).join(", ")) + "." : "Reading every job site once.", main);
    return J(state, kept ? `${jobs(kept)} on your shortlist` : "Clear sky", (kept ? "Nothing new right now, so it's a good time to apply to the ones you kept." : r24 ? `It read ${jobs(r24)} in the last 24 hours and none of the new ones are waiting for you.` : cloud && cloud.state === "ok" ? "Nothing new right now. The cloud keeps reading, even with this computer off." : "Nothing new right now. It keeps reading your job sites while the app is open.") + note, main);
  }

  /* ---------------------------------------------------------------- where every job went: four numbers, a click opens the details */
  function stations(f) {
    const [r, , cut] = read(24), waiting = f.rate.running ? Math.max(0, (f.rate.total || 0) - (f.rate.done || 0)) : f.rate.waiting || 0, loading = FP.jobsLoading && !FP.data.loaded;
    const find = L.ok === false ? ["bad", "?", "can't reach the app"] : f.fetching || f.busy.length ? ["work", n(r), `reading ${f.busy.map((b) => BOARD[b] || b).join(", ") || "job sites"}`] : f.bad.length ? ["wait", n(r), `${f.bad.join(", ")} had a problem last time`] : ["ok", n(r), "jobs in the last 24 hours"];
    const check = f.err ? ["bad", n(cut), "the AI check has a problem"] : f.paused ? ["wait", n(cut), `AI rests until ${hhmm(f.paused)}, ${n(waiting)} waiting`] : f.rate.running ? ["work", n(cut), `checking ${n(waiting)} more`] : waiting ? ["wait", n(cut), `${n(waiting)} still to check`] : ["ok", n(cut), "didn't fit. See why"];
    const match = loading ? ["work", "…", "loading"] : ["ok fit", n(f.fresh), f.fresh ? "new, waiting for you" : "nothing new right now"];
    const applied = Math.max(appliedToday(), (f.t.counts || {}).applied ?? 0);
    const apply = f.applying ? ["work", n(applied), `now: ${f.cur?.title || "a job"}`.slice(0, 60)] : f.needs.length ? ["wait", n(applied), `${f.needs.length} need${f.needs.length === 1 ? "s" : ""} you`] : f.live.on && !f.extOk ? ["wait", n(applied), "today. Waiting for Chrome"] : ["ok", n(applied), f.live.on ? "today. Automatic applying is on" : "today"];
    return [["find", "Read", "radar", find], ["check", "Dropped", "funnel", check], ["match", "Fit you", "sparkle", match], ["apply", "Applied", "send", apply]].map(([k, name, icon, [st, big, what]]) =>
      `<button class="stn ${st}${open === k ? " on" : ""}" data-open="${k}" aria-expanded="${open === k}"><div class="name">${I(icon)}${name}<i class="st"></i></div><div class="big">${big}</div><div class="what">${esc(what)}</div></button>`).join("");
  }

  function look(f) {
    if (!open) return "";
    const kv = (a) => `<div class="kv">${a.map(([b, s]) => `<div><b>${b}</b><span>${esc(s)}</span></div>`).join("")}</div>`;
    let title = "", body = "";
    if (open === "find") {
      title = "Where jobs come from";
      const rows = Object.entries(f.boards).sort((a, b) => (Date.parse(b[1].at || 0) || 0) - (Date.parse(a[1].at || 0) || 0)).map(([k, b]) => `<div class="src-row"><span class="dot ${b.busy ? "busy" : b.error ? "warn" : "ok"}"></span><b>${esc(BOARD[k] || k)}</b><span class="faint">${b.error ? esc(String(b.error).slice(0, 80)) : b.added ? `${b.added} new last time` : "nothing new last time"}</span><span class="when">${b.busy ? "reading now" : ago(b.at)}</span></div>`);
      body = (rows.length ? rows.join("") : `<p class="muted">Nothing read yet since the app started. This list shows what this computer reads itself. Jobs from your cloud, if you set it up, arrive on their own.</p>`)
        + `<div class="row" style="margin-top:14px"><button class="btn sm" data-fetch>${I("refresh", "sm")} Look now</button><a class="btn ghost sm" href="/setup#platforms">Choose job sites</a></div>`;
    } else if (open === "check") {
      title = "Why jobs were dropped in the last 24 hours";
      const cats = Object.entries(FP.data.meta.cut_24h || {}).sort((a, b) => b[1] - a[1]).slice(0, 8), top = cats[0]?.[1] || 1;
      body = cats.length ? `<div class="cuts">${cats.map(([c, v]) => `<div><span>${esc(FP.CATEGORY[c] || c)}</span><i style="width:${Math.max(2, (100 * v) / top)}%"></i><b>${n(v)}</b></div>`).join("")}</div><div class="row" style="margin-top:16px"><a class="btn sm" href="#/jobs/dropped">Look at them</a><a class="btn ghost sm" href="#/settings">Change what I look for</a></div>` : `<p class="muted">Nothing dropped in the last 24 hours.</p>`;
    } else if (open === "match") {
      title = "Jobs that fit you";
      const j = FP.data.jobs.filter((x) => x.status === "keep");
      body = kv([[n(f.fresh), "new, not reviewed yet"], [n(FP.savedJobs().length), "on your shortlist"], [n(j.filter((x) => x.ai_fit === "strong").length), "strong match with your skills"], [n(j.filter((x) => x.apply_mode === "easy").length), "can be applied to inside the job site"]])
        + `<div class="row" style="margin-top:14px"><a class="btn sm" href="#/jobs">Open the list</a></div>`;
    } else {
      title = "Applying";
      const lv = f.live, pa = f.p.apply || {};
      body = kv([[lv.on ? "On" : "Off", "automatic applying to new jobs"], [f.extOk ? "Connected" : "Not connected", "Chrome extension: it fills the forms"], [n(pa.ready ?? 0), "fitting jobs you haven't applied to"], [n(f.site.queued || 0), "waiting for a company site"]])
        + `<div class="row" style="margin-top:14px"><a class="btn sm" href="#/apply">Open Applying</a>${lv.paused_s ? `<button class="btn sm" data-live="1">Resume now</button>` : ""}</div>`;
    }
    return `<div class="card look"><h3>${esc(title)}</h3>${body}</div>`;
  }

  /* ---------------------------------------------------------------- lists */
  const REASON_HELP = "Answer here and it carries on in the same window.";
  function needsHtml(list) {
    if (!list.length) return "";
    return `<section class="sect" id="needs"><h2>${I("hand")} Needs you <span class="chip warn">${list.length}</span></h2><div class="card">${list.map((x) => `<div class="item">${avatar(x.company || x.title)}<div class="grow"><div class="ellipsis" style="font-weight:650">${esc(x.title || x.uid)}</div><div class="small muted">${esc(x.why || "")}${x.company ? " · " + esc(x.company) : ""}</div>
      ${x.kind === "site" ? `<div class="row" style="gap:6px;margin-top:8px"><input class="input sm" data-ans="${esc(x.uid)}" placeholder="${esc(REASON_HELP)}" style="max-width:320px"><button class="btn sm" data-answer="${esc(x.uid)}">Send</button><button class="btn sm" data-cont="${esc(x.uid)}">Continue</button></div>` : ""}</div>
      ${x.kind === "board" ? `<button class="btn sm primary" data-p="continue" data-uid="${esc(x.uid)}">Continue</button><button class="btn sm" data-p="skip" data-uid="${esc(x.uid)}">Skip</button>` : x.url ? `<a class="btn sm" href="${esc(FP.safeUrl(x.url))}" target="_blank" rel="noopener">Open page</a>` : ""}${x.kind === "site" ? `<button class="btn sm" data-dismiss="${esc(x.uid)}">Dismiss</button>` : ""}</div>`).join("")}</div></section>`;
  }
  function freshHtml() {
    const list = FP.freshJobs(), rows = list.length ? list : FP.savedJobs();
    if (!rows.length) return `<div class="card"><div class="empty" style="padding:26px 10px">${FP.kiteSvg("clear sky")}<h3>${FP.jobsLoading ? "Loading your jobs" : "Nothing new right now"}</h3><p>${FP.jobsLoading ? "This takes a moment after a start." : "New matches show up here as soon as they pass the check."}</p></div></div>`;
    return `<div class="card">${rows.slice(0, 5).map((j) => `<a class="item" href="#/jobs/${encodeURIComponent(j.uid)}">${avatar(j.employer || j.company || j.title)}<div class="grow"><div class="t ellipsis">${esc(j.title)}</div><div class="small muted ellipsis">${esc([j.employer || j.company, j.location].filter(Boolean).join(" · "))}</div>${j.ai_fit_reason ? `<div class="small ellipsis" style="margin-top:2px">${esc(j.ai_fit_reason)}</div>` : ""}</div><span class="faint small">${esc(FP.postedLabel(j))}</span></a>`).join("")}${rows.length > 5 ? `<div style="padding-top:14px"><a class="link" href="#/jobs">See all ${n(rows.length)}</a></div>` : ""}</div>`;
  }
  function feedHtml() {
    const ev = (FP.feed || []).filter((e) => e.text).slice(0, 7);
    return ev.length ? `<h2>What just happened</h2><div class="card feed">${ev.map((e) => `<div class="ev ${e.kind || ""}"><time>${clock(e.at).slice(0, 5)}</time><div class="t">${esc(e.text)}${e.sub ? `<div class="s">${esc(e.sub)}</div>` : ""}</div></div>`).join("")}</div>` : "";
  }
  function failedHtml(list) {
    if (!list.length) return "";
    return `<section class="sect"><details><summary class="link">${list.length} application${list.length === 1 ? "" : "s"} did not go through. Why, and a retry button</summary><div class="card" style="margin-top:10px">${list.map((x) => `<div class="item"><div class="grow"><div class="ellipsis" style="font-weight:650">${esc((x.title || (x.uid || "").split(":").slice(-1)[0]).slice(0, 60) || x.uid)}</div><div class="small muted">${esc(x.company ? x.company + " · " : "")}${esc(x.reason || "")} · ${esc(when(x.at))}</div></div>${x.has_shot ? `<a class="btn sm" href="/api/failures/shot?id=${encodeURIComponent(x.id)}" target="_blank">Screenshot</a>` : ""}${x.url ? `<button class="btn sm" data-retry="${esc(x.uid)}" data-url="${esc(x.url)}">Retry</button>` : ""}<button class="btn sm" data-dismiss="${esc(x.uid)}">Dismiss</button></div>`).join("")}</div></details></section>`;
  }

  /* ---------------------------------------------------------------- your week: the tail of a kite, one bow a day, against a goal only you set */
  const GOALS = [5, 10, 20, 40], BOW = ["#e8186d", "#ffb51c", "#16a565", "#2b45d8", "#f4471f", "#08a8bd", "#7b35b8"];
  function weekHtml() {
    const now = new Date(), mon = new Date(now.getFullYear(), now.getMonth(), now.getDate() - ((now.getDay() + 6) % 7)), apps = FP.data.jobs.filter((j) => j.application), per = [0, 0, 0, 0, 0, 0, 0];
    for (const j of apps) { const d = Math.floor((new Date(j.application.applied_at) - mon) / 864e5); if (d >= 0 && d < 7) per[d]++; }
    const sum = per.reduce((a, b) => a + b, 0), goal = store.get("goal", 0), today = (now.getDay() + 6) % 7, st = (s) => apps.filter((j) => j.application.status === s).length;
    const talk = st("interview"), offer = st("offer"), left = goal - sum;
    return `<div class="card week"><div class="row between"><b class="wsum">${goal ? `${n(sum)} of ${n(goal)}` : n(sum)} <span>applied this week</span></b><select class="select sm" id="goalSel" aria-label="Weekly goal"><option value="0">No goal</option>${GOALS.map((g) => `<option value="${g}" ${g === goal ? "selected" : ""}>Goal: ${g} a week</option>`).join("")}</select></div>
      ${goal ? `<div class="bar-p"><i style="width:${Math.min(100, (100 * sum) / goal)}%"></i></div>` : ""}
      <ol class="days">${["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((d, i) => `<li class="${i === today ? "today" : ""} ${per[i] ? "did" : ""} ${i === 1 ? "dk" : ""} ${i > today ? "ahead" : ""}" style="--bowc:${BOW[i]}"><span class="bow"><svg viewBox="0 0 50 36" aria-hidden="true"><path d="M17 18 2 6v24zM33 18 48 6v24z"/><path d="M36 18a11 11 0 1 1-22 0 11 11 0 0 1 22 0z"/></svg><b>${i > today ? "" : per[i]}</b></span>${d}</li>`).join("")}</ol>
      <p class="small muted">${goal ? (left > 0 ? `${n(left)} to go by Sunday.` : "You reached your goal. Anything more is a bonus.") : "Set a goal if it helps you. Nobody else sees it."}</p>
      ${apps.length ? `<div class="wout"><div><b>${n(apps.length)}</b>applied in all</div><div><b>${n(talk + offer)}</b>got an interview</div><div><b>${n(offer)}</b>offer${offer === 1 ? "" : "s"}</div></div><p class="faint small">Heard back? Open the job under <a class="link" href="#/jobs/applied">Applied</a> and change its status.</p>` : ""}</div>`;
  }
  /* the one next thing that would help most, from the setup's own order */
  const GAIN = { platforms: ["Choose your job sites", "So it knows where to look."], hands: ["Let it fill the forms", "Add the Chrome extension: names, dates and answers are typed for you."], gmail: ["Connect Gmail", "It sends applications that must go by e-mail, and reads sign-up codes."], telegram: ["Get jobs on your phone", "A message as soon as a good job appears."], cloud: ["Keep it running with the laptop off", "Free on Cloudflare."] };
  let setup = null;
  function nextHtml() {
    const k = setup && Object.keys(GAIN).find((x) => (setup.parts?.[x] || 0) < 1); if (!k || store.get("skip." + k, false)) return "";
    return `<div class="card row nextup"><div class="grow"><b>${GAIN[k][0]}</b><div class="small muted">${GAIN[k][1]}</div></div><button class="btn ghost sm" data-skipnext="${k}">Not now</button><a class="btn sm" href="/setup#${k}">Set it up</a></div>`;
  }

  /* ---------------------------------------------------------------- LinkedIn hiring posts: read only when you press the button */
  function liHtml() {
    if (!li || !li.on || !(FP.hasExtension() || li.running)) return "";   // it needs the Chrome extension
    const r = li.running;
    if (r) return `<div class="card row" style="gap:10px;align-items:center;margin-top:14px"><span class="dot busy"></span><div class="grow"><b>LinkedIn posts</b> · reading search ${Math.min((r.done || 0) + 1, r.total || 1)} of ${r.total || "?"}<div class="small muted">${n(r.posts || 0)} posts read · ${n(r.with_contact || 0)} with an e-mail or phone · ${n(r.added || 0)} new</div></div></div>`;
    const last = li.last || {};
    const seen = li.last_read_at ? when(new Date(li.last_read_at * 1000).toISOString()) : "never";
    const said = li.last_read_at ? `Last read ${seen}: ${n(last.posts || 0)} posts, ${n(last.with_contact || 0)} with a contact, ${n(last.added || 0)} new.` : "Reads recruiters' hiring posts that give an e-mail or phone (few people see them).";
    return `<div class="card row" style="gap:10px;align-items:center;margin-top:14px"><span class="dot ${li.due ? "warn" : "ok"}"></span><div class="grow"><b>${li.due ? "Time to read LinkedIn posts" : "LinkedIn posts"}</b> · read ${esc(seen)}<div class="small muted">${esc(said)} ${n(li.searches)} searches, about 3 min.</div></div><button class="btn sm ${li.due ? "primary" : ""}" data-liread>Read posts</button></div>`;
  }

  /* ---------------------------------------------------------------- paint (each region only when it changed: no flashing) */
  function set(id, html) { const el = $("#" + id, root); if (el && el._h !== html) { el._h = html; el.innerHTML = html; } }
  function flySky() {
    if (!sky) return; const fresh = FP.freshJobs(), list = fresh.length ? [...fresh].sort((a, b) => (b.ai_fit === "strong") - (a.ai_fit === "strong") || found(b) - found(a)) : FP.savedJobs();
    const sig = list.slice(0, 14).map((j) => j.uid).join("|"); if (sig !== sky.sig) { sky.sig = sig; sky.set(list); }
  }
  function paint() {
    if (!root?.isConnected) return; const f = facts();
    set("say", headline(f)); set("track", stations(f)); set("look", look(f)); set("needsBox", needsHtml(f.needs)); set("freshBox", freshHtml()); set("feedBox", feedHtml()); set("failedBox", failedHtml(f.failed)); set("liBox", liHtml()); set("weekBox", weekHtml()); set("nextBox", nextHtml());
    const h = FP.freshJobs().length || !FP.savedJobs().length ? "New for you" : "Your shortlist"; set("freshHead", h); flySky();
  }
  async function loadToday() { try { today = await api("/api/today", { quiet: true }); paint(); } catch {} }
  async function loadLi() { try { li = await api("/api/lipost/status", { quiet: true }); paint(); } catch {} }
  /* hours since you were last here (only when it was a real break) */
  const seenHere = () => store.set("lastHere", Date.now());
  (() => { const t = store.get("lastHere", 0), h = (Date.now() - t) / 3.6e6; away = t && h >= 0.75 && h < 72 ? h : null; })();

  FP.views.now = {
    full: true, sky: true,
    mount(el) {
      root = el;
      root.innerHTML = `<section class="hero"><div id="sky"></div><div class="words" id="say"></div></section>
        <div class="wrap under"><div class="track" id="track"></div><div id="look"></div><div id="needsBox"></div><div id="nextBox"></div><div id="liBox"></div>
        <div class="two"><section><h2 id="freshHead">New for you</h2><div id="freshBox"></div></section><section><h2>Your week</h2><div id="weekBox"></div><div id="feedBox"></div></section></div><div id="failedBox"></div></div>`;
      sky = FP.sky($("#sky", root), { jobs: [], tags: 3, onPick: (uid) => FP.go((FP.job(uid)?.saved_at ? "jobs/" : "review/") + encodeURIComponent(uid)) });
      paint(); loadToday(); loadLi(); timer = setInterval(() => { if (!document.hidden) { loadToday(); seenHere(); } }, 6000);
      const slow = setInterval(() => !document.hidden && loadLi(), 30000); offs.push(() => clearInterval(slow));
      offs.push(bus.on("live", paint), bus.on("jobs", paint), bus.on("feed", paint));
      if (!(FP.data.me || {}).demo) api("/api/setup", { quiet: true }).then((s) => { setup = s; paint(); }).catch(() => {});
      root.onchange = (e) => { if (e.target.id === "goalSel") { store.set("goal", +e.target.value); paint(); } };
      root.onclick = async (e) => {
        const sk = e.target.closest("[data-skipnext]"); if (sk) { store.set("skip." + sk.dataset.skipnext, true); return paint(); }
        const t = (s) => e.target.closest(s);
        const o = t("[data-open]"); if (o) { open = open === o.dataset.open ? null : o.dataset.open; store.set("now.open", open); return paint(); }
        if (t("[data-fetch]")) return FP.startFetch();
        const lr = t("[data-liread]"); if (lr) {
          if (!FP.hasExtension()) return toast("This needs Chrome with the JobKite extension.", { kind: "bad" });
          lr.disabled = true;
          try { const r = await FP.toExtension({ type: "jf-lipost-read" }, 15000); toast(r && r.running ? "Already reading LinkedIn posts" : `Reading ${r?.total || ""} LinkedIn searches in background tabs. Keep Chrome open.`, { kind: "good" }); }
          catch (x) { toast(x.message, { kind: "bad" }); }
          return loadLi();
        }
        const lv = t("[data-live]"); if (lv) { try { await api("/api/autoapply/live", { json: { on: lv.dataset.live === "1" } }); toast(lv.dataset.live === "1" ? "On. New jobs that fit are applied to by themselves." : "Off. Nothing is sent until you say so.", { kind: "good" }); FP.pollNow(); } catch (x) { toast(x.message, { kind: "bad" }); } return; }
        const p = t("[data-p]"); if (p) { p.disabled = true; try { await api("/api/autoapply/command", { json: { action: p.dataset.p, uid: p.dataset.uid } }); } catch (x) { toast(x.message, { kind: "bad" }); } return loadToday(); }
        const dm = t("[data-dismiss]"); if (dm) { dm.disabled = true; try { await api("/api/failures/dismiss", { json: { uid: dm.dataset.dismiss } }); } catch (x) { toast(x.message, { kind: "bad" }); } return loadToday(); }
        const rt = t("[data-retry]"); if (rt) { rt.disabled = true; try { await api("/api/failures/retry", { json: { uid: rt.dataset.retry, url: rt.dataset.url } }); toast("Queued again", { kind: "good" }); } catch (x) { toast(x.message, { kind: "bad" }); } return loadToday(); }
        const an = t("[data-answer]"); if (an) { const v = $(`[data-ans="${CSS.escape(an.dataset.answer)}"]`, root)?.value.trim(); if (!v) return; try { await api("/api/site/answer", { json: { uid: an.dataset.answer, answers: { answer: v, code: v } } }); toast("Sent. It carries on.", { kind: "good" }); } catch (x) { toast(x.message, { kind: "bad" }); } return loadToday(); }
        const ct = t("[data-cont]"); if (ct) { try { await api("/api/site/answer", { json: { uid: ct.dataset.cont, cmd: "continue" } }); toast("Told it to continue", { kind: "good" }); } catch (x) { toast(x.message, { kind: "bad" }); } return loadToday(); }
        const h = t('a[href="#needs"]'); if (h) { e.preventDefault(); $("#needs", root)?.scrollIntoView({ behavior: "smooth" }); }
      };
    },
    unmount() { clearInterval(timer); sky?.stop(); sky = null; seenHere(); offs.forEach((f) => f()); offs = []; },
  };
})();

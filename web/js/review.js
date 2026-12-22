/* REVIEW: new matches one at a time, until none are left. Every key is also a button.
   ← not for me · → keep for later · Enter open the job · A I applied · Space read the post · Z undo */
(() => {
  const { $, esc, I, n, bus, api, toast, safeUrl, postedLabel, avatar } = FP;
  let root, offs = [], queue = [], at = 0, past = [], tally = {}, opened = false, wide = false, moving = false;

  const total = () => queue.length;
  const cur = () => FP.job(queue[at]);
  const company = (j) => j.employer || j.company || "Company not shown";
  const key = (k) => `<span class="kbd">${k}</span>`;

  function card(j) {
    const url = safeUrl(j.url), meta = [[j.location, "pin"], [j.experience && !/^not /i.test(j.experience) ? j.experience : "", "briefcase"], [j.salary && !/^not /i.test(j.salary) ? j.salary : "", "star"], [postedLabel(j), "clock"], [j.source, "globe"]].filter(([x]) => x);
    const chips = [j.ai_fit === "strong" ? '<span class="chip good">Strong fit</span>' : j.ai_fit === "partial" ? '<span class="chip">Partial fit</span>' : "", j.apply_mode === "easy" ? '<span class="chip info">Easy Apply</span>' : ""].join("");
    return `<article class="rcard" id="rcard" tabindex="-1" aria-label="${esc(j.title)} at ${esc(company(j))}">
      <div class="jhead">${avatar(company(j), "lg")}<div class="grow"><h1>${esc(j.title)}</h1><div class="co">${esc(company(j))}</div></div><div class="row" style="gap:6px">${chips}</div></div>
      <div class="jmetaline">${meta.map(([x, i]) => `<span>${I(i, "sm")}${esc(x)}</span>`).join("")}</div>
      <div class="rwhy"><h2>Why it's here</h2>${j.ai_fit_reason ? `<p>${esc(j.ai_fit_reason)}</p>` : `<p>${esc(j.ai_reason || "It passed every point of your search.")}</p>`}${j.ai_evidence ? `<p class="muted">The post says: “${esc(j.ai_evidence)}”</p>` : ""}</div>
      <button class="link rmore" data-act="read" aria-expanded="${wide}">${wide ? "Hide the post" : "Read the whole post"} ${key("Space")}</button>
      ${wide ? `<div class="desc rdesc" id="rdesc">${esc(j.description || "Loading…")}</div>` : ""}
      ${url ? "" : '<p class="muted small">This post has no link. The way to apply is in its text.</p>'}
    </article>`;
  }
  function bar() {
    const j = cur(), auto = FP.hasExtension() && j.status === "keep" && !j.application;
    return `<div class="ract"><button class="btn lg" data-act="pass">${I("x")} Not for me ${key("←")}</button><button class="btn lg" data-act="later">Later ${key("→")}</button><span class="sp"></span>
      ${auto && !opened ? `<button class="btn lg" data-act="auto">${I("bolt")} Apply for me</button>` : ""}
      ${opened || !safeUrl(j.url) ? `<button class="btn primary lg" data-act="applied">${I("check")} I applied ${key("A")}</button>` : `<button class="btn primary lg" data-act="open">Open the job ${I("external")} ${key("Enter")}</button>`}</div>
      ${opened ? `<p class="faint small rnote">The job is open in another tab. Come back and tell me how it went.</p>` : ""}`;
  }
  function end() {
    const did = tally.applied + tally.passed + tally.later + tally.auto;
    const line = [tally.applied && `${n(tally.applied)} applied`, tally.passed && `${n(tally.passed)} passed`, tally.auto && `${n(tally.auto)} handed to auto-apply`, tally.later && `${n(tally.later)} kept for later`].filter(Boolean).join(", ");
    root.innerHTML = `<section class="rend"><div class="rkite">${FP.KITE}</div><h1 tabindex="-1">${did ? "That's all of them." : "You're all caught up."}</h1><p>${did ? esc(line) + ". " : ""}${tally.applied ? "New matches will be waiting here when they arrive." : "There's nothing left to review. New matches show up here when they arrive."}</p>
      <div class="row" style="justify-content:center"><a class="btn primary lg" href="#/now">Done</a>${past.length ? `<button class="btn lg" data-act="undo">Undo the last one ${key("Z")}</button>` : ""}<a class="btn lg" href="#/jobs">All jobs</a></div></section>`;
    $("h1", root).focus({ preventScroll: true });
  }
  function paint(focus = true) {
    if (!root?.isConnected) return; const j = cur();
    if (!j) return end();
    root.innerHTML = `<div class="rtop"><b>${n(at + 1)} of ${n(total())}</b><div class="bar-p" role="progressbar" aria-label="Reviewed" aria-valuemin="0" aria-valuemax="${total()}" aria-valuenow="${at}"><i style="width:${(100 * at) / total()}%"></i></div>${past.length ? `<button class="btn ghost sm" data-act="undo">Undo ${key("Z")}</button>` : ""}</div>${card(j)}${bar()}`;
    if (focus) $("#rcard", root).focus({ preventScroll: true });
    if (wide) load(j);
  }
  async function load(j) {
    if (!j.lazy_description) return;
    try { const r = await api(`/api/job/description?uid=${encodeURIComponent(j.uid)}`, { quiet: true }); j.description = r.description || "No text."; j.lazy_description = false; } catch { j.description ||= "Couldn't load the text."; }
    const el = $("#rdesc", root); if (el && cur() === j) el.textContent = j.description;
  }
  async function next(how, side) {
    if (moving) return; const j = cur(); if (!j) return; moving = true;
    past.push({ uid: j.uid, how, seen: !!j.visited_at }); tally[how]++;
    $("#rcard", root)?.classList.add(side); await FP.sleep(matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 170);
    at++; opened = wide = moving = false; paint();
    if (how === "applied") FP.setStatus(j.uid, "applied"); else if (how === "passed") FP.setVisited([j.uid], true);
  }
  async function undo() {
    const p = past.pop(); if (!p) return; tally[p.how]--; at = Math.max(0, at - 1); opened = wide = false;
    if (p.how === "applied") await FP.setStatus(p.uid, ""); if ((p.how === "applied" || p.how === "passed") && !p.seen) await FP.setVisited([p.uid], false);
    paint();
  }
  const ACT = {
    pass: () => next("passed", "goL"), later: () => next("later", "goR"), applied: () => next("applied", "goU"), undo,
    read: () => { wide = !wide; paint(); },
    open: () => { const u = safeUrl(cur()?.url); if (!u) return; window.open(FP.tagUrl(u, cur().uid), "_blank", "noopener"); opened = true; paint(); },
    auto: () => { const j = cur(); FP.startAutoApply([j.uid]); next("auto", "goU"); },
  };

  FP.views.review = {
    mount(el) {
      root = el; at = 0; past = []; tally = { applied: 0, passed: 0, later: 0, auto: 0 }; opened = wide = moving = false; queue = FP.freshJobs().map((j) => j.uid);
      if (!queue.length && FP.jobsLoading) root.innerHTML = '<div class="sk block" style="height:340px"></div>'; else paint();
      root.onclick = (e) => { const b = e.target.closest("[data-act]"); if (b) ACT[b.dataset.act](); };
      offs.push(bus.on("jobs", (d) => {   // jobs that arrive while you review join the end of the line
        const known = new Set(queue), add = FP.freshJobs().map((j) => j.uid).filter((u) => !known.has(u)); if (!add.length && d?.reason !== "load") return;
        const was = cur(); queue.push(...add); if (!was || at === 0) paint(false); else { const t = $(".rtop b", root); if (t) t.textContent = `${n(at + 1)} of ${n(total())}`; }
      }));
      const onKey = (e) => {
        if (!root.isConnected || e.ctrlKey || e.metaKey || e.altKey || e.target.matches("input, select, textarea") || $("#palette")) return;
        const k = e.key.toLowerCase(), onButton = e.target.matches("button, a");
        const a = { arrowleft: "pass", arrowright: "later", a: "applied", z: "undo", enter: opened ? "applied" : "open", " ": "read" }[k];
        if (!a || (onButton && (k === "enter" || k === " ")) || (a !== "undo" && !cur())) return; e.preventDefault(); ACT[a]();
      };
      document.addEventListener("keydown", onKey); offs.push(() => document.removeEventListener("keydown", onKey));
    },
    unmount() { offs.forEach((f) => f()); offs = []; },
  };
})();

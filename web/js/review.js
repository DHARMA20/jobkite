/* REVIEW: a deck of ten, one card at a time. Each card hangs on its kite: "not for me" cuts the string, "keep" lets it fly to your shortlist.
   Swipe or drag the card, or use the keys: ← not for me · → keep · ↓ later · Enter open the job · A I applied · Space read on · Z undo */
(() => {
  const { $, $$, esc, I, n, bus, toast, safeUrl, company } = FP;
  const DECK = 10, calm = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
  let root, sky = null, offs = [], deck = [], at = 0, past = [], opened = false, started = 0, asked = null;

  const cur = () => FP.job(deck[at]);
  const key = (k) => `<span class="kbd" aria-hidden="true">${k}</span>`;
  const count = (how) => past.filter((p) => p.how === how).length;
  const waiting = () => { const mine = new Set(deck); return FP.freshJobs().filter((j) => !mine.has(j.uid)); };
  const keyed = () => $("#palette") || $("dialog[open]");

  function deal() {   // the best fits first, then the newest; the kite you clicked goes on top
    const all = FP.freshJobs().sort((a, b) => (b.ai_fit === "strong") - (a.ai_fit === "strong") || Date.parse(b.first_seen || 0) - Date.parse(a.first_seen || 0)).map((j) => j.uid);
    if (asked && FP.job(asked)) { const u = asked; all.splice(0, 0, ...all.splice(all.indexOf(u) < 0 ? all.length : all.indexOf(u), 1)); if (all[0] !== u) all.unshift(u); }
    asked = null; deck = all.slice(0, DECK); at = 0; past = []; opened = false; started = Date.now();
  }

  /* ---------------------------------------------------------------- one card */
  const kite = (j) => `<div class="ckite" aria-hidden="true">${FP.kiteSvg(company(j))}<svg class="cstring" viewBox="0 0 60 70"><path d="M30 0C30 24 46 34 40 70"/></svg></div>`;
  function card(j) {
    const chips = [j.ai_fit === "strong" ? '<span class="chip good">Strong fit</span>' : j.ai_fit === "partial" ? '<span class="chip">Partial fit</span>' : "", `<span class="chip">${esc(FP.postedLabel(j) || "New")}</span>`, `<span class="chip">${esc(j.source)}</span>`, j.apply_mode === "easy" ? '<span class="chip">Quick apply</span>' : ""].join("");
    return `${kite(j)}<article class="rcard" id="rcard" tabindex="-1" aria-label="${esc(j.title)} at ${esc(company(j))}">
      <span class="stamp no">Not for me</span><span class="stamp yes">Keep</span>
      <h1>${esc(j.title)}</h1><div class="co">${esc(company(j))}</div><div class="tagline">${chips}</div>
      <p class="rwhy"><b>Fits you:</b> ${esc(FP.whyLine(j))}</p>
      ${FP.asks(j) || `<div class="jmetaline">${FP.metaLine(j, ["when", "source"])}</div>`}</article>`;
  }
  function actions(j) {
    const url = safeUrl(j.url);
    return `<div class="ract"><button class="btn no" data-act="pass">${I("cut")} Not for me ${key("←")}</button><button class="btn primary" data-act="keep">${I("keep")} Keep ${key("→")}</button>
      ${opened || !url ? `<button class="btn wide" data-act="applied">${I("check")} I applied ${key("A")}</button>` : ""}</div>
      <div class="rmore">${url && !opened ? `<button class="btn ghost sm" data-act="open">Open the job ${I("external", "sm")} ${key("Enter")}</button>` : ""}<button class="btn ghost sm" data-act="later">Decide later ${key("↓")}</button></div>
      ${opened ? '<p class="muted small rnote">It\'s open in another tab. Come back and say how it went.</p>' : url ? "" : '<p class="muted small rnote">This post has no link. How to apply is written in its text.</p>'}`;
  }
  function post(j) {
    return `<h2><span>The post</span>${j.ai_evidence ? '<span class="faint small" style="font-weight:450"><mark>marked</mark> = what the AI relied on</span>' : ""}</h2>${FP.instrHtml(j)}<div class="desc" id="rdesc">${FP.postHtml(j)}</div>`;
  }
  function toEvidence() { const p = $("#rpost", root), m = $("#evidence", p); if (m && p.scrollHeight > p.clientHeight) { p.style.scrollBehavior = "auto"; p.scrollTop = Math.max(0, m.offsetTop - p.clientHeight * .45); p.style.scrollBehavior = ""; } }

  function paint(focus = true) {
    if (!root?.isConnected) return; const j = cur();
    if (!j) return end();
    const box = $("#rin", root), left = deck.length - at;
    $(".rtop", box).innerHTML = `<b>${n(at + 1)} of ${n(deck.length)}</b><div class="bar-p" role="progressbar" aria-label="Reviewed" aria-valuemin="0" aria-valuemax="${deck.length}" aria-valuenow="${at}"><i style="width:${(100 * at) / deck.length}%"></i></div>${past.length ? `<button class="btn ghost sm" data-act="undo">${I("undo", "sm")} Undo ${key("Z")}</button>` : ""}`;
    $$(".ghost2, .ckite:not(.off), .rcard:not(.gone)", box).forEach((e) => e.remove());
    $("#deck", box).insertAdjacentHTML("afterbegin", `${left > 2 ? '<div class="ghost2"></div>' : ""}${left > 1 ? '<div class="ghost2"></div>' : ""}${card(j)}`);
    $("#ract", box).innerHTML = actions(j); const p = $("#rpost", box); p.innerHTML = post(j); p.scrollTop = 0; toEvidence();
    sky?.set(deck.slice(at + 1).map(FP.job).filter(Boolean)); drag($("#rcard", box));
    if (focus) $("#rcard", box).focus({ preventScroll: true });
    FP.loadPost(j).then((ok) => { if (ok && cur() === j) { $("#rdesc", box).innerHTML = FP.postHtml(j); toEvidence(); } });
  }

  /* ---------------------------------------------------------------- drag or swipe */
  function drag(el) {
    let id = null, x0 = 0, dx = 0, t0 = 0, on = false; const no = $(".stamp.no", el), yes = $(".stamp.yes", el), k = $(".ckite:not(.off)", root);
    const put = () => { el.style.transform = `translate(${dx}px, ${Math.abs(dx) * .05}px) rotate(${dx * .035}deg)`; if (k) k.style.transform = `translate(${dx * .8}px, 0) rotate(${dx * .05}deg)`; no.style.opacity = Math.min(1, Math.max(0, -dx / 90)); yes.style.opacity = Math.min(1, Math.max(0, dx / 90)); };
    el.onpointerdown = (e) => { if (e.button || e.target.closest("a, button")) return; id = e.pointerId; x0 = e.clientX; dx = 0; t0 = e.timeStamp; on = false; };
    el.onpointermove = (e) => { if (e.pointerId !== id) return; dx = e.clientX - x0; if (!on) { if (Math.abs(dx) < 7) return; on = true; el.setPointerCapture(id); el.classList.add("drag"); } put(); };
    const drop = (e) => {
      if (e.pointerId !== id) return; id = null; if (!on) return; on = false; const fast = Math.abs(dx) / Math.max(1, e.timeStamp - t0) > .55;
      if (e.type === "pointerup" && (Math.abs(dx) > 120 || (fast && Math.abs(dx) > 45))) return decide(dx < 0 ? "passed" : "kept");
      el.classList.remove("drag"); el.classList.add("back"); dx = 0; put(); setTimeout(() => el.classList.remove("back"), 500);
    };
    el.onpointerup = el.onpointercancel = drop;
  }

  /* ---------------------------------------------------------------- decisions: the page moves at once, saving happens behind it */
  const WAY = { passed: "goL", kept: "goR", applied: "goU", later: "goD" }, NOTE = { passed: "cut", kept: "keep", applied: "applied", later: "flip" };
  function decide(how) {
    const j = cur(); if (!j) return; const el = $("#rcard", root), k = $(".ckite:not(.off)", root);
    past.push({ uid: j.uid, how, seen: !!j.visited_at, saved: !!j.saved_at }); FP.sound.play(NOTE[how]); FP.buzz(how === "passed" ? 8 : 16);
    if (el && !calm()) {
      el.id = ""; el.classList.remove("drag"); el.classList.add("gone"); k?.classList.add("off", how === "passed" ? "cut" : how === "later" ? "later" : "away"); void el.offsetWidth; el.classList.add(WAY[how]);
      setTimeout(() => el.remove(), 480); setTimeout(() => k?.remove(), how === "passed" ? 1500 : 700);
    }
    at++; opened = false; paint();
    if (how === "passed") FP.setVisited([j.uid], true); else if (how === "kept") FP.setSaved([j.uid], true); else if (how === "applied") FP.setStatus(j.uid, "applied");
  }
  async function undo() {
    const p = past.pop(); if (!p) return; at = Math.max(0, at - 1); opened = false;
    if ($(".rend", root)) frame(); paint();
    if (p.how === "applied") await FP.setStatus(p.uid, ""); if (p.how === "kept" && !p.saved) await FP.setSaved([p.uid], false);
    if ((p.how === "applied" || p.how === "passed") && !p.seen) await FP.setVisited([p.uid], false);
  }

  /* ---------------------------------------------------------------- the end of a deck */
  function end() {
    const did = past.length, kept = past.filter((p) => p.how === "kept").map((p) => FP.job(p.uid)).filter((j) => j && !j.application), more = waiting().length, mins = Math.max(1, Math.round((Date.now() - started) / 60000));
    const can = FP.hasExtension() || (FP.data.me || {}).demo, next = more ? `<button class="btn ${kept.length ? "" : "primary"} lg" data-act="more">${more > DECK ? "Next 10" : `The last ${n(more)}`}</button>` : "";
    const sum = [["kept", "kept"], ["passed", "passed"], ["applied", "applied"], ["later", "for later"]].map(([h, l]) => [count(h), l]).filter(([c]) => c);
    sky?.set([]); $(".rv", root).classList.add("done");
    $("#rin", root).innerHTML = `<section class="rend">${FP.KITE}<h1 tabindex="-1">${!did ? "Nothing to review" : more ? "Deck done" : "Sky cleared"}</h1>
      <p>${!did ? "New matches fly in here as soon as they pass the check." : `${n(did)} job${did === 1 ? "" : "s"} looked at in ${mins} minute${mins === 1 ? "" : "s"}.${more ? ` ${n(more)} more waiting.` : " That's every new match."}`}</p>
      ${sum.length ? `<div class="tally">${sum.map(([c, l]) => `<div><b>${n(c)}</b>${l}</div>`).join("")}</div>` : ""}
      ${kept.length ? `<div class="card kept">${kept.map((j) => `<a class="item" href="#/jobs/${encodeURIComponent(j.uid)}">${FP.avatar(company(j))}<div class="grow"><div class="t ellipsis">${esc(j.title)}</div><div class="small muted ellipsis">${esc(company(j))}</div></div>${I("back", "sm flip")}</a>`).join("")}</div>` : ""}
      <div class="row" style="justify-content:center">${kept.length ? (can ? `<button class="btn primary lg" data-act="applyall">${I("bolt")} Apply to ${kept.length === 1 ? "it" : `these ${n(kept.length)}`}</button>` : '<a class="btn primary lg" href="#/jobs/shortlist">Open your shortlist</a>') : ""}${next}${!kept.length && !more ? '<a class="btn primary lg" href="#/now">Done</a>' : '<a class="btn lg" href="#/now">Done for now</a>'}</div>
      ${past.length ? `<div class="rmore"><button class="btn ghost sm" data-act="undo">${I("undo", "sm")} Undo the last one ${key("Z")}</button></div>` : ""}</section>`;
    $("h1", root).focus({ preventScroll: true });
    if (did && !more) { FP.sound.play("clear"); FP.party?.($("#rin", root)); }
  }

  const ACT = {
    pass: () => decide("passed"), keep: () => decide("kept"), later: () => decide("later"), applied: () => decide("applied"), undo,
    more: () => { deal(); frame(); paint(); }, applyall: () => FP.startAutoApply(past.filter((p) => p.how === "kept" && !FP.job(p.uid)?.application).map((p) => p.uid)),
    open: () => { const j = cur(), u = safeUrl(j?.url); if (!u) return; window.open(FP.tagUrl(u, j.uid), "_blank", "noopener"); opened = true; $("#ract", root).innerHTML = actions(j); },
    read: () => { const p = $("#rpost", root), inside = p.scrollHeight > p.clientHeight + 4 && getComputedStyle(p).position === "sticky"; if (inside) p.scrollTop + p.clientHeight >= p.scrollHeight - 4 ? (p.scrollTop = 0) : p.scrollBy({ top: p.clientHeight * .8 }); else p.scrollIntoView({ behavior: "smooth" }); },
  };
  const frame = () => { $(".rv", root).classList.remove("done"); $("#rin", root).innerHTML = '<div class="rtop"></div><div class="rleft"><div class="deck" id="deck"></div><div id="ract"></div></div><aside class="rpost" id="rpost" aria-label="The post" tabindex="0"></aside>'; };

  FP.views.review = {
    full: true, sky: true,
    mount(el, params) {
      root = el; asked = params?.[0] || null; deal();
      root.innerHTML = '<div class="rv"><div id="rsky"></div><div class="in" id="rin"></div></div>';
      sky = FP.sky($("#rsky", root), { jobs: [], max: 9, slots: "strip", onPick: (uid) => { const i = deck.indexOf(uid); if (i > at) { deck.splice(at, 0, ...deck.splice(i, 1)); opened = false; paint(); } } });
      if (!deck.length && FP.jobsLoading) $("#rin", root).innerHTML = '<div class="rtop"></div><div class="sk block" style="height:420px;border-radius:26px"></div><div class="sk block" style="height:420px;border-radius:26px"></div>'; else if (deck.length) { frame(); paint(); } else end();
      root.onclick = (e) => { const b = e.target.closest("[data-act]"); if (b) ACT[b.dataset.act](); };
      offs.push(bus.on("jobs", (d) => {   // jobs that arrive while you review join the end of a short deck
        if (d?.reason && d.reason !== "load") return; if (!deck.length) { deal(); if (deck.length) { frame(); paint(); } else end(); return; }
        const add = waiting().slice(0, Math.max(0, DECK - deck.length)).map((j) => j.uid); if (!add.length) return; const was = cur(); deck.push(...add);
        if (!was) { frame(); paint(); } else { const t = $(".rtop b", root); if (t) t.textContent = `${n(at + 1)} of ${n(deck.length)}`; sky?.set(deck.slice(at + 1).map(FP.job).filter(Boolean)); }
      }));
      const onKey = (e) => {
        if (!root.isConnected || e.ctrlKey || e.metaKey || e.altKey || e.target.matches("input, select, textarea") || keyed()) return;
        const k = e.key.toLowerCase(), onButton = e.target.matches("button, a"), a = { arrowleft: "pass", arrowright: "keep", arrowdown: "later", a: "applied", z: "undo", enter: "open", " ": "read" }[k];
        if (!a || (onButton && (k === "enter" || k === " ")) || (a !== "undo" && !cur()) || (a === "undo" && !past.length)) return; e.preventDefault(); if (e.repeat && a !== "read") return; ACT[a]();
      };
      document.addEventListener("keydown", onKey); offs.push(() => document.removeEventListener("keydown", onKey));
    },
    update(params) { if (params?.[0] && params[0] !== deck[at]) { asked = params[0]; deal(); frame(); paint(); } },
    unmount() { offs.forEach((f) => f()); offs = []; sky?.stop(); sky = null; },
  };
})();

/* SETTINGS: what it looks for, where, and how it reaches you. PROFILE: the answers it writes on forms.
   #/settings/<section> opens a section. Search changes are saved together from the bar that appears at the bottom. */
(() => {
  const { $, $$, esc, I, n, store, api, toast, sleep, BOARD } = FP;
  const LISTS = ["skills", "telegram_channels"], BRIEF = ["roles", "cities", "avoid_words", "keep_words"];
  const KEYS = [["GROQ_API_KEY", "Groq", "Reads and judges the jobs. Free: <a href=\"https://console.groq.com/keys\" target=\"_blank\" rel=\"noopener\">make a key</a>. Several keys? Separate them with commas.", "gsk_…"], ["NVIDIA_API_KEY", "NVIDIA", "Takes over when Groq's free limit is used up. Free: <a href=\"https://build.nvidia.com/settings/api-keys\" target=\"_blank\" rel=\"noopener\">make a key</a>.", "nvapi-…"], ["APIFY_API_KEY", "Apify", "Only for the cloud part: it reads Naukri, LinkedIn and Indeed while this computer is off. The free $5 a month is enough.", "apify_api_…"], ["GMAIL_ADDRESS", "Gmail address", "Sends applications by e-mail when a post asks for that.", "you@gmail.com", false], ["GMAIL_APP_PASSWORD", "Gmail app password", "16 letters, not your real password: <a href=\"https://myaccount.google.com/apppasswords\" target=\"_blank\" rel=\"noopener\">make one</a>.", ""], ["TELEGRAM_BOT_TOKEN", "Telegram bot token", "From @BotFather, for alerts on your phone.", "123456789:AA…"]];
  const SECTIONS = [["search", "The job you want"], ["where", "Where to look"], ["words", "Companies and words"], ["about", "How it introduces you"], ["resume", "A resume for each job"], ["telegram", "Alerts on your phone"], ["keys", "Keys"], ["look", "Look and sound"], ["account", "Account"], ["data", "Your data"]];
  const SITE = { linkedin: "Most jobs, posted first", naukri: "India's biggest job site", indeed: "A wide mix of companies", internshala: "Full-time jobs for beginners", wellfound: "Startups", telegram: "Public job channels you name below", careers: "Companies' own career pages" };
  let root, me, offs = [];

  /* chip input for comma lists */
  const tagBox = (id, vals, ph) => `<div class="tagbox" data-tags="${id}"><div class="tags">${vals.map((v) => `<span class="chip" data-v="${esc(v)}">${esc(v)}<button type="button" class="link" data-x aria-label="Remove ${esc(v)}">${I("x", "sm")}</button></span>`).join("")}</div><input class="tag-in" placeholder="${esc(ph || "Type and press Enter")}"></div>`;
  const tagVals = (id) => $$(`[data-tags="${id}"] .chip`, root).map((c) => c.dataset.v);
  function wireTags() {
    root.addEventListener("keydown", (e) => { const inp = e.target.closest(".tag-in"); if (!inp) return; if (e.key === "Enter" || e.key === ",") { e.preventDefault(); add(inp); } else if (e.key === "Backspace" && !inp.value) inp.previousElementSibling.lastElementChild?.remove(); });
    root.addEventListener("focusout", (e) => { if (e.target.closest?.(".tag-in")) add(e.target); });
    root.addEventListener("click", (e) => { const x = e.target.closest("[data-x]"); if (x) { x.closest(".chip").remove(); dirty(true); } const box = e.target.closest(".tagbox"); if (box && !x) box.querySelector("input").focus(); });
    function add(inp) { const v = inp.value.replace(/,$/, "").trim(); if (!v) return; const box = inp.closest(".tagbox"); if ($$(".chip", box).some((c) => c.dataset.v.toLowerCase() === v.toLowerCase())) { inp.value = ""; return; } const s = document.createElement("span"); s.className = "chip"; s.dataset.v = v; s.innerHTML = `${esc(v)}<button type="button" class="link" data-x aria-label="Remove ${esc(v)}">${I("x", "sm")}</button>`; box.querySelector(".tags").appendChild(s); inp.value = ""; dirty(true); }
  }
  /* the bar with "Save" appears as soon as something changed, and only then */
  const dirty = (on) => { const b = $("#savebar", root); if (b) { b.hidden = !on; if (on) b.classList.add("in"); } };
  const savebar = (id) => `<div class="savebar" id="savebar" hidden><b>Unsaved changes</b><span class="sp"></span><button class="btn sm" id="discard">Discard</button><button class="btn primary sm" id="${id}">Save</button></div>`;
  const msg = (id, t, kind = "") => { const el = $("#" + id, root); if (el) { el.textContent = t; el.className = "msg " + kind; } };
  const field = (id, label, input, hint = "") => `<label class="field"><span>${label}</span>${input}${hint ? `<span class="hint">${hint}</span>` : ""}</label>`;

  async function loadTelegram() {
    const t = await api("/api/telegram", { quiet: true }).catch(() => ({}));
    const el = $("#tgStatus", root); if (!el) return;
    el.innerHTML = !t.token ? "Not connected yet." : t.error ? `<span class="chip bad">Problem</span> ${esc(t.error)}` : t.connected ? `<span class="chip good">${I("check", "sm")} Connected</span> to @${esc(t.bot)}${t.alerts ? "" : ". Alerts are paused: send /resume to the bot"}` : `<span class="chip warn">Almost</span> Found @${esc(t.bot)}. Now press Connect.`;
    $("#tgHow", root).hidden = !!t.connected; $("#tgConnect", root).hidden = !!t.connected || !t.token;
    $("#tgTest", root).disabled = !t.connected;
  }

  async function sites() {
    const box = $("#sites", root); let st; try { st = await api("/api/setup", { quiet: true }); } catch { box.innerHTML = '<p class="muted small">Couldn\'t load the list of sites.</p>'; return; }
    box.innerHTML = Object.entries(st.platforms).map(([b, x]) => `<label class="srow"><span class="grow"><b>${esc(BOARD[b] || b)}</b><small>${esc(SITE[b] || "")}</small></span><input class="switch" type="checkbox" role="switch" data-board="${b}" ${x.on ? "checked" : ""}></label>`).join("");
  }
  async function saveSites(input) {
    const on = $$("[data-board]", root).filter((x) => x.checked).map((x) => x.dataset.board);
    try { await api("/api/setup/platforms", { json: { on, telegram_channels: tagVals("telegram_channels") } }); toast(`${BOARD[input.dataset.board] || input.dataset.board}: ${input.checked ? "on" : "off"}`, { kind: "good", ms: 1800 }); }
    catch (e) { input.checked = !input.checked; toast(e.message, { kind: "bad" }); }
  }
  const seg = (id, opts, cur) => `<div class="seg" data-seg="${id}" role="radiogroup">${opts.map(([k, l]) => `<button type="button" role="radio" aria-checked="${k === cur}" class="${k === cur ? "on" : ""}" data-pick="${k}">${l}</button>`).join("")}</div>`;

  function render() {
    const s = me.prefs || {}, b = s.brief || {}, u = me.user || {}, list = (k) => (s[k] || []).map((x) => String(x).trim()).filter(Boolean);
    const sec = (k, title, sub, body) => `<section class="card sec" id="sec-${k}"><div class="card-head"><div><h2>${title}</h2>${sub ? `<p class="sub">${sub}</p>` : ""}</div></div>${body}</section>`;
    root.innerHTML = `<div class="page-head"><div><h1>Settings</h1><p>What it looks for, where it looks, and how it reaches you.</p></div></div>
    <div class="settings"><nav class="snav" aria-label="Settings">${SECTIONS.map(([k, l]) => `<a href="#/settings/${k}" data-jump="${k}">${l}</a>`).join("")}</nav><div id="secs">
      ${me.needs_consent ? `<section class="card sec"><div class="card-head"><h2>The terms changed</h2></div><p class="muted">Please read the new <a class="link" href="/terms" target="_blank">Terms</a> and <a class="link" href="/privacy" target="_blank">Privacy Policy</a>.</p><div class="row" style="margin-top:12px"><button class="btn primary" id="acceptTerms">I agree</button></div></section>` : ""}
      ${sec("search", "The job you want", `Every job is checked against this. Want something quite different? <a class="link" href="/setup#goal">Do the interview again</a>.`, `<div class="form">${b.roles ? "" : '<p class="msg bad">Your search isn\'t set up yet.</p>'}
        ${field("want", "In your own words", `<textarea class="textarea" id="want" rows="4">${esc(b.want || "")}</textarea>`, "What you want, what you would also take, what you don't want.")}
        ${field("roles", "Job titles", tagBox("roles", b.roles || [], "e.g. staff nurse"))}
        <div class="grid-2">${field("min_years", "Experience the job asks for: from", `<input class="input" id="min_years" type="number" min="0" step="0.5" value="${esc(b.min_years ?? 0)}">`)}${field("max_years", "up to (years)", `<input class="input" id="max_years" type="number" min="0" step="0.1" value="${esc(b.max_years ?? "")}">`, "For “less than 5” write 4.9.")}</div>
        ${field("cities", "Cities", tagBox("cities", b.cities || [], "e.g. Nagpur"), "Empty = anywhere in India.")}
        <div class="grid-2">${field("remote", "Remote work", `<select class="select" id="remote">${[["yes", "Fine"], ["no", "No"], ["only", "Only remote"]].map(([k, l]) => `<option value="${k}" ${b.remote === k ? "selected" : ""}>${l}</option>`).join("")}</select>`)}${field("min_pay_lpa", "Lowest pay (lakhs a year, 0 = any)", `<input class="input" id="min_pay_lpa" type="number" min="0" step="0.5" value="${esc(b.min_pay_lpa ?? 0)}">`)}</div></div>`)}
      ${sec("where", "Where to look", "What is off isn't read, and nothing is applied to there.", `<div id="sites"><div class="sk block"></div></div><div class="form" style="margin-top:18px">
        ${field("telegram_channels", "Telegram job channels", tagBox("telegram_channels", list("telegram_channels"), "channel name or t.me link"), "Public channels only. Add ones you already trust.")}
        ${field("linkedin_queries", "Extra LinkedIn searches, one per line", `<textarea class="textarea" id="linkedin_queries" rows="3">${esc((s.linkedin_queries || []).join("\n"))}</textarea>`, "OR, AND and “quotes” work as on LinkedIn. Up to 6.")}
        ${field("watch_channel", "A private Telegram channel you're in", `<input class="input" id="watch_channel" value="${esc(s.watch_channel || "")}" placeholder="its name, as Telegram shows it">`, "Read only while you have it open in Telegram Web. Empty = none.")}</div>`)}
      ${sec("words", "Companies and words", "", `<div class="form">
        <div class="grid-2">${field("priority_companies", "Dream companies, one per line", `<textarea class="textarea" id="priority_companies" rows="4">${esc((s.priority_companies || []).join("\n"))}</textarea>`, "Starred in alerts, and shown even when the job is in another city.")}
        ${field("blocked_companies", "Never show me these, one per line", `<textarea class="textarea" id="blocked_companies" rows="4">${esc((s.blocked_companies || []).join("\n"))}</textarea>`, "Their jobs are dropped at once.")}</div>
        ${field("avoid_words", "Skip titles with these words", tagBox("avoid_words", b.avoid_words || []))}
        ${field("keep_words", "…unless the title also has one of these", tagBox("keep_words", b.keep_words || []))}
        ${field("far_min_lpa", "Show jobs in other cities from this pay (lakhs a year, 0 = never)", `<input class="input" type="number" min="0" id="far_min_lpa" value="${esc(s.far_min_lpa ?? 0)}">`)}</div>`)}
      ${sec("about", "How it introduces you", `Used in letters, e-mails and answers. Your address, pay, notice period and so on are in <a class="link" href="#/profile">your profile</a>.`, `<div class="form">
        ${field("headline", "Who you are, in a few words", `<input class="input" id="headline" value="${esc(s.headline || "")}">`)}${field("summary", "About you, in a sentence", `<textarea class="textarea" id="summary" rows="2">${esc(s.summary || "")}</textarea>`)}
        ${field("skills", "Skills", tagBox("skills", list("skills")), "Empty = read from your resume.")}<div><a class="btn" href="/setup#resume">${I("file")} Upload a new resume</a></div></div>`)}
      ${sec("resume", "A resume for each job", "Your resume, reordered for the job you're applying to: headline, summary, skills, projects. It can reword your own lines, but never adds a skill, a number or a job you don't have.", `<label class="srow"><span class="grow"><b>Send a tailored resume</b><small>Off = always the same resume.</small></span><input type="checkbox" class="switch" role="switch" id="tailor_on"></label><p class="msg" id="tailorMsg"></p>`)}
      ${sec("telegram", "Alerts on your phone", "A message as soon as a job passes the check, with buttons to mark it. Free.", `<p id="tgStatus" class="row">Checking…</p>
        <ol class="do" id="tgHow" hidden><li>In Telegram, open <a class="link" href="https://t.me/BotFather" target="_blank" rel="noopener">@BotFather</a>, send <code>/newbot</code> and pick a name.</li><li>Paste the token it gives you under <a class="link" href="#/settings/keys">Keys</a> and save.</li><li>Press <b>Connect Telegram</b>, open the link and tap <b>Start</b>.</li></ol>
        <div class="row" style="margin-top:14px"><button class="btn" id="tgConnect" hidden>Connect Telegram</button><button class="btn" id="tgTest">Send a test message</button><span class="msg" id="tgMsg"></span></div>`)}
      ${sec("keys", "Keys", "Stored encrypted on this computer. Leave a box empty to keep what is saved.", `<div class="form">
        ${KEYS.map(([k, l, h, ph, secret]) => field(k, `${l} ${me.keys?.[k] ? `<span class="chip good">${I("check", "sm")} Saved</span>` : ""}`, `<input class="input" id="${k}" ${secret === false ? "" : 'type="password"'} autocomplete="off" placeholder="${me.keys?.[k] ? "Saved. Type to replace it" : esc(ph)}">`, h)).join("")}
        <div class="row"><button class="btn" id="saveKeys">Save keys</button><span class="msg" id="keysMsg"></span></div></div>`)}
      ${sec("look", "Look and sound", "", `<div class="lookrow"><b>Light or dark</b>${seg("theme", [["", "Same as this computer"], ["light", "Light"], ["dark", "Dark"]], store.get("theme", null) || "")}</div>
        <div class="lookrow"><b>The sky</b>${seg("phase", [["", "Follows the clock"], ["dawn", "Dawn"], ["day", "Day"], ["dusk", "Dusk"], ["night", "Night"]], store.get("phase", null) || "")}</div>
        <label class="srow"><span class="grow"><b>Sounds</b><small>A snip when you pass on a job, a chime when you keep one.</small></span><input type="checkbox" class="switch" role="switch" id="soundOn" ${FP.sound.on() ? "checked" : ""}></label>`)}
      ${sec("account", "Account", me.local && !u.has_password ? "Only on this computer. No password, nothing to sign in to." : `Signed in as <b>${esc(u.username)}</b>`, me.local && !u.has_password && !u.google && !me.google_client_id ? "" : `<div class="form">${u.google || me.google_client_id ? `<p class="muted" id="googleState">${u.google ? `Google sign-in is on (${esc(u.email)}).` : "You can also sign in with Google."}</p>` : ""}<div id="googleLink"></div>
        ${u.has_password ? `<div class="grid-2">${field("oldPw", "Current password", '<input class="input" id="oldPw" type="password" autocomplete="current-password">')}${field("newPw", "New password (8 or more characters)", '<input class="input" id="newPw" type="password" autocomplete="new-password">')}</div>` : ""}<div class="row">${u.has_password ? '<button class="btn" id="savePw">Change password</button>' : ""}${me.local && !u.has_password ? "" : `<button class="btn" id="logout">${I("logout")} Sign out</button>`}<span class="msg" id="pwMsg"></span></div></div>`)}
      ${u.owner ? `<section class="card sec" id="invitePanel" hidden><div class="card-head"><div><h2>Invites</h2><p class="sub">Only for running JobKite for a few people. These e-mail addresses may make an account.</p></div></div><div class="form">${field("invites", "Invited", '<textarea class="textarea" id="invites" rows="3"></textarea>', "One per line.")}<div class="row"><button class="btn" id="saveInvites">Save</button><span class="msg" id="invitesMsg"></span></div><div id="members"></div></div></section>` : ""}
      ${sec("data", "Your data", `Everything is in the <code>users</code> folder on this computer. <a class="link" href="/privacy" target="_blank">What is stored and why</a>`, `<div class="row"><a class="btn" href="/api/account/export">${I("download")} Download all of it</a></div>
        ${u.owner ? "" : `<div class="row" style="margin-top:14px"><input class="input" id="deleteConfirm" placeholder="Type DELETE to confirm" style="max-width:240px"><button class="btn danger" id="deleteAccount">${I("trash")} Delete my account</button><span class="msg" id="deleteMsg"></span></div>`}`)}
      ${savebar("savePrefs")}</div></div>`;
    sites(); spy();
    loadTelegram(); if (u.owner) loadInvites(); googleLink();
    api("/api/resume/tailor", { quiet: true }).then((d) => { const c = $("#tailor_on", root); if (c) c.checked = !!d.on; }).catch(() => {});
    $("#tailor_on", root)?.addEventListener("change", async (e) => {
      const box = e.target, msg = $("#tailorMsg", root);
      try {
        if (box.checked) {   // look at it before a company does
          box.disabled = true; msg.innerHTML = '<span class="spinner"></span> Making the first one from your resume. About half a minute…';
          const r = await api("/api/resume/build", { json: {} });
          msg.innerHTML = `<a class="link" href="${esc(r.url)}" target="_blank" rel="noopener">Look at your resume in this layout</a>. Is something missing? Turn this off and your own PDF is sent.`;
        } else msg.textContent = "";
        const d = await api("/api/resume/tailor", { json: { on: box.checked } });
        toast(d.on ? "Tailored resumes on" : "Tailored resumes off", { kind: "good" });
      } catch (err) { msg.textContent = err.message; box.checked = !box.checked; }
      box.disabled = false;
    });
  }

  /* the side menu follows the page */
  let io = null;
  function spy() {
    io?.disconnect(); const links = $$(".snav a", root), on = (id) => links.forEach((a) => a.classList.toggle("on", "sec-" + a.dataset.jump === id));
    io = new IntersectionObserver((xs) => { const x = xs.filter((e) => e.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top)[0]; if (x) on(x.target.id); }, { rootMargin: "-15% 0px -70% 0px" });
    $$(".sec", root).forEach((s) => io.observe(s));
  }
  const jump = (k, smooth = true) => { const el = $("#sec-" + k, root); if (el) el.scrollIntoView({ behavior: smooth && !matchMedia("(prefers-reduced-motion: reduce)").matches ? "smooth" : "auto", block: "start" }); };

  function googleLink() {
    const u = me.user; if (u.google || !me.google_client_id) return; const sc = document.createElement("script"); sc.src = "https://accounts.google.com/gsi/client"; sc.async = true;
    sc.onload = () => { google.accounts.id.initialize({ client_id: me.google_client_id, callback: async (r) => { try { const d = await api("/api/account/google", { json: { credential: r.credential } }); $("#googleLink", root).hidden = true; $("#googleState", root).textContent = `Google sign-in is on (${d.user.email}).`; toast("Google linked", { kind: "good" }); } catch (e) { toast(e.message, { kind: "bad" }); } } }); google.accounts.id.renderButton($("#googleLink", root), { theme: "outline", size: "medium", text: "signin_with" }); };
    document.head.appendChild(sc);
  }
  function members(list) { const box = $("#members", root); box.innerHTML = list.map((m) => `<div class="srow"><span class="grow"><b>${esc(m.username)}</b><small>${m.owner ? "Owner" : esc(m.email || "")}</small></span>${m.owner ? "" : `<button class="btn sm danger" data-rm="${esc(m.id)}" data-name="${esc(m.username)}">Remove</button>`}</div>`).join(""); }
  async function loadInvites() { try { const d = await api("/api/admin/invites", { quiet: true }); $("#invitePanel", root).hidden = !(d.emails.length || d.users.length > 1 || me.google_client_id); $("#invites", root).value = d.emails.join("\n"); members(d.users); } catch {} }

  const KEYF = KEYS.map((k) => k[0]);
  async function saveKeys() {
    const body = {}; for (const k of KEYF) { const v = $("#" + k, root).value.trim(); if (v) body[k] = v; }
    if (!Object.keys(body).length) return msg("keysMsg", "Nothing to save.", "bad");
    try { await api("/api/account/keys", { method: "PUT", json: body }); me = await api("/api/me", { quiet: true }); FP.data.me = me; toast("Keys saved", { kind: "good" }); render(); jump("keys", false); }
    catch (e) { msg("keysMsg", "Couldn't save the keys.", "bad"); }
  }
  async function savePrefs() {
    const v = (id) => $("#" + id, root).value.trim(), lines = (id) => v(id).split("\n").map((x) => x.trim()).filter(Boolean);
    const p = { summary: v("summary"), headline: v("headline"), watch_channel: v("watch_channel"), blocked_companies: lines("blocked_companies"), priority_companies: lines("priority_companies"), far_min_lpa: Number(v("far_min_lpa") || 0), linkedin_queries: lines("linkedin_queries").slice(0, 6) };
    for (const k of LISTS) p[k] = tagVals(k);
    if ((me.prefs.brief || {}).roles) { p.brief = { want: v("want"), min_years: Number(v("min_years") || 0), max_years: Number(v("max_years") || 0), remote: v("remote"), min_pay_lpa: Number(v("min_pay_lpa") || 0) }; for (const k of BRIEF) p.brief[k] = tagVals(k); }
    const b = $("#savePrefs", root); b.classList.add("busy");
    try { await api("/api/account/prefs", { method: "PUT", json: p }); me = await api("/api/me", { quiet: true }); FP.data.me = me; dirty(false); toast("Saved. New jobs are checked against this from now on.", { kind: "good" }); } catch (e) { toast("Couldn't save: " + e.message, { kind: "bad" }); } finally { b.classList.remove("busy"); }
  }

  FP.views.settings = {
    async mount(el, params) {
      root = document.createElement("div"); el.innerHTML = ""; el.appendChild(root); root.innerHTML = `<div class="sk block" style="height:90px"></div><div class="sk block" style="height:300px;margin-top:14px"></div>`;
      me = await api("/api/me"); FP.data.me = me; render(); wireTags(); if (params?.[0]) jump(params[0], false);
      const SEARCH = "#sec-search, #sec-where, #sec-words, #sec-about";
      root.addEventListener("input", (e) => { if (e.target.closest(SEARCH) && !e.target.matches("[data-board], .tag-in")) dirty(true); });
      root.addEventListener("change", (e) => { if (e.target.dataset.board) saveSites(e.target); if (e.target.id === "soundOn") FP.sound.set(e.target.checked); });
      root.onclick = async (e) => {
        const t = (s) => e.target.closest(s), id = (t("button,a") || {}).id;
        const j = t("[data-jump]"); if (j) { e.preventDefault(); history.replaceState(null, "", "#/settings/" + j.dataset.jump); return jump(j.dataset.jump); }
        const pk = t("[data-pick]"); if (pk) { const s = pk.closest("[data-seg]"); $$("button", s).forEach((x) => { x.classList.toggle("on", x === pk); x.setAttribute("aria-checked", x === pk); }); return s.dataset.seg === "theme" ? FP.setTheme(pk.dataset.pick || null) : FP.setPhase(pk.dataset.pick || null); }
        if (id === "discard") { render(); return; }
        if (id === "saveKeys") return saveKeys(); if (id === "savePrefs") return savePrefs();
        if (id === "logout") { await api("/api/auth/logout", { method: "POST" }).catch(() => {}); location.href = "/login"; }
        if (id === "tgConnect") { try { const d = await api("/api/telegram/connect", { method: "POST" }); window.open(d.link, "_blank"); msg("tgMsg", "Tap Start in Telegram, then come back."); for (let i = 0; i < 40 && root.isConnected; i++) { await sleep(3000); const x = await api("/api/telegram", { quiet: true }).catch(() => ({})); if (x.connected) { msg("tgMsg", ""); return loadTelegram(); } } } catch (x) { msg("tgMsg", x.message, "bad"); } }
        if (id === "tgTest") { try { await api("/api/telegram/test", { method: "POST" }); msg("tgMsg", "Sent. Check Telegram.", "good"); } catch (x) { msg("tgMsg", x.message, "bad"); } }
        if (id === "acceptTerms") { try { await api("/api/account/consent", { method: "POST" }); me.needs_consent = false; render(); toast("Thanks", { kind: "good" }); } catch { toast("Couldn't save", { kind: "bad" }); } }
        if (id === "saveInvites") { const emails = $("#invites", root).value.split(/[\s,;]+/).map((x) => x.trim()).filter(Boolean); try { const d = await api("/api/admin/invites", { method: "PUT", json: { emails } }); $("#invites", root).value = d.emails.join("\n"); members(d.users); msg("invitesMsg", `Saved (${d.emails.length} invited)`, "good"); } catch (x) { msg("invitesMsg", x.message, "bad"); } }
        const rm = t("[data-rm]"); if (rm && (await FP.confirm({ title: `Remove ${rm.dataset.name}?`, text: "This also deletes all their data.", ok: "Remove", danger: true }))) { try { const d = await api(`/api/admin/users/${encodeURIComponent(rm.dataset.rm)}`, { method: "DELETE" }); members(d.users); } catch (x) { toast(x.message, { kind: "bad" }); } }
        if (id === "savePw") { try { await api("/api/account/password", { json: { old: $("#oldPw", root).value, new: $("#newPw", root).value } }); msg("pwMsg", "Password changed", "good"); } catch (x) { msg("pwMsg", x.message, "bad"); } }
        if (id === "deleteAccount") { if ($("#deleteConfirm", root).value !== "DELETE") return msg("deleteMsg", "Type DELETE first.", "bad"); try { await api("/api/account/delete", { json: { confirm: "DELETE" } }); location.href = "/login"; } catch (x) { msg("deleteMsg", x.message, "bad"); } }
      };
    },
    update(params) { if (params?.[0]) jump(params[0]); },
    unmount() { io?.disconnect(); io = null; },
  };

  /* ---------------------------------------------------------------- profile */
  const LABELS = { first_name: "First name", middle_name: "Middle name", last_name: "Last name", full_name: "Full name", email: "E-mail", phone: "Phone (10 digits)", phone_country_code: "Country code", city: "City you live in", state: "State", country: "Country", pincode: "PIN code", address: "Address", date_of_birth: "Date of birth", gender: "Gender", nationality: "Nationality", linkedin: "LinkedIn", github: "GitHub", portfolio: "Your website", leetcode: "LeetCode", total_experience_years: "Total experience (years)", relevant_experience: "Relevant experience", current_company: "Current company", current_ctc_lpa: "Current pay (lakhs a year)", expected_ctc_lpa: "Expected pay (lakhs a year)", notice_period: "Notice period", willing_to_relocate: "Would you move to another city?", preferred_locations: "Preferred cities", work_mode: "Office, hybrid or remote", authorized_to_work_in_india: "May you work in India without a visa?", requires_visa_sponsorship: "Do you need a visa sponsor?", graduation_year: "Year you graduated", shifts: "Night or rotating shifts?", travel: "Travel for work?", bond: "Service bond?", nothing_to_declare: "Nothing to declare? (court case, bond, backlog, relative at the company)", core_skills: "Main skills, best first", other_skills: "Other skills", languages: "Languages you speak", available_from: "Can start from", disability: "Disability", veteran: "Veteran", caste_category: "Category", hispanic_latino: "Hispanic or Latino (US forms)", race_ethnicity: "Race or ethnicity (US forms)", end_year: "Finished in", start_year: "Started in", cgpa: "CGPA", percentage: "Percentage", start: "From", end: "To", current: "Still there?", employer: "Company", title: "Your role", summary: "What you did", field: "Subject" };
  const HINT = { date_of_birth: "Year-month-day, like 1998-04-21", nothing_to_declare: "Yes = nothing to declare", expected_ctc_lpa: "Written on forms that ask for it" };
  const TITLES = { personal: ["You", "Name, contact and address."], job_preferences: ["Work and pay", "What it writes when a form asks about notice period, pay, moving or visas."], experience: ["Where you worked", ""], education: ["Education", ""], links: ["Links", ""], diversity: ["Equal-opportunity questions", "Optional. Empty = “prefer not to say”."], custom_answers: ["Answers you've saved", "For questions you get often. It uses your exact words."] };
  const pretty = (k) => LABELS[k] || k.replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase());
  let prof = null, missing = [];
  const isLong = (k, v) => String(v ?? "").length > 70 || /summary|description|address|answer|about|_skills/.test(k);
  const pfield = (attrs, k, v, miss) => `<label class="field ${miss ? "missing" : ""} ${isLong(k, v) ? "wide" : ""}"><span>${esc(pretty(k))}${miss ? ' <em>forms ask for this</em>' : ""}</span>${isLong(k, v) ? `<textarea class="textarea" ${attrs} rows="2">${esc(v)}</textarea>` : `<input class="input" ${attrs} value="${esc(v)}">`}${HINT[k] ? `<span class="hint">${HINT[k]}</span>` : ""}</label>`;
  function renderProfile() {
    const order = [...Object.keys(TITLES), ...Object.keys(prof).filter((k) => !TITLES[k])], secs = [];
    for (const key of order) {
      const val = prof[key], [title, sub] = TITLES[key] || [pretty(key), ""]; let body = "";
      if (key === "custom_answers") body = `<div class="col" id="answers">${Object.entries(val || {}).map(([q, a], i) => `<div class="repeat"><label class="field"><span>Question</span><input class="input" data-q="${i}" value="${esc(q)}"></label><label class="field"><span>Your answer</span><textarea class="textarea" data-a="${i}">${esc(a)}</textarea></label><button type="button" class="btn ghost sm danger" data-rmans="${i}" style="align-self:flex-start">${I("trash", "sm")} Remove</button></div>`).join("")}</div><div style="margin-top:12px"><button class="btn" id="addAns">${I("plus", "sm")} Add an answer</button></div>`;
      else if (Array.isArray(val) && val.length && typeof val[0] === "object") body = `<div class="col">${val.map((it, i) => `<div class="repeat"><div class="grid-2">${Object.entries(it).filter(([, v]) => typeof v !== "object").map(([k, v]) => pfield(`data-arr="${esc(key)}" data-i="${i}" data-key="${esc(k)}"`, k, v)).join("")}</div></div>`).join("")}</div>`;
      else if (val && typeof val === "object" && !Array.isArray(val)) { const flat = Object.entries(val).filter(([, v]) => v === null || typeof v !== "object"); if (flat.length) body = `<div class="grid-2">${flat.map(([k, v]) => pfield(`data-sec="${esc(key)}" data-key="${esc(k)}"`, k, v, missing.includes(`${key}.${k}`))).join("")}</div>`; }
      if (body) secs.push([key, title, sub, body, missing.filter((m) => m.startsWith(key + ".")).length]);
    }
    root.innerHTML = `<div class="page-head"><div><h1>Your profile</h1><p>${missing.length ? `${n(missing.length)} answer${missing.length === 1 ? " is" : "s are"} missing. Forms that need ${missing.length === 1 ? "it" : "them"} wait for you.` : "The answers it writes on application forms. What isn't here, it asks you."}</p></div><a class="btn" href="/api/resume" download>${I("download")} Your resume</a></div>
      <div class="settings"><nav class="snav" aria-label="Profile">${secs.map(([k, l, , , m]) => `<a href="#/profile/${k}" data-jump="${k}">${l}${m ? `<span class="count">${m}</span>` : ""}</a>`).join("")}</nav>
      <div>${secs.map(([k, l, sub, body]) => `<section class="card sec" id="sec-${k}"><div class="card-head"><div><h2>${l}</h2>${sub ? `<p class="sub">${sub}</p>` : ""}</div></div>${body}</section>`).join("")}${savebar("saveProf")}</div></div>`;
    spy();
  }
  function readProfile() {
    const out = JSON.parse(JSON.stringify(prof)), r = root;
    $$("[data-sec]", r).forEach((x) => (out[x.dataset.sec][x.dataset.key] = x.value.trim()));
    $$("[data-arr]", r).forEach((x) => (out[x.dataset.arr][+x.dataset.i][x.dataset.key] = x.value.trim()));
    out.custom_answers = {}; $$("[data-q]", r).forEach((q) => { const a = $(`[data-a="${q.dataset.q}"]`, r); if (q.value.trim()) out.custom_answers[q.value.trim()] = a.value.trim(); });
    return out;
  }
  FP.views.profile = {
    async mount(el, params) {
      root = document.createElement("div"); el.innerHTML = ""; el.appendChild(root); root.innerHTML = `<div class="sk block" style="height:80px"></div><div class="sk block" style="height:260px;margin-top:14px"></div>`;
      let saved; const load = (d) => { saved = d.profile; prof = d.profile; missing = d.missing || []; renderProfile(); };
      load(await api("/api/profile")); if (params?.[0]) jump(params[0], false);
      root.addEventListener("input", () => dirty(true));
      root.onclick = async (e) => {
        const t = (s) => e.target.closest(s), j = t("[data-jump]"); if (j) { e.preventDefault(); history.replaceState(null, "", "#/profile/" + j.dataset.jump); return jump(j.dataset.jump); }
        if (t("#addAns")) { prof = readProfile(); prof.custom_answers["New question"] = ""; renderProfile(); dirty(true); jump("custom_answers", false); $$("[data-q]", root).pop()?.select(); }
        const rm = t("[data-rmans]"); if (rm) { prof = readProfile(); delete prof.custom_answers[Object.keys(prof.custom_answers)[+rm.dataset.rmans]]; renderProfile(); dirty(true); jump("custom_answers", false); }
        if (t("#discard")) { prof = saved; renderProfile(); }
        if (t("#saveProf")) { const b = $("#saveProf", root), y = scrollY; b.classList.add("busy"); try { load(await api("/api/profile", { method: "PUT", json: { profile: readProfile() } })); window.scrollTo(0, y); toast("Profile saved", { kind: "good" }); } catch (x) { b.classList.remove("busy"); toast("Couldn't save: " + x.message, { kind: "bad" }); } }
      };
    },
    update(params) { if (params?.[0]) jump(params[0]); },
    unmount() { io?.disconnect(); io = null; },
  };
})();

/* The setup app. One step on screen at a time. On the left you build your own kite: a part appears when its step is really connected
   (the server tests before it saves), it takes off when the three needed steps are done, and it flies higher the more is switched on. */
(() => {
  const { $, $$, esc, I, api, toast, sleep, BOARD } = FP;
  const work = $("#work");
  let S = null, step = "", draft = null, lastError = "";

  const STEPS = {
    brain: { name: "An AI that can read", icon: "cpu", todo: "First the frame: an AI that can read.", lit: "The frame holds. Now the paper.", next: "Connect an AI" },
    resume: { name: "Your resume", icon: "file", todo: "Now the paper: who you are.", lit: "That half is you. Now what you want.", next: "Add your resume" },
    goal: { name: "What you want", icon: "target", todo: "The other half: what you want next.", lit: "It flies!", next: "Say what you want" },
    platforms: { name: "Job sites", icon: "eye", todo: "Give it eyes: where should it look?", lit: "It can see jobs now.", next: "Choose the job sites" },
    hands: { name: "Your Chrome", icon: "hand", todo: "Take the string: your Chrome, your logins.", lit: "You're holding the string.", next: "Connect your Chrome" },
    gmail: { name: "Gmail", icon: "mail", todo: "Add the tail: applications by e-mail.", lit: "It can write to recruiters now.", next: "Connect Gmail" },
    telegram: { name: "Telegram", icon: "bell", todo: "Tie on the ribbons: a message when a job fits.", lit: "You'll hear from it.", next: "Connect Telegram" },
    cloud: { name: "The cloud", icon: "cloud", todo: "Hang up the lanterns: it flies at night too.", lit: "It flies while you sleep.", next: "Set up the cloud" },
  };
  const ORDER = Object.keys(STEPS);
  const LOGIN_URL = { linkedin: "https://www.linkedin.com/login", naukri: "https://www.naukri.com/nlogin/login", indeed: "https://secure.indeed.com/auth", internshala: "https://internshala.com/login", wellfound: "https://wellfound.com/login" };
  const done = (k) => (S?.parts?.[k] || 0) >= 1;
  const open = (k) => S?.account && (k === "brain" || (k === "resume" ? done("brain") : k === "goal" ? done("brain") && done("resume") : S.ready));   // the first three unlock the rest
  const nextStep = () => ORDER.find((k) => !done(k)) || "";

  /* ---------------------------------------------------------------- your kite */
  const FLYER = '<svg class="flyer" viewBox="0 0 44 70" aria-hidden="true"><g class="reel"><path d="M6 41h12M6 38v6M18 38v6"/></g><path class="legs" d="M18 46 15.5 69M25 46l3.5 23"/><path class="shirt" d="M15 25q6.5-4 13 0l2 22q-8.5 3-17 0z"/><path class="arm" d="M27.5 27 36 13M16 27.5 11.5 39"/><circle class="head" cx="21.5" cy="15.5" r="6.7"/></svg>';
  const POLE = '<svg class="pole" viewBox="0 0 44 70" aria-hidden="true"><path d="M30 69V34M23 69h14"/></svg>';
  const calm = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
  let climb = 0, aim = 0, raf = 0;
  $("#logo").innerHTML = FP.KITE; $("#shopSky").innerHTML = FP.scene() + FP.roofs(); $("#post").innerHTML = POLE + FLYER;
  $("#line .lamps").innerHTML = [.3, .5, .7].map(() => '<g class="lamp"><circle class="glow" r="17"/><path d="M-5-7h10l2.500 4v7l-2.500 4H-5l-2.500-4v-7z"/></g>').join("");
  /* the string is redrawn while the kite moves; when it hangs still, nothing runs */
  function fly(t = performance.now()) {
    raf = 0; const air = $("#air"), box = air.getBoundingClientRect(), k = $("#mykite"), w = k.offsetWidth, kh = k.offsetHeight, room = Math.max(0, box.height - kh - 26), up = aim > 0;
    climb += (aim - climb) * (calm() ? 1 : .045); const s = t / 1000, sway = up && !calm() ? 1 : 0, x = Math.sin(s * .9) * 9 * sway, y = room - room * climb + Math.sin(s * 1.3) * 5 * sway, r = up ? 9 + Math.sin(s * .9 + .7) * 5 * sway : -9;
    k.style.transform = `translate(${x.toFixed(1)}px,${y.toFixed(1)}px) rotate(${r.toFixed(2)}deg)`;
    const kx = k.offsetLeft + w / 2 + x, ky = y + kh * .52, post = $("#post"), held = post.classList.contains("on"), hx = post.offsetLeft + post.offsetWidth * (held ? .82 : .68), hy = post.offsetTop + post.offsetHeight * (held ? .19 : .49), mx = (kx + hx) / 2 + 26, my = (ky + hy) / 2 + 30;
    $("#line").setAttribute("viewBox", `0 0 ${box.width} ${box.height}`); $("#line .thread").setAttribute("d", up ? `M${hx} ${hy}Q${mx} ${my} ${kx} ${ky}` : "");
    $$("#line .lamp").forEach((g, i) => { const u = .22 + i * .2, v = 1 - u, lx = v * v * hx + 2 * v * u * mx + u * u * kx, ly = v * v * hy + 2 * v * u * my + u * u * ky; g.setAttribute("transform", `translate(${lx.toFixed(1)} ${(ly + 9).toFixed(1)})`); });
    if (!document.hidden && (Math.abs(aim - climb) > .002 || (sway && t < restAt))) raf = requestAnimationFrame(fly);
  }
  let restAt = 0; const wake = () => { restAt = performance.now() + 40000; if (!raf) raf = requestAnimationFrame(fly); };
  addEventListener("pointermove", wake, { passive: true }); addEventListener("resize", wake); document.addEventListener("visibilitychange", wake);
  function show(lit) {
    const pct = S?.percent || 0, nx = nextStep(), parts = S?.parts || {};
    $$(".shop [data-part]").forEach((g) => {
      const k = g.dataset.part, v = parts[k] || 0;
      g.classList.toggle("on", v >= 1); g.classList.toggle("half", v > 0 && v < 1); g.classList.toggle("next", !!S?.account && !v && k === (step in STEPS ? step : nx));
      if (k === lit) { g.classList.remove("pop"); void g.getBoundingClientRect(); g.classList.add("pop"); }
    });
    aim = S?.ready ? Math.min(1, .34 + .66 * (pct / 100)) : 0; $("#air").classList.toggle("aloft", !!S?.ready); $("#kit").classList.toggle("whole", parts.resume >= 1 && parts.goal >= 1); wake(); if (lit) { FP.sound.play(lit === "goal" ? "clear" : "keep"); if (lit === "goal") FP.party(); }
    $("#says").textContent = !S?.account ? "Your kite is waiting to be built." : lit ? STEPS[lit].lit : !nx ? "Nothing is missing." : (STEPS[step] && !done(step) ? STEPS[step] : STEPS[nx]).todo;
    FP.countUp($("#pct"), pct); $("#pfill").style.width = pct + "%"; $("#pbar").setAttribute("aria-valuenow", pct);
    $("#parts").innerHTML = ORDER.map((k, i) => `<li><button data-go="${k}" class="${done(k) ? "done" : parts[k] ? "half" : ""} ${k === step ? "on" : ""}" ${open(k) ? "" : "disabled"}><span class="tick">${done(k) ? I("check") : i + 1}</span>${STEPS[k].name}<span class="w">${done(k) ? "on" : i < 3 ? "needed" : "+" + Math.round((S?.weights?.[k] || 0) * (1 - (parts[k] || 0))) + "%"}</span></button></li>`).join("");
  }

  /* ---------------------------------------------------------------- shared bits */
  const say = (text, kind = "") => { const el = $("#res"); if (!el) return; el.className = "result " + kind; el.innerHTML = (kind === "busy" ? '<span class="spinner"></span>' : "") + `<span>${esc(text)}</span>`; if (kind === "bad") lastError = text; };
  const link = (url, text, cls = "btn") => `<a class="${cls}" href="${url}" target="_blank" rel="noopener">${esc(text)} ↗</a>`;
  const page = (k, title, lead, body, foot = "") => {
    const left = Math.round((S?.weights?.[k] || 0) * (1 - (S?.parts?.[k] || 0)));
    work.innerHTML = `<section><span class="gain ${done(k) ? "ok" : ""}">${I(done(k) ? "check" : STEPS[k].icon, "sm")} ${done(k) ? "Connected" : ORDER.indexOf(k) < 3 ? `Step ${ORDER.indexOf(k) + 1} of 3` : `Optional · switches on ${left}% more`}</span><h1 tabindex="-1">${title}</h1><p class="lead">${lead}</p>${body}<div class="result" id="res" role="status"></div>
      <div class="foot">${foot}<button class="btn ghost" id="aiHelp">${I("sparkle", "sm")} Stuck? Copy a prompt for any AI</button><span class="sp"></span>${S.ready ? `<button class="btn" id="later">${done(k) ? "Next" : "Later"}</button>` : ""}</div></section>`;
    $("h1", work).focus({ preventScroll: true });
  };
  const busy = async (btn, text, fn) => {
    btn.classList.add("busy"); say(text, "busy");
    try { return await fn(); } catch (e) { say(e.message, "bad"); return null; } finally { btn.classList.remove("busy"); }
  };
  async function lit(k, st, msg) {   // a step finished: the part lights up, then the next step opens by itself
    S = st || (await api("/api/setup")); lastError = ""; show(done(k) ? k : ""); say(msg, "good");
    if (!done(k)) return;
    const here = step; await sleep(1500); if (step === here) go(nextStep() || "finish");
  }

  /* A prompt the user can paste into ChatGPT, Claude or Gemini: the step, the exact error, never a key. */
  const GOAL = {
    brain: "get a free Groq API key from https://console.groq.com/keys (starts with gsk_), or a free NVIDIA key from https://build.nvidia.com/settings/api-keys (starts with nvapi-), or run a model on my own computer with Ollama, and paste it into the app's Setup page",
    resume: "upload my resume as a PDF that has real text in it (not a scanned picture)",
    goal: "answer the app's questions about the job I want (kind of work, level, city, pay, what to avoid)",
    platforms: "choose which job sites the app reads",
    hands: "load the app's Chrome extension: chrome://extensions, turn on Developer mode, press 'Load unpacked', choose the app's 'extension' folder, then refresh the Setup page; after that be signed in to my job sites in the same Chrome",
    gmail: "turn on 2-Step Verification on my Google account, create an app password at https://myaccount.google.com/apppasswords and paste the 16 letters into the app",
    telegram: "create a Telegram bot with @BotFather (/newbot), paste its token into the app, then open my bot and press Start",
    cloud: "install Node.js from https://nodejs.org, make a free Cloudflare account, sign in with 'npx wrangler login' and run 'python cloud/deploy.py' in the app's folder",
  };
  const prompt = () => `I'm setting up JobKite, a free open-source job-search app that runs on my own computer (${navigator.platform || "Windows"}).
I'm not technical. Guide me one small step at a time and wait for my reply after each step.

What I need to do now: ${GOAL[step] || "finish the setup"}.
${lastError ? `The app shows this message: "${lastError}"\n` : ""}
Important: never ask me to paste an API key, password or bot token into this chat. I paste those only into the app.`;

  /* Three people, three posts each: what the app does, shown instead of told. Invented jobs. */
  const EX = [
    ["A nurse with 4 years in ICU, looking in Nagpur", [[1, "Staff Nurse, ICU", "2-5 years · Nagpur", "ICU work, right level, right city"], [0, "Nursing Superintendent", "12+ years · Nagpur", "Asks for 12 years"], [0, "Home Care Nurse", "Contract · Wardha", "A contract, and not the city you chose"]]],
    ["An accountant who wants 2+ but less than 5 years", [[1, "Accountant, GST", "2-4 years · Pune", "GST filing is what you do now"], [0, "Accounts Trainee", "0-1 years · Pune", "Below the level you want"], [0, "Finance Manager", "8 years · Pune", "Asks for 8 years"]]],
    ["A graduate looking for a first job in code", [[1, "Python Developer", "Freshers welcome · Remote", "Open to a first job, and you know Python"], [0, "Backend Engineer", "3+ years, in line 41 of the post", "Asks for 3 years"], [0, "Developer Intern", "6 months, stipend", "An internship, not a full-time job"]]],
  ];
  function example(i) {
    const box = $("#example"); if (!box) return; const [who, jobs] = EX[i % EX.length];
    box.innerHTML = `<p class="exwho"><span class="faint">Example</span> ${esc(who)}</p>${jobs.map(([ok, t, m, w], k) => `<div class="ex ${ok ? "yes" : "no"}" style="--d:${(0.35 + k * 0.55).toFixed(2)}s"><div class="grow"><b>${esc(t)}</b><small>${esc(m)}</small></div><span class="verdict">${I(ok ? "check" : "x", "sm")} ${esc(w)}</span></div>`).join("")}`;
    if (!matchMedia("(prefers-reduced-motion: reduce)").matches) setTimeout(() => example(i + 1), 6500);
  }

  /* The last screen: the first real reads, as they happen. */
  async function firstJobs() {
    const box = $("#first"); if (!box) return;
    let live, jobs; try { [live, jobs] = await Promise.all([api("/api/live", { quiet: true }), api("/api/jobs?slim=true&rejected=true", { quiet: true })]); } catch { await sleep(5000); return firstJobs(); }
    if (!$("#first")) return;
    const all = jobs.jobs || [], ok = all.filter((j) => j.status === "keep"), out = all.filter((j) => j.status === "reject").length, wait = all.filter((j) => j.status === "unchecked").length;
    const off = live.system?.power && !live.system.power.on, busy = (live.status?.live?.busy || []).map((b) => BOARD[b] || b), num = (v, t) => `<div><b>${v.toLocaleString()}</b>${t}</div>`;
    const now = off ? "Paused. Press Turn on in the app to start reading." : wait ? `Checking ${wait.toLocaleString()} jobs against what you want…` : busy.length ? `Reading ${busy.join(", ")}…` : all.length ? "Done for now. It looks again every few minutes." : "Starting. The first jobs take a minute or two.";
    box.innerHTML = `<p class="fnow">${off || (!wait && !busy.length && all.length) ? "" : '<span class="spinner"></span>'}${esc(now)}</p><div class="fnum">${num(all.length, "jobs read")}${num(out, "didn't fit")}${num(ok.length, "fit you")}</div>${ok.slice(0, 4).map((j) => `<a class="ex yes" href="/#/jobs/${encodeURIComponent(j.uid)}"><div class="grow"><b>${esc(j.title)}</b><small>${esc([j.employer || j.company, j.location].filter(Boolean).join(" · "))}</small></div><span class="verdict">${I("check", "sm")} ${esc((j.ai_fit_reason || "Fits your search").slice(0, 70))}</span></a>`).join("")}`;
    await sleep(6000); firstJobs();
  }

  /* ---------------------------------------------------------------- the steps */
  const V = {
    wake() {
      work.innerHTML = `<section><h1 tabindex="-1">Stop reading job posts that don't fit you.</h1><p class="lead">Tell it what you want. It reads the job sites, throws out what doesn't fit, tells you why, and helps you apply. Any profession, first job or tenth.</p>
        <div class="example" id="example"></div>
        <label class="check"><input type="checkbox" id="agree"><span>I agree to the <a href="/terms" target="_blank">Terms</a> and <a href="/privacy" target="_blank">Privacy Policy</a>. My data stays on this computer, except what is sent to the services I connect.</span></label>
        <div class="row"><button class="btn primary lg" id="wake">Set it up</button><span class="faint small">Free. Three short steps, about 5 minutes.</span></div><div class="result" id="res" role="status"></div></section>`;
      example(0);
    },
    brain() {
      page("brain", done("brain") ? "The AI is connected" : "First, an AI that can read", "It reads every job post and decides if it really fits you. Pick one. You can add more later.",
        `<div class="pick2"><button class="opt on" data-brain="online">${I("bolt")}<span><b>Free online key</b><small>Best for most people. Fast, and takes a minute.</small></span></button><button class="opt" data-brain="local">${I("cpu")}<span><b>AI on this computer</b><small>Private and without limits, but slow. Needs a strong computer.</small></span></button></div><div id="brainBody"></div>`);
      online();
    },
    resume() {
      page("resume", "Who are we finding a job for?", "Drop your resume. The AI reads it, then asks you what you want next.",
        `<label class="drop" id="drop">${I("file")}<b id="dropName">Drop your resume PDF here, or click to choose</b><span class="faint small">It stays on this computer. Its text goes only to the AI you connected.</span><input type="file" id="pdf" accept="application/pdf"></label>
        <details style="margin-top:14px"><summary class="link">No resume yet? Write a few lines instead</summary><p class="faint small" style="margin-top:8px">Enough to find jobs. You'll need a PDF before you apply.</p><textarea class="textarea" id="about" rows="4" style="margin-top:10px;max-width:640px" placeholder="e.g. Staff nurse for 4 years, ICU and emergency, B.Sc Nursing, in Nagpur"></textarea><button class="btn" id="readAbout" style="margin-top:10px">Use this</button></details>`);
    },
    review() {
      const p = draft.profile.personal, j = draft.profile.job_preferences || {}, s = draft.prefs, jobs = draft.profile.experience || [], list = (a) => (a || []).map((x) => String(x).trim()).join(", ");
      const f = (id, label, v, hint = "", extra = "") => `<label class="field"><span>${label}</span><input class="input" id="r_${id}" value="${esc(v ?? "")}" ${extra}>${hint ? `<span class="hint">${hint}</span>` : ""}</label>`;
      const sel = (id, label, opts, v) => `<label class="field"><span>${label}</span><select class="select" id="r_${id}">${opts.map((o) => `<option ${o === v ? "selected" : ""} value="${esc(o)}">${esc(o || "Choose…")}</option>`).join("")}</select></label>`;
      page("resume", "Did I get this right?", "This goes on your applications. Fix anything that's wrong.", `<div class="form review">
        <div class="grid-2">${f("full_name", "Full name", p.full_name)}${f("email", "Email", p.email)}${f("phone", "Phone", p.phone)}${f("city", "City you live in", p.city)}</div>
        ${f("skills", "Your skills", list(s.skills), "Separate with commas.")}
        <div class="grid-2">${f("passout_year", "Year you graduated (or will)", s.passout_year, "", 'type="number" min="2010" max="2040"')}
        ${sel("visa", "Can you work in India without a visa?", ["", "Yes", "No"], j.authorized_to_work_in_india || "")}</div>
        ${jobs.length ? `<p class="faint small" style="margin:2px 0 0">Work I found: ${jobs.map((e) => esc([e.title, e.employer].filter(Boolean).join(" at ") + (e.start ? ` (${e.start} to ${e.end || "?"})` : ""))).join("; ")}. You can edit it later in Profile.</p>` : ""}
        <label class="check"><input type="checkbox" id="r_clean" ${j.nothing_to_declare === "Yes" ? "checked" : ""}><span>None of these apply to me: a criminal record or court case, a bond with my current employer, unfinished college subjects (backlogs), relatives in the companies I apply to. <span class="faint">Leave it empty and I'll ask you whenever a form wants to know.</span></span></label>
        <div class="row"><button class="btn primary lg" id="saveMe">That's me</button><button class="btn" id="otherResume">Use another resume</button></div></div>`);
    },
    async goal() {
      if (S.tuned && !V.goal.sure) return page("goal", "Change what it looks for?", "Your search is already set up. The interview asks about the job you want now and <b>replaces</b> your current search. A copy of the old one is kept.", '<button class="btn primary lg" id="goalYes">Start the interview</button>');
      if (done("goal") && !S.tuned && !V.goal.sure) return page("goal", "It knows what you want", "Changed your mind? Answer the questions again and the search is rebuilt.", '<button class="btn primary lg" id="goalAgain">Ask me again</button>');
      page("goal", "What do you want next?", "Your resume shows your past. A few quick questions show where you're going.", '<div id="talk"></div>');
      const again = V.goal.sure; V.goal.sure = false; talk(again ? "again" : "start");
    },
    platforms() {
      const sub = { linkedin: "Most jobs, posted first", naukri: "India's biggest job site", indeed: "Wide mix of companies", internshala: "Full-time jobs for beginners", wellfound: "Startups", telegram: "Public job channels", careers: "Company career pages" };
      page("platforms", "Where should it look?", "Everything you leave off stays off: it isn't read and nothing is applied to there. You can change this any time.",
        `<div class="pick2">${Object.entries(S.platforms).map(([b, x]) => `<label class="opt"><span><b>${esc(BOARD[b] || b)}</b><small>${esc(sub[b] || "")}</small></span><input type="checkbox" role="switch" data-board="${b}" ${b === "telegram" ? (x.on && (S.telegram_channels || []).length ? "checked" : "") : x.on ? "checked" : ""}></label>`).join("")}</div>
        <label class="field" id="chanBox" style="max-width:640px;margin-bottom:18px" hidden><span>Telegram channels to read</span><input class="input" id="chans" value="${esc((S.telegram_channels || []).join(", "))}" placeholder="channel name or t.me link, separated by commas"><span class="hint">Public channels only. Add ones you already trust.</span></label>
        <button class="btn primary lg" id="savePlat">Look here</button>`);
      chanBox();
    },
    hands() {
      const ext = FP.hasExtension(), need = Object.entries(S.platforms).filter(([, x]) => x.on && x.login);
      page("hands", ext ? "Now check your logins" : "Let it fill in the forms", ext ? "It works inside your own Chrome with your own logins. It never asks for these passwords." : "A small Chrome extension fills in application forms for you, with the logins you already have in this Chrome.",
        ext ? `${need.map(([b, x]) => `<div class="site"><b>${esc(BOARD[b])}</b>${x.ok ? `<span class="chip good">${I("check", "sm")} ${x.how === "told" ? "You said you're signed in" : "Signed in"}</span>` : x.how === "seen" ? '<span class="chip warn">Not signed in</span>' : `<span class="chip">${x.asked ? "The site won't say" : "Not checked"}</span>`}<span class="sp"></span>${x.ok ? "" : link(LOGIN_URL[b], "Sign in", "btn sm") + (x.asked ? `<button class="btn sm" data-told="${b}">I'm signed in</button>` : "")}</div>`).join("") || '<p class="muted">None of the sites you chose needs a login.</p>'}
          <div class="row" style="margin-top:18px"><button class="btn primary lg" id="checkLogins">Check my logins</button></div>
          <div class="notice warn" style="margin-top:22px;max-width:640px">${I("alert")}<div><b>Automatic applying is off</b>, and stays off until you turn it on in the app. Job sites can limit accounts that apply automatically, so start by filling forms and pressing Submit yourself.</div></div>`
          : !/Chrome\//.test(navigator.userAgent) ? `<div class="notice info" style="max-width:640px">${I("info")}<div class="grow"><b>Open this page in Google Chrome.</b> The extension works there (and in Edge and Brave), not in this browser.<div class="path"><code>${location.origin}/setup#hands</code><button class="btn sm" data-copy="${location.origin}/setup#hands">Copy</button></div></div></div>`
          : `<ol class="how"><li>Copy this address, paste it in a new Chrome tab and press Enter.<div class="path"><code>chrome://extensions</code><button class="btn sm" data-copy="chrome://extensions">Copy</button></div></li><li>Turn on <b>Developer mode</b> (top right).</li><li>Press <b>Load unpacked</b> and choose this folder:<div class="path"><code>${esc(S.extension_path)}</code><button class="btn sm" data-copy="${esc(S.extension_path)}">Copy</button></div></li><li>Come back here and press the button.</li></ol><button class="btn primary lg" id="recheck">I've done it</button>`);
    },
    gmail() {
      page("gmail", done("gmail") ? "Gmail is connected" : "Let it send applications by e-mail", "Some posts ask for an e-mail instead of a form. It writes and sends it from your Gmail, with your resume, and reads the sign-up codes job sites mail you.",
        `<ol class="how"><li>Google needs <b>2-Step Verification</b> on first.<br>${link("https://myaccount.google.com/signinoptions/twosv", "Turn it on", "btn sm")}<small>Already on? Go to step 2.</small></li><li>Make an <b>app password</b>. Name it JobKite.<br>${link("https://myaccount.google.com/apppasswords", "Create app password", "btn sm")}<small>Google shows 16 letters. It isn't your Gmail password, and you can delete it any time.</small></li><li>Paste it here.</li></ol>
        <div class="ask"><input class="input" id="gAddr" type="email" autocomplete="off" placeholder="you@gmail.com" aria-label="Gmail address"><input class="input" id="gPass" type="password" autocomplete="off" placeholder="16-letter app password" aria-label="App password"><button class="btn primary" id="saveGmail">Test and connect</button></div>`);
    },
    telegram() {
      page("telegram", done("telegram") ? "Telegram is connected" : "Get jobs on your phone", "Good jobs can close within the hour. You get a message as soon as one passes the check.",
        `<ol class="how"><li>Open BotFather and send <code>/newbot</code>.<br>${link("https://t.me/BotFather", "Open BotFather", "btn sm")}<button class="btn sm" data-copy="/newbot">Copy /newbot</button></li><li>Choose any name, then a username that ends in <b>bot</b>.</li><li>Paste BotFather's reply here. The whole message is fine.</li></ol>
        <div class="ask"><input class="input" id="tgTok" autocomplete="off" type="password" placeholder="123456789:AAH…" aria-label="Bot token"><button class="btn primary" id="saveTg">Connect</button></div><div id="tgNext"></div>`);
    },
    async cloud() {
      page("cloud", done("cloud") ? "It works while you sleep" : "Let it work while your computer is off", "It runs on Cloudflare's free plan, so alerts reach you at any hour. This is the hardest step, and JobKite works well without it.", `<div id="cloudBody"><div class="result busy"><span class="spinner"></span><span>Checking this computer…</span></div></div>`);
      if (!done("cloud")) cloudDraw(true); else $("#cloudBody").innerHTML = "";
    },
    finish() {
      const nx = nextStep();
      work.innerHTML = `<section><span class="gain ok">${I("check", "sm")} ${S.percent}% switched on</span><h1 tabindex="-1">${nx ? "It's looking for you now." : "Everything is on."}</h1><p class="lead">These are your real jobs, as they come in. You can leave this page: it carries on while the app is open.</p><div class="first" id="first"><p class="fnow"><span class="spinner"></span>Starting…</p></div><div class="row" style="margin-top:26px"><a class="btn primary lg" href="/#/now">Open the app</a>${nx ? `<button class="btn lg" data-go="${nx}">${STEPS[nx].next}</button>` : ""}</div></section>`;
      firstJobs();
    },
  };

  /* The interview. The server decides when it is sure; the page only shows the next question, or the search it understood. */
  async function talk(action, text) {
    const box = $("#talk"); if (!box) return;
    $$("button", box).forEach((x) => { x.disabled = true; }); say(action === "answer" ? "Thinking about that…" : "Reading your resume…", "busy");
    let r; try { r = await api("/api/setup/interview", { json: { action, text } }); }
    catch (e) { if (step !== "goal") return; say(e.message, "bad"); if (!$("#talkRetry")) $("#res").insertAdjacentHTML("beforeend", ' <button class="btn sm" id="talkRetry">Try again</button>'); $$("button", box).forEach((x) => { x.disabled = false; }); return; }
    if (step !== "goal" || !$("#talk")) return;
    say("");
    const sure = (label) => `<div class="sure"><p><span>${label}</span><span>${r.sure}%</span></p><div class="bar-p"><i style="width:${r.sure}%"></i></div></div>`;
    if (r.draft) {
      const d = r.draft, t = r.terms || {}, L = (v) => v && `${v} LPA`;
      const terms = [["Can join", t.notice_period], ["Expected pay", L(t.expected_ctc_lpa)], ["Current pay", L(t.current_ctc_lpa)], ["Will move city", t.willing_to_relocate], ["Travel", t.travel], ["Night shifts", t.shifts]].filter((x) => x[1]);
      box.innerHTML = `${sure("I'm sure now")}<h2 class="q" tabindex="-1">Here's what I'll look for. Right?</h2><ul class="brief">${d.points.map((p) => `<li>${I("check")}<span>${esc(p)}</span></li>`).join("")}</ul>
        <p class="faint small" style="margin-bottom:8px">Job titles I'll search</p><div class="roles">${d.roles.map((x) => `<span class="chip">${esc(x)}</span>`).join("")}</div>
        ${terms.length ? `<p class="faint small" style="margin-bottom:8px">What I'll write on forms</p><div class="roles">${terms.map(([k, v]) => `<span class="chip">${k}: ${esc(v)}</span>`).join("")}</div>` : ""}
        <div class="row"><button class="btn primary lg" id="goalOk">Yes, look for these</button></div>
        <div class="ask" style="margin-top:22px"><input class="input" id="talkText" placeholder="Not quite? Tell me what to change" aria-label="What should change"><button class="btn" id="talkSend">Change it</button></div>`;
    } else {
      const q = r.question;
      box.innerHTML = `${sure(r.asked ? "How sure I am about what you want" : "Let's find out")}<h2 class="q" tabindex="-1">${esc(q.text)}</h2><div class="answers" data-several="${q.several ? 1 : ""}">${q.options.map((o) => `<button aria-pressed="false" data-ans="${esc(o)}">${esc(o)}</button>`).join("")}</div>
        <div class="ask"><input class="input" id="talkText" placeholder="${q.several ? "Pick any, or type your own" : "Or type your own answer"}" aria-label="Your answer"><button class="btn primary" id="talkSend">Next</button></div>
        <div class="row" style="margin-top:12px">${r.asked ? '<button class="btn ghost sm" id="talkBack">Back</button>' : ""}<button class="btn ghost sm" id="talkSkip">No preference</button></div>`;
    }
    $(".q", box).focus({ preventScroll: true });
  }
  const chosen = () => [...$$("#talk [aria-pressed=true]").map((x) => x.dataset.ans), $("#talkText")?.value.trim()].filter(Boolean).join(", ");

  const chanBox = () => { $("#chanBox").hidden = !$('[data-board="telegram"]').checked; };
  function online() {
    $("#brainBody").innerHTML = `<ol class="how"><li>Open Groq and sign in with Google. It's free, no card needed.<br>${link("https://console.groq.com/keys", "Open Groq", "btn sm")}</li><li>Press <b>Create API Key</b>, give it any name, and copy it.</li><li>Paste it here.</li></ol>
      <div class="ask"><input class="input" id="aiKey" type="password" autocomplete="off" placeholder="gsk_…  (or an NVIDIA key, nvapi-…)" aria-label="API key"><button class="btn primary" id="saveAi">${done("brain") ? "Add this key" : "Connect"}</button></div>`;
  }
  async function local() {
    const box = $("#brainBody"); box.innerHTML = `<div class="result busy"><span class="spinner"></span><span>Looking for an AI on this computer…</span></div>`;
    const r = await api("/api/setup/local-ai").catch(() => ({ found: [] })); if (step !== "brain") return;
    const opts = r.found.flatMap((x) => x.models.map((m) => `<option value="${esc(JSON.stringify([x.url, m]))}">${esc(m)} (${esc(x.name)})</option>`));
    box.innerHTML = opts.length ? `<div class="ask"><select class="select" id="localPick" style="flex:1;height:48px" aria-label="Model">${opts.join("")}</select><button class="btn primary" id="saveLocal">Use this one</button></div><p class="faint small" style="margin-top:10px;max-width:640px">The first answer can take a few minutes while the model loads. Small models make more mistakes.</p>`
      : `<ol class="how"><li>Install Ollama.<br>${link("https://ollama.com/download", "Get Ollama", "btn sm")}</li><li>Open a terminal and run this. It downloads about 5 GB.<div class="path"><code>ollama pull qwen3:8b</code><button class="btn sm" data-copy="ollama pull qwen3:8b">Copy</button></div></li></ol><button class="btn primary lg" id="findLocal">Look again</button>`;
  }

  async function cloudDraw(check) {
    let c; try { c = await api("/api/setup/cloud" + (check ? "?check=true" : ""), { quiet: true }); } catch (e) { $("#cloudBody") && ($("#cloudBody").innerHTML = ""); return say(e.message, "bad"); }
    const box = $("#cloudBody"); if (!box || step !== "cloud") return;
    const log = c.log.length ? `<details ${c.error ? "open" : ""}><summary class="link" style="margin-top:14px">Details</summary><div class="log">${esc(c.log.slice(-25).join("\n"))}</div></details>` : "";
    if (c.done) { box.innerHTML = `<p style="max-width:640px">The cloud is running. <b>Close the black JobKite window and start the app again</b> so your laptop connects to it.</p>${log}`; return say("Deployed.", "good"); }
    if (c.running) { box.innerHTML = `<div class="result busy"><span class="spinner"></span><span>${c.running === "login" ? "Cloudflare opened in your browser. Press Allow there." : `Putting it in the cloud… step ${c.step || 1} of 6. This takes a few minutes.`}</span></div>${log}`; await sleep(2000); return step === "cloud" && cloudDraw(false); }
    if (c.error) { lastError = c.error + " " + c.log.slice(-3).join(" ").slice(0, 400); say(c.error, "bad"); }
    if (!check && !c.error) return cloudDraw(true);   // a step just ended: ask again who is signed in
    const row = (ok, text, act) => `<div class="site"><span class="chip ${ok ? "good" : ""}">${ok ? I("check", "sm") + " Ready" : "To do"}</span><span>${text}</span><span class="sp"></span>${ok ? "" : act}</div>`;
    const tg = !c.needs.includes("telegram"), ai = !c.needs.includes("online_ai"), signed = !!c.signed_in, all = tg && ai && c.node && signed;
    box.innerHTML = row(tg, "Telegram connected", '<button class="btn sm" data-go="telegram">Connect</button>') + row(ai, "An online AI key (the cloud can't reach an AI on your laptop)", '<button class="btn sm" data-go="brain">Add key</button>')
      + row(c.node, "Node.js installed", link("https://nodejs.org/en/download", "Get Node.js", "btn sm")) + row(signed, "Signed in to a free Cloudflare account", c.node ? '<button class="btn sm" data-cloud="login">Sign in</button>' : "")
      + `<div class="row" style="margin-top:18px"><button class="btn primary lg" data-cloud="deploy" ${all ? "" : "disabled"}>Put it in the cloud</button><button class="btn" id="cloudAgain">Check again</button></div><p class="faint small" style="margin-top:12px;max-width:640px">This creates one program and one database in your own Cloudflare account and stores your AI key and bot token there, encrypted.</p>${log}`;
  }

  /* ---------------------------------------------------------------- moving around */
  function go(k) {
    if (k in STEPS && !open(k)) k = S?.account ? nextStep() : "wake";
    if (k === "review" && !draft) k = "resume";
    step = k === "review" ? "resume" : k; lastError = "";
    history.replaceState(null, "", "#" + step); show(); V[k](); window.scrollTo({ top: 0 });
  }

  async function readResume(file, about) {
    const drop = $("#drop"); drop.classList.add("busy"); say("Reading… this takes about 20 seconds.", "busy");
    try {
      const fd = new FormData(); if (file) fd.append("file", file); fd.append("about", about || "");
      draft = await api("/api/onboarding/resume", { method: "POST", body: fd }); go("review");
    } catch (e) { say(e.message, "bad"); } finally { drop.classList.remove("busy"); }
  }
  async function saveMe(btn) {
    const v = (id) => $("#r_" + id).value.trim(), list = (id) => v(id).split(",").map((x) => x.trim()).filter(Boolean), pr = draft.profile, p = pr.personal, s = { ...draft.prefs };
    if (!v("full_name") || !v("email")) return say("Your name and email are needed for applications.", "bad");
    const renamed = v("full_name") !== p.full_name;
    for (const k of ["full_name", "email", "phone", "city"]) p[k] = v(k);
    if (renamed || !p.first_name) { const w = p.full_name.split(/\s+/); p.first_name = w[0]; p.last_name = w.slice(1).join(" "); }
    pr.job_preferences = { ...(pr.job_preferences || {}), graduation_year: v("passout_year"), authorized_to_work_in_india: v("visa"), requires_visa_sponsorship: v("visa") === "Yes" ? "No" : v("visa") === "No" ? "Yes" : "", nothing_to_declare: $("#r_clean").checked ? "Yes" : "" };
    Object.assign(s, { skills: list("skills"), passout_year: Number(v("passout_year")) || new Date().getFullYear() });
    await busy(btn, "Saving…", async () => { await api("/api/onboarding/save", { json: { profile: pr, prefs: s } }); await api("/api/me", { quiet: true }); await lit("resume", null, "Saved."); });
  }
  async function checkLogins(btn) {
    const sites = Object.entries(S.platforms).filter(([, x]) => x.on && x.login).map(([b]) => b);
    await busy(btn, "Asking each site…", async () => {
      const r = await FP.toExtension({ type: "jf-login-check", sites }, 40000);
      if (!r) throw new Error("Chrome is running an older copy of the extension. Press its reload arrow in chrome://extensions, then refresh this page.");
      const st = await api("/api/setup/logins", { json: { extension: r.version, logins: r.logins } });
      const out = sites.filter((b) => r.logins[b] === false).map((b) => BOARD[b]), quiet = sites.filter((b) => r.logins[b] === null && !st.platforms[b].ok);
      if (st.parts.hands >= 1) return lit("hands", st, "All signed in.");
      S = st; quiet.forEach((b) => { S.platforms[b].asked = true; }); show(); V.hands();
      say(out.length ? `Sign in to ${out.join(", ")} in this Chrome, then check again.` : "Some sites don't tell. If you're signed in there, press “I'm signed in”.", out.length ? "bad" : "");
    });
  }

  document.addEventListener("click", async (e) => {
    const b = e.target.closest("button"); if (!b) return; const id = b.id, d = b.dataset;
    if (d.go) return go(d.go);
    if (id === "aiHelp") { try { await navigator.clipboard.writeText(prompt()); toast("Copied. Paste it into ChatGPT, Claude or Gemini.", { kind: "good" }); } catch { toast("Couldn't copy", { kind: "bad" }); } return; }
    if (id === "later") { const rest = ORDER.slice(ORDER.indexOf(step) + 1).find((k) => !done(k)); return go(rest || "finish"); }
    if (id === "wake") { if (!$("#agree").checked) return say("Please tick the box first.", "bad"); return busy(b, "Getting ready…", async () => { await api("/api/auth/start-local", { json: { consent: true } }); S = await api("/api/setup"); go(S.ready ? "finish" : "brain"); }); }
    if (d.brain) { $$("[data-brain]").forEach((x) => x.classList.toggle("on", x === b)); say(""); return d.brain === "local" ? local() : online(); }
    if (id === "findLocal") return local();
    if (id === "saveAi") { const key = $("#aiKey").value.trim(); if (!key) return say("Paste the key first.", "bad"); return busy(b, "Asking the AI if it's there…", async () => { const r = await api("/api/setup/brain", { json: { key } }); await lit("brain", r, `${r.name} answered. It's connected.`); }); }
    if (id === "saveLocal") { const [url, model] = JSON.parse($("#localPick").value); return busy(b, "Waking the model up… the first time can take a few minutes.", async () => { const r = await api("/api/setup/brain", { json: { url, model } }); await lit("brain", r, `${r.name} answered. It's connected.`); }); }
    if (id === "readAbout") { const t = $("#about").value.trim(); return t.length < 30 ? say("Write a little more: your degree, skills and the job you want.", "bad") : readResume(null, t); }
    if (id === "otherResume") { draft = null; return go("resume"); }
    if (id === "saveMe") return saveMe(b);
    if (d.ans) { const many = b.parentElement.dataset.several; if (!many) $$("#talk [data-ans]").forEach((x) => x.setAttribute("aria-pressed", "false")); b.setAttribute("aria-pressed", String(b.getAttribute("aria-pressed") !== "true")); if (!many) return talk("answer", chosen()); return; }
    if (id === "talkSend") { const t = chosen(); return t ? talk("answer", t) : say("Pick or type an answer first.", "bad"); }
    if (id === "talkSkip") return talk("answer", "No preference");
    if (id === "talkBack") return talk("back");
    if (id === "talkRetry") return talk("start");
    if (id === "goalYes" || id === "goalAgain") { V.goal.sure = true; return V.goal(); }
    if (id === "goalOk") return busy(b, "Building your search…", async () => { const r = await api("/api/setup/interview", { json: { action: "accept" } }); await lit("goal", r.state, "Your search is ready."); });
    if (id === "savePlat") { const on = $$("[data-board]").filter((x) => x.checked).map((x) => x.dataset.board); return busy(b, "Saving…", async () => { const st = await api("/api/setup/platforms", { json: { on, telegram_channels: $("#chans").value.split(",").map((x) => x.trim()).filter(Boolean) } }); await lit("platforms", st, "Got it. Looking there."); }); }
    if (id === "recheck") { sessionStorage.setItem("fp.extTry", "1"); return location.reload(); }   // the extension only joins pages opened after it was loaded
    if (id === "checkLogins") return checkLogins(b);
    if (d.told) return busy(b, "Saving…", async () => { const asked = Object.entries(S.platforms).filter(([, x]) => x.asked).map(([k]) => k); const st = await api("/api/setup/logins", { json: { how: "told", logins: { [d.told]: true } } }); asked.forEach((k) => { st.platforms[k].asked = true; }); S = st; show(); if (done("hands")) return lit("hands", st, "Ready."); V.hands(); });
    if (id === "saveGmail") return busy(b, "Signing in to Gmail once to test it…", async () => { const st = await api("/api/setup/gmail", { json: { address: $("#gAddr").value, password: $("#gPass").value } }); await lit("gmail", st, "Gmail works. No email was sent."); });
    if (id === "saveTg") return busy(b, "Asking Telegram…", async () => {
      const r = await api("/api/setup/telegram", { json: { token: $("#tgTok").value } });
      $("#tgNext").innerHTML = `<div class="notice info" style="margin-top:16px;max-width:640px">${I("bell")}<div class="grow"><b>Last thing:</b> open @${esc(r.bot)} and press <b>Start</b>.</div>${link(r.link, "Open my bot", "btn sm primary")}</div>`; say("Waiting for you to press Start…", "busy");
      for (let i = 0; i < 200 && step === "telegram"; i++) { await sleep(3000); const t = await api("/api/telegram", { quiet: true }).catch(() => ({})); if (t.connected) return lit("telegram", null, "Connected. Check your phone."); }
      if (step === "telegram") throw new Error("Nothing arrived from Telegram. Press Connect and try again.");
    });
    if (d.cloud) return busy(b, "Starting…", async () => { await api("/api/setup/cloud", { json: { action: d.cloud } }); say(""); cloudDraw(false); });
    if (id === "cloudAgain") { say(""); return V.cloud(); }
  });
  document.addEventListener("change", (e) => { if (e.target.id === "pdf" && e.target.files[0]) readResume(e.target.files[0]); if (e.target.dataset?.board === "telegram") chanBox(); });
  document.addEventListener("keydown", (e) => { if (e.key === "Enter" && e.target.matches(".ask .input")) { e.preventDefault(); e.target.closest(".ask").querySelector(".btn.primary").click(); } });
  for (const ev of ["dragover", "dragleave", "drop"]) document.addEventListener(ev, (e) => { const d = e.target.closest?.("#drop"); if (ev !== "dragleave") e.preventDefault(); if (!d) return; d.classList.toggle("over", ev === "dragover"); if (ev === "drop") { const f = e.dataTransfer.files[0]; if (f) readResume(f); } });

  (async () => {
    try {
      const a = await api("/api/auth/setup", { quiet: true });
      if (!a.account) { S = { ...a, account: false, parts: {} }; show(); return V.wake(); }
      S = await api("/api/setup");
      if (FP.hasExtension() && S.extension !== document.documentElement.dataset.jobfinderExtension) S = await api("/api/setup/logins", { json: { extension: document.documentElement.dataset.jobfinderExtension } });
      const want = location.hash.slice(1); go(want in STEPS && open(want) ? want : nextStep() || "finish");
      if (sessionStorage.getItem("fp.extTry")) { sessionStorage.removeItem("fp.extTry"); if (step === "hands" && !FP.hasExtension()) say("I can't see the extension yet. Check that it's switched on in chrome://extensions, and that this is the same Chrome.", "bad"); }
    } catch (e) { work.innerHTML = `<section><h1>I can't reach the app</h1><p class="lead">${esc(e.message)}</p><button class="btn primary lg" onclick="location.reload()">Try again</button></section>`; }
  })();
})();

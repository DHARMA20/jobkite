/* HELP: how to use it, the prompt that lets an AI set it up on any computer, a check of this one, shortcuts, and short answers. */
(() => {
  const { $, $$, esc, I, api, toast } = FP;
  const REPO = "https://github.com/Rugvedrc/jobkite";
  /* the same text as in README.md and docs/SETUP_WITH_AI.md (tests/test_docs.py compares them) */
  FP.SETUP_PROMPT = `Set up JobKite on this computer for me and stay with me until it runs.
JobKite is a free, open-source job search app that runs on my own computer: ${REPO}

1. Read docs/SETUP_WITH_AI.md in that repository and follow it step by step. If the folder isn't on this computer yet, download it first.
2. Do everything you can do yourself. When only I can do something (make a free key, sign in, choose my resume), tell me exactly where to click, one step at a time, and wait for me.
3. Never ask me to paste a key, a password or a token into this chat. I type those only into the JobKite page.
4. Leave automatic applying switched off.
5. If something fails, read the error, fix the cause and run the check again. Don't stop at the first problem.
6. When it runs, open it in my browser and explain in three short lines how I use it.`;

  const KEYS = [["Next new job, keep it", "→"], ["Not for me", "←"], ["Decide later", "↓"], ["I applied", "A"], ["Open the job", "Enter"], ["Undo", "Z"], ["Search anything", "Ctrl K"], ["Search the job list", "/"], ["Down and up the list", "J K"], ["Put on the shortlist", "S"]];
  const QA = [
    ["Does it work while my computer is off?", `Only with the optional cloud part, which is free and runs in your own Cloudflare account. Without it, JobKite reads jobs while it is open and catches up on up to 7 days when you start it again. <a class="link" href="/setup#cloud">Set up the cloud part</a>`],
    ["Will it apply to jobs without asking me?", "No, unless you switch that on under Applying. Until then it fills forms and you decide."],
    ["Why was a job dropped?", `Every dropped job keeps its reason. <a class="link" href="#/jobs/dropped">Look at them</a>, and if the reason is wrong, change <a class="link" href="#/settings/search">what you're looking for</a>.`],
    ["“The AI is resting”: what now?", `The free daily limit of your key is used up. It goes on by itself later. A second free key (<a class="link" href="#/settings/keys">Settings, Keys</a>) makes that rare.`],
    ["The extension stopped doing anything", "Chrome doesn't update it by itself. Open <code>chrome://extensions</code>, press the round arrow on JobKite, then refresh this page."],
    ["Can a job site block my account?", "Job sites don't allow automatic applying in their terms and can limit accounts that do it. Filling the form and pressing Submit yourself is the safe way. If you do apply automatically, keep the numbers small."],
    ["Where is my data?", `In the <code>users</code> folder on this computer. Your resume and the job posts go to the AI you connected, nowhere else. <a class="link" href="#/settings/data">Download it all</a>`],
  ];

  /* the technical check, in words that say what to do */
  const CHECK = {
    python_deps: ["Program files", "All there", "Something is missing. Close JobKite and start it with <code>start.bat</code> (Windows) or <code>./start.sh</code>: it installs what is missing."],
    system_power: ["Working", "On", "Paused. Press <b>Turn on</b> at the top."],
    disk_free: ["Disk space", "Enough", "Less than 2 GB free. Make some room."],
    chrome_binary: ["Chrome", "Found", "Not found. Install Google Chrome: it is needed for applying."],
    extension_manifest: ["Extension files", "Fine", "Damaged. Download JobKite again (keep your <code>users</code> folder)."],
    user_account: ["Account", "Fine", 'Not set up yet. <a class="link" href="/setup">Start the setup</a>'],
    profile_and_resume: ["Profile and resume", "Complete", 'Something is missing. <a class="link" href="#/profile">Open your profile</a>'],
    local_cache_size: ["Saved jobs", "Fine", "Many jobs are stored. Old ones are packed away by themselves every 6 hours."],
    runner_chrome_profile: ["Company sites", "Ready", "Not used yet. It gets ready at the first application on a company's own site."],
    ai_keys: ["The AI", "Connected", 'No key. Without one no job can be checked. <a class="link" href="/setup#brain">Connect an AI</a>'],
    messaging_keys: ["Telegram and Gmail", "Connected", 'One of them isn\'t connected. Both are optional. <a class="link" href="/setup">Set them up</a>'],
    cloud_config: ["Cloud", "Connected", "Not set up, so it works only while this computer is on. That's fine."],
    cloud_health: ["Cloud answers", "Yes", "It doesn't answer right now."],
  };
  const CALM = new Set(["cloud_config", "messaging_keys", "runner_chrome_profile"]);   // optional parts: grey, not amber
  let root, report = null, io = null;
  const cp = async (text, ok) => ((await FP.copy(text)) ? toast(ok, { kind: "good" }) : toast("Couldn't copy. Select the text and press Ctrl C.", { kind: "bad" }));
  async function check() {
    const box = $("#checks", root), b = $("#runCheck", root); if (!box) return; b?.classList.add("busy");
    try {
      report = await api("/api/doctor", { quiet: true }); const ext = document.documentElement.dataset.jobfinderExtension;
      const rows = report.checks.map((c) => { const [name, ok, bad] = CHECK[c.name] || [c.name, "Fine", esc(c.detail)]; return [c.status === "ok" ? "ok" : CALM.has(c.name) ? "idle" : c.status === "fail" ? "bad" : "warn", name, c.status === "ok" ? ok : bad]; });
      if ((FP.data.me || {}).demo) rows.forEach((r) => { if (r[0] !== "ok") { r[0] = "idle"; r[2] = "Not needed in the demo."; } });
      rows.splice(4, 0, [ext ? "ok" : (FP.data.me || {}).demo ? "idle" : "warn", "Chrome extension", ext ? `On (version ${esc(ext)})` : 'Not on in this browser. <a class="link" href="/setup#hands">Add it</a>']);
      box.innerHTML = rows.map(([d, a, t]) => `<div><span class="dot ${d}"></span><b>${a}</b><span>${t}</span></div>`).join("");
    } catch (e) { box.innerHTML = `<div><span class="dot bad"></span><b>The app</b><span>${esc(e.message)}</span></div>`; } finally { b?.classList.remove("busy"); }
  }
  /* what an AI needs to help, and nothing that says who you are: states and versions only */
  async function problem() {
    if (!report) await check(); const live = await api("/api/live", { quiet: true }).catch(() => null), sys = live?.system || {};
    const parts = Object.entries(sys.parts || {}).map(([k, v]) => `- ${k}: ${v?.state || v?.status || "?"}${v?.note ? ` (${v.note})` : ""}`);
    return `I use JobKite (${REPO}), a job search app that runs on my own computer. Something isn't working. Help me fix it.

What I was doing: (write one line here)
What happened instead: (write one line here)

Check of this computer:
${(report?.checks || []).map((c) => `- ${c.name}: ${c.status}${c.status === "ok" ? "" : ` (${c.detail})`}`).join("\n")}
- chrome_extension: ${document.documentElement.dataset.jobfinderExtension || "not on in this browser"}
- browser: ${(navigator.userAgent.match(/(Edg|OPR|Chrome|Firefox|Version)\/[\d.]+/) || ["?"])[0]}
- system: ${navigator.userAgentData?.platform || navigator.platform}
${parts.length ? `\nParts right now:\n${parts.join("\n")}\n` : ""}
The project's own notes are in README.md (Troubleshooting) and AGENTS.md. Start with the most likely cause and give me one step at a time. Never ask me for a key, a password or a token.`;
  }

  FP.views.help = {
    mount(el, params) {
      root = document.createElement("div"); root.className = "guide"; el.innerHTML = ""; el.appendChild(root); const demo = (FP.data.me || {}).demo;
      const NAV = [["use", "How to use it"], ["prompt", "Let an AI set it up"], ["check", "Is everything working?"], ["keys", "Shortcuts"], ["qa", "Good to know"]];
      root.innerHTML = `<div class="page-head"><div><h1>Help</h1><p>How to use it, how to set it up anywhere, and what to do when it's stuck.</p></div></div>
      <div class="settings"><nav class="snav" aria-label="Help">${NAV.map(([k, l]) => `<a href="#/help/${k}">${l}</a>`).join("")}</nav><div>
      <section class="card" id="h-use"><h2>How to use it</h2><ol class="do">
        <li><b>It reads the job sites</b>Every few minutes while JobKite is open. Can't wait? Press <i>Find new jobs</i>. Most posts are dropped, each with a reason.</li>
        <li><b>You go through the new ones</b>What is left waits as kites in your sky. <a class="link" href="#/review">Review them</a> one at a time: <i>Not for me</i> cuts the string, <i>Keep</i> puts the job on your shortlist.</li>
        <li><b>You apply</b>Open the job and the extension fills the form, or press <i>Apply for me</i>. It writes only what is in <a class="link" href="#/profile">your profile</a> and asks you when it doesn't know.</li>
        <li><b>You say what happened</b>Under <a class="link" href="#/jobs/applied">Applied</a>, mark an interview, an offer or a no. That's how you see what works.</li></ol></section>
      <section class="card" id="h-prompt"><div class="card-head"><div><h2>Let an AI set it up</h2><p class="sub">On another computer, or for a friend. Paste this into Claude Code, Codex, Cursor, Gemini CLI or any AI that can use a computer. It installs everything and tells you the few clicks only you can make.</p></div><button class="btn primary" id="copyPrompt">${I("copy")} Copy the prompt</button></div>
        <pre class="prompt" tabindex="0" id="promptText">${esc(FP.SETUP_PROMPT)}</pre><p class="small muted" style="margin-top:12px">Does your AI only chat? Then it guides you instead: the steps are in <a class="link" href="${REPO}#set-it-up" target="_blank" rel="noopener">the setup guide</a>.</p></section>
      <section class="card" id="h-check"><div class="card-head"><div><h2>Is everything working?</h2><p class="sub">Checks this computer. Nothing is sent anywhere.</p></div><button class="btn" id="runCheck">${I("refresh", "sm")} Check again</button></div>
        <div class="checks" id="checks"><div><span class="spinner"></span><b>Checking</b><span></span></div></div>
        <div class="row" style="margin-top:16px"><button class="btn" id="copyProblem">${I("sparkle")} Copy a report for an AI</button><span class="small muted">Versions and states only: no name, no key, no resume.</span></div></section>
      <section class="card" id="h-keys"><h2>Shortcuts</h2><div class="keys">${KEYS.map(([t, k]) => `<div><span>${t}</span><span>${k.split(" ").map((x) => `<span class="kbd">${x}</span>`).join(" ")}</span></div>`).join("")}</div></section>
      <section class="card" id="h-qa"><h2>Good to know</h2><div class="qa">${QA.map(([q, a]) => `<details><summary>${q}</summary><p>${a}</p></details>`).join("")}</div></section>
      <p class="muted center" style="margin-top:26px">JobKite is free and open source. <a class="link" href="${REPO}" target="_blank" rel="noopener">See the code</a>${demo ? "" : ` · <a class="link" href="${REPO}/issues" target="_blank" rel="noopener">Report a problem</a>`}</p></div></div>`;
      const go = (id) => $("#h-" + id, root)?.scrollIntoView({ block: "start" });
      io = new IntersectionObserver((xs) => { const x = xs.find((e) => e.isIntersecting); if (x) $$(".snav a", root).forEach((a) => a.classList.toggle("on", a.getAttribute("href").endsWith("/" + x.target.id.slice(2)))); }, { rootMargin: "-15% 0px -70% 0px" }); $$("section", root).forEach((s) => io.observe(s));
      $("#copyPrompt", root).onclick = (e) => { cp(FP.SETUP_PROMPT, "Copied. Paste it into your AI."); const b = e.currentTarget; b.innerHTML = `${I("check")} Copied`; setTimeout(() => { b.innerHTML = `${I("copy")} Copy the prompt`; }, 2200); };
      $("#runCheck", root).onclick = check; $("#copyProblem", root).onclick = async () => cp(await problem(), "Copied. Paste it into any AI and fill in the two lines.");
      check(); if (params?.[0]) requestAnimationFrame(() => go(params[0]));
    },
    unmount() { io?.disconnect(); io = null; },
    update(params) { if (params?.[0]) $("#h-" + params[0], root)?.scrollIntoView({ behavior: "smooth", block: "start" }); },
  };
})();

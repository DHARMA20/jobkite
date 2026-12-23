/* Shared pieces: a confirm window, copy buttons, "you asked / the post says", and the post itself with the AI's quote marked. */
(() => {
  const { $, esc, I, toast } = FP;
  FP.confirm = ({ title, text = "", ok = "OK", cancel = "Cancel", danger = false }) => new Promise((resolve) => {
    const d = document.createElement("dialog"); d.className = "modal confirm";
    d.innerHTML = `<form method="dialog" class="modal-body"><h2>${esc(title)}</h2><p class="muted">${esc(text)}</p><div class="row"><button class="btn" value="no">${esc(cancel)}</button><button class="btn ${danger ? "danger" : "primary"}" value="yes" autofocus>${esc(ok)}</button></div></form>`;
    document.body.appendChild(d); d.addEventListener("close", () => { resolve(d.returnValue === "yes"); d.remove(); });
    d.addEventListener("click", (e) => { if (e.target === d) d.close("no"); }); d.showModal();
  });
  FP.copy = async (text) => {
    try { await navigator.clipboard.writeText(text); return true; } catch {}
    const t = document.createElement("textarea"); t.value = text; t.style.cssText = "position:fixed;opacity:0"; document.body.appendChild(t); t.select();   // no clipboard permission (http on another machine)
    const ok = document.execCommand("copy"); t.remove(); return ok;
  };
  document.addEventListener("click", async (e) => {
    const c = e.target.closest("[data-copy]"); if (!c) return;
    (await FP.copy(c.dataset.copy)) ? toast("Copied", { kind: "good", ms: 1400 }) : toast("Couldn't copy", { kind: "bad" });
  });

  /* ---------------------------------------------------------------- one job, the same everywhere */
  FP.company = (j) => j.employer || j.company || "Company not shown";
  const told = (v) => v && !/^\s*(not |n\/a|na$|none|-$|undisclosed)/i.test(v);
  FP.metaLine = (j, skip = []) => [[j.location, "pin", "place"], [told(j.experience) ? j.experience : "", "briefcase", "level"], [told(j.salary) ? j.salary : "", "star", "pay"], [FP.postedLabel(j), "clock", "when"], [j.source, "globe", "source"]]
    .filter(([x, , k]) => x && !skip.includes(k)).map(([x, i]) => `<span>${I(i, "sm")}${esc(x)}</span>`).join("");

  /* Every point of your search next to what this job says. A tick = the post states it and it fits. A dash = the post doesn't say, so ask. */
  const yrs = (y) => (y < 1 ? `${Math.round(y * 12)} months` : `${+(+y).toFixed(1)} year${+y === 1 ? "" : "s"}`);
  const TYPE = { full_time: "Full-time", internship: "Internship", contract: "Contract", part_time: "Part-time", freelance: "Freelance" };
  FP.asks = (j) => {
    const b = ((FP.data.me || {}).prefs || {}).brief || {}; if (!(b.roles || []).length) return "";
    const lo = b.min_years || 0, hi = Math.ceil(b.max_years || 0), loc = String(j.location || ""), low = loc.toLowerCase(), cities = b.cities || [], remote = /remote|work from home|wfh|anywhere/.test(low);
    const level = j.ai_freshers ? "Beginners welcome" : typeof j.ai_years === "number" ? (j.ai_years ? `Asks for ${yrs(j.ai_years)} or more` : "No experience needed") : "";
    const rows = [
      ["Level", level, (b.max_years || 0) < 1 ? "no experience" : lo ? `${lo} to ${hi} years` : `up to ${hi} years`, !!level],
      ["Place", loc, [...cities.slice(0, 3), ...(cities.length > 3 ? [`${cities.length - 3} more`] : []), ...(b.remote === "no" ? [] : ["remote"])].join(", ") || "anywhere", remote || (loc && (!cities.length || cities.some((c) => low.includes(c.toLowerCase()))))],
      ["Pay", told(j.salary) ? j.salary : "", b.min_pay_lpa ? `${b.min_pay_lpa} LPA or more` : "", told(j.salary)],
      ["Type", TYPE[j.ai_employment] || "", (b.types || []).map((t) => (TYPE[t] || t).toLowerCase()).join(", "), !!TYPE[j.ai_employment]],
    ];
    return `<ul class="asks" aria-label="What you asked for and what the post says">${rows.map(([k, says, asked, ok]) => `<li class="${ok ? "" : "unk"}">${I(ok ? "check" : "minus")}<span>${k}</span><b>${esc(says || "The post doesn't say")}${asked ? `<small>You asked for ${esc(asked)}</small>` : ""}</b></li>`).join("")}</ul>`;
  };

  /* The post, readable: headings bold, bullets hanging, and the sentence the AI relied on marked, so you can check it yourself. */
  const rx = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"), A = "\u0001", Z = "\u0002";
  FP.postHtml = (j) => {
    let text = String(j.description || (j.lazy_description ? "Loading the full post…" : "This post has no text.")).replace(/[\u0001\u0002]/g, "");
    const q = String(j.ai_evidence || "").replace(/^[\s"'“”.…-]+|[\s"'“”.…-]+$/g, "").split(/\s+/).filter(Boolean);
    for (const k of [q.length, 8, 5]) { if (q.length < 2 || k > q.length) continue; const m = new RegExp(q.slice(0, k).map(rx).join("[\\s*•-]+"), "i").exec(text); if (m) { text = text.slice(0, m.index) + A + m[0] + Z + text.slice(m.index + m[0].length); break; } }
    const lines = text.split(/\n/).map((x) => x.trim()), out = []; let open = false, gap = true;
    lines.forEach((line, i) => {
      if (!line) { if (!gap) out.push('<div class="gap"></div>'); gap = true; return; } gap = false;
      const b = /^[-•*·▪●–]\s+/.exec(line), next = lines.slice(i + 1).find(Boolean) || "", bare = line.replace(/[\u0001\u0002]/g, ""), head = !b && bare.length < 64 && !/[.!?;,]$/.test(bare) && (/:$/.test(bare) || /^[-•*·▪●–]\s+/.test(next));
      let h = (open ? "<mark>" : "") + esc(b ? line.slice(b[0].length) : line).replace(A, '<mark id="evidence" title="The AI relied on this line">').replace(Z, "</mark>");
      if (line.includes(A)) open = true; if (line.includes(Z)) open = false; if (open) h += "</mark>";
      out.push(b ? `<div class="li">${h}</div>` : head ? `<b class="hd">${h}</b>` : `<div>${h}</div>`);
    });
    return out.join("");
  };
  FP.loadPost = async (j) => {
    if (!j || !j.lazy_description || j._dl) return false; j._dl = true;
    try { const r = await FP.api(`/api/job/description?uid=${encodeURIComponent(j.uid)}`, { quiet: true }); j.description = r.description || ""; j.lazy_description = false; return true; } catch { return false; } finally { j._dl = false; }
  };
  /* a post with its own way to apply: say so, with the links and addresses ready to use */
  FP.instrHtml = (j) => {
    const x = j.apply_instructions; if (!x) return "";
    const links = (x.links || []).map((u) => `<li>${I("external")}<a class="v grow" href="${esc(/^https?:/i.test(u) ? u : "https://" + u)}" target="_blank" rel="noopener">${esc(u)}</a></li>`).join("");
    const emails = (x.emails || []).map((e) => `<li>${I("mail")}<a class="v grow" href="mailto:${esc(e)}${x.subject_line ? "?subject=" + encodeURIComponent(x.subject_line) : ""}">${esc(e)}</a><button class="btn ghost sm icon-only" data-copy="${esc(e)}" aria-label="Copy the address">${I("copy", "sm")}</button></li>`).join("");
    return `<div class="notice warn" style="margin-bottom:14px">${I("alert")}<div class="grow"><b>This post has its own way to apply</b><p style="margin-top:4px">${esc(x.summary || "")}</p>${x.subject_line ? `<p class="small">Subject line they want: <code>${esc(x.subject_line)}</code></p>` : ""}${links || emails ? `<ul class="contact-list" style="margin-top:8px">${links}${emails}</ul>` : ""}</div></div>`;
  };
  /* a handful of paper kites rising once, when the work is really done */
  FP.party = (host) => {
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) return; const box = document.createElement("div"); box.className = "party"; box.setAttribute("aria-hidden", "true");
    box.innerHTML = Array.from({ length: 16 }, (_, i) => `<span style="left:${3 + ((i * 37) % 94)}%;width:${26 + ((i * 13) % 34)}px;animation-delay:${(i % 8) * .13}s;--sway:${((i * 29) % 120) - 60}px;--turn:${((i * 47) % 70) - 35}deg">${FP.kiteSvg("party " + i)}</span>`).join("");
    document.body.appendChild(box); setTimeout(() => box.remove(), 5200);
  };
  /* what the AI said about the fit, in one line */
  FP.whyLine = (j) => j.ai_fit_reason || j.ai_reason || "It passed every point of your search.";
})();

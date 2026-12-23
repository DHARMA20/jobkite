/* The JobKite look: paper kites, the sky they fly in, and small optional sounds.
   Every company gets its own kite (pattern + two paper colours, always the same for the same name), so a kite you saw in the sky is the
   one you meet again in the list. The sky is not decoration: each kite is a job that fits you, bigger = better fit. */
(() => {
  const { $, $$, esc, store } = FP;
  const calm = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ---------------------------------------------------------------- one kite */
  const RANI = "#e8186d", HALDI = "#ffb51c", TOTA = "#16a565", SINDOOR = "#f4471f", NEEL = "#2b45d8", FIROZI = "#08a8bd", JAMUN = "#7b35b8", KORA = "#fff4de";
  const PAIRS = [[RANI, HALDI], [NEEL, HALDI], [SINDOOR, KORA], [TOTA, HALDI], [FIROZI, RANI], [NEEL, SINDOOR], [JAMUN, FIROZI], [HALDI, SINDOOR], [RANI, KORA], [TOTA, KORA], [NEEL, KORA], [SINDOOR, NEEL], [HALDI, JAMUN], [FIROZI, KORA], [JAMUN, HALDI], [HALDI, TOTA]];
  /* second colour, drawn inside the sail (top 50,4 · right 94,46 · bottom 50,98 · left 6,46) */
  const PATTERN = [
    '<path d="M50 4 94 46 50 98z"/>',                                                       // half and half
    '<path d="M50 4 94 46H50zM50 98 6 46h44z"/>',                                          // quarters
    '<path d="M50 98 28.5 72.6h43z"/>',                                                     // tip
    '<path d="M6 46h88L79.6 63H20.4z"/>',                                                  // belt
    '<circle cx="50" cy="47" r="17"/>',                                                     // moon
    '<path d="M50 24 73 46 50 73 27 46z"/>',                                               // inner diamond
    '<path d="M50 4 94 46H6z"/>',                                                          // crown
    '<circle cx="33" cy="45" r="8.5"/><circle cx="67" cy="45" r="8.5"/>',                  // eyes
    '<path d="M61 14.5 72 25 27.9 71.9 17.8 60zM80 32.6 94 46 50 98 39 85z"/>',            // slanted stripes
    '<path d="M50 4 64.7 18 50 32 35.3 18zM50 98 35 80.3 50 62.5 65 80.3z"/>',             // two small diamonds
  ];
  const hash = (s) => { let h = 2166136261; for (const c of String(s || "?").trim().toLowerCase()) h = Math.imul(h ^ c.codePointAt(0), 16777619); return h >>> 0; };
  const look = (name) => { const h = hash(name); return { pair: PAIRS[h % PAIRS.length], pat: PATTERN[(h >>> 8) % PATTERN.length] }; };
  function draw({ pair: [a, b], pat }) {
    return `<svg class="kite" viewBox="0 0 100 114" aria-hidden="true"><path d="M50 90 38 112h24z" fill="${b}"/><path d="M50 4 94 46 50 98 6 46z" fill="${a}"/><g fill="${b}">${pat}</g><path d="M50 4 94 46 50 98z" fill="#0b1233" opacity=".1"/><path d="M50 4v94M6 46Q50 13 94 46" fill="none" stroke="#0b1233" stroke-opacity=".36" stroke-width="2.4" stroke-linecap="round"/></svg>`;
  }
  FP.kiteSvg = (name) => draw(look(name));
  FP.avatar = (name, cls = "") => `<span class="avatar ${cls}">${FP.kiteSvg(name)}</span>`;
  const OWN = { pair: [RANI, HALDI], pat: PATTERN[1] };          // the JobKite kite itself
  FP.KITE = draw(OWN);

  /* ---------------------------------------------------------------- the time of day */
  FP.phase = (d = new Date()) => { const t = d.getHours() + d.getMinutes() / 60; return t >= 5 && t < 8 ? "dawn" : t >= 8 && t < 16.5 ? "day" : t >= 16.5 && t < 19 ? "dusk" : "night"; };
  const setPhase = () => { document.documentElement.dataset.phase = store.get("phase", null) || FP.phase(); };
  FP.setPhase = (p) => { store.set("phase", p); setPhase(); };
  setPhase(); setInterval(setPhase, 60000);

  /* ---------------------------------------------------------------- rooftops: flat roofs, water tanks, a clothes line. x, width, height */
  const FRONT = [[0, 92, 58], [92, 64, 84], [156, 118, 50], [274, 70, 72], [344, 128, 42], [472, 78, 66], [550, 104, 46], [654, 160, 74], [814, 88, 52], [902, 72, 90], [974, 124, 48], [1098, 82, 70], [1180, 110, 56], [1290, 66, 82], [1356, 144, 50]];
  const BACK = [[0, 60, 78], [60, 96, 104], [156, 54, 88], [210, 110, 116], [320, 70, 92], [390, 92, 124], [482, 60, 96], [542, 120, 108], [662, 64, 88], [726, 104, 100], [830, 74, 128], [904, 90, 94], [994, 66, 114], [1060, 116, 90], [1176, 72, 120], [1248, 98, 98], [1346, 60, 112], [1406, 94, 86]];
  const H = 140;
  function roofs(rows, extra) {
    let d = "", win = "";
    rows.forEach(([x, w, h], i) => {
      const y = H - h; d += `M${x} ${H}V${y}h${w}V${H}z`;
      if (i % 3 === 0) d += `M${x + 8} ${y}v-10h${Math.round(w * 0.34)}v10z`;                                                                 // stair room
      if (extra && i % 3 === 1) d += `M${x + w - 34} ${y}v-7h3v-3h-3v-13q0-4 4-4h16q4 0 4 4v13h-3v3h3v7h-3v-7h-18v7z`;                         // water tank on legs
      if (i % 4 === 2) d += `M${x + 14} ${y}v-26h1.6v26zM${x + 7} ${y - 25}h16v1.6h-16zM${x + 9.5} ${y - 19}h11v1.6h-11z`;                       // aerial
      if (extra) for (let k = 0; k < Math.floor(w / 26); k++) for (let r = 0; r < Math.floor(h / 26); r++) if ((i * 7 + k * 3 + r * 5) % 4 !== 1) win += `M${x + 10 + k * 25} ${y + 14 + r * 24}h9v11h-9z`;
    });
    return `<path class="wall" d="${d}"/>${win ? `<path class="win" d="${win}"/>` : ""}`;
  }
  const wrap = (cls, body) => `<svg class="roofs ${cls}" viewBox="0 0 1500 ${H}" preserveAspectRatio="xMidYMax slice" aria-hidden="true">${body}</svg>`;
  FP.roofs = () => wrap("back", roofs(BACK, false)) + wrap("front", roofs(FRONT, true));
  /* you, on the roof, seen from behind: one arm up with the strings, the reel in the other hand */
  const FLYER = '<svg class="flyer" viewBox="0 0 44 70" aria-hidden="true"><g class="reel"><path d="M6 41h12M6 38v6M18 38v6"/></g><path class="legs" d="M18 46 15.5 69M25 46l3.5 23"/><path class="shirt" d="M15 25q6.500-4 13 0l2 22q-8.500 3-17 0z"/><path class="arm" d="M27.500 27 36 13M16 27.500 11.500 39"/><circle class="head" cx="21.500" cy="15.500" r="6.700"/></svg>';
  const cloud = (c) => `<svg class="cloud ${c}" viewBox="0 0 200 70" aria-hidden="true"><path d="M30 70a26 26 0 0 1 3-52 38 38 0 0 1 70-6 30 30 0 0 1 48 12 23 23 0 0 1 16 46z"/></svg>`;
  FP.scene = () => `<div class="stars"></div><div class="orb"></div>${cloud("c1")}${cloud("c2")}${cloud("c3")}`;

  /* ---------------------------------------------------------------- the sky: kites on strings, held by the person on the roof */
  /* places in the order they are filled: x and y in % of the sky, s = how near (size) */
  const SLOTS = {
    wide: [[73, 27, 1], [58.5, 19, .92], [88, 22, .95], [64.500, 45, .8], [82, 47, .86], [94.500, 43, .7], [51.500, 39, .72], [79.500, 9, .6], [67.500, 7.500, .52], [96, 11, .52], [48.500, 12, .46], [90, 62, .56], [55, 58, .5], [74, 60, .5]],
    strip: [[63, 26, .8], [76, 22, .74], [88.500, 27, .8], [95.500, 12, .54], [69.500, 10, .5], [82, 8, .5], [57, 12, .46], [50, 24, .54], [44, 10, .44]],
    stripSlim: [[13, 27, .9], [31, 30, .8], [47, 26, .84], [22, 14, .5], [40, 13, .5], [56, 11, .46]],
    slim: [[52, 27, 1], [24, 24, .86], [80, 23, .9], [38, 47, .7], [68, 48, .74], [12, 46, .56], [90, 47, .56], [52, 8, .5]],
  };
  /* sky(host, {jobs, max, tags, onPick}) -> {set, cut, soar, stop}. Runs only while it is on screen and someone is there. */
  FP.sky = (host, opts = {}) => {
    host.classList.add("sky");
    host.innerHTML = `${FP.scene()}<svg class="strings" aria-hidden="true"></svg>${FP.roofs()}<div class="stand">${FLYER}</div><div class="kites"></div>`;
    const strings = $(".strings", host), layer = $(".kites", host), stand = $(".stand", host);
    let kites = [], W = 0, HH = 0, ax = 0, ay = 0, raf = 0, last = 0, wind = 0, gust = 0, visible = true, seen = performance.now(), dead = false;
    const now = () => performance.now();

    function measure() {
      const r = host.getBoundingClientRect(), s = stand.getBoundingClientRect(); W = r.width; HH = r.height;
      ax = s.left - r.left + s.width * 0.82; ay = s.top - r.top + s.height * 0.19;
      strings.setAttribute("viewBox", `0 0 ${W} ${HH}`); place();
    }
    function place() {
      const slots = W < 760 ? (opts.slots ? SLOTS.stripSlim : SLOTS.slim) : SLOTS[opts.slots || "wide"], base = W < 760 ? (opts.slots ? 44 : 62) : Math.min(104, 58 + W / 30);
      kites.filter((k) => !k.leaving).forEach((k, i) => { const [x, y, s] = slots[i % slots.length]; k.bx = (x / 100) * W; k.by = (y / 100) * HH; k.size = base * s * (k.job.ai_fit === "strong" ? 1 : .78); k.el.style.width = k.size + "px"; k.el.classList.toggle("tagged", !!opts.tags && i < opts.tags && W >= 760); });
    }
    function add(job, i) {
      const el = document.createElement("button"), path = document.createElementNS("http://www.w3.org/2000/svg", "path");
      el.className = "k"; el.type = "button"; el.tabIndex = -1; el.dataset.uid = job.uid;
      el.innerHTML = `${FP.kiteSvg(job.employer || job.company || job.title)}<span class="ktag"><b>${esc(job.title)}</b><i>${esc(job.employer || job.company || "")}</i></span>`;
      layer.appendChild(el); strings.appendChild(path);
      const h = hash(job.uid); kites.push({ job, uid: job.uid, el, sail: $(".kite", el), path, born: now() + (calm() ? -5000 : 140 + i * 110), p: (h % 628) / 100, q: ((h >>> 7) % 628) / 100, f: .55 + ((h >>> 3) % 100) / 260, x: 0, y: 0, vx: 0 });
    }
    function set(jobs) {
      const want = jobs.slice(0, host.clientWidth < 760 ? (opts.slots ? 6 : 8) : opts.max || 14), ids = new Set(want.map((j) => j.uid));
      kites.filter((k) => !ids.has(k.uid) && !k.leaving).forEach((k) => leave(k.uid, opts.slots ? "take" : "cut"));   // on the home page a job that went away is a cut kite; in the deck it became the card
      const have = new Set(kites.map((k) => k.uid)); let i = 0; want.forEach((j) => { if (!have.has(j.uid)) add(j, i++); });
      const order = new Map(want.map((j, n) => [j.uid, n])); kites.sort((a, b) => (order.get(a.uid) ?? 99) - (order.get(b.uid) ?? 99)); measure(); wake();
    }
    const leave = (uid, how) => { const k = kites.find((x) => x.uid === uid && !x.leaving); if (!k) return; k.leaving = how; k.left = now(); k.lx = k.x; k.ly = k.y; k.el.classList.add("leaving"); wake(); if (calm()) { k.el.remove(); k.path.remove(); kites = kites.filter((x) => x !== k); } };
    const cut = (uid) => leave(uid, "cut"), soar = (uid) => leave(uid, "soar");

    function frame(t) {
      raf = 0; if (dead) return;
      if (t - last < 22) { raf = requestAnimationFrame(frame); return; }      // about 40 pictures a second is smooth enough here
      const s = t / 1000; last = t; gust += (wind - gust) * .06; wind *= .96;
      for (const k of kites) {
        let e = 1, rot, x, y, tail = 1;
        if (t < k.born) { k.el.style.opacity = 0; k.path.setAttribute("d", ""); continue; }
        if (k.leaving) {
          const u = (t - k.left) / ({ cut: 1700, take: 320 }[k.leaving] || 1100);
          if (u >= 1) { k.el.remove(); k.path.remove(); k.gone = true; continue; }
          if (k.leaving === "cut") { x = k.lx + W * .34 * u * u + Math.sin(u * 9) * 22; y = k.ly - 30 * Math.sin(u * 3.1) + HH * .5 * u * u; rot = Math.sin(u * 11) * 34 + u * 120; tail = Math.max(0, 1 - u * 3.2); }
          else if (k.leaving === "take") { x = k.lx - 46 * u; y = k.ly + 26 * u; rot = -14 * u; tail = 1 - u; e = 1 - u * .5; }
          else { x = k.lx + 40 * u; y = k.ly - HH * 1.1 * u * u - 20 * u; rot = 12 * Math.sin(u * 5); }
          k.el.style.opacity = k.leaving === "take" ? 1 - u : u > .72 ? (1 - u) / .28 : 1;
        } else {
          const u = Math.min(1, (t - k.born) / 1500); e = 1 - Math.pow(1 - u, 3.4);
          const sx = Math.sin(s * k.f + k.p) * 9 + Math.sin(s * k.f * 2.3 + k.q) * 4 + gust * 26, sy = Math.cos(s * k.f * .8 + k.q) * 7 - Math.abs(gust) * 8;
          x = ax + (k.bx + sx - ax) * e; y = ay + (k.by + sy - ay) * (1 - Math.pow(1 - u, 2.4)); const dx = x - k.x; k.vx += (dx - k.vx) * .2;
          rot = Math.atan2(k.bx - ax, ay - k.by) * 24 + k.vx * 3.4 + Math.sin(s * k.f * 1.7 + k.p) * 4; k.el.style.opacity = Math.min(1, u * 4);
        }
        k.x = x; k.y = y; const h = k.size * 1.14;
        k.el.style.transform = `translate3d(${(x - k.size / 2).toFixed(1)}px,${(y - h * .42).toFixed(1)}px,0) scale(${(.35 + .65 * e).toFixed(3)})`; k.sail.style.transform = `rotate(${rot.toFixed(2)}deg)`;
        const ex = ax + (x - ax) * tail, ey = ay + (y - ay) * tail, sag = Math.min(60, Math.abs(ex - ax) * .16) + 12;
        k.path.setAttribute("d", tail ? `M${ax.toFixed(1)} ${ay.toFixed(1)}Q${((ax + ex) / 2 + (ex - ax) * .12).toFixed(1)} ${((ay + ey) / 2 + sag).toFixed(1)} ${ex.toFixed(1)} ${ey.toFixed(1)}` : "");
      }
      kites = kites.filter((k) => !k.gone);
      const settled = kites.every((k) => !k.leaving && t - k.born > 1600);
      if (calm() ? !settled : visible && !document.hidden && (t - seen < 40000 || !settled)) raf = requestAnimationFrame(frame);   // nobody there for 40 s: the sky rests (no heat for nothing)
    }
    function wake() { if (!raf && !dead) raf = requestAnimationFrame(frame); }
    const alive = () => { seen = now(); if (visible && !document.hidden) wake(); };
    const move = (e) => { if (e.movementX) wind = Math.max(-1, Math.min(1, wind + e.movementX * .012)); alive(); };
    const io = new IntersectionObserver(([x]) => { visible = x.isIntersecting; if (visible) alive(); }), ro = new ResizeObserver(() => { measure(); wake(); });
    io.observe(host); ro.observe(host); addEventListener("pointermove", move, { passive: true }); addEventListener("keydown", alive); document.addEventListener("visibilitychange", alive);
    layer.onclick = (e) => { const b = e.target.closest(".k"); if (b && opts.onPick) opts.onPick(b.dataset.uid, b); };
    set(opts.jobs || []);
    return { set, cut, soar, wake, stop() { dead = true; cancelAnimationFrame(raf); io.disconnect(); ro.disconnect(); removeEventListener("pointermove", move); removeEventListener("keydown", alive); document.removeEventListener("visibilitychange", alive); } };
  };

  /* ---------------------------------------------------------------- sounds: tiny, made here, off until you switch them on */
  let ac = null;
  const tone = (f, at, len, type = "sine", vol = .07, to = f) => { const o = ac.createOscillator(), g = ac.createGain(), t = ac.currentTime + at; o.type = type; o.frequency.setValueAtTime(f, t); o.frequency.exponentialRampToValueAtTime(to, t + len); g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(vol, t + .008); g.gain.exponentialRampToValueAtTime(.0001, t + len); o.connect(g).connect(ac.destination); o.start(t); o.stop(t + len + .02); };
  const snip = () => { const n = ac.sampleRate * .07, b = ac.createBuffer(1, n, ac.sampleRate), d = b.getChannelData(0); for (let i = 0; i < n; i++) d[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / n, 5); const s = ac.createBufferSource(), f = ac.createBiquadFilter(), g = ac.createGain(); f.type = "highpass"; f.frequency.value = 2600; g.gain.value = .16; s.buffer = b; s.connect(f).connect(g).connect(ac.destination); s.start(); };
  const PLAY = { cut: () => { snip(); tone(420, .02, .14, "triangle", .04, 210); }, keep: () => { tone(660, 0, .2, "triangle", .07); tone(990, .06, .26, "sine", .05); }, applied: () => [523, 659, 784, 1047].forEach((f, i) => tone(f, i * .07, .34, "triangle", .06)), clear: () => [392, 523, 659, 784].forEach((f, i) => tone(f, i * .09, .9, "sine", .055)), flip: () => tone(1200, 0, .04, "square", .012) };
  FP.sound = { on: () => store.get("sound", false), set(v) { store.set("sound", v); if (v) this.play("keep"); }, play(name) { if (!store.get("sound", false)) return; try { ac ||= new AudioContext(); if (ac.state === "suspended") ac.resume(); PLAY[name]?.(); } catch {} } };
  FP.buzz = (ms = 12) => { try { navigator.vibrate?.(ms); } catch {} };
})();

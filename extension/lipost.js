// LinkedIn hiring POSTS (Dec 7 2026). On a LinkedIn post search page ("search/results/content") this reads the post
// cards and sends them to the JobKite app (POST /api/lipost/ingest via background.js), which keeps only posts with
// an e-mail or phone number. It only reads: it clicks nothing but a post's own "… more" (to read the whole text).
// A tab opened by the app's "Read posts" button (URL has fp_lipost=1, fp_run, fp_i, fp_since) scrolls the results back
// to the last read (or 24 h / the end of the list), then says "final" and background.js closes it and opens the next search.
// A search the owner opens by hand is read the same way, without scrolling for them.
(() => {
  if (window.__jfLiPost) return;
  window.__jfLiPost = true;
  const AUTO = /[?&]fp_lipost=1\b/.test(location.href);
  const PARAMS = new URLSearchParams(location.search);
  const RUN = PARAMS.get("fp_run") || "", IDX = Number(PARAMS.get("fp_i") || 0);
  const sent = new Set();
  const TRACE = [];   // what the scroll loop saw per step (sent with the final read: the app logs it, li_posts_debug.jsonl)
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const jitter = (a, b) => a + Math.random() * (b - a);
  const query = () => { try { return new URL(location.href).searchParams.get("keywords") || ""; } catch (e) { return ""; } };

  // A card = the outermost box around one visually hidden "Feed post" heading that holds no other card (class names are
  // obfuscated and change; this heading and the card key are what stayed stable).
  function cards() {
    const heads = [...document.querySelectorAll("h1,h2,h3,h4,span,div,p")]
      .filter((e) => e.childElementCount === 0 && e.textContent.trim() === "Feed post");
    return heads.map((h) => {
      let c = h;
      while (c.parentElement && c.parentElement !== document.body && c.parentElement.innerText.split("Feed post").length <= 2) c = c.parentElement;
      return c;
    });
  }

  function keyOf(card) {
    for (const el of [card, ...card.querySelectorAll("[componentkey]")]) {
      const m = (el.getAttribute("componentkey") || "").match(/^expanded(.+?)FeedType/);
      if (m) return m[1];
    }
    return "";
  }

  async function expand(list) {
    for (const c of list) {
      const b = [...c.querySelectorAll("button")].find((x) => /^…\s*more$/.test((x.innerText || "").trim()));
      if (b) { b.click(); await sleep(jitter(200, 450)); }
    }
  }

  function read(card) {
    const links = [...card.querySelectorAll("a[href]")].map((a) => a.href);
    const author = links.find((h) => /linkedin\.com\/(in|company)\//.test(h)) || "";
    return {
      key: keyOf(card),
      raw: (card.innerText || "").slice(0, 20000),
      author_url: author.split("?")[0],
      links: [...new Set(links.filter((h) => !/\/search\/results|\/feed\/hashtag/.test(h)).map((h) => (h.startsWith("mailto:") ? h : h.split("?")[0])))].slice(0, 30),
    };
  }

  async function send(final) {
    const list = cards();
    await expand(list.filter((c) => !sent.has(keyOf(c))));
    const posts = cards().map(read).filter((p) => p.key && !sent.has(p.key));
    if (!posts.length && !final) return;
    try {
      const res = await chrome.runtime.sendMessage({ type: "jf-lipost", posts, query: query(), auto: AUTO, final, run_id: RUN, i: IDX,
                                                     trace: final && AUTO ? TRACE.slice(-90) : undefined });
      if (res && !res.error) posts.forEach((p) => sent.add(p.key));
    } catch (e) { /* app not running: the next visit reads them again */ }
  }

  // Age of a card in minutes ("7m", "2h", "1d", "now"), from the first short line that looks like one.
  const AGE = /^(?:(now)|(\d+)\s*(mo|yr|m|h|d|w))\b/i;
  const MIN = { m: 1, h: 60, d: 1440, w: 10080, mo: 43200, yr: 525600 };
  function ageOf(card) {
    for (const ln of (card.innerText || "").split("\n").slice(0, 14)) {
      const m = AGE.exec(ln.trim());
      if (m) return m[1] ? 0 : Number(m[2]) * MIN[m[3].toLowerCase()];
    }
    return null;
  }
  // The results scroll inside their own box (<main>), not the window: window.scrollBy moved nothing and a search
  // showed 3-6 of its ~90 posts a day (Dec 8). Scroll the scrollable box that holds the WHOLE list (first and last
  // card): the nearest scrollable box of one card can be a text / image box inside that post (it moved nothing).
  function scroller() {
    const list = cards();
    const first = list[0], last = list[list.length - 1];
    let e = first;
    while (e && e !== document.body) {
      const s = getComputedStyle(e);
      if ((!last || e.contains(last)) && /(auto|scroll)/.test(s.overflowY) && e.scrollHeight > e.clientHeight + 50) return e;
      e = e.parentElement;
    }
    const main = document.querySelector("main");
    return main && main.scrollHeight > main.clientHeight + 50 ? main : document.scrollingElement;
  }

  // Read the whole time window: scroll until the oldest post is older than the last read (fp_since minutes, set by
  // the app = time since the last read + 30 min overlap, max 24 h) or the list ends (no new cards 6 times, nudged up and down each time).
  async function autoRun() {
    const SINCE = Math.min(1440, Number(PARAMS.get("fp_since") || 1440));
    const started = Date.now();
    await sleep(jitter(3500, 5500));            // let the results draw
    await send(false);
    let prev = 0, same = 0;
    for (let i = 0; i < 90 && same < 6 && Date.now() - started < 220000; i++) {
      // Chrome draws nothing in a hidden page (background tab, covered or minimised window) and LinkedIn then loads no
      // more posts: ask for the reader window to come forward and wait; hidden time never counts as "list ended".
      if (document.hidden) {
        chrome.runtime.sendMessage({ type: "jf-lipost-hidden" }).catch(() => {});
        const t0 = Date.now();
        while (document.hidden && Date.now() - t0 < 20000) await sleep(1000);
        if (document.hidden) continue;
      }
      const box = scroller();
      if (same > 0) {                           // nothing new last time: already at the bottom, so setting it again fires
        box.scrollTop = Math.max(0, box.scrollHeight - box.clientHeight - jitter(900, 1500));  // no scroll event (Dec 8:
        await sleep(jitter(500, 900));          // stuck at 45 of 91); go up a little first, then down again
      }
      box.scrollTop = box.scrollHeight;         // to the bottom: LinkedIn loads the next posts there (measured: ~3 per step)
      await sleep(jitter(2000, 3000) + same * 700);
      await send(false);                        // in chunks: the app takes <= 60 posts per call
      const list = cards();
      const ages = list.map(ageOf).filter((a) => a !== null);
      const oldest = ages.length ? Math.max(...ages) : 0;
      TRACE.push({ n: list.length, old: oldest, hid: document.hidden, box: box.tagName, sh: box.scrollHeight, st: Math.round(box.scrollTop),
                   ch: box.clientHeight, w: innerWidth, t: Math.round((Date.now() - started) / 1000) });
      if (oldest > SINCE) break;                // reached the last read: nothing older is new
      same = list.length === prev ? same + 1 : 0;
      prev = list.length;
    }
    await send(true);                           // final: background.js closes this tab
  }

  const onSearch = () => location.pathname.startsWith("/search/results/content");
  if (AUTO && onSearch()) {
    autoRun();
  } else {
    // A search opened by hand (LinkedIn is a one-page app: the URL changes without a reload, so this runs on every
    // LinkedIn page and acts only while a post search is shown): read what is on screen, again when more cards appear.
    let t = null;
    const later = () => { if (!onSearch()) return; clearTimeout(t); t = setTimeout(() => send(false), 2500); };
    setTimeout(later, 1500);
    new MutationObserver(later).observe(document.body, { childList: true, subtree: true });
  }
})();

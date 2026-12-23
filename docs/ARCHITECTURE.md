# Architecture

JobKite has three parts. Only the local app needs your computer.

| Part | Runs on | Does |
|---|---|---|
| **Local app** (`jobkite/`, `web/`, `applybot/`) | your computer, when you start it | reading job sites, the review deck and job list, *Find new jobs*, applying, contacts, messages |
| **Cloud** (`cloud/`) | Cloudflare Worker + D1, cron every minute | reads Telegram, Naukri (Apify), Internshala, Wellfound and career pages; AI check; Telegram alerts, buttons and commands; password dashboard at `/app` |
| **Extension** (`extension/`) | your Chrome | form autofill, board auto-apply playbooks, optional private-channel reader |

## 1. Data flow

```
local app readers (LinkedIn, Indeed, Naukri) ──▶ laptop list
cloud sources (Telegram, Careers, Apify ...) ──┬─▶ D1 `jobs` (status new)
extension tgwatch (private channel) ──▶ laptop ┘
                                              │
cron, every minute: AI step ◀─────────────────┘
  rules → title screen → facts → decide() → skill fit → second look (rejections)
  └─▶ status keep/reject ─▶ Telegram alert (dedupe: D1 `claims`, 30 days)
                          └─▶ local app pulls jobs + verdicts (GET /api/jobs) while it's open
Telegram buttons / dashboard buttons ─▶ D1 `actions` + `applied` ─▶ local app marks applied / seen
local app marks (applied, opened) ──POST /api/mark──▶ D1 `alerts.state` + `applied`
```

- **One decision logic, two languages.** The cloud uses the local app's own prompts and rules (`cloud/deploy.py` builds
  `cloud/src/config.json` from them); `brief.decide()`, the title rules, the board rules and the duplicate fingerprints exist in
  Python and JavaScript and must stay in sync (verified identical on real data). Run `python cloud/deploy.py --config` after
  any change.
- **Cron tick (every minute).** (1) cheap Telegram "new post?" check (newest post number only); (2) one source step from an
  8-minute cycle: Apify every 2 min (Naukri every ~4), Internshala 4, Wellfound / career pages 8; a new Telegram post replaces
  the step; (3) one AI step (≤ 10 jobs: title screen →
  facts → fit → ≤ 2 second looks) and alerts (≤ 6). Each step records `src_ok` / `src_err` for the status pages.
- **Heartbeats.** The laptop's passive heartbeat (manual mode) doesn't pause anything; a non-passive one (the old always-on
  laptop mode) pauses the cloud readers for 15 minutes. `deploy.py` must never send one.

## 2. Filtering: what reaches you

**The search ("brief")** is the only source of rules. `apply/interview.py` asks until each topic is clear (work, related work, level, type, place, pay,
notice, moving, what to avoid); `jobs/brief.py` holds the result: `want`, `roles`, `years`, `min_years` / `max_years`, `levels`, `types`, `avoid_words`,
places and pay. No profession, skill or city is written in the code. Before the interview the brief is `OPEN` and rejects nothing.

1. **Free rules** (`brief.title_reject`, `board_reject`; Worker `briefTitle`, `briefBoard`): a level word above the person's own, "5+ yrs" in the title,
   years on the board that don't overlap the wanted range, words to avoid, blocked companies, places and stated pay.
2. **AI title screen** drops only clear cases.
3. **AI facts -> `brief.decide()`**: type of job, years asked, level, postgraduate degree, each with a quote. Ranges overlap: someone who wants 2 to under
   5 years keeps "1-3 years" and "4-9 years", and loses "0-1", "5-8" and "freshers only". A stated number of years outranks a level word; a senior level
   with no word for it in the post is treated as a guess, a lead or manager role never is.
4. **AI fit**: is this the work they want, with their skills? Every rejection here gets a **second look** at the full post.

`python -m scripts.check_filter` runs three invented people through this with real AI. `tests/test_brief.py` covers the rules without AI.

### AI providers (`jobs/llm_filter.py`, cloud mirror in `index.js`)

Order per call: Groq 120b on every key → Groq 20b → NVIDIA (nemotron-3-ultra → nemotron-3.5-lightning → minimax-flash; thinking
off; keys rotated per worker) → Groq qwen last. A per-minute 429 cools that key+model (no sleeping); an NVIDIA timeout (60 s)
skips that model for 10 minutes; a daily limit or 401 marks the key exhausted for 30 minutes; all keys out pauses the checker
5 minutes. The second look goes NVIDIA-first (saves ~300k Groq tokens/day). The local app runs one worker per Groq key and adds
NVIDIA workers only when chunks > 2 × Groq keys. The cloud logs usage in D1 `ai_usage` (`/api/usage?days=N`) and reuses an
earlier answer for the same title + company within 7 days when the description is ≥ 85 % the same (`findReusable`).

## 3. Duplicates and alerts

- **Per board** (`merge_external`): same title|company is a duplicate only if the description is ≥ 0.8 similar (`_same_post`);
  otherwise it is another opening (`dedupe_variant`, key `title|company#n`). Old copies leave the cache after 21 days.
- **Across boards**: visited keys = uid, `title|company`, loose `fz:` (cleaned company + title words) and `ds:` (description
  hash). The list collapses jobs sharing a key (best copy by source rank) and shows "also on".
- **Alerts**: the only "already alerted" check is D1 `claims` (fingerprints of jobs shown: alerted or visited), kept 30 days;
  blocked dupes get an `alerts` row state `dup`, too-old ones `old` (> 30 h by real time / read time + `within_min`). Approved
  jobs without an alert row from the last day are retried. Alerts carry a ⭐ PRIORITY banner for the companies the user marked as priority.
- **Buttons** (✅ Applied, 👀 Seen, 🚫 Not for me) are handled by the Worker's webhook: they write `actions` (+ `applied` for ✅)
  and update the alert. The app pulls `actions` and marks the job locally; it pushes its own marks back (`/api/mark`) so the
  two sides agree.
- **Posting age**: LinkedIn / Indeed give only a date; reads stamp `posted_within_min` and alerts show "< 32 min ago".
- **Apply mode**: `easy` (inside LinkedIn / Indeed / Naukri / Internshala / Wellfound) or `site` (company careers page), from the
  board's apply button or `route.classify` evidence; shown on alerts and filterable.

## 4. Telegram bot

`/dashboard` `/today` (applied today = every job in D1 `applied`, with priority = target company), `/jobs` `/easy` `/site`,
`/status` (pipeline, 24 h drop reasons, D1 budget), `/stop` `/resume`, `/laptopoff`, `/help`. Only the owner's chat is served;
other private chats get a once-an-hour "not linked yet, here is how to set up your own" message with the repo links.

## 5. D1 tables (`cloud/schema.sql`)

| Table | Holds |
|---|---|
| `seen` | job IDs the cloud/laptop/reader already know (cleaned after 45 days) |
| `jobs` | every read job with status new / keep / reject, facts, fit, category, found_at, within_min (21 days) |
| `claims` | fingerprints of jobs shown to you (30 days) |
| `alerts` | alert text, source, url, state (NULL / applied / seen / hidden / dup / old) |
| `actions` | button taps, pulled by the laptop (`a` applied, `v` seen, `x` hidden) |
| `applied` | one row per job marked applied anywhere, with its real time, title and company: counted by `/dashboard` |
| `state` | key-value: source timestamps, `d1_use`, `alerts_off`, ... |
| `ai_usage` | AI tokens per day / provider / model / key / step |
| `apply_otp` | verification codes asked for by the laptop's portal runner and answered on Telegram |

Daily free limits are metered (`metered(env.DB)`): > 60 % of a limit raises one Telegram warning a day.

## 6. LinkedIn and Indeed

Read by the open local app (`live_poller`: guest search at 2.5 s a request, python-jobspy). `stalled_boards()` asks the cloud whether it
brought a job of these boards in the last 2 hours; if not, the laptop's readers start by themselves. The GitHub Actions reader was
removed (Dec 3 2026) after GitHub blocked it: no scraping in GitHub Actions.

## 7. Local app

- FastAPI server (`server.py`) with JSON files per user under `users/<id>/` (no database): `jobs_cache.json`,
  `llm_verdicts.json`, `visited.json`, `applications.json`, `telegram_alerts.json`, `cloud_sync.json`, `autoapply_*`,
  `site_*` (accounts, memory, ledger, sessions, commands), `applicant_profile.json`, `search_prefs.json`, `keys.enc`.
- Binds both loopback addresses (otherwise `localhost` waits ~2 s for IPv6 to fail on Windows).
- `/api/jobs?slim=true` is what the web list loads (rejected jobs without descriptions; memoized by file mtimes; gzip).
- Independent stages: AI-consumer thread (every 20 s checks unrated jobs), live readers (`live_poller.run_once` = Fetch button:
  every board once + one LinkedIn round + Naukri on Apify), auto-apply; `GET /api/pipeline` shows the three queues.
- `telegram_bot.cloud_sync` (every ~40 s while open): heartbeat (passive) → imports cloud jobs with AI verdicts (no re-check, other
  cities skipped) → pulls button taps → pushes marks (applied with real times, seen). `live_poller._cloud_failover` starts the
  always-on readers if the cloud stops answering.
- Housekeeping: `_trim_old_rejects` shortens old rejected descriptions; `reopen_stale_board_rejects` re-opens free rejects after a
  rule change; visited keys and the unrated-job set are cached.

## 8. Applying

### A. Board auto-apply (extension)
`autoapply.start()` builds the queue (`eligible_jobs`: closed jobs pre-checked, never-again / blocked companies removed, per-site
breaker `failures.tripped_sources`) and leaves a payload in `STATE["pending"]`; the extension long-polls
`GET /api/autoapply/pending?wait=25` and runs it. Per job `decide()` picks the next step (playbooks for LinkedIn Easy Apply,
Naukri, Indeed, Wellfound, Internshala; "already applied" only from a real button or page text; Submit > Review > Next; success
text "Application sent"). `content.js` fills fields (shadow DOM, custom dropdowns, React-safe setters; a field the page marks invalid is asked again with
the page's own error text) with answers from the profile, the answer bank and the AI (batches in parallel per key; demographics straight
from the profile). Jobs needing you are parked; per-job limit 8 minutes; Stop and per-job commands come from the Auto-apply
page. Special instructions: email-your-CV posts are sent from Gmail (guards against placeholder subjects and non-CV
addresses); Google Forms are filled and wait for you.

### B. Company-portal runner (`site_apply.py` → `scripts/apply_site.py` → `applybot/`)
Per job a real Chrome window (Playwright). Pages with a form go to the loop in `agent.py`: observe (`observe.py`: the accessibility tree with stable
refs), decide (one AI call returns up to a page of actions), act (`tools.py`), then read the page again. `classify.py` and fixed handlers in `engine.py` cover
sign-in, new accounts (per-portal derived password), codes and links from Gmail, and finished or closed pages. `answerbank.py` and `person.py` answer standard
questions without AI. A repeated state moves to a stronger model, then a screenshot model, then `needs_you`. `proof.py` reads the confirmation. The attempt ledger (sign-ins 2, reset mails 1, code mails 6 per portal per 24 h) prevents lock-outs.
Saved logins are reused for 72 hours. Submit policy `site_submit`: `all` (default: submit on every portal, but "applied" is only reported when the page
confirms it), `verified` (only Greenhouse / Lever / Ashby, the rest is filled and left open), `never`.
After `needs_you` the runner stays alive and continues in the same window when a command file arrives.

### Routing and health
`route.classify(job)` → easy / site / needs_check with evidence; `route.classify_page` reads decisive page signals;
`apply_health` ranks failure codes. Closed jobs were 44 % of early skips, hence the preflight.

## 9. Private channel (optional)
A private Telegram channel named in Settings is read by the extension (`tgwatch.js`) from an open Telegram Web tab, posted to
`/api/pro/ingest`, parsed by `jobs/pro_channel.py` (digest blocks, role lists, single posts; short links resolved to the real
page) and merged like any other source.

## 10. Limits that shape the design

- Cloudflare free: ~10 ms CPU and ~45 sub-requests per run → one source per minute + one AI step.
- LinkedIn rate-limits by IP (~1 request / 2.5 s) → one slow reader.
- Apify's $5/month pays for Naukri only; per-run caps and a daily share (credit left / days left).
- Groq free: 200k tokens/day per model per key, 8k/minute; NVIDIA ~10 requests/minute per key.
- Never put `# comments` after `KEY=` in `.env`; keys are never printed or logged.

See also: [`DEPLOY.md`](DEPLOY.md) (self-hosting).

## Tailored resume
`apply/resume_facts.py` (sorts the uploaded resume into jobs, points, skills; keeps only what its text says) -> `apply/me.py` (one profile file) -> `apply/tailor.py` (AI chooses content) -> `apply/resume_builder.py` (guards, fixed template, one A4 page). A bullet
may only reword its own source bullet; a refused text falls back to the original, a refused summary to the default one.
`skills.form_only` = skills the forms may claim but the resume never shows. Tests: `python -m tests.test_resume_builder`.

## Reading long posts
`jobs/jd.py` (Worker mirror `cloud/src/jd.js`, same `jd_weights.json`, trained by `python -m scripts.train_jd`): `split(text, limit)` -> first part + rest.
The model only ranks; a sentence is dropped only as proven boilerplate (word for word in 4+ roles of one company AND nothing like a candidate rule).
`llm_filter._read_rest` reads the rest (NVIDIA first), `merge_rest` needs a quote that is in the text, `_confirm_rest` / `_confirm_wordy` need a second
reader for every changed decision. Approved posts are read whole for application instructions (`send_cv_to`). Tests: `python -m tests.test_jd`.

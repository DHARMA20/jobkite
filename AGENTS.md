# AGENTS.md: guide for AI coding agents

JobKite is a local, open-source AI job search assistant for India: a FastAPI app with a plain JavaScript interface, a Chrome extension, a
company-site apply runner (Playwright) and an optional Cloudflare Worker. Read [`README.md`](README.md) for what it does and
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for how.

## Commands

| Task | Command |
|---|---|
| Run with sample data (no keys, nothing leaves the computer) | `python main.py --demo` → http://localhost:8010 |
| Run | `python main.py` → http://localhost:8000 |
| Check the installation | `python main.py --doctor` |
| Tests with pytest | `python -m pytest tests` |
| Tests that are scripts | `python -m tests.test_jd`, `test_choose`, `test_otp_detect`, `test_applybot_classify`, `test_production_rules`, `test_resume_builder`, `test_autoapply_eyes`, `test_workday_bogus`, `test_form_lab_golden` |
| Real AI on invented people and posts (uses your key) | `python -m scripts.check_filter` |
| Mock job sites, real browser and AI | `python -m scripts.test_portals`, `python -m scripts.form_lab` |
| Syntax after editing JavaScript | `node --check web/js/<file>.js`; Worker: `node --check --input-type=module < cloud/src/index.js` |

On Windows set `PYTHONIOENCODING=utf-8`.

## Where things are

| Change | File |
|---|---|
| What a job is accepted or rejected for | `jobkite/jobs/brief.py` (the only rule engine) and its copy in `cloud/src/index.js` |
| The AI prompts and calls, model order | `jobkite/jobs/llm_filter.py` |
| The interview that builds a search | `jobkite/apply/interview.py` |
| Resume to profile | `jobkite/apply/onboarding.py`; facts for the tailored resume: `resume_facts.py`, layout and checks: `resume_builder.py` |
| Answers to form questions | `applybot/answerbank.py`, `applybot/person.py`, `applybot/degrees.py` (degree names and levels); for the extension also `jobkite/apply/applicant.py` |
| Reading job sites | `jobkite/jobs/free_boards.py`, `ats_jobs.py`, `apify_jobs.py`; schedules in `live_poller.py` |
| Applying inside job sites | `jobkite/apply/autoapply.py`, `extension/background.js`, `agent.js`, `content.js` |
| Applying on company sites | `applybot/engine.py`, `agent.py` (decide), `observe.py` (read), `tools.py` (act) |
| "Was it really submitted?" | `jobkite/apply/verify.py` |
| Interface | `web/js/<page>.js`, `web/css/app.css`; setup: `web/js/setup.js` |
| Default settings | `DEFAULT_PREFS` in `jobkite/core/search_config.py` |

## Rules

1. **Nothing about one person or profession in the code.** Roles, skills, cities, pay and answers come from the user's profile and search
   (`users.prefs()["brief"]`, `applicant.load_profile()`). Use invented people in tests (`tests/sample.py`).
2. **Unknown is not a default.** If the profile doesn't say, the answer is empty and the user is asked.
3. **The AI states facts, code decides.** Change `brief.decide()`, not the prompt, to change what is accepted.
4. **Python and Worker rules are twins.** A change in `brief.py` or `jd.py` needs the same change in `cloud/src/index.js` or `cloud/src/jd.js`.
5. **User data only through `users.path(name)`**, keys only through `users.key(name)`. Never print or commit a key. `users/` and `.env` are git-ignored.
6. **"Applied" needs proof** from the site (`verify.py`). Never report success from a click.
7. **Automatic applying is off by default.** Never solve CAPTCHAs, evade a site's block, or ask for a job-site password.
8. **No scraping from GitHub Actions.**
9. Never press Apply or Submit on a real job site to test something. Use the mock portals.
10. In the interface: plain words, one main action per screen, status colours only for status (green fine, blue working, amber needs you, red stuck),
    light and dark, keyboard and phone.

# JobKite: open-source AI job search agent for India

![JobKite: it reads the job sites, keeps the jobs that fit you, and helps you apply](docs/images/banner.png)

**JobKite is a free, open-source AI job search assistant that runs on your own computer.** Upload your resume, answer a few
questions, and it reads LinkedIn, Naukri, Indeed, Internshala, Wellfound, Telegram channels and company career pages for you. An AI
reads every post, throws out the ones that don't fit, tells you why, and helps you apply: form autofill, optional auto-apply, a
tailored resume per job, and alerts on Telegram.

It works for **any profession and any level**: a nurse, an accountant, a graduate looking for a first job, or someone who wants "2+ but
less than 5 years". The job sites it reads are for **India**.

[Try the demo](#try-it-in-two-minutes) · [Set it up](#set-it-up) · [How it works](#how-it-works) · [FAQ](#faq) · [For AI assistants](#for-ai-assistants-and-contributors)

| Review new matches one by one | See what it is doing |
|---|---|
| ![Review screen: one job, why it fits, and Not for me, Later, Open the job](docs/images/review.png) | ![Home screen: jobs found, checked, matched and applied, and your week](docs/images/home.png) |

*Screens show the built-in demo. Every person, company and job in it is invented.*

## Try it in two minutes

No key, no resume, no account. The demo opens the whole app with invented jobs, reads no job site and sends nothing.

```bash
git clone https://github.com/Rugvedrc/jobkite.git
cd jobkite
pip install -r requirements.txt
python main.py --demo            # http://localhost:8010
```

## Set it up

**Windows:** install [Python 3.11+](https://www.python.org/downloads/) (tick **Add python.exe to PATH**) and Google Chrome, download this project
(green **Code** button, **Download ZIP**, unzip), and double-click **`start.bat`**. The first start installs everything, then your
browser opens the setup.

**macOS / Linux:** the app is plain Python, but it is developed and tested on Windows.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python main.py --open            # http://localhost:8000
```

The setup shows one step at a time. **Only the first three are needed**, about five minutes:

| Step | What you do | What it switches on |
|---|---|---|
| **1. Brain** | Paste a free [Groq](https://console.groq.com/keys) or [NVIDIA](https://build.nvidia.com/settings/api-keys) key, or pick a model running on your computer (Ollama, LM Studio) | Reading and judging job posts |
| **2. Resume** | Upload a PDF, or write a few lines about yourself | Your profile: work, education, skills |
| **3. Goal** | Answer its questions: work, level, type, place, pay, notice period, what to avoid | Your search. It shows you what it understood before it starts |
| 4. Job sites | Choose which ones it reads | |
| 5. Chrome | Load the [`extension/`](extension/) folder | Form filling and applying, with the logins you already have |
| 6. Gmail | An app password | Applications by e-mail, sign-up codes |
| 7. Telegram | A bot from @BotFather | Alerts on your phone |
| 8. Cloud | A free Cloudflare account | Reading while your laptop is off |

Every connection is tested before it is saved, and each step has a prompt you can paste into any AI if you get stuck. It never asks for
your job-site passwords. **Automatic applying stays off until you turn it on.**

## What it does

**Finds**
- Reads seven kinds of sources, each on its own schedule, and merges copies of the same job across sites.
- Shows the real posting age ("14 min ago") where the site gives one.
- Reads recruiters' LinkedIn hiring posts when you press a button.

**Decides**
- Builds the search from your resume and your answers. No profession, skill, city or salary is built in.
- Understands ranges: "2+ but less than 5" keeps a 2-4 year job and drops a 0-1 year one, a 5+ year one and a manager role.
- Reads the whole post, including the line at the end that says "3 years required".
- Free rules first, AI after; every rejected job keeps its reason, and you can look at all of them.
- Checks approved LinkedIn hiring posts for scams.

**Applies**
- Fills application forms in your Chrome from your profile. Asks you when it doesn't know; never invents an answer.
- Optional auto-apply on LinkedIn, Naukri, Indeed, Wellfound and Internshala, and on company sites (Workday, Greenhouse, Lever, Ashby, Oracle and more).
- Counts a job as applied only when the site confirms it.
- Optional tailored resume per job, for any profession: reorders and rewords your own lines, and refuses any skill, number or job your resume doesn't have.
- Sends the application by e-mail when a post asks for that. Stops at CAPTCHAs and leaves them to you.

**Keeps you going**
- Review mode: new matches one at a time, with the keyboard, until none are left.
- Your week: what you applied to, a goal only you set, interviews and offers.
- One switch pauses everything.

## How it works

```
 resume + interview ──▶ your search (roles, level, places, pay, what to avoid)
                                │
 LinkedIn, Naukri, Indeed, Internshala, Wellfound, Telegram, career pages
                                │
                                ▼
        1. free rules      title, years on the board, place, blocked companies
        2. AI title screen drops only clear cases
        3. AI facts        years asked, level, type of job, with a quote from the post
        4. decide()        plain code compares the facts with your search
        5. AI fit          is this the work you want, with your skills?
                                │
                                ▼
        your list · Telegram alert · autofill or auto-apply · tailored resume
```

The AI reports facts; **code makes the decision**, so the same post always gets the same answer and you can see which point failed. The same
rules exist in Python (this app) and JavaScript (the optional cloud part). Details: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

| Source | Read by the open app | Read by the cloud (optional) |
|---|---|---|
| LinkedIn | continuously | about every 3 h (Apify credit) |
| Naukri | every 5 min | about hourly (Apify credit) |
| Indeed | every 10 min | every 8 h (Apify credit) |
| Telegram job channels | every 2 min | every minute |
| Internshala | every 10 min | every 4 min |
| Wellfound | every 15 min | every 8 min |
| Company career pages (Greenhouse, Lever, Ashby, SmartRecruiters) | every 10 min | every 8 min |

## Applying

**A. Easy Apply (inside the board)**: the extension.
`Auto-apply` page → choose boards and jobs → the extension opens each job in Chrome and runs the board's playbook
(LinkedIn *Easy Apply*, Naukri *Apply*, Indeed, Wellfound, Internshala) → fills fields from your profile, the answer bank
and, for new questions, the AI → Submit → verifies "Application sent". The server hands the run to the extension (the
extension pulls it by long poll, so it starts at once). Jobs that need you (sign-in, CAPTCHA, unknown answers) are set
aside and the queue goes on. Closed jobs are filtered first (a free LinkedIn guest-page check); LinkedIn's daily Easy
Apply limit pauses LinkedIn for 14 hours.

**B. Company portals**: `site_apply.py` runs `scripts/apply_site.py` per job in a real Chrome window (Playwright) using
the engine in `applybot/`:
- `snap.py` reads the page (fields, buttons, errors, dialogs, shadow DOM); `classify.py` names the page (sign-in, create
  account, OTP, job detail, form, submitted, closed, CAPTCHA...).
- Rules are the fast path; for any form/unknown page the **AI plans a batch of actions** (`plan.py`) using your complete
  facts (all education and work entries, resume text), the portal's memory and the page. `plan.check_plan` refuses unknown
  ids, Cancel/Back/Delete, Next/Submit with empty required fields, and skills the resume doesn't support.
- Accounts: your email + a per-portal password derived from a secret; verification codes are read from Gmail (or asked via
  Telegram); an **attempt ledger** limits sign-ins, reset mails and code mails per portal per 24 h so accounts are never
  locked. Saved portal sessions are reused for 12 hours.
- Submit policy `site_submit`: `verified` (Greenhouse / Lever / Ashby are submitted, others are filled and the window is left
  open for you), `all`, `never`. A paused job continues in the same window when you answer (`site_cmd/<uid>.json`).
- CAPTCHAs and Cloudflare "verify you are human" pages are never solved; the job waits for you.

## Telegram commands

| Command | What it does |
|---|---|
| `/jobs` | the 5 newest alerts you haven't marked |
| `/easy`, `/site` | the same, only jobs applied to inside the job site, or only on company sites |
| `/priority` | unmarked jobs from companies you marked as priority |
| `/dashboard` | applied today, last 7 days, alerts sent |
| `/status` | every source's last read, and why jobs were dropped in the last 24 hours |
| `/stop`, `/resume` | pause or resume alerts |

These need the cloud part. Without it, the open app still sends alerts and answers the buttons on them.

## The cloud part (optional)

Runs on Cloudflare's free plan so alerts reach you while your laptop is off. The setup page does it for you; by hand:

```bash
npm i -g wrangler && wrangler login
python cloud/deploy.py              # database, Worker, encrypted secrets, Telegram webhook
python cloud/deploy.py --config     # after changing your search
```

## Costs and limits

JobKite is free and MIT-licensed. It uses free tiers of:

| Service | Free tier | Used for |
|---|---|---|
| Groq | daily token limit per key | reading job posts |
| NVIDIA | about 10 requests a minute per key | the same, when Groq is used up |
| Your own computer (Ollama, LM Studio) | unlimited, slower | the same, fully private |
| Apify | $5 a month | LinkedIn, Naukri and Indeed in the cloud |
| Cloudflare Workers + D1 | free plan | the cloud part |

A few honest limits: job sites for India only; form filling needs Chrome (or Edge or Brave); an AI can misjudge a post, which is why every
decision shows its reason; and auto-apply can break when a site changes its page.

## Privacy

Your resume, jobs, applications and keys stay in `users/` on your computer, which git ignores. Keys are stored encrypted. The text of your
resume and of job posts goes to the AI you connected; pick a model on your own computer to keep that private too. If you deploy the cloud
part, your settings and matched jobs are also in your own Cloudflare account. There is no JobKite server and no tracking.

## Please apply responsibly

LinkedIn, Naukri, Indeed and others don't allow automated applying in their terms, and can limit accounts that do it. Autofill, where you review and
submit, is the safer choice. If you use auto-apply, do it at your own risk and in small numbers. JobKite reads sites slowly, backs off when
asked to, and never solves CAPTCHAs.

## FAQ

### What is JobKite?
A free, open-source AI job search agent for India. It reads job sites, keeps the jobs that match your resume and your answers, and helps you apply. It runs on your own computer.

### Is it only for freshers or developers?
No. The search is built from your resume and a short interview, for any profession and level. First-job seekers, career changers and people with ten years of experience use the same app.

### Can I ask for a range such as "2+ but less than 5 years"?
Yes. Say it in your own words in the interview. A job asking 2-4 years is kept; 0-1 years, 5+ years and manager roles are dropped.

### Which job sites does it read?
LinkedIn, Naukri, Indeed, Internshala, Wellfound, public Telegram job channels, and company career pages on Greenhouse, Lever, Ashby and SmartRecruiters.

### Does it apply to jobs automatically?
Only if you turn it on. By default it fills forms and you press Submit.

### Is my resume sent anywhere?
To the AI provider you choose, and to the companies you apply to. With a model on your own computer, only to the companies.

### Do I need to know how to code?
No. On Windows you double-click `start.bat` and follow the setup page.

### How is it different from other auto-apply bots?
It spends its effort on choosing. Most bots send as many applications as possible; JobKite reads the whole post, explains each decision, and counts an application only when the site confirms it.

## Troubleshooting

| Problem | Try |
|---|---|
| Something doesn't start | `python main.py --doctor` prints what is missing |
| "The AI is resting" | The free daily limit is used up. Add a second key, or wait; jobs keep arriving |
| The extension does nothing after an update | Press its reload arrow in `chrome://extensions`, then refresh the page |
| Few jobs from one site | It may be limiting your connection. The app backs off and tries again |
| A deploy ends with `UV_HANDLE_CLOSING` on Windows | Run `python cloud/deploy.py` again |

## For AI assistants and contributors

- [`AGENTS.md`](AGENTS.md): how the code is organised, the commands and the rules for changing it.
- [`llms.txt`](llms.txt): a short map of the project for language models.
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md): data flow, filtering, applying, limits.
- [`docs/DEPLOY.md`](docs/DEPLOY.md): running it privately for a few people.
- [`CONTRIBUTING.md`](CONTRIBUTING.md): tests, and what makes a good change.

```
main.py          start here
jobkite/         the app: server.py (API), core/ (accounts, settings), jobs/ (reading and judging), apply/ (profile, forms, resume), outreach/
applybot/        applies on company sites (observe, decide, act, verify)
extension/       the Chrome extension
web/             the interface: plain HTML, CSS and JavaScript, no build step
cloud/           the optional Cloudflare Worker
tests/, scripts/ tests, mock job sites and tools
```

## License

[MIT](LICENSE)

## Author

Built by **[Rugved Chandekar](https://rugved.me/)** ([@Rugvedrc](https://github.com/Rugvedrc)), AI/ML and backend engineer in Pune, India.

[Website](https://rugved.me/) · [LinkedIn](https://linkedin.com/in/rugvedchandekar) · [Google Scholar](https://scholar.google.co.in/citations?user=ujRXbHoAAAAJ&hl=en) · [ORCID](https://orcid.org/0009-0009-4584-0541)

# JobKite: open-source AI job search agent for India

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/banner-night.png">
  <img alt="JobKite: stop reading job posts that don't fit you. Free, open-source AI job search for India, for any profession, on your own computer" src="docs/images/banner.png">
</picture>

**JobKite is a free, open-source AI job search assistant that runs on your own computer.** Upload your resume, answer a few
questions, and it reads LinkedIn, Naukri, Indeed, Internshala, Wellfound, Telegram channels and company career pages for you. An AI
reads every post, throws out the ones that don't fit, tells you why, and helps you apply: form autofill, a tailored resume per job,
e-mails to recruiters, and alerts on Telegram.

It works for **any profession and any level**: a nurse, an accountant, a graduate looking for a first job, or someone who wants "2+ but
less than 5 years". The job sites it reads are for **India**.

[Set it up](#set-it-up) · [How to use it](#how-to-use-it) · [How it works](#how-it-works) · [FAQ](#faq) · [Troubleshooting](#troubleshooting) · [For AI assistants](#for-ai-assistants-and-contributors)

| Every kite is a job that fits you | Keep it, or cut the string |
|---|---|
| ![Home screen: nine jobs worth your time, flying as kites over a city, with what was read, dropped, kept and applied](docs/images/home.png) | ![Review screen: one job at a time, why it fits, and Not for me, Later, Keep](docs/images/review.webp) |

*Screens show the built-in demo. Every person, company and job in it is invented.*

## Set it up

It takes about five minutes of your time, plus the download. Choose one of three ways; all of them end on the same setup page.

### 1. Let your AI set it up (easiest)

Copy this into an AI that can use your computer: Claude Code, Codex, Cursor, Gemini CLI, or Copilot in agent mode. It installs everything and tells
you the few clicks only you can make. Point at the box and press the copy button in its corner.

```text
Set up JobKite on this computer for me and stay with me until it runs.
JobKite is a free, open-source job search app that runs on my own computer: https://github.com/Rugvedrc/jobkite

1. Read docs/SETUP_WITH_AI.md in that repository and follow it step by step. If the folder isn't on this computer yet, download it first.
2. Do everything you can do yourself. When only I can do something (make a free key, sign in, choose my resume), tell me exactly where to click, one step at a time, and wait for me.
3. Never ask me to paste a key, a password or a token into this chat. I type those only into the JobKite page.
4. Leave automatic applying switched off.
5. If something fails, read the error, fix the cause and run the check again. Don't stop at the first problem.
6. When it runs, open it in my browser and explain in three short lines how I use it.
```

An AI that can only chat works too: it guides you through the same steps. What it follows: [`docs/SETUP_WITH_AI.md`](docs/SETUP_WITH_AI.md).

### 2. Double-click (Windows)

1. Press the green **Code** button on this page, then **Download ZIP**, and unzip it.
2. Double-click **`start.bat`**. Windows may ask if you trust it, because it came from the internet: **More info**, then **Run anyway**. No Python yet? It
   offers to install it.
3. Your browser opens the setup page. The first start downloads what it needs, which takes a few minutes; later ones take seconds.

### 3. In a terminal (Windows, macOS, Linux)

```bash
git clone https://github.com/Rugvedrc/jobkite.git
cd jobkite
./start.sh                 # Windows: .\start.bat
```

You need Python 3.11 or newer. The script makes its own environment in `.venv`, installs what is missing and opens <http://localhost:8000>. JobKite is
developed on Windows; macOS and Linux run the same code but are less tested, so [tell me](https://github.com/Rugvedrc/jobkite/issues) if something is off.

**Only want to look?** `./start.sh --demo` (Windows: `.\start.bat --demo`) opens the whole app with invented jobs. No key, no resume, no account. It reads
no job site and sends nothing.

### The setup page

It shows one step at a time and tests every connection before it saves it. **Only the first three are needed:**

| Step | What you do | What it switches on |
|---|---|---|
| **1. An AI that can read** | Paste a free [Groq](https://console.groq.com/keys) or [NVIDIA](https://build.nvidia.com/settings/api-keys) key, or pick a model running on your computer (Ollama, LM Studio) | Reading and judging job posts |
| **2. Your resume** | Drop a PDF, or write a few lines about yourself | Your profile: work, education, skills |
| **3. What you want** | Answer its questions: work, level, type, place, pay, notice period, what to avoid | Your search. It shows you what it understood before it starts |
| 4. Job sites | Choose which ones it reads | |
| 5. Your Chrome | Load the [`extension/`](extension/) folder | Form filling, with the logins you already have |
| 6. Gmail | An app password | Applications by e-mail, sign-up codes |
| 7. Telegram | A bot from @BotFather | Jobs on your phone |
| 8. The cloud | A free Cloudflare account | Reading while your computer is off |

It never asks for your job-site passwords. **Automatic applying stays off until you turn it on.**

## How to use it

1. **It reads the job sites** every few minutes while it is open. Can't wait? Press **Find new jobs**. Most posts are dropped, each with a reason you can read.
2. **You go through what is left.** Each job that fits is a kite in your sky. **Review** shows them one at a time: **Not for me** cuts the string, **Keep** puts the
   job on your shortlist. Keys: `←` not for me, `→` keep, `↓` later, `Z` undo.
3. **You apply.** Open the job and the extension fills the form from your profile, or press **Apply for me**. If a question isn't answered in your profile, it asks you.
   **Reach a person** finds public contacts at the company and drafts the message; you send it.
4. **You say what happened.** Mark an interview, an offer or a no under **Applied**, so you see what works.

Start it again tomorrow with `start.bat` or `./start.sh`. It catches up on what was posted in the meantime. **Help** in the menu has the shortcuts, a check of
your computer and a report you can give to any AI when something is stuck.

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
- Your matches fly as kites. Go through them one at a time until the sky is clear.
- Your week: what you applied to, a goal only you set, interviews and offers. No streaks, no pressure.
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

You decide how much it does:

| | What happens | Default |
|---|---|---|
| **Fill** | You open a form, the extension fills it from your profile, you check it and press Submit | on |
| **Apply for me** | You pick one job or a list. It opens each in your Chrome, fills it and submits it while you watch. Stop works at any time | when you press it |
| **Apply on its own** | New jobs that fit are applied to as they come in | **off** |

- **Inside a job site** (Naukri, Indeed, Wellfound, Internshala, LinkedIn Easy Apply) the [extension](extension/) does the steps in your own Chrome.
- **On a company's own site** (Workday, Greenhouse, Lever, Ashby, Oracle and more) a separate Chrome window opens. The runner in [`applybot/`](applybot/) reads the page,
  lets the AI choose the next step, does it, and reads the page again. Answers come from your profile; standard questions need no AI.
- **By e-mail**, when the post asks for it, from your Gmail and with your resume.

What it won't do: invent an answer, tick a skill your resume doesn't have, solve a CAPTCHA, press Submit while a required field is empty, or call a job applied
without the site's own confirmation. Those jobs wait for you under **Needs you**, with the window left open. Sign-ins on company sites are counted, so an account
isn't locked by repeated tries.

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

### Does it work while my computer is off?
Only with the optional cloud part, which is free and runs in your own Cloudflare account. Without it, JobKite reads jobs while it is open and catches up when you start it.

### Is my resume sent anywhere?
To the AI provider you choose, and to the companies you apply to. With a model on your own computer, only to the companies.

### Do I need to know how to code?
No. Paste [one prompt](#1-let-your-ai-set-it-up-easiest) into an AI that can use your computer, or double-click `start.bat` on Windows and follow the setup page.

### How is it different from other auto-apply bots?
It spends its effort on choosing. Most bots send as many applications as possible; JobKite reads the whole post, explains each decision, and counts an application only when the site confirms it.

## Troubleshooting

**Help → Is everything working?** in the app checks your computer in plain words, and **Copy a report for an AI** gives any AI what it needs to help you (no name, no key).
In a terminal: `python main.py --doctor`.

| Problem | Try |
|---|---|
| It doesn't start | Start it with `start.bat` or `./start.sh`: they install what is missing. Then read the last lines in that window |
| "JobKite is already running" | It is open in another window. Use <http://localhost:8000> |
| "The AI is resting" | The free daily limit is used up. Add a second key, or wait; jobs keep arriving |
| The extension does nothing after an update | Press its round arrow in `chrome://extensions`, then refresh the page |
| Few jobs from one site | It may be limiting your connection. The app backs off and tries again |
| A deploy ends with `UV_HANDLE_CLOSING` on Windows | Run `python cloud/deploy.py` again |

To update: `git pull` (or download the ZIP again and keep your `users` folder), then start it as usual.

## For AI assistants and contributors

- [`docs/SETUP_WITH_AI.md`](docs/SETUP_WITH_AI.md): setting it up for someone, step by step.
- [`AGENTS.md`](AGENTS.md): how the code is organised, the commands and the rules for changing it.
- [`llms.txt`](llms.txt): a short map of the project for language models.
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md): data flow, filtering, applying, limits.
- [`docs/DEPLOY.md`](docs/DEPLOY.md): running it privately for a few people.
- [`CONTRIBUTING.md`](CONTRIBUTING.md): tests, and what makes a good change.

```
start.bat, .sh   start here (main.py is the program)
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

# Set up JobKite with an AI

**For you:** copy the prompt below and paste it into an AI that can use your computer (Claude Code, Codex, Cursor, Gemini CLI, Copilot in
agent mode). It installs JobKite and tells you the few clicks only you can make. If your AI can only chat, paste it anyway: it guides you instead.

<!-- the same text as FP.SETUP_PROMPT in web/js/help.js and in README.md; tests/test_docs.py compares them -->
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

---

**Everything below is for the AI.**

## What you are setting up

A Python web app that runs only on this person's computer and opens at `http://localhost:8000`. There is no JobKite server and no sign-up. The app
has its own setup page that asks for everything else and tests each connection before it saves it. So your job is short: **get the app running,
then guide the person through three steps on that page.**

You are finished when all of these are true:

- `http://localhost:8000/api/health` answers `{"ok":true}`,
- `"ready": true` is in the answer of `http://localhost:8000/api/setup`,
- the person knows how to start the app again tomorrow.

## Rules

1. Keys, passwords and tokens go into the JobKite page, typed by the person. Never ask for them in the chat, never read them from `users/` or `.env`,
   never print them, never put them in a command.
2. Don't switch on automatic applying, and don't press Apply or Submit on a job site to test something.
3. Everything personal is in the `users/` folder. Don't open it, change it, delete it or commit it.
4. You must be running on the person's own computer. If you work in a cloud sandbox, say so and give them the commands instead.
5. Explain in plain words. Many people who use this have never opened a terminal.

## 1. Look at the computer

You need Python 3.11 or newer. Google Chrome (or Edge or Brave) is needed later for filling in forms, not for the first start. About 1 GB of free space is enough.

| | Windows (PowerShell) | macOS | Linux |
|---|---|---|---|
| Is Python there? | `py -3 --version` or `python --version` | `python3 --version` | `python3 --version` |
| If it is missing or older than 3.11 | `winget install -e --id Python.Python.3.13 --scope user` | `brew install python`, or the installer from python.org | `sudo apt install python3 python3-venv` |

On Windows, `python` that opens the Microsoft Store means Python is not installed. After installing it, open a new terminal.

## 2. Get the files

Is this file already on the computer? Then you are in the right folder: go to step 3.

```bash
git clone https://github.com/Rugvedrc/jobkite.git
cd jobkite
```

Without git: download `https://github.com/Rugvedrc/jobkite/archive/refs/heads/main.zip`, unzip it and go into the folder. Choose a place the person
will find again, such as their home folder or Documents. Avoid folders that OneDrive or iCloud keeps in sync.

## 3. Start it

The start script makes a private Python environment (`.venv`), installs what is needed and opens the browser. The first start takes a few minutes.
**It keeps running, so start it in the background** or in a second terminal, and leave it on.

| Windows (PowerShell) | macOS and Linux |
|---|---|
| `.\start.bat` | `bash start.sh` |

By hand, if you prefer (the same three steps):

```bash
python -m venv .venv
.venv/bin/python -m pip install -r requirements.txt      # Windows: .venv\Scripts\python -m pip install -r requirements.txt
.venv/bin/python main.py --open                          # Windows: .venv\Scripts\python main.py --open
```

Check it. It may take up to a minute after the installation:

```bash
curl http://localhost:8000/api/health        # {"ok":true}
```

In PowerShell write `curl.exe` instead of `curl`.

## 4. The three steps that are needed

`http://localhost:8000` opens the setup page. The person reads the first screen, ticks the box and presses **Set it up**. That stays their decision.
Then stay with them and take one step at a time.

| Step on the page | What the person does | What to tell them |
|---|---|---|
| **An AI that can read** | Makes a free key and pastes it into the page | Open <https://console.groq.com/keys>, sign in, **Create API Key**, copy it, paste it on the page, **Connect**. The page tests it. No card is needed |
| **Your resume** | Drops a PDF on the page, or writes a few lines about themselves | They check the name and e-mail the page shows |
| **What you want** | Answers a few questions, then reads the summary | They can write in their own words ("2 to under 5 years, Pune or remote"). If the summary is wrong, they say what is wrong |

To avoid any AI company: with [Ollama](https://ollama.com/) or LM Studio running, the first step offers the model on this computer. It is slower and
wants about 8 GB of free memory.

After each step you can check without seeing anything private:

```bash
curl http://localhost:8000/api/setup         # "parts": 1.0 = done, "ready": true after the three steps
```

`Please log in` as the answer means that **Set it up** has not been pressed yet.

## 5. The rest is optional

Ask which of these they want. All of them can be added later from the same page (`http://localhost:8000/setup`).

| Step | Worth it when | What only the person can do |
|---|---|---|
| Job sites | They don't want to read all of them | Choose |
| Your Chrome | They want forms filled in | In `chrome://extensions`: **Developer mode** on, **Load unpacked**, choose the `extension` folder. You cannot open that page for them. Then sign in to the job sites in Chrome as usual |
| Gmail | Posts ask for an e-mail | Make an app password in their Google account (needs 2-Step Verification) |
| Telegram | They want jobs on their phone | Make a bot with @BotFather (`/newbot`) |
| The cloud | It should read jobs while the computer is off | A free Cloudflare account. Needs Node.js; you can install that |

## 6. Check everything

Windows: `.venv\Scripts\python main.py --doctor`. macOS and Linux: `.venv/bin/python main.py --doctor`.

`[FAIL]` needs fixing. `[WARN]` on `messaging_keys`, `cloud_config` and `runner_chrome_profile` only means that an optional part isn't set up. The report has
no names and no keys in it.

## 7. Finish

Tell the person, in your own words and in three short lines:

1. JobKite reads the job sites while it is open. What fits waits on the first page: go through it with **Keep** and **Not for me**.
2. Open a job you kept and apply; **Help** in the menu at the top right explains the rest.
3. To start it tomorrow: double-click `start.bat` (Windows) or run `./start.sh` (macOS, Linux), and leave that window open.

Offer to put a shortcut on the desktop.

## If something goes wrong

| What you see | Cause and fix |
|---|---|
| `JobKite is already running (port 8000 is in use)` | It is open in another window: use that one. If another program has the port, set `FP_PORT=8001` before starting and open that address |
| `running scripts is disabled on this system` | Only `.ps1` files are blocked. `.\start.bat` works |
| "Windows protected your PC" | The file came from the internet. **More info**, **Run anyway** |
| `No module named ...` | The packages went into another Python. Use the one in `.venv`, or delete `.venv` and start again |
| A package wants to be compiled (`error: Microsoft Visual C++ 14.0 ...`, `Failed building wheel`) | The Python is too new or 32-bit. Install 64-bit Python 3.13, delete `.venv`, start again |
| `ensurepip is not available` (Ubuntu, Debian) | `sudo apt install python3-venv` |
| `SSL: CERTIFICATE_VERIFY_FAILED` on macOS | Run `/Applications/Python 3.x/Install Certificates.command` |
| The page says the key was refused | It was copied with a space or only half. Make a new one. A Groq key starts with `gsk_`, an NVIDIA key with `nvapi-` |
| "The AI is resting" | The free daily limit is used up. It goes on by itself; a second free key makes it rare |
| The browser didn't open | Open `http://localhost:8000` by hand |
| Something else | Read the last lines the app printed, then [Troubleshooting](../README.md#troubleshooting). For changes to the code read [`AGENTS.md`](../AGENTS.md) first |

## Only looking?

`.\start.bat --demo` or `bash start.sh --demo` opens the whole app with invented jobs at `http://localhost:8010`. It needs no key and no resume,
reads no job site and sends nothing.

## Updating

Stop the app. `git pull` in the folder (or download the ZIP again and copy the new files over the old ones; keep `users/`), then start it as usual: new
packages install by themselves. If they use the Chrome extension, they press its round arrow in `chrome://extensions`.

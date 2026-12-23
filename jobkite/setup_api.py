"""The setup app's server side (/setup): what is connected, how much of the system is switched on, and one endpoint per
connection that TESTS before it saves. Nothing here ever returns or logs a key or password.

The percentage is "how much of the system is switched on", not a chance of getting a job: each part has a fixed weight.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import requests
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse

from jobkite.core import users

router = APIRouter()
ROOT = Path(__file__).resolve().parents[1]

WEIGHTS = {"brain": 25, "resume": 10, "goal": 10, "platforms": 10, "hands": 15, "gmail": 15, "telegram": 10, "cloud": 5}
# board -> needs a login in the user's own Chrome before anything can be applied to there
PLATFORMS = {"linkedin": True, "naukri": True, "indeed": True, "internshala": True, "wellfound": True, "telegram": False, "careers": False}


# ---------------------------------------------------------------- saved progress (per user; no secrets)

def _path():
    return users.path("setup_state.json")


def _load() -> dict[str, Any]:
    try:
        return json.loads(_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save(**changes: Any) -> dict[str, Any]:
    st = {**_load(), **changes}
    users.write_atomic(_path(), json.dumps(st, indent=1))
    return st


def _has_resume() -> bool:
    from jobkite.jobs import candidate

    try:
        return candidate._resume_path().exists()
    except Exception:  # noqa: BLE001
        return False


def _knows_you() -> bool:
    """Resume (or a few typed lines) read, and the name + e-mail every application needs are confirmed."""
    from jobkite.apply import applicant

    me = applicant.load_profile().get("personal") or {}
    return _has_resume() and bool(me.get("full_name") and me.get("email"))


def _has_cloud() -> bool:
    from jobkite.outreach import telegram_bot

    return bool(telegram_bot._cloud())


def _parts(st: dict[str, Any]) -> dict[str, float]:
    """How complete each part is, 0..1."""
    from jobkite.outreach import messages, telegram_bot

    on = [b for b in PLATFORMS if users.board_on(b)]
    need = [b for b in on if PLATFORMS[b]]
    logins = st.get("logins") or {}
    signed_in = sum(1 for b in need if (logins.get(b) or {}).get("ok"))
    ext = bool(st.get("extension"))
    asked = users.prefs().get("onboarded", True) is not False   # False until the interview is accepted
    return {
        "brain": float(users.has_ai()),
        "resume": float(_knows_you()),
        "goal": float(asked),
        # an account from before the setup existed already searches every platform: that is a choice too
        "platforms": float(bool(on) and (bool(st.get("platforms_chosen")) or asked and not st.get("new"))),
        "hands": (0.4 + 0.6 * (signed_in / len(need) if need else 1.0)) if ext else 0.0,
        "gmail": float(messages.email_configured()),
        "telegram": float(bool(telegram_bot._token() and telegram_bot.chat_id())),
        "cloud": float(_has_cloud()),
    }


def state() -> dict[str, Any]:
    st = _load()
    parts = _parts(st)
    p = users.prefs()
    return {
        "account": True, "percent": round(sum(WEIGHTS[k] * v for k, v in parts.items())), "weights": WEIGHTS, "parts": parts,
        "platforms": {b: {"on": users.board_on(b), "login": PLATFORMS[b], **{"ok": False, "how": "", **((st.get("logins") or {}).get(b) or {})}} for b in PLATFORMS},
        "telegram_channels": p.get("telegram_channels") or [],
        "extension": st.get("extension") or "", "extension_path": str(ROOT / "extension"),
        "ai": {"groq": bool(users.key("GROQ_API_KEY")), "nvidia": bool(users.key("NVIDIA_API_KEY")), "local": users.key("LOCAL_AI_MODEL")},
        "ready": bool(parts["brain"] and parts["resume"] and parts["goal"]),
        "tuned": bool(parts["goal"]) and not st.get("new"),   # an older account whose search the interview would replace
    }


@router.get("/api/setup")
def get_state() -> dict:
    return state()


# ---------------------------------------------------------------- first start (no account yet)

@router.get("/api/auth/setup")
def before_account() -> dict:
    """What the setup page shows before an account exists (public, no data)."""
    return {"account": bool(users.list_usernames()), "local": users.local_mode(), "percent": 0, "weights": WEIGHTS}


@router.post("/api/auth/start-local")
def start_local(body: dict, request: Request) -> JSONResponse:
    """First start on the user's own computer: one tick instead of a username and password."""
    from jobkite import server

    if not server._from_this_computer(request.scope, dict(request.headers)):
        raise HTTPException(403, "Open the app on the computer it runs on.")
    if not body.get("consent"):
        raise HTTPException(400, "Please accept the Terms and Privacy Policy first.")
    try:
        token = users.register_local()
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    reset = users.set_current(users.session_user(token))
    try:
        adopted = users.path("applicant_profile.json").exists()   # an old single-user copy: already set up
        if not adopted:
            users.save_prefs({"onboarded": False})
            _save(new=True)
    finally:
        users._current.reset(reset)
    return server._with_cookie(token, {"ok": True}, request)


# ---------------------------------------------------------------- the brain

LOCAL_SERVERS = (("Ollama", "http://localhost:11434/v1"), ("LM Studio", "http://localhost:1234/v1"))


def _loopback(url: str) -> str:
    """The address of an AI server on THIS computer, normalised to .../v1. Anything else is refused (the app must not be
    talked into calling other machines)."""
    u = urlparse(url.strip() if "://" in url else "http://" + url.strip())
    if u.scheme != "http" or (u.hostname or "") not in ("localhost", "127.0.0.1", "::1"):
        raise HTTPException(400, "A local AI runs on this computer: its address starts with http://localhost")
    host = f"[{u.hostname}]" if ":" in (u.hostname or "") else u.hostname
    try:
        port = u.port or 80
    except ValueError:
        raise HTTPException(400, "That address has no valid port number.") from None
    return f"http://{host}:{port}{u.path.rstrip('/') or '/v1'}"


def _models(base: str, key: str = "", timeout: float = 15) -> requests.Response:
    return requests.get(base + "/models", headers={"Authorization": f"Bearer {key}"} if key else {}, timeout=timeout)


def _try_chat(base: str, model: str, key: str = "", timeout: float = 60) -> None:
    """One tiny real question: a key that lists models but cannot answer is not a brain."""
    r = requests.post(base + "/chat/completions", timeout=timeout, headers={"Authorization": f"Bearer {key}"} if key else {},
                      json={"model": model, "messages": [{"role": "user", "content": "Reply with OK"}], "max_tokens": 16})
    if r.status_code in (401, 403):
        raise HTTPException(400, "That key was refused. Copy it again, the whole key, and paste it here.")
    if r.status_code == 429:
        return   # busy, but the key is real
    if not r.ok:
        raise HTTPException(400, f"The AI answered with an error (HTTP {r.status_code}). Try again in a minute.")


@router.get("/api/setup/local-ai")
def find_local() -> dict:
    """AI programs already running on this computer, with the models they have."""
    found = []
    for name, base in LOCAL_SERVERS:
        try:
            ids = [str(m.get("id")) for m in _models(base, timeout=2).json().get("data") or [] if m.get("id")]
        except (requests.RequestException, ValueError, AttributeError):
            continue
        found.append({"name": name, "url": base, "models": [i for i in ids if "embed" not in i.lower()]})
    return {"found": found}


@router.post("/api/setup/brain")
def connect_brain(body: dict, request: Request) -> dict:
    """{key} (Groq or NVIDIA, recognised by its first letters) or {url, model} for an AI on this computer."""
    from jobkite import server
    from jobkite.jobs import llm_filter

    token = server._token(request)
    key = re.sub(r"\s", "", str(body.get("key") or "")).strip("\"'")
    try:
        if key.startswith("gsk_"):
            r = _models("https://api.groq.com/openai/v1", key)
            if r.status_code in (401, 403):
                raise HTTPException(400, "Groq refused that key. Copy it again, the whole key, and paste it here.")
            if not r.ok:
                raise HTTPException(400, f"Groq answered with an error (HTTP {r.status_code}). Try again in a minute.")
            users.add_key(token, "GROQ_API_KEY", key)
            name = "Groq"
        elif key.startswith("nvapi-"):
            _try_chat(llm_filter.NVIDIA_BASE, llm_filter.NVIDIA_MODELS[min(1, len(llm_filter.NVIDIA_MODELS) - 1)], key)
            users.add_key(token, "NVIDIA_API_KEY", key)
            name = "NVIDIA"
        elif key:
            raise HTTPException(400, "That doesn't look like a Groq key (starts with gsk_) or an NVIDIA key (starts with nvapi-).")
        else:
            base, model = _loopback(str(body.get("url") or "")), str(body.get("model") or "").strip()
            if not model:
                raise HTTPException(400, "Choose a model first.")
            _try_chat(base, model, timeout=llm_filter.LOCAL_TIMEOUT)
            users.save_keys(token, {"LOCAL_AI_URL": base, "LOCAL_AI_MODEL": model})
            name = model
    except requests.RequestException as exc:
        raise HTTPException(400, "No answer. " + ("Check your internet connection and try again." if key else "Is the AI program running on this computer?")) from exc
    server._T()["check"].update(error=None, paused_until=0.0)
    return {"name": name, **state()}


# ---------------------------------------------------------------- the interview: which jobs does this person want?

@router.post("/api/setup/interview")
def interview_step(body: dict) -> dict:
    """{action: start | answer (text) | back | again | accept}. Answers are saved as they come: a reload or an AI error loses nothing."""
    from jobkite import server
    from jobkite.apply import interview
    from jobkite.jobs import llm_filter

    action = str(body.get("action") or "start")
    try:
        if action == "answer":
            return interview.answer(str(body.get("text") or ""))
        if action == "back":
            return interview.back()
        if action == "accept":
            out = interview.accept()
            server.live_poller.ensure_running(server._start_checker, server._start_fetch)
            return {**out, "state": state()}
        return interview.start(again=action == "again")
    except llm_filter.DailyLimitReached as exc:
        raise HTTPException(429, "The AI has used up its free limit for now. Your answers are saved; come back later or add another key.") from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:  # noqa: BLE001 — provider errors: the answers are saved, the page offers "try again"
        raise HTTPException(502, "The AI didn't answer. Your answers are saved; press Try again.") from exc


# ---------------------------------------------------------------- platforms, extension, logins

@router.post("/api/setup/platforms")
def choose_platforms(body: dict) -> dict:
    on = {str(x) for x in body.get("on") or []}
    if not on & set(PLATFORMS):
        raise HTTPException(400, "Choose at least one place to look for jobs.")
    changes: dict[str, Any] = {"boards_off": [b for b in PLATFORMS if b not in on]}
    if isinstance(body.get("telegram_channels"), list):
        names = [re.sub(r"^(?:https?://)?(?:t\.me/)?(?:s/)?@?", "", str(c).strip()).strip("/") for c in body["telegram_channels"]]
        changes["telegram_channels"] = list(dict.fromkeys(n for n in names if re.fullmatch(r"\w{4,32}", n)))
    if "telegram" in on and not (changes.get("telegram_channels") or users.prefs().get("telegram_channels")):
        raise HTTPException(400, "Add at least one Telegram channel, or switch Telegram channels off.")
    users.save_prefs(changes)
    _save(platforms_chosen=True)
    return state()


@router.post("/api/setup/logins")
def save_logins(body: dict) -> dict:
    """From the page: the extension's version and what it saw for each site ({linkedin: true | false | null}). how = "seen"
    (the extension opened the site's own page) or "told" (the site hides it, the user said so)."""
    st = _load()
    logins = dict(st.get("logins") or {})
    how = "told" if body.get("how") == "told" else "seen"
    for b, ok in (body.get("logins") or {}).items():
        if not PLATFORMS.get(b):
            continue
        if ok is None:   # the site did not say: keep the user's own word, drop an old "seen"
            if (logins.get(b) or {}).get("how") != "told":
                logins.pop(b, None)
            continue
        logins[b] = {"ok": bool(ok), "how": how, "at": int(time.time())}
    changes: dict[str, Any] = {"logins": logins}
    if "extension" in body:
        changes["extension"] = str(body.get("extension") or "")[:20]
    _save(**changes)
    return state()


# ---------------------------------------------------------------- Gmail

@router.post("/api/setup/gmail")
def connect_gmail(body: dict, request: Request) -> dict:
    """Signs in once for sending and once for reading; saves only when both work. No mail is sent or opened."""
    import imaplib
    import smtplib

    from jobkite import server

    address = str(body.get("address") or "").strip()
    password = re.sub(r"\s", "", str(body.get("password") or ""))
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", address):
        raise HTTPException(400, "Type your full Gmail address, like name@gmail.com.")
    if not re.fullmatch(r"[A-Za-z]{16}", password):
        raise HTTPException(400, "An app password is 16 letters (Google shows it as 4 groups of 4). Your normal Gmail password won't work here.")
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20) as s:
            s.login(address, password)
        m = imaplib.IMAP4_SSL("imap.gmail.com", timeout=20)
        try:
            m.login(address, password)
        finally:
            try:
                m.logout()
            except Exception:  # noqa: BLE001
                pass
    except (smtplib.SMTPAuthenticationError, imaplib.IMAP4.error) as exc:
        raise HTTPException(400, "Google refused it. Check that the address is the account you made the app password in, then copy the 16 letters again.") from exc
    except (OSError, smtplib.SMTPException) as exc:
        raise HTTPException(400, "Couldn't reach Gmail. Check your internet connection (some office and college networks block mail).") from exc
    users.save_keys(server._token(request), {"GMAIL_ADDRESS": address, "GMAIL_APP_PASSWORD": password})
    return state()


# ---------------------------------------------------------------- Telegram (token here; connect + status endpoints already exist)

@router.post("/api/setup/telegram")
def save_bot(body: dict, request: Request) -> dict:
    from jobkite import server
    from jobkite.outreach import telegram_bot

    m = re.search(r"\d{6,12}:[A-Za-z0-9_-]{30,}", str(body.get("token") or ""))   # people paste BotFather's whole message
    if not m:
        raise HTTPException(400, "That isn't a bot token. It looks like 123456789:AAH… in BotFather's message.")
    try:
        name = telegram_bot.bot_username(m.group(0))
    except telegram_bot.TelegramError as exc:
        raise HTTPException(400, "Telegram doesn't know that token. Copy it again from BotFather.") from exc
    except requests.RequestException as exc:
        raise HTTPException(400, "Couldn't reach Telegram. Check your internet connection.") from exc
    users.save_keys(server._token(request), {"TELEGRAM_BOT_TOKEN": m.group(0)})
    server.live_poller.ensure_running(server._start_checker, server._start_fetch)   # the bot must be listening before "Start" is pressed
    return {"bot": name, "link": telegram_bot.connect_link()}


# ---------------------------------------------------------------- Cloudflare: 24/7

CLOUD: dict[str, Any] = {"running": "", "step": 0, "log": [], "error": "", "done": False}
_cloud_lock = threading.Lock()
_NPX = "npx.cmd" if os.name == "nt" else "npx"
_SECRET = re.compile(r"\d{6,12}:[A-Za-z0-9_-]{30,}|gsk_\w+|nvapi-[\w-]+|apify_api_\w+|/tg/[\w-]+")


def _this_owner(request: Request) -> None:
    """These run programs on the computer: only its owner, only from the computer itself."""
    from jobkite import server

    if not users.local_mode() or not server._from_this_computer(request.scope, dict(request.headers)) or users.current() != users.owner_id():
        raise HTTPException(403, "Only possible on the computer the app runs on.")


def _say(line: str) -> None:
    line = _SECRET.sub("[hidden]", re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", line)).strip()
    if line:
        CLOUD["log"] = [*CLOUD["log"], line[:300]][-60:]
        m = re.match(r"(\d)/6 ", line)
        if m:
            CLOUD["step"] = int(m.group(1))


def _run(what: str, cmd: list[str], cwd: Path, timeout: int) -> None:
    try:
        env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1"}
        p = subprocess.Popen(cmd, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", env=env)
        killer = threading.Timer(timeout, p.kill)
        killer.start()
        try:
            for line in p.stdout or []:
                _say(line)
            code = p.wait()
        finally:
            killer.cancel()
        if code:
            CLOUD["error"] = "It stopped before finishing. The last lines below say why."
        elif what == "deploy":
            CLOUD["done"] = True
    except OSError as exc:
        CLOUD["error"] = f"Couldn't start it: {exc}"
    finally:
        CLOUD["running"] = ""


def _start(what: str, cmd: list[str], cwd: Path, timeout: int) -> None:
    with _cloud_lock:
        if CLOUD["running"]:
            raise HTTPException(409, "Still working on the last step.")
        CLOUD.update(running=what, step=0, log=[], error="", done=False)
    threading.Thread(target=_run, args=(what, cmd, cwd, timeout), daemon=True).start()


@router.get("/api/setup/cloud")
def cloud_status(request: Request, check: bool = False) -> dict:
    """check=true also asks Cloudflare's tool who is signed in (a few seconds)."""
    import shutil

    _this_owner(request)
    out: dict[str, Any] = {**CLOUD, "connected": _has_cloud(), "node": bool(shutil.which("node") and shutil.which("npx"))}
    parts = _parts(_load())
    out["needs"] = [n for n, ok in (("telegram", parts["telegram"]), ("online_ai", users.key("GROQ_API_KEY") or users.key("NVIDIA_API_KEY"))) if not ok]
    if check and out["node"] and not CLOUD["running"]:
        try:
            r = subprocess.run([_NPX, "--yes", "wrangler", "whoami"], cwd=ROOT / "cloud", capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=120, stdin=subprocess.DEVNULL)
            text = (r.stdout or "") + (r.stderr or "")
            out["signed_in"] = r.returncode == 0 and "not authenticated" not in text.lower()
        except (OSError, subprocess.TimeoutExpired):
            out["signed_in"] = False
    return out


@router.post("/api/setup/cloud")
def cloud_action(body: dict, request: Request) -> dict:
    _this_owner(request)
    action = body.get("action")
    if action == "login":     # opens Cloudflare's own "Allow" page in the browser
        _start("login", [_NPX, "--yes", "wrangler", "login"], ROOT / "cloud", 300)
    elif action == "deploy":
        if _has_cloud():
            raise HTTPException(409, "The cloud is already connected.")
        _start("deploy", [sys.executable, str(ROOT / "cloud" / "deploy.py")], ROOT, 900)
    else:
        raise HTTPException(400, "Unknown action")
    return dict(CLOUD)

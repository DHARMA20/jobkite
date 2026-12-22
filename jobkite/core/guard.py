"""The system watches itself (Dec 22 2026, owner: "every time I can't call you to monitor").

One thread, one look a minute, no AI, no network except the Telegram line. It reports only what needs you or has stopped working, each problem at
most once in 12 h, and a short summary once a day:
- the browser extension has been silent for 15 min while live apply is on (Chrome closed, computer just woke up: a grace period applies)
- a site keeps failing on OUR side (3 different jobs in 6 h, nothing applied there since)
- jobs wait for you (sign-in, CAPTCHA, a question only you can answer): in the daily summary, with links
Everything it knows is also in GET /api/system (part "guard")."""
from __future__ import annotations

import html
import json
import time
from collections import Counter, defaultdict
from datetime import datetime
from typing import Any

EVERY_S, QUIET_H, SUMMARY_HOUR = 60, 12, 21
OURS = {"page_error", "button_not_found", "validation_loop", "too_many_steps", "stuck_timeout", "wrong_page", "other"}   # failures.classify codes that are not the job's fault
STATE: dict[str, Any] = {"at": 0.0, "problems": []}


def _ts(at: str) -> float:
    try:
        return datetime.fromisoformat(str(at).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0.0


def read_log(path, since: float, tail: int = 400_000) -> list[dict]:
    """The newest entries of autoapply_log.jsonl (only the end of the file is read)."""
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - tail))
            lines = f.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return []
    out = []
    for ln in lines:
        try:
            d = json.loads(ln)
        except ValueError:
            continue   # the first line may be cut
        if _ts(d.get("at", "")) >= since:
            out.append(d)
    return out


def breaking_sources(log: list[dict], now: float, hours: float = 6, limit: int = 3) -> dict[str, tuple[int, str]]:
    """{source: (jobs, example)} where `limit`+ different jobs failed on our side and nothing was applied there after the first of them."""
    from jobkite.apply import failures
    bad: dict[str, dict[str, str]] = defaultdict(dict)
    for d in log:
        uid = str(d.get("uid") or "")
        src = uid.split(":")[0]
        if not uid or now - _ts(d.get("at", "")) > hours * 3600:
            continue
        if d.get("event") == "applied":
            bad.pop(src, None)
        elif d.get("event") in ("skipped", "failed") and failures.classify(d.get("detail") or "", d["event"]) in OURS:
            bad[src][uid] = str(d.get("detail") or "")
    return {s: (len(j), list(j.values())[-1][:140]) for s, j in bad.items() if len(j) >= limit}


def summary(log: list[dict]) -> dict[str, Any]:
    from jobkite.apply import failures
    last: dict[str, dict] = {}
    for d in log:
        if d.get("uid") and d.get("event") in ("applied", "skipped", "failed"):
            if last.get(d["uid"], {}).get("event") != "applied":
                last[d["uid"]] = d
    applied = [d for d in last.values() if d["event"] == "applied"]
    rest = Counter(failures.classify(d.get("detail") or "", d["event"]) for d in last.values() if d["event"] != "applied")
    you = [d for d in last.values() if d["event"] != "applied" and str(d.get("detail") or "").startswith("needs you")]
    return {"applied": applied, "you": you, "closed": rest.get("closed_posting", 0), "ours": sum(n for c, n in rest.items() if c in OURS)}


def summary_text(s: dict[str, Any]) -> str:
    e = html.escape
    lines = [f"\U0001F4CB <b>Today: {len(s['applied'])} applied</b>"]
    if s["closed"]:
        lines.append(f"{s['closed']} were already closed")
    if s["ours"]:
        lines.append(f"{s['ours']} could not be finished by the system")
    if s["you"]:
        lines.append("\n<b>Waiting for you:</b>")
        for d in s["you"][:8]:
            why = str(d.get("detail") or "").removeprefix("needs you").strip(" :")[:110]
            lines.append(f"• {e(str(d.get('title') or 'a job'))} @ {e(str(d.get('company') or ''))}: {e(why)}")
        if len(s["you"]) > 8:
            lines.append(f"… and {len(s['you']) - 8} more on the Applying page")
    return "\n".join(lines)


def problems(log: list[dict], now: float, live_on: bool, poll_seen: float, started: float) -> list[tuple[str, str]]:
    """[(key, plain sentence)] of what is wrong right now."""
    out = []
    quiet = now - max(poll_seen or 0, started)
    if live_on and quiet > 900:
        out.append(("extension", f"Applying has stopped: Chrome or the JobKite extension has not answered for {int(quiet // 60)} min. Open Chrome and it goes on by itself."))
    for src, (n, ex) in breaking_sources(log, now).items():
        out.append((f"src:{src}", f"{src}: {n} jobs in a row could not be finished ({ex}). The other sites go on."))
    return out


def tick(now: float, started: float) -> None:
    from jobkite.apply import autoapply
    from jobkite.core import power, users
    from jobkite.outreach import telegram_bot

    if not power.is_on():
        STATE.update(at=now, problems=[])
        return
    log = read_log(users.path("autoapply_log.jsonl"), now - 86400)
    probs = problems(log, now, bool(autoapply.load_prefs().get("live_easy")), autoapply.STATE.get("poll_seen") or 0, started)
    STATE.update(at=now, problems=[t for _, t in probs])
    p = users.path("guard_state.json")
    try:
        sent = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        sent = {}
    todo = [(k, "⚠️ " + html.escape(t)) for k, t in probs if now - sent.get(k, 0) > QUIET_H * 3600]
    day = time.strftime("%Y-%m-%d", time.localtime(now))
    if time.localtime(now).tm_hour >= SUMMARY_HOUR and sent.get("day") != day:
        midnight = now - (time.localtime(now).tm_hour * 3600 + time.localtime(now).tm_min * 60)
        s = summary([d for d in log if _ts(d.get("at", "")) >= midnight])
        if s["applied"] or s["you"] or s["ours"]:
            todo.append(("day", summary_text(s)))
    for key, text in todo:
        telegram_bot.send(text)
        sent[key] = day if key == "day" else now
        users.write_atomic(p, json.dumps(sent))


def loop() -> None:
    started = time.time()
    last = started
    while True:
        time.sleep(EVERY_S)
        now = time.time()
        if now - last > EVERY_S * 5:   # the computer slept: give Chrome time to come back before calling it silent
            started = now
        last = now
        try:
            tick(now, started)
        except Exception as exc:  # noqa: BLE001 — the guard itself must never take anything down
            print(f"[guard] {type(exc).__name__}: {str(exc)[:160]}", flush=True)

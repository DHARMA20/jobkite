"""Did the page say the application was received? Read right after OUR Submit click, kept for the whole run.

Dec 18 Phoenix IT: the popup said "Application Submitted! Thank you for applying to Associate Engineer", the page behind it still had "Apply Now"
buttons, so classify() did not call it submitted; the popup was closed, "done" was refused, and the same application was sent THREE times.
Rules: only words that were NOT on the page before the click count; conditional sentences ("once your application is submitted...") do not;
a page that still asks for required answers is not a confirmation. Pure functions except `read` / `wait_for`."""
from __future__ import annotations

import re
import time

from .classify import SUBMITTED

_EXTRA = re.compile(r"(application|response|form|resume|cv|details|profile) (has been |have been |was |is )?(successfully )?(submitted|received|recorded|sent)\b|"
                    r"thank(s| you) for (applying|your (application|interest|submission|response))|submission (successful|received)|successfully submitted", re.I)
_CONDITIONAL = re.compile(r"\b(once|after|when|if|before|until|unless|as soon as|will be|to be|not|never|hasn'?t|cannot|can'?t|could ?n'?t|unable|fail(ed)?|error)\b[^.!?\n]{0,60}$", re.I)
# "thank you for your interest" alone is also said on rejection / closed pages and in job adverts
_WEAK = re.compile(r"^thank(s| you) for your interest$", re.I)
UNPROVEN = "Submit was pressed and the form closed, but the page showed no confirmation"


def flat(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def find(text: str, before: str = "") -> str:
    """The confirming sentence that is on the page now and was not there before the click; '' when there is none."""
    now, old = flat(text), flat(before).lower()
    for rx in (SUBMITTED, _EXTRA):
        for m in rx.finditer(now):
            if _CONDITIONAL.search(now[max(0, m.start() - 70):m.start()]) or _WEAK.match(m.group(0)):
                continue
            if now.lower().count(m.group(0).lower()) <= old.count(m.group(0).lower()):
                continue   # the same words were there before we pressed Submit (an FAQ, a header)
            return now[max(0, m.start() - 20):m.end() + 60].strip()
    return ""


def read(page) -> str:
    """Everything the page shows as text, embedded frames included (the accessibility tree covers iframes; Greenhouse confirms inside one)."""
    from . import observe

    parts = []
    try:
        parts.append(page.inner_text("body", timeout=2500)[:40000])
    except Exception:  # noqa: BLE001
        pass
    try:
        main = flat(parts[0]).lower() if parts else ""
        extra = [t for n in observe.parse(observe.tree(page, 5000)) for t in (n.name, n.value) if t and flat(t).lower() not in main]
        parts.append(" . ".join(extra)[:40000])
    except Exception:  # noqa: BLE001
        pass
    return "\n".join(parts)


def still_asking(page) -> bool:
    """Two or more required answers are empty: this is a form step, not a confirmation."""
    from .snap import snapshot

    try:
        s = snapshot(page)
        return len([f for f in s["fields"] if f.get("required") and not f.get("value") and not f.get("checked") and f["kind"] != "file"]) >= 2
    except Exception:  # noqa: BLE001
        return False


def wait_for(run, before: str, seconds: float = 10.0) -> str:
    """After a final click: look for the confirmation for a few seconds (popups and toasts disappear again)."""
    end = time.time() + seconds
    while time.time() < end:
        try:
            page = run.page if not run.page.is_closed() else (run._real_pages() or [run.page])[-1]
            page.wait_for_timeout(700)
            hit = find(read(page), before)
            if hit and not still_asking(page):
                return hit
            if not hit and time.time() > end - seconds + 2.5:
                from .snap import snapshot
                if snapshot(page)["errors"]:   # the page refused it and says so: nothing to wait for
                    return ""
        except Exception:  # noqa: BLE001
            time.sleep(0.5)
    return ""


# ------------------------------------------------------------------------------------------------ never send the same form twice
def _key(page, name: str) -> str:
    return page.url.split("?")[0].split("#")[0][:120] + "|" + re.sub(r"[^a-z]+", " ", (name or "").lower()).strip()


def _labels(run) -> set[str]:
    snap = getattr(run, "_cur_page_snap", None) or {}
    return {re.sub(r"[^a-z]+", "", f["label"].lower())[:30] for f in snap.get("fields", []) if f.get("label", "").strip()}


def note_submit(run, page, name: str) -> None:
    run.__dict__.setdefault("_submits", {})[_key(page, name)] = {"gone": False, "labels": _labels(run)}


def note_look(run, button_names: list[str]) -> None:
    """Every look: a Submit button that is not on the page any more = that form was taken (or closed)."""
    if not button_names:
        return   # a blank page is still loading
    names = {re.sub(r"[^a-z]+", " ", b.lower()).strip() for b in button_names}
    for k, v in getattr(run, "_submits", {}).items():
        if k.rsplit("|", 1)[1] not in names:
            v["gone"] = True


def sent_before(run, page, name: str) -> bool:
    """True when this very form was already submitted in this run, disappeared, and is now open again (the second application)."""
    rec = getattr(run, "_submits", {}).get(_key(page, name))
    if not rec or not rec["gone"]:
        return False
    if (getattr(run, "_cur_page_snap", None) or {}).get("errors"):
        rec["gone"] = False   # the page brought the form back WITH errors: it was refused, a corrected Submit is right
        return False
    now = _labels(run)
    return bool(now) and len(now & rec["labels"]) >= 0.6 * max(1, len(rec["labels"]))


def form_gone(run) -> bool:
    return any(v["gone"] for v in getattr(run, "_submits", {}).values())

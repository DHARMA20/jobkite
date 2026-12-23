"""Reach out to the people found for a job: one email (Gmail) and/or WhatsApp message each.

Messages come from YOUR templates with placeholders ({name}, {role}, {company}, {skills}…), filled
in by code, so sending costs no AI tokens. Emails go out through Gmail's SMTP with an app password;
WhatsApp messages are sent by the browser extension through WhatsApp Web (your logged-in account).

Guard rails: an address is contacted once (re-sending needs an explicit tick), daily caps, a short
random pause between emails, and only real-looking addresses / Indian mobile numbers are used.
"""

from __future__ import annotations

import json
import random
import re
import smtplib
import threading
import time
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from jobkite.apply import applicant
from jobkite.outreach import contacts

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")
def _p(name: str) -> Path:
    from jobkite.core import users

    return users.path(name)
_lock = threading.Lock()

DAILY_EMAIL_CAP = 60       # Gmail allows ~500/day; cold email from a personal account should stay far lower
DAILY_WHATSAPP_CAP = 15    # WhatsApp bans numbers that message many strangers; keep it small
EMAIL_GAP = (4.0, 9.0)     # seconds between two emails
WHATSAPP_GAP = (25, 45)    # seconds between two WhatsApp messages (used by the extension)

DEFAULT_SETTINGS: dict[str, Any] = {
    "email_subject": "Application - {role}",
    "email_body": (
        "Hi {name},\n\n"
        "I saw the {role} opening at {company} and would like to apply. I am {who}. My main skills are {skills}.\n\n"
        "{availability} Please find my resume attached.\n\n"
        "Regards,\n{my_name}\n{phone}\n{email}\nPortfolio: {portfolio}\nGitHub: {github}\nLinkedIn: {linkedin}"
    ),
    "whatsapp_body": (
        "Hi {name}, this is {first_name}. I'm {who}. I saw the {role} opening at {company} and would like to apply. "
        "My main skills are {skills}. Can I share my resume?\n{linkedin}"
    ),
    "attach_resume": True,
    "show_draft": True,  # show the draft before sending; turned off with "don't show again"
}

PLACEHOLDERS = {
    "name": "first name of the person, or 'there'",
    "role": "job title",
    "company": "company name",
    "skills": "your skills this job asks for (up to 3)",
    "who": "who you are, e.g. 'a staff nurse with 4 years of experience'",
    "headline": "the short line about you, e.g. 'Staff nurse, 4 years' (Settings)",
    "availability": "when you can join, from your profile",
    "my_name": "your full name",
    "first_name": "your first name",
    "phone": "your phone",
    "email": "your email",
    "linkedin": "your LinkedIn",
    "github": "your GitHub",
    "portfolio": "your portfolio",
    "job_link": "link to the job post",
}

# Inboxes that never reach a hiring person.
_BAD_INBOX = re.compile(
    r"^(no-?reply|do-?not-?reply|donotreply|privacy|abuse|legal|unsubscribe|press|media|investor|ir|sales|billing|"
    r"support|help|helpdesk|security|postmaster|webmaster|admin|accounts?|customercare|feedback|marketing|grievance)"
    r"([._-].*)?@", re.I)
_EMAIL_OK = re.compile(r"^[\w.+-]+@[\w-]+(\.[\w-]+)+$")
_FILE_TLD = re.compile(r"\.(png|jpe?g|gif|svg|webp|css|js)$", re.I)
# Placeholder addresses copied from website templates / examples.
_FAKE_DOMAIN = re.compile(r"@(example|mysite|yoursite|yourdomain|domain|yourcompany|company|email|test|sample|website|mail)\.(com|in|org|net|co)$", re.I)
# Example people from "email format" sites (contactout.com showed "john.smith@squareyards.com" and
# "jsmith@binocs.co"; the first bounced with 5.1.1 "account does not exist", Nov 2026).
_PLACEHOLDER_PERSON = re.compile(
    r"^(j\.?smith|john[._-]?smith|smith\.?j|j\.?doe|john[._-]?doe|jane[._-]?doe|first[._-]?last|f\.?last|"
    r"firstname([._-]?lastname)?|lastname|first|last|name|your[._-]?name|yourname|user(name)?|someone|abc|xyz|[a-z]x{3,})@", re.I)


# ---------------------------------------------------------------- storage


def _read(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default
    except json.JSONDecodeError:
        return default


def settings() -> dict[str, Any]:
    return {**DEFAULT_SETTINGS, **_read(_p("outreach_settings.json"), {})}


def save_settings(changes: dict[str, Any]) -> dict[str, Any]:
    with _lock:
        cur = {**_read(_p("outreach_settings.json"), {}), **{k: v for k, v in changes.items() if k in DEFAULT_SETTINGS}}
        _p("outreach_settings.json").write_text(json.dumps(cur, indent=1, ensure_ascii=False), encoding="utf-8")
    return settings()


def log() -> list[dict[str, Any]]:
    return _read(_p("outreach_log.json"), [])


def record(uid: str, channel: str, to: str, ok: bool, error: str = "", company: str = "", role: str = "") -> dict[str, Any]:
    entry = {"at": datetime.now(timezone.utc).isoformat(), "uid": uid, "channel": channel, "to": to,
             "ok": ok, "error": error[:300], "company": company, "role": role}
    with _lock:
        data = _read(_p("outreach_log.json"), [])
        data.append(entry)
        _p("outreach_log.json").write_text(json.dumps(data[-5000:], indent=1, ensure_ascii=False), encoding="utf-8")
    return entry


def _sent_map() -> dict[str, str]:
    """address -> when it was last contacted successfully."""
    return {e["to"].lower(): e["at"] for e in log() if e.get("ok")}


def _sent_today(channel: str) -> int:
    today = datetime.now().astimezone().date()
    return sum(1 for e in log() if e.get("ok") and e["channel"] == channel
               and datetime.fromisoformat(e["at"]).astimezone().date() == today)


def for_job(uid: str) -> dict[str, int]:
    out = {"email": 0, "whatsapp": 0}
    for e in log():
        if e.get("ok") and e["uid"] == uid and e["channel"] in out:
            out[e["channel"]] += 1
    return out


def sent_by_job() -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    for e in log():
        if e.get("ok"):
            out.setdefault(e["uid"], {"email": 0, "whatsapp": 0})[e["channel"]] += 1
    return out


# ---------------------------------------------------------------- recipients


def whatsapp_number(raw: str) -> str:
    """Digits for wa.me (country code + number) if this looks like a mobile number, else ''."""
    digits = re.sub(r"\D", "", raw or "")
    if len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if len(digits) == 10 and digits[0] in "6789":
        return "91" + digits
    if len(digits) == 12 and digits.startswith("91") and digits[2] in "6789":
        return digits
    return ""


def _email_ok(addr: str) -> bool:
    a = (addr or "").strip()
    return (bool(_EMAIL_OK.match(a)) and not _BAD_INBOX.match(a) and not _FILE_TLD.search(a)
            and not _FAKE_DOMAIN.search(a) and not _PLACEHOLDER_PERSON.match(a) and "example." not in a.lower())


def recipients(job: dict[str, Any], found: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """Emails and WhatsApp numbers from the contacts search, with where each came from."""
    sent = _sent_map()
    jd = found.get("from_description") or {}
    c = found.get("company") or {}
    g = found.get("guessed") or {}
    emails: dict[str, dict[str, Any]] = {}

    def add_email(addr: str, origin: str, name: str = "", default: bool = True) -> None:
        addr = (addr or "").strip().strip(".").lower()
        if not _email_ok(addr) or addr in emails:
            return
        emails[addr] = {"to": addr, "origin": origin, "name": name, "selected": default and addr not in sent,
                        "sent_at": sent.get(addr)}

    for e in jd.get("emails") or []:
        add_email(e, "job post")
    for e in c.get("emails") or []:
        add_email(e.get("value", ""), "found online")
    # Guessed inboxes may bounce (bounces hurt your Gmail reputation): offered, but not ticked.
    for e in g.get("emails") or []:
        add_email(e, "guessed", default=False)

    phones: dict[str, dict[str, Any]] = {}
    for raw, origin in [(p, "job post") for p in jd.get("phones") or []] + \
                       [(p.get("value", ""), "found online") for p in c.get("phones") or []]:
        num = whatsapp_number(raw)
        if num and num not in phones:
            phones[num] = {"to": num, "display": raw, "origin": origin, "name": "",
                           "selected": num not in sent, "sent_at": sent.get(num)}
    return {"emails": list(emails.values()), "phones": list(phones.values())}


# ---------------------------------------------------------------- templates


def clean_role(title: str) -> str:
    t = re.sub(r"^\s*(urgent(ly)?\s+)?(we\s+are\s+)?(hiring|opening|vacancy|requirement)\s+((for|of)\s+)?(an?\s+)?", "",
               title or "", flags=re.I)
    t = re.sub(r"\s*[-|–,:]?\s*\(?20\d\d\s+(batch|pass ?outs?|graduates?)\)?.*$", "", t, flags=re.I)
    t = re.sub(r"[\(\[][^)\]]*(yrs?|years?|exp|fresher|lpa|ctc|remote|wfh|hybrid|onsite)[^)\]]*[\)\]]", "", t, flags=re.I)
    t = re.sub(r"\s*[-|–,:]\s*(freshers?|entry level|0\s*-\s*\d+\s*(yrs?|years?)|immediate joiners?).*$", "", t, flags=re.I)
    t = re.sub(r"\b(freshers?|trainees? hiring)\b\s*$", "", t, flags=re.I)
    return re.sub(r"\s{2,}", " ", t).strip(" -|,:") or (title or "").strip()


def _skills_for(job: dict[str, Any]) -> str:
    from jobkite.jobs import candidate

    text = f"{job.get('title', '')}\n{job.get('description', '')}"
    # The skills this job mentions most (ties: resume order); one per family (SQL / PostgreSQL / MySQL).
    counts = [(len(pat.findall(text)), i, skill) for i, (skill, pat) in enumerate(candidate.skill_patterns().items())]
    picks: list[str] = []
    for n, _, skill in sorted((c for c in counts if c[0]), key=lambda c: (-c[0], c[1])):
        if not any(skill.lower() in p.lower() or p.lower() in skill.lower() or
                   {skill, p} <= {"SQL", "PostgreSQL", "MySQL"} for p in picks):
            picks.append(skill)
    picks = picks[:3] or list(candidate.load_profile().skills)[:3]   # only skills this person really has
    if not picks:
        return ""   # `render` leaves the sentence out
    return picks[0] if len(picks) == 1 else ", ".join(picks[:-1]) + " and " + picks[-1]


def _first_name(full: str) -> str:
    words = [w for w in re.findall(r"[A-Za-z]+", full or "") if len(w) > 1]
    return words[0].capitalize() if words else ""


def _headline() -> str:
    from jobkite.core import users

    return str(users.prefs().get("headline") or "").strip()


def _who() -> str:
    """The headline as part of a sentence: "Staff nurse, 4 years" -> "a staff nurse with 4 years of experience". "" when nothing is known."""
    from jobkite.core import users

    head, _, rest = _headline().rstrip(" .").partition(",")
    if not head.strip():
        jobs = applicant.load_profile().get("experience") or []
        head = str((jobs[0] or {}).get("title") or "") if jobs else ""
    words = head.split()
    if not words:
        return ""
    names = {w.lower() for s in users.prefs().get("skills") or [] for w in str(s).split()}
    if any(w[:1].islower() for w in words[1:]) or len(words) == 1:   # "Data analyst" -> "data analyst"; "Java Developer", "AI engineer" keep their capitals
        if words[0][1:].islower() and words[0].lower() not in names:
            words[0] = words[0].lower()
    first, rest = words[0], rest.strip()
    vowel = bool(re.match(r"[AEFHILMNORSX](?=[A-Z0-9/.&-]|$)", first) if re.match(r"[A-Z](?=[A-Z0-9/.&-]|$)", first) else re.match(r"(?i)(?!uni|use|usu|eu|one)[aeiou]|8|11|18", first))
    out = f"{'an' if vowel else 'a'} {' '.join(words)}"
    if re.match(r"\d", rest):
        return f"{out} with {rest}" + (" of experience" if re.fullmatch(r"[\d.]+\s*\+?\s*(?:years?|yrs?|months?)", rest, re.I) else "")
    return f"{out}, {rest}" if rest else out


def values(job: dict[str, Any], person: str = "") -> dict[str, str]:
    p = applicant.load_profile()
    me, links = p.get("personal", {}), p.get("links", {})
    phone = f"{me.get('phone_country_code', '')} {me.get('phone', '')}".strip()
    return {
        "name": _first_name(person) or "there",
        "role": clean_role(job.get("title", "")),
        "company": contacts.resolve_company(job) or job.get("company") or "your company",
        "skills": _skills_for(job),
        "headline": _headline() or "candidate",
        "who": _who(),
        "my_name": " ".join(x for x in [me.get("first_name"), me.get("last_name")] if x) or me.get("full_name", ""),
        "first_name": me.get("first_name", ""),
        "phone": phone,
        "email": me.get("email", ""),
        "linkedin": links.get("linkedin", ""),
        "github": links.get("github", ""),
        "portfolio": links.get("portfolio", ""),
        "job_link": job.get("url", ""),
        "availability": applicant.availability_line(p),
    }


def _part(text: str, vals: dict[str, str]) -> str:
    """One sentence with its blanks filled; "" when something it needs isn't known ("GitHub: " with nothing after it)."""
    keys = [k for k in re.findall(r"\{(\w+)\}", text) if k in vals]
    return "" if any(not str(vals[k]).strip() for k in keys) else re.sub(r"\{(\w+)\}", lambda m: str(vals.get(m.group(1), m.group(0))), text)


def render(template: str, vals: dict[str, str]) -> str:
    """Fill the template. The page shows the same text (`fill` in web/js/outreach.js)."""
    lines = []
    for line in (template or "").replace("{availability}", vals.get("availability", "")).split("\n"):
        parts = [_part(p, vals) for p in re.split(r"(?<=[.!?])\s+", line)]
        if line.strip() and not any(parts):
            continue   # nothing left of this line
        lines.append(" ".join(p for p in parts if p))
    out = "\n".join(lines)
    return re.sub(r"\n{3,}", "\n\n", re.sub(r"\n[ \t]+", "\n", re.sub(r"[ \t]+\n", "\n", out))).strip()


def preview(job: dict[str, Any], found: dict[str, Any]) -> dict[str, Any]:
    s = settings()
    vals = values(job)
    return {
        "settings": s,
        "placeholders": PLACEHOLDERS,
        "values": vals,
        "recipients": recipients(job, found),
        "email_ready": email_configured(),
        "sender": sender_address(),
        "sent_today": {"email": _sent_today("email"), "whatsapp": _sent_today("whatsapp")},
        "caps": {"email": DAILY_EMAIL_CAP, "whatsapp": DAILY_WHATSAPP_CAP},
        "rendered": {
            "email_subject": render(s["email_subject"], vals),
            "email_body": render(s["email_body"], vals),
            "whatsapp_body": render(s["whatsapp_body"], vals),
        },
    }


# ---------------------------------------------------------------- email (Gmail SMTP)


_CLOSING = re.compile(r"^(thanks|thank you|regards|best|best regards|kind regards|warm regards|sincerely|cheers)\b.*$", re.I)
_URL = re.compile(r"(https?://[^\s<>|]+)")


def _esc(t: str) -> str:
    import html as _h
    return _h.escape(t or "", quote=True)


def _linkify(t: str) -> str:
    """Escaped text with URLs turned into short, readable links (no raw https://... strings in the mail)."""
    out, last = [], 0
    for m in _URL.finditer(t):
        out.append(_esc(t[last:m.start()]))
        url = m.group(1).rstrip(".,)")
        label = re.sub(r"^https?://(www\.)?", "", url).rstrip("/")
        out.append(f'<a href="{_esc(url)}" style="color:#1d4ed8;text-decoration:none;">{_esc(label)}</a>')
        last = m.start() + len(m.group(1).rstrip(".,)"))
    out.append(_esc(t[last:]))
    return "".join(out)


def html_email(text_body: str, vals: dict[str, str], resume_name: str = "") -> str:
    """The HTML version of an application e-mail (Dec 4, owner: the plain-text mail looked unpolished). Plain and professional on purpose: a
    recruiter's inbox, not a newsletter. Body paragraphs come from the template as written; the signature is built from the profile (name,
    headline, phone, e-mail, LinkedIn / GitHub / portfolio as words). Inline styles + one table: Gmail, Outlook and phones render it the same."""
    lines = (text_body or "").splitlines()
    cut = next((i for i, l in enumerate(lines) if _CLOSING.match(l.strip())), len(lines))
    closing = lines[cut].strip() if cut < len(lines) else ""
    paras = [p.strip() for p in "\n".join(lines[:cut]).split("\n\n") if p.strip()]
    body = "".join(
        f'<p style="margin:0 0 16px 0;">{"<br>".join(_linkify(x) for x in p.splitlines())}</p>' for p in paras)
    links = []
    for key, label in (("linkedin", "LinkedIn"), ("github", "GitHub"), ("portfolio", "Portfolio")):
        url = (vals.get(key) or "").strip()
        if url:
            links.append(f'<a href="{_esc(url)}" style="color:#1d4ed8;text-decoration:none;font-weight:600;">{label}</a>')
    contact = []
    if vals.get("phone"):
        contact.append(f'<a href="tel:{_esc(re.sub(r"[^0-9+]", "", vals["phone"]))}" style="color:#374151;text-decoration:none;">{_esc(vals["phone"])}</a>')
    if vals.get("email"):
        contact.append(f'<a href="mailto:{_esc(vals["email"])}" style="color:#374151;text-decoration:none;">{_esc(vals["email"])}</a>')
    sep = '<span style="color:#d1d5db;">&nbsp;&nbsp;|&nbsp;&nbsp;</span>'
    signature = ""
    if cut < len(lines) or vals.get("my_name"):
        signature = (
            f'<p style="margin:0 0 6px 0;">{_esc(closing or "Thanks,")}</p>'
            '<table role="presentation" cellpadding="0" cellspacing="0" border="0" style="margin-top:6px;border-left:3px solid #1d4ed8;">'
            '<tr><td style="padding:2px 0 2px 12px;">'
            f'<div style="font-size:16px;font-weight:700;color:#111827;">{_esc(vals.get("my_name", ""))}</div>'
            + (f'<div style="font-size:13px;color:#6b7280;margin-top:2px;">{_esc(vals.get("headline", ""))}</div>' if vals.get("headline") else "")
            + (f'<div style="font-size:13px;margin-top:8px;">{sep.join(contact)}</div>' if contact else "")
            + (f'<div style="font-size:13px;margin-top:4px;">{sep.join(links)}</div>' if links else "")
            + '</td></tr></table>')
    attach = ''   # the body already says the resume is attached (Dec 7: the grey file-name footer looked automated)
    return (
        '<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head>'
        '<body style="margin:0;padding:0;background:#ffffff;">'
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr><td align="left" style="padding:8px 4px;">'
        '<table role="presentation" cellpadding="0" cellspacing="0" border="0" style="max-width:600px;width:100%;"><tr>'
        '<td style="font-family:\'Segoe UI\',Roboto,Helvetica,Arial,sans-serif;font-size:15px;line-height:1.6;color:#1f2937;">'
        + body + signature + attach +
        '</td></tr></table></td></tr></table></body></html>')


def sender_address() -> str:
    from jobkite.core import users

    return (users.key("GMAIL_ADDRESS") or applicant.load_profile().get("personal", {}).get("email") or "").strip()


def email_configured() -> bool:
    from jobkite.core import users

    return bool(sender_address() and users.key("GMAIL_APP_PASSWORD"))


# ---------------------------------------------------------------- last check before ANY mail leaves (a sent mail cannot be undone)
_FREE_MAIL = re.compile(r"@(?:g(?:oogle)?mail|yahoo|ymail|outlook|hotmail|live|msn|rediff(?:mail)?|proton(?:mail)?|pm\.me|icloud|me|aol|zoho|gmx|mail|yandex)\.[a-z.]+$", re.I)
_JUNK_WORD = re.compile(r"\b(unknown|undefined|null|nan|none|n/a|tbd|lorem|xxx+|your name|candidate name|company name|job title|hr name)\b", re.I)
_BRACKET_LEFT = re.compile(r"\{\w+\}|\[[^\]\n]{1,40}\]|<[^>\n]{1,40}>|%\w+%|\$\{|\bYYYY\b|\bXXXX\b")
_EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200d\ufffd]")
_ROLE_JUNK = re.compile(r"hiring|opportunit|alert|walk-?in|drive|urgent|openings?|vacanc|apply|batch|pass ?out|graduates?|#|@|https?:|www\.|\||!|\?|\d{4}", re.I)


def is_free_mail(addr: str) -> bool:
    """Gmail / Yahoo / Outlook... : never mailed (owner, Dec 18)."""
    return bool(_FREE_MAIL.search((addr or "").strip()))


def safe_role(role: str) -> str:
    """The role as it is written in a mail, "" when the post's "title" is a banner ("OPPORTUNITY IS HERE", "ALERT! | FRESHERS | 2026 GRADUATES")."""
    r = re.sub(r"\s+", " ", clean_role(role or "")).strip(" -|,:")
    if not r or len(r) > 70 or len(r.split()) > 9 or _EMOJI.search(r) or _ROLE_JUNK.search(r):
        return ""
    letters = [c for c in r if c.isalpha()]
    if len(letters) > 8 and sum(c.isupper() for c in letters) / len(letters) > 0.8:   # SHOUTING: a banner, not a title
        return r.title() if not _ROLE_JUNK.search(r.title()) and len(r.split()) <= 5 else ""
    return r


def mail_problems(to: str, subject: str, body: str, has_pdf: bool, me_addr: str = "", my_name: str = "") -> list[str]:
    """Everything that makes a mail unfit to send. [] = fine. Checked on the FINAL text, per recipient."""
    out: list[str] = []
    subject, body = str(subject or ""), str(body or "")
    if not _email_ok(to):
        out.append("recipient address is not a real mailbox")
    if _FREE_MAIL.search(to or ""):   # owner, Dec 18: company mails only (free-mail replies came from scams / referral sellers)
        out.append("free-mail address (Gmail, Yahoo...): company e-mail addresses only")
    if me_addr and to.strip().lower() == me_addr.strip().lower():
        out.append("recipient is your own address")
    if not subject.strip() or len(subject) > 120:
        out.append("subject empty or too long")
    for label, text in (("subject", subject), ("body", body)):
        if _BRACKET_LEFT.search(text):
            out.append(f"unfilled placeholder in the {label}: {_BRACKET_LEFT.search(text).group(0)[:30]}")
        m = _JUNK_WORD.search(text)
        if m:
            out.append(f"{label} contains '{m.group(0)}'")
        if _EMOJI.search(text):
            out.append(f"emoji / broken character in the {label}")
    if "\r\n\r\n\r\n" in body or re.search(r"(?m)^(.{25,})\n\1$", body):
        out.append("a line is repeated")
    words = len(re.findall(r"\w+", body))
    if words < 25:
        out.append("body is nearly empty")
    if words > 220:
        out.append("body is too long for a cold mail")
    if re.search(r"attach", body, re.I) and not has_pdf:
        out.append("the mail says the resume is attached but no resume file was found")
    low = body.lower()
    if not low.startswith(("dear", "hi ", "hello", "good ")):
        out.append("no greeting")
    if my_name and my_name.split()[0].lower() not in low[-400:]:
        out.append("signature missing")
    if re.search(r"\b(position|role) at\s*[.,\n]|\bat\s+[.,]", body):
        out.append("a company name is missing in a sentence")
    return list(dict.fromkeys(out))



def send_emails(job: dict[str, Any], uid: str, items: list[dict[str, str]], subject_tpl: str, body_tpl: str,
                attach_resume: bool = True, resume_file: str = "") -> list[dict[str, Any]]:
    """Send one email per recipient (never CC'd together). items: [{"to":..., "name":...}]."""
    if not email_configured():
        raise RuntimeError("Gmail isn't set up: add GMAIL_APP_PASSWORD to .env (see the README).")
    left = DAILY_EMAIL_CAP - _sent_today("email")
    if left <= 0:
        raise RuntimeError(f"Daily email limit reached ({DAILY_EMAIL_CAP}); try again tomorrow.")
    items = [i for i in items if _email_ok(i.get("to", ""))][: min(10, left)]
    me = sender_address()
    profile = applicant.load_profile()
    my_name = " ".join(x for x in [profile["personal"].get("first_name"), profile["personal"].get("last_name")] if x)
    resume = applicant.resume_path(profile) if attach_resume else None
    if attach_resume and resume_file:   # the job's tailored resume (same file name as the master), when the switch is on
        from pathlib import Path as _P
        if _P(resume_file).exists():
            resume = _P(resume_file)
    pdf = resume.read_bytes() if resume and resume.exists() else None
    company, role = contacts.resolve_company(job) or job.get("company", ""), job.get("title", "")
    results = []
    from jobkite.core import users

    from jobkite.outreach import domains

    # Ask each company's mail server first: an address it says doesn't exist would bounce (and bounces
    # hurt your Gmail reputation). Unclear answers (blocked check, catch-all servers) are sent as before.
    checked = []
    for item in items:
        missing = domains.mailbox_missing(item["to"])
        if missing:
            results.append(record(uid, "email", item["to"], False, f"Not sent: {missing}", company, role))
        else:
            checked.append(item)
    items = checked
    if not items:
        return results
    password = re.sub(r"\s", "", users.key("GMAIL_APP_PASSWORD"))
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as smtp:
        smtp.login(me, password)
        for n, item in enumerate(items):
            vals = values(job, item.get("name", ""))
            msg = EmailMessage()
            msg["From"] = f"{my_name} <{me}>" if my_name else me
            msg["To"] = item["to"]
            msg["Subject"] = render(subject_tpl, vals).replace("\n", " ")
            text = render(body_tpl, vals)
            problems = mail_problems(item["to"], msg["Subject"], text, bool(pdf), me, my_name)
            if problems:
                results.append(record(uid, "email", item["to"], False, "Not sent (checked before sending): " + "; ".join(problems)[:300], company, role))
                continue
            msg.set_content(text)   # plain text stays: some clients / filters read only that part
            msg.add_alternative(html_email(text, vals, resume.name if pdf else ""), subtype="html")
            if pdf:
                msg.add_attachment(pdf, maintype="application", subtype="pdf", filename=resume.name)
            try:
                smtp.send_message(msg)
                results.append(record(uid, "email", item["to"], True, company=company, role=role))
            except smtplib.SMTPException as exc:
                results.append(record(uid, "email", item["to"], False, str(exc), company, role))
            if n < len(items) - 1:
                time.sleep(random.uniform(*EMAIL_GAP))
    return results


def whatsapp_jobs(job: dict[str, Any], uid: str, items: list[dict[str, str]], body_tpl: str) -> list[dict[str, Any]]:
    """Messages for the extension to send through WhatsApp Web."""
    left = DAILY_WHATSAPP_CAP - _sent_today("whatsapp")
    if left <= 0:
        raise RuntimeError(f"Daily WhatsApp limit reached ({DAILY_WHATSAPP_CAP}); try again tomorrow.")
    out = []
    for item in items[:left]:
        num = whatsapp_number(item.get("to", ""))
        if num:
            out.append({"uid": uid, "phone": num, "text": render(body_tpl, values(job, item.get("name", "")))})
    return out

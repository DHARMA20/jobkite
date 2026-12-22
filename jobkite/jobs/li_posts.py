"""LinkedIn hiring POSTS (not job listings): recruiters and small companies post "We're hiring ... send your resume to
x@y.com" on their own feed. Few people see them (1-3 reactions is common), so there is little competition.

Dec 7 2026 (owner): read from the owner's own logged-in Chrome, ONLY when the owner presses "Read posts" on the app's
Now page. The extension (background.js) then opens the saved post searches ("latest", past 24 h) one after another in
background tabs; lipost.js reads the cards, scrolls a little and the tab is closed. It never likes, comments, follows or
messages. Searches the owner opens by hand are read too. Each card arrives here as its raw text; only posts with a
contact (e-mail or Indian phone) become jobs. "Comment interested" / "DM me" posts have no contact, so they never pass.
Measured Dec 7 on one search: 15 posts in 24 h, 7 with an e-mail or phone, most with 1-3 reactions.

Jobs: source "LinkedIn Post", id = LinkedIn's stable card key, url = the poster's profile (search cards carry no post
link). The AI check reads them like any post; e-mail ones are applied to by e-mail only (never opened in the browser:
the page is a person's profile)."""

from __future__ import annotations

import json
import re
import unicodedata
from datetime import datetime, timedelta, timezone
from typing import Any

from jobkite.jobs import free_boards as fb

SOURCE = "LinkedIn Post"

# The searches the extension cycles through (LinkedIn post search: quotes and OR work). Kept in li_posts.json
# (per user) after the first read, so they can be edited without a code change.
# They are made from the person's brief (brief.post_queries). LinkedIn post search returns NOTHING above 6 terms (a quoted phrase =
# 1 term; measured Dec 8: 5-6 terms fine, 7+ always 'No results'), so each query stays <= 6 (query_terms) and junk is left to the AI.
# Read ONLY when the owner presses "Read posts" in the app (owner, Dec 7: "give it in my hand"); the app shows how long ago
# the last read was and nudges after `due_hours`.
DEFAULT_CONFIG = {"on": True, "queries": [], "due_hours": 3}


def load_state() -> dict[str, Any]:
    from jobkite.core import users

    try:
        return json.loads(users.path("li_posts_state.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_state(state: dict[str, Any]) -> None:
    from jobkite.core import users

    users.write_atomic(users.path("li_posts_state.json"), json.dumps(state, indent=1))

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_PHONE = re.compile(r"(?<![\d+])(?:\+?91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?!\d)")
_AGE = re.compile(r"^(?:(now)|(\d+)\s*(m|h|d|w|mo|yr))\b", re.I)
_ZW = re.compile(r"[​‌‍⁠﻿]")
# US staffing posts (OPT / CPT / H1B / C2C / W2, "Remote - USA") are not jobs for a fresher in India.
_FOREIGN = re.compile(r"\b(OPT|STEM OPT|CPT|H-?1B|C2C|W2|green card|USC|EAD|GC holders?|US staffing)\b|"
                      r"\bremote\s*[-–(]\s*(usa|us|canada|uk)\b|,\s*(TX|CA|NJ|NY|NC|GA|IL|WA|VA|FL|MA|PA|OH|AZ|CO|MI|MN)\b|"
                      r"\b(canada|usa|uk|dubai|uae|germany) hiring\b", re.I)
# A JOB SEEKER's own post ("I am looking for a Python developer role, mail me / any opportunity"), also written about a friend. The
# system used to e-mail the seeker its CV (Dec 17). Free check before the AI; a post with hiring words is an employer's.
_SEEKER = re.compile(
    r"\b(?:i\s*am|i'?m|im|am)\s+(?:currently\s+|actively\s+|urgently\s+|now\s+)?(?:looking|searching|seeking|in search)\b|"
    r"\bopen\s+to\s+work\b|\blooking\s+for\s+my\s+(?:first|next|new)\s+(?:role|job|opportunit)|"
    r"\bmy\s+(?:friend|brother|sister|cousin|colleague|junior|batchmate|classmate)\b.{0,120}\b(?:looking|seeking|fresher|opportunit)|"
    r"\b(?:any|an)\s+(?:job\s+)?(?:opportunit(?:y|ies)|openings?|referrals?)\b.{0,60}\b(?:me|my|mail|email|dm|share)\b|"
    r"\b(?:please|kindly|pls)\s+(?:refer|help)\s+me\b", re.I | re.S)
_HIRING_WORDS = re.compile(
    r"\b(?:we\s*are|we'?re|is|are)\s+hiring\b|\bhiring\b.{0,20}\b(?:for|alert|drive|now)\b|\bvacanc(?:y|ies)\b|\bjob\s+opening\b|"
    r"\bwalk[- ]?in\b|\bjoin\s+(?:our|my)\s+team\b|\bour\s+(?:client|company|team)\b|\bwe\s+(?:need|require)\b|\bresponsibilit", re.I)
_NOISE_LINE = re.compile(r"^(follow|connect|feed post|… ?more|…see less|see less|edited|• ?(1st|2nd|3rd\+?)|"
                         r"verified|promoted|\d+(st|nd|rd|th)\+?|•)$", re.I)
_HEADLINE_AT = re.compile(r"\b(?:at|@)\s+([A-Z][\w&.,' -]{1,50}?)(?:\s*[|•,]|$)")
_TITLE_LINE = re.compile(r"(?:hiring|position|role|opening|vacancy|job title|designation)\s*(?:for|:|–|-)?\s*(.{3,80})", re.I)
_CITIES = ["Pune", "Mumbai", "Bengaluru", "Bangalore", "Hyderabad", "Ahmedabad", "Surat", "Chennai", "Noida", "Gurugram",
           "Gurgaon", "Delhi", "Kolkata", "Navi Mumbai", "Thane", "Remote", "Indore", "Nagpur", "Jaipur", "Kochi"]


def config() -> dict[str, Any]:
    from jobkite.core import users

    p = users.path("li_posts.json")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    out = {**DEFAULT_CONFIG, **{k: v for k, v in data.items() if k in DEFAULT_CONFIG}}
    if not data:
        users.write_atomic(p, json.dumps(out, indent=1))
    return out


MAX_TERMS = 6   # LinkedIn post search gives "No results" above this (Dec 8 2026)


def query_terms(query: str) -> int:
    """Search terms LinkedIn counts: quoted phrases and bare words, without AND / OR / NOT and brackets."""
    q = re.sub(r'"[^"]*"', " T ", query)
    return len([w for w in re.split(r"[\s()]+", q) if w and w.upper() not in ("AND", "OR", "NOT")])


def search_url(query: str) -> str:
    from urllib.parse import quote

    return (f"https://www.linkedin.com/search/results/content/?keywords={quote(query)}"
            "&sortBy=%22date_posted%22&datePosted=%22past-24h%22")


def parse_card(raw: str) -> dict[str, Any]:
    """The raw innerText of one search card -> author, headline, age (minutes), body, reactions, comments."""
    text = unicodedata.normalize("NFKC", _ZW.sub("", raw or ""))
    lines = [ln.strip() for ln in text.splitlines()]
    lines = [ln for ln in lines if ln]
    if lines and lines[0].lower() == "feed post":
        lines = lines[1:]
    # trailing counters: "21" / "2" (reactions, comments) or "5 comments" / "3 reposts"
    nums: list[int] = []
    comments = None
    while lines and re.fullmatch(r"[\d,]+(\s+(comments?|reposts?|reactions?))?", lines[-1], re.I):
        ln = lines.pop()
        n = int(re.sub(r"\D", "", ln) or 0)
        if re.search(r"comment", ln, re.I):
            comments = n
        elif not re.search(r"repost", ln, re.I):
            nums.insert(0, n)
    reactions = nums[0] if nums else 0
    if comments is None:
        comments = nums[1] if len(nums) > 1 else 0
    age_i = next((i for i, ln in enumerate(lines[:12]) if _AGE.match(ln)), None)
    minutes = None
    if age_i is not None:
        m = _AGE.match(lines[age_i])
        minutes = 0 if m.group(1) else int(m.group(2)) * {"m": 1, "h": 60, "d": 1440, "w": 10080, "mo": 43200,
                                                          "yr": 525600}[m.group(3).lower()]
    author = lines[0] if lines else ""
    head_lines = [ln for ln in lines[1:age_i or 1] if not _NOISE_LINE.match(ln) and ln != author]
    body_lines = [ln for ln in lines[(age_i + 1) if age_i is not None else 1:] if not _NOISE_LINE.match(ln)]
    body = "\n".join(body_lines)
    body = re.sub(r"\s*…\s*more$", "", body).strip()
    return {"author": author, "headline": " ".join(head_lines)[:200], "minutes": minutes, "body": body,
            "reactions": reactions, "comments": comments}


_URL = re.compile(r"https?://[^\s<>()\"']+|\b(?:forms\.gle|lnkd\.in|bit\.ly)/[^\s<>()\"']+", re.I)
_LI_OWN = re.compile(r"linkedin\.com/(in|company|feed|posts|search|school|groups|events|newsletters|pulse|learning)/|"
                     r"linkedin\.com/?$|linkedin\.com/(redir|safety)", re.I)


def text_fingerprint(body: str) -> str:
    """The post's words without links, numbers, emoji and spacing (reposted copies differ in those): "" if too short."""
    import hashlib

    words = re.findall(r"[a-z]{3,}", re.sub(r"https?://\S+", " ", (body or "").lower()))
    if len(words) < 12:
        return ""
    return hashlib.sha1(" ".join(words[:80]).encode("utf-8")).hexdigest()[:16]


def _seen_texts() -> dict[str, Any]:
    from jobkite.core import users

    try:
        data = json.loads(users.path("li_posts_seen.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    cut = datetime.now(timezone.utc).timestamp() - 7 * 86400
    return {k: v for k, v in data.items() if isinstance(v, dict) and v.get("t", 0) >= cut}


def _save_seen_texts(seen: dict[str, Any]) -> None:
    from jobkite.core import users

    users.write_atomic(users.path("li_posts_seen.json"), json.dumps(seen))


def apply_links_of(links: list[str], body: str) -> list[str]:
    """Links in a post that can be an application: forms, careers / ATS pages, job-board job pages, short links (they
    usually hide one of those; auto-apply resolves them). Not: the poster, company pages, hashtags, LinkedIn itself."""
    from urllib.parse import parse_qs, unquote, urlparse

    from jobkite.apply import route

    out: list[str] = []
    for u in list(links) + _URL.findall(body or ""):
        u = str(u or "").strip().rstrip(".,;:!)")
        if not u or u.lower().startswith("mailto:"):
            continue
        u = u if u.lower().startswith("http") else f"https://{u}"
        if re.search(r"linkedin\.com/(redir|safety/go)", u, re.I):   # LinkedIn's outbound wrapper: the real target
            u = unquote((parse_qs(urlparse(u).query).get("url") or [""])[0]) or u
        host = route.host_of(u)
        if not host or (_LI_OWN.search(u) and "linkedin.com/jobs/view" not in u):
            continue
        if re.search(r"(^|\.)(youtube\.com|youtu\.be|instagram\.com|facebook\.com|twitter\.com|x\.com|t\.me|telegram\.me|"
                     r"chat\.whatsapp\.com|medium\.com|github\.com)$", host):
            continue
        if u not in out:
            out.append(u)
    return out[:8]


def contacts(text: str) -> tuple[list[str], list[str]]:
    from jobkite.outreach import messages

    emails = []
    for e in _EMAIL.findall(text or ""):
        e = e.strip(".").lower()
        if "linkedin.com" in e or e in emails:
            continue
        if messages._email_ok(e):
            emails.append(e)
    phones = []
    for p in _PHONE.findall(text or ""):
        d = re.sub(r"\D", "", p)[-10:]
        if d not in phones:
            phones.append(d)
    return emails, phones


def _title_company(body: str, headline: str, author: str, author_url: str) -> tuple[str, str]:
    lines = fb._tg_lines(body)
    company, title = fb._labeled(lines, "company"), fb._labeled(lines, "title")
    if lines and not (company and title):
        m = fb._HIRING.match(lines[0])
        if m:
            company = company or m.group("company").strip()
            t = (m.group("title") or "").strip(" ,-–:|!")
            if t and not re.fullmatch(r"(?i)(freshers?|apply|apply now|now)", t):
                title = title or re.sub(r"(?i)^(for|freshers?)\s+", "", t)
    if not title:
        for ln in lines[:6]:
            m = _TITLE_LINE.search(ln)
            if m and re.search(r"[A-Za-z]{3}", m.group(1)):
                title = m.group(1)
                break
    title = re.sub(r"(?i)^\W*(we'?re|we are|is|are)\s+hiring\W*", "", title or "")
    title = re.sub(r"(?i)\s*[(\[][^)\]]*(fresher|welcome|urgent|immediate|batch|exp|yrs?|years?)[^)\]]*([)\]]|$)", "", title)
    title = title.strip(" ,-–:|!()")
    if not company:
        if "/company/" in (author_url or ""):
            company = author
        else:
            m = _HEADLINE_AT.search(headline or "")
            company = m.group(1).strip() if m else ""
    return (title or (lines[0] if lines else "Hiring post"))[:120], (company or "Unknown")[:80]


def _location(body: str) -> str:
    loc = fb._labeled(fb._tg_lines(body), "location")
    if loc:
        return loc[:80]
    found = [c for c in _CITIES if re.search(rf"\b{re.escape(c)}\b", body, re.I)]
    return ", ".join(found[:3])


def to_jobs(posts: list[dict[str, Any]], query: str = "",
            trace: list[dict[str, Any]] | None = None) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Cards from the extension {key, raw, author_url, links} -> jobs. Returns (jobs, counts of why the rest were dropped).
    trace (optional) gets one row per post: query, age, contact, outcome (query quality report: log_posts / report)."""
    now = datetime.now(timezone.utc)
    jobs: list[dict[str, Any]] = []
    why = {"no_contact": 0, "foreign": 0, "old": 0, "not_job": 0, "copy": 0, "seeker": 0}
    seen = _seen_texts()
    seen_changed = False
    for post in posts:
        key = str(post.get("key") or "")[:80]
        if not key:
            continue
        card = parse_card(str(post.get("raw") or ""))
        body = card["body"]
        links = [str(u) for u in (post.get("links") or []) if isinstance(u, str)]
        mails = " ".join(u[7:] for u in links if u.lower().startswith("mailto:"))
        emails, phones = contacts(f"{body}\n{mails}")
        apply_links = apply_links_of(links, body)
        # owner, Dec 8: a post with a form / careers page / job link and no e-mail is kept too (auto-apply does all of them)
        out = ("no_contact" if not emails and not phones and not apply_links else "foreign" if _FOREIGN.search(body)
               else "seeker" if _SEEKER.search(body) and not _HIRING_WORDS.search(body)
               else "old" if card["minutes"] is not None and card["minutes"] > 3 * 1440
               else "not_job" if not fb._JOBWORD.search(body) else "job")
        fp = text_fingerprint(body)
        if out == "job" and fp:
            # Dec 8: one "Citi fresher hiring update" text came from 19 accounts (engagement farming): the same text again
            # under another post key is a copy, not a new job (the first copy stays)
            if seen.get(fp, {}).get("key") not in (None, key):
                out = "copy"
            elif fp not in seen:
                seen[fp] = {"key": key, "t": now.timestamp()}
                seen_changed = True
        if trace is not None:
            trace.append({"key": key, "query": query, "minutes": card["minutes"], "email": bool(emails), "link": bool(apply_links),
                          "phone": bool(phones), "out": out, "id": f"lipost:{key}" if out == "job" else "",
                          "head": body.replace("\n", " ")[:90]})
        if out != "job":
            why[out] += 1
            continue
        author_url = str(post.get("author_url") or "").split("?")[0]
        title, company = _title_company(body, card["headline"], card["author"], author_url)
        posted = now - timedelta(minutes=card["minutes"] or 0)
        web = list(dict.fromkeys(apply_links + [u for u in links if u.startswith("http") and "linkedin.com/in/" not in u
                                                and "linkedin.com/company/" not in u and "/search/results" not in u
                                                and "/feed/hashtag" not in u]))
        footer = (f"\n\n(LinkedIn post by {card['author']}" + (f", {card['headline']}" if card["headline"] else "")
                  + f": {card['reactions']} reactions, {card['comments']} comments. Contact: "
                  + (", ".join(emails + phones) or "none") + (f". Links: {' '.join(web[:6])}" if web else "") + ")")
        jobs.append({
            "id": f"lipost:{key}", "source": SOURCE, "title": title, "company": company,
            "location": _location(body), "experience": fb._labeled(fb._tg_lines(body), "experience") or "Not specified",
            "salary": fb._labeled(fb._tg_lines(body), "salary") or "Not disclosed",
            "url": author_url or search_url(query or "hiring"),
            "posted": posted.isoformat(), "posted_days": 0 if (card["minutes"] or 0) < 1440 else (card["minutes"] or 0) // 1440,
            "posted_within_min": card["minutes"], "skills": [], "work_type": "",
            "description": f"{body[:16000]}{footer}",
            "lipost": True, "li_query": query, "contact_emails": emails, "contact_phones": phones, "apply_links": apply_links,
            "reactions": card["reactions"], "comments": card["comments"], "poster": card["author"],
            "poster_headline": card["headline"],
        })
    if seen_changed:
        _save_seen_texts(seen)
    return jobs, why


def log_posts(trace: list[dict[str, Any]]) -> None:
    """Append the per-post rows of one ingest to li_posts_log.jsonl (query quality report)."""
    from jobkite.core import users

    if not trace:
        return
    t = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with users.path("li_posts_log.jsonl").open("a", encoding="utf-8") as f:
        for row in trace:
            f.write(json.dumps({"t": t, **row}, ensure_ascii=False) + "\n")

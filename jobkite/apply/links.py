"""Where does a link from a LinkedIn / Telegram POST really lead? Resolved with plain page reads BEFORE a Chrome window is opened.

Dec 7-18 audit: 23 of 46 post links were job blogs, channels or referral sellers; none ended in an application and several ran the full 15 minutes.
    resolve(url, company) -> {"url": page to apply on or "", "board": board job link or "", "why": what was found}
A company site / hiring platform is used as it is. On any other page the outgoing "Apply" link is followed (at most 2 hops). A page that only sends
people on to another unknown site, a messenger, or a page of a job re-poster without a way out is dropped."""
from __future__ import annotations

import re
import threading
import time
from typing import Any
from urllib.parse import parse_qs, unquote, urljoin, urlparse

import requests

from applybot import trust
from jobkite.apply import route

_HEAD = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36",
         "Accept-Language": "en-IN,en;q=0.9"}
_BOARD_JOB = re.compile(r"linkedin\.com/jobs/view/|naukri\.com/job-listings|indeed\.com/viewjob|internshala\.com/(job|internship)/detail|wellfound\.com/jobs/", re.I)
_APPLY = re.compile(r"\bapply\b|official (link|site|notification)|application (link|form)|register here|click here", re.I)
_JUNK = re.compile(r"(^|\.)(google|googletagmanager|gstatic|doubleclick|googlesyndication|cloudflare|wordpress|blogger|gravatar|w3|schema|apple|microsoft|pinterest|reddit|"
                   r"sharethis|addtoany|onesignal|linktr|medium|substack|github|wikipedia)\.(com|org|net|ee|io)$", re.I)
_memo: dict[str, tuple[float, dict[str, Any]]] = {}
_lock = threading.Lock()


_SHORT = re.compile(r"^(lnkd\.in|bit\.ly|tinyurl\.com|linkcutly\.com|cutt\.ly|t\.co|rb\.gy|shorturl\.at|rebrand\.ly|goo\.gl|is\.gd)$", re.I)


def _never(host: str) -> bool:
    """Hosts known to hold no application (route.NOT_A_PORTAL: blogs, channels, Amazon's employee portal); a link shortener is only a way somewhere."""
    return not _SHORT.match(host) and any(host == d or host.endswith("." + d) for d in route.NOT_A_PORTAL)


def _good(url: str, company: str) -> bool:
    h = trust.host_of(url)
    if _never(h) or _SHORT.match(h):
        return False
    p = urlparse(url)
    return bool(h) and bool(p.path.strip("/") or p.query) and (trust.is_ats(h) or trust.is_company_site(h, company))


def outgoing(html: str, base: str) -> list[tuple[str, str]]:
    """(link, its words) of every link that leaves the page's own site, document order."""
    from bs4 import BeautifulSoup

    own = trust.site_name(trust.host_of(base))[1]
    out, seen = [], set()
    for a in BeautifulSoup(html or "", "html.parser").select("a[href]"):
        u = urljoin(base, a["href"].strip())
        q = parse_qs(urlparse(u).query)
        inner = next((unquote(q[k][0]) for k in ("url", "u", "to", "target", "redirect") if k in q and q[k][0].startswith("http")), "")
        if inner and trust.site_name(trust.host_of(u))[1] in (own, "google.com", "linkedin.com"):
            u = inner   # a redirect wrapper
        h = trust.host_of(u)
        if not u.startswith("http") or not h or trust.site_name(h)[1] == own or _JUNK.search(h) or u in seen:
            continue
        seen.add(u)
        out.append((u, f"{a.get_text(' ', strip=True)} {a.get('title') or ''} {a.get('aria-label') or ''}".strip()))
    return out


def choose(html: str, base: str, company: str) -> dict[str, Any]:
    """The way out of an intermediate page (pure): {"url"} | {"board"} | {"next": another unknown site} | {}."""
    links = outgoing(html, base)
    apply_ = [u for u, t in links if _APPLY.search(t)]
    company_known = bool([w for w in re.findall(r"[a-z0-9]+", (company or "").lower()) if w not in trust._GENERIC])
    for pool in (apply_, [u for u, _ in links]):
        for u in pool:
            if trust.is_company_site(trust.host_of(u), company) and _good(u, company):
                return {"url": u}
    # a hiring-platform link must be the page's Apply link, or the only one there (a job list links to many other companies' jobs)
    ats = [u for u, _ in links if trust.is_ats(trust.host_of(u)) and _good(u, company)]
    named = [u for u in ats if u in apply_]
    if len(named) == 1 or (len(ats) == 1 and company_known):
        return {"url": (named or ats)[0]}
    boards = [u for u in apply_ if _BOARD_JOB.search(u)]
    if len(boards) == 1:
        return {"board": boards[0]}
    nxt = [u for u in apply_ if not trust.MESSENGER.search(trust.host_of(u)) and not route.board_of_host(trust.host_of(u)) and not trust.is_ats(trust.host_of(u))]
    return {"next": nxt[0]} if nxt else {}


def _get(url: str) -> tuple[str, str]:
    r = requests.get(url, headers=_HEAD, timeout=(6, 12), allow_redirects=True)
    if "html" not in r.headers.get("content-type", "html"):
        return r.url, ""
    return r.url, r.text[:1_500_000]


def _resolve(url: str, company: str, hop: int) -> dict[str, Any]:
    if _good(url, company):
        return {"url": url, "board": "", "why": "company site or hiring platform"}
    try:
        final, html = _get(url)
    except requests.RequestException as exc:   # the runner's real browser may still open it
        h = trust.host_of(url)
        if hop or trust.MESSENGER.search(h) or trust.AGGREGATOR.search(trust.site_name(h)[0]):
            return {"url": "", "board": "", "why": f"{h} could not be read ({type(exc).__name__}) and is not the company's site"}
        return {"url": url, "board": "", "why": "could not be checked"}
    host = trust.host_of(final)
    if _good(final, company):
        return {"url": final, "board": "", "why": "redirects to the company site"}
    if trust.MESSENGER.search(host):
        return {"url": "", "board": "", "why": f"leads to {host}, not to an application"}
    if _SHORT.match(host):
        return {"url": "", "board": "", "why": f"the short link never left {host}"}
    if _BOARD_JOB.search(final):
        return {"url": "", "board": final, "why": "leads to a job board"}
    got = choose(html, final, company)
    if got.get("url"):
        return {"url": got["url"], "board": "", "why": f"apply link found on {host}"}
    if got.get("board"):
        return {"url": "", "board": got["board"], "why": f"{host} sends applicants to a job board"}
    if got.get("next"):
        if hop < 1:
            r = _resolve(got["next"], company, hop + 1)
            if r["url"] and _good(r["url"], company) or r["board"]:
                return r
        return {"url": "", "board": "", "why": f"{host} only passes people on to {trust.host_of(got['next'])}, which is not the company's site"}
    if _never(host) or trust.AGGREGATOR.search(trust.site_name(host)[0]) or re.search(r"\.(blogspot|wordpress)\.", host):
        return {"url": "", "board": "", "why": f"{host} re-posts other companies' jobs and has no link to the company"}
    return {"url": final if hop == 0 else "", "board": "", "why": "unknown site with no way out: may be the employer's own small site"}


def resolve(url: str, company: str = "") -> dict[str, Any]:
    key = f"{url}|{company}".lower()
    with _lock:
        hit = _memo.get(key)
    if hit and time.time() - hit[0] < 6 * 3600:
        return hit[1]
    try:
        r = _resolve(url, company, 0)
    except Exception as exc:  # noqa: BLE001 - the check must never lose a job by crashing
        return {"url": url, "board": "", "why": f"check failed ({type(exc).__name__})"}
    with _lock:
        _memo[key] = (time.time(), r)
    return r

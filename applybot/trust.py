"""On which sites may the runner sign in or create an account (= hand over e-mail, phone, birth date and a password)?

Only the employer's own site, a known hiring platform (ATS), or the site a job BOARD itself names as the company page. Dec 18: links in LinkedIn posts
led to jobseager.com and codelura.com (job re-posters / paid referrals); the runner tried to register there for 15 minutes. Pure functions."""
from __future__ import annotations

import re
from urllib.parse import urlparse

ATS = re.compile(r"(^|\.)(myworkdayjobs|myworkdaysite|workday|greenhouse|lever|ashbyhq|smartrecruiters|successfactors|sapsf|jobs2web|taleo|icims|oraclecloud|"
                 r"zohorecruit|zrecruit|phenompeople|phenom|eightfold|bamboohr|recruitee|workable|jobvite|breezy|darwinbox|keka|avature|turbohire|pinpointhq|"
                 r"njoyn|peoplestrong|zwayam|ripplehire|freshteam|teamtailor|personio|ultipro|ukg|dayforcehcm|adp|csod|cornerstoneondemand|brassring|"
                 r"jobscore|applytojob|rippling|gem|joinsuperset|hirevue|skillate|springworks|recruitcrm|comeet|welcomekit|sutihr|hibob|"
                 r"paylocity|paycomonline|kula|trakstar|jazzhr|hiringthing|mynexthire|talentrecruit|greythr|ceipal|talentpool|zappyhire)"
                 r"\.(com|io|co|net|in|eu|ai|org|tech|hr|jobs|cloud)$|(^|\.)amazon\.(jobs|com)$|(^|\.)atoz\.amazon$", re.I)
# words in a domain NAME that say "we list other people's jobs"
AGGREGATOR = re.compile(r"job|career|hiring|hire|fresher|campus|intern|vacanc|recruit|naukri|rozgar|sarkari|placement|referral|alert|openings?", re.I)
MESSENGER = re.compile(r"(^|\.)(whatsapp\.com|wa\.me|t\.me|telegram\.(me|dog|org)|x\.com|twitter\.com|instagram\.com|facebook\.com|youtube\.com|youtu\.be|"
                       r"discord\.(gg|com)|chromewebstore\.google\.com|play\.google\.com|topmate\.io)$", re.I)
_GENERIC = {"the", "and", "ltd", "pvt", "private", "limited", "inc", "llc", "llp", "corp", "company", "corporation", "india", "global", "technologies", "technology", "tech",
            "solutions", "services", "group", "systems", "software", "consulting", "international", "labs", "digital", "hiring", "jobs", "job", "career", "careers",
            "freshers", "fresher", "alert", "confidential", "unknown", "team", "official", "leading", "client", "startup", "recruitment", "talent", "infotech"}
_OK_REST = re.compile(r"^(careers?|jobs?|india|in|group|global|tech|technologies|technology|infotech|solutions?|systems?|software|apps?|inc|corp|consulting|services?|"
                      r"labs?|ai|hq|get|join|the|work(at|with)?|digital|international|online|it)*$", re.I)
_BOARD_UID = re.compile(r"^(linkedin|indeed|naukri|careers|internshala|wellfound)[:_]", re.I)


_HOSTING = {"vercel.app", "netlify.app", "github.io", "pages.dev", "web.app", "firebaseapp.com", "herokuapp.com", "onrender.com", "blogspot.com",
            "wordpress.com", "wixsite.com", "weebly.com"}


def host_of(url: str) -> str:
    try:
        h = (urlparse(url if "//" in (url or "") else "https://" + (url or "")).hostname or "").lower()
    except ValueError:
        return ""
    return h[4:] if h.startswith("www.") else h


def site_name(host: str) -> tuple[str, str]:
    """('infosys', 'infosys.com'): the registrable name and domain (co.in / com.au style endings handled)."""
    p = (host or "").split(".")
    if len(p) < 2:
        return host or "", host or ""
    if len(p) >= 3 and ".".join(p[-2:]) in _HOSTING:   # dream-job-portal.vercel.app: the name is the owner's part
        return p[-3], ".".join(p[-3:])
    n = 3 if len(p) >= 3 and p[-2] in ("co", "com", "net", "org", "ac", "gov", "bank") and len(p[-1]) == 2 else 2
    return p[-n], ".".join(p[-n:])


def is_ats(host: str) -> bool:
    return bool(ATS.search(host or ""))


def is_company_site(host: str, company: str) -> bool:
    """The domain name carries the employer's name (and nothing that says 'job board')."""
    name, dom = site_name(host)
    name = re.sub(r"[^a-z0-9]", "", name)
    words = re.findall(r"[a-z0-9]+", (company or "").lower())
    own = [w for w in words if w not in _GENERIC]
    if not name or not own:
        return False
    joined, joined_all = "".join(own), "".join(words)
    if name in (joined, joined_all) or (len(joined) >= 4 and name.startswith(joined) and _OK_REST.match(name[len(joined):])):
        return True
    if len(words) >= 3 and name == "".join(w[0] for w in words if w not in ("the", "and", "ltd", "pvt", "limited", "private")):
        return True   # Tata Consultancy Services = tcs
    for w in own:
        if len(w) >= 3 and w in name:
            rest = name.replace(w, "", 1)
            if _OK_REST.match(rest) or (len(w) >= 5 and not AGGREGATOR.search(rest)):
                return True
        if len(w) >= 3 and w == name:
            return True
    return len(name) >= 5 and not AGGREGATOR.search(name) and joined.startswith(name)


def may_have_account(host: str, job: dict) -> bool:
    host = host_of(host)
    if host in ("localhost", "127.0.0.1"):   # the test portals on this PC
        return True
    if is_ats(host) or is_company_site(host, str(job.get("company") or "")):
        return True
    uid = str(job.get("uid") or "")
    if not uid or _BOARD_UID.match(uid):   # a job board (or you, by hand) named this very site as the company's own page
        return site_name(host)[1] == site_name(host_of(str(job.get("url") or "")))[1]
    return False


def refusal(host: str, job: dict) -> str:
    return (f"{host} is not {str(job.get('company') or 'the employer')[:50]}'s own site or a known hiring platform: no account made and no password typed there. "
            f"Apply by hand if you trust it")

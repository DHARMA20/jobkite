"""Answer bank: the standard questions job forms keep asking, answered from the profile without the AI.

Two parts:
  * bank_answer(field, profile): label/question wording (many aliases per question) -> the profile's answer.
    Works for long question labels too ("Are you legally authorized to work in India?").
  * alias_match(value, options): picks the dropdown/radio option that means the same thing
    ("India" = "IN" = "India (+91)" = "+91"; "Karnataka" = "KA"; "B.E." = "Bachelor of Engineering"; "Bangalore" = "Bengaluru").
An answer the bank is not sure about is still returned but flagged for review. Anything the bank does not know goes to the AI.
"""
from __future__ import annotations

import re
import unicodedata
from datetime import date, timedelta
from typing import Any, Callable

from . import degrees, person as who


def _n(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9+#.%@ ]+", " ", unicodedata.normalize('NFKD', (text or '')).encode('ascii', 'ignore').decode().lower())).strip()


# ------------------------------------------------------------------ option aliases
# Each group = words that mean the same thing in a form option. Matching is on normalized text.
_GROUPS: list[list[str]] = [
    # Nov 24 audit: an alias group must hold words of EQUAL meaning in every form. Removed: "indian" (matched "British Indian Ocean
    # Territory"), "graduate"/"graduation" (= postgraduate in US degree lists), "agree" (consent is not "yes"), "none"/"not applicable"
    # (not "no"), "student"/"graduate student" (not "fresher"), the source group's linkedin/website/other/social media (different answers).
    ["india", "in", "ind", "republic of india", "bharat", "+91", "91", "in +91", "india +91", "+91 india", "india 91"],
    ["indian citizen", "citizen of india", "i am a citizen of india", "indian national", "india citizen"],
    ["male", "m", "man", "mr", "mr.", "he him", "he/him"],
    ["yes", "y", "true", "yes i am", "yes i do", "yes i have"],
    ["no", "n", "false", "no i am not", "no i do not", "no i don t"],
    ["mobile", "cell", "cell phone", "mobile phone", "personal mobile", "phone mobile"],
    ["full time", "full-time", "permanent", "fulltime", "regular full time", "full time employee"],
    ["information technology", "it", "b.e. it", "be it", "b.e. information technology", "computer science and information technology"],
    ["bangalore", "bengaluru", "bengaluru karnataka", "bangalore karnataka", "blr"],
    ["mumbai", "bombay", "navi mumbai"],
    ["chhatrapati sambhajinagar", "aurangabad", "sambhajinagar", "aurangabad maharashtra"],
    ["pune", "pimpri chinchwad", "pcmc"],
    ["hyderabad", "secunderabad", "hyd"],
    ["job portal", "job board", "online job portal", "job site", "jobs portal", "job search website", "job website", "online job board"],
    ["company website", "career site", "careers page", "company career site", "company careers page", "company s website", "employer website"],
    ["fresher", "no experience", "0 years", "0 year", "less than 1 year", "less than 1", "0-1 years", "0 1 years", "less than one year",
     "recent graduate", "new graduate", "entry level", "entry-level"],
    ["immediate", "immediately", "0 days", "right away", "asap", "available immediately", "immediate joiner"],
    ["not a protected veteran", "i am not a protected veteran", "no i am not a protected veteran", "i am not a veteran", "not a veteran"],
    ["prefer not to say", "decline to self identify", "i do not wish to answer", "choose not to disclose", "prefer not to disclose"],
    ["english", "eng"],
    ["linkedin", "linked in", "linkedin.com"],
    ["asian", "asian indian", "south asian", "asian (indian)", "asian india"],
    ["general", "gen", "open", "unreserved", "ur", "general category", "open category"],
]

_STATES = {
    "andhra pradesh": "AP", "arunachal pradesh": "AR", "assam": "AS", "bihar": "BR", "chhattisgarh": "CG", "goa": "GA", "gujarat": "GJ",
    "haryana": "HR", "himachal pradesh": "HP", "jharkhand": "JH", "karnataka": "KA", "kerala": "KL", "madhya pradesh": "MP",
    "maharashtra": "MH", "manipur": "MN", "meghalaya": "ML", "mizoram": "MZ", "nagaland": "NL", "odisha": "OD", "punjab": "PB",
    "rajasthan": "RJ", "sikkim": "SK", "tamil nadu": "TN", "telangana": "TS", "tripura": "TR", "uttar pradesh": "UP",
    "uttarakhand": "UK", "west bengal": "WB", "delhi": "DL", "jammu and kashmir": "JK", "ladakh": "LA", "puducherry": "PY",
    "chandigarh": "CH",
}
for _name, _abbr in _STATES.items():
    _GROUPS.append([_name, _abbr.lower(), f"in-{_abbr.lower()}", f"{_name} india", f"{_abbr.lower()} india"])
_GROUPS.append(["telangana", "tg"])
_GROUPS.append(["delhi", "new delhi", "nct of delhi", "national capital territory of delhi"])

_MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"]
for _i, _m in enumerate(_MONTHS, 1):
    _GROUPS.append([_m, _m[:3], str(_i), f"{_i:02d}"])

_ALIAS: dict[str, list[str]] = {}
for _g in _GROUPS:
    _ng = [_n(x) for x in _g]
    for _x in _ng:
        _ALIAS.setdefault(_x, [])
        for _y in _ng:
            if _y not in _ALIAS[_x]:
                _ALIAS[_x].append(_y)

# These words are too generic to be matched loosely against long option texts (only exact / whole-option equality).
_STRICT_ONLY = {"in", "it", "be", "m", "n", "y", "na", "0", "ug", "gen", "ur", "now", "i am", "i do", "i have", "other", "online", "open",
                "regular", "graduate", "graduation", "no", "yes", "none", "true", "false", "agree"}


def alias_match(value: str, options: list[str]) -> str:
    """The option equivalent to value through the alias groups ("" when none)."""
    v = _n(value)
    if not v or not options:
        return ""
    if degrees.degree_of(value) or degrees.level_of(value):   # degrees have their own table: B.Tech is not B.E. when the list offers both
        hit = degrees.match(value, options)
        if hit:
            return hit
    norm = {o: _n(o) for o in options if str(o).strip()}
    alts = [v] + [a for a in _ALIAS.get(v, []) if a != v]
    # whole-option equality first
    for a in alts:
        for o, n in norm.items():
            if n == a:
                return o
    # option text that contains the alias as whole words ("India (+91)" holds "india"), longest alias first. Exactly ONE row may hold it
    # (two rows both holding "india" = ambiguous = no answer), and the row must not add a negation the value does not have.
    # Containment never DROPS words of the value: "Bachelor of Engineering" must not be found through its shorter alias "bachelor" inside
    # "Bachelor of Arts". Only the value itself, or a LONGER expansion of a short code ("B.E." -> "bachelor of engineering", "KA" -> "karnataka"),
    # may be looked for inside a row.
    neg = re.compile(r"(?<![a-z])(not|no|never|do not|don t|decline)(?![a-z])")
    vt = set(re.findall(r"[a-z0-9]+", v))
    for a in sorted(alts, key=len, reverse=True):
        if a in _STRICT_ONLY or len(a) < 3:
            continue
        if a != v and not vt <= set(re.findall(r"[a-z0-9]+", a)) and len(v.replace(".", "").replace(" ", "")) > 4:
            continue
        def lead_ok(n: str) -> bool:   # words BEFORE the alias name another thing ("Actuarial Science" is not "Science", Dec 5 Ensemble)
            m = re.search(rf"(?<![a-z0-9]){re.escape(a)}(?![a-z0-9])", n)
            lead = {w for w in re.findall(r"[a-z]{3,}", n[:m.start()])} if m else set()
            return lead <= (vt | set(re.findall(r"[a-z0-9]+", a)) | {"the", "and"})

        hits = [o for o, n in norm.items() if re.search(rf"(?<![a-z0-9]){re.escape(a)}(?![a-z0-9])", n)
                and bool(neg.search(n)) == bool(neg.search(v)) and lead_ok(n)]
        if len(hits) == 1:
            return hits[0]
        if len(hits) > 1:
            return ""
    return ""


def alts(value: str) -> list[str]:
    """Other wordings of the same answer (for a typeahead dropdown whose options the page does not show up front)."""
    out: list[str] = degrees.names(value)
    for a in _ALIAS.get(_n(value), []):
        if a != _n(value) and a not in _STRICT_ONLY and len(a) >= 2 and a not in out:
            out.append(a)
    return out[:6]


# ------------------------------------------------------------------ question rules
_FOREIGN = re.compile(
    r"\b(united states|u\.?s\.?a?\b|usa|america|united kingdom|u\.?k\b|uk\b|britain|england|europe|european|eu\b|canada|canadian|australia|new zealand|"
    r"singapore|uae|dubai|emirates|saudi|qatar|germany|france|netherlands|ireland|japan|china|malaysia|philippines|mexico|brazil|poland|romania|"
    r"israel|south africa|hong kong|switzerland|sweden|spain|italy)\b", re.I)

Rule = tuple[re.Pattern[str], Callable[[dict[str, Any], dict[str, Any], str], Any], bool]  # (pattern, answer fn, needs review)
RULES: list[Rule] = []


def _r(pattern: str, fn: Callable[[dict[str, Any], dict[str, Any], str], Any], review: bool = False) -> None:
    RULES.append((re.compile(pattern, re.I), fn, review))


def _const(value: str) -> Callable[[dict[str, Any], dict[str, Any], str], Any]:
    return lambda p, f, t: value


def _p(*path: str, default: str = "") -> Callable[[dict[str, Any], dict[str, Any], str], Any]:
    def get(p: dict[str, Any], f: dict[str, Any], t: str) -> Any:
        cur: Any = p
        for k in path:
            cur = (cur or {}).get(k) if isinstance(cur, dict) else None
        return str(cur) if cur not in (None, "") else default
    return get


def _edu(kind: str) -> Callable[[dict[str, Any], dict[str, Any], str], Any]:
    def get(p: dict[str, Any], f: dict[str, Any], t: str) -> Any:
        rows = p.get("education") or []
        def find(rx: str) -> dict[str, Any]:
            return next((e for e in rows if re.search(rx, (e.get("degree") or "") , re.I)), {})
        if kind in ("10", "tenth"):
            e = find(r"\bX\b|10")
            return e.get("percentage") or ""
        if kind in ("12", "twelfth"):
            e = find(r"XII|12")
            return e.get("percentage") or ""
        k = int(f.get("entry") or 0)   # education block k of a repeated section (the page reader counts them)
        e = rows[k] if k < len(rows) else ({} if k else (rows[0] if rows else {}))
        if kind == "cgpa":
            return e.get("cgpa") or ""
        if kind == "scale":
            return e.get("cgpa_scale") or "10"
        if kind == "pct":  # graduation percentage: given, else CGPA x 9.5 (common university conversion)
            if e.get("percentage"):
                return e["percentage"]
            try:
                return f"{float(e.get('cgpa')) * 9.5:.2f}"
            except (TypeError, ValueError):
                return ""
        return e.get(kind) or ""
    return get


def _age(p: dict[str, Any], f: dict[str, Any], t: str) -> Any:
    try:
        y, m, d = (int(x) for x in str(p["personal"]["date_of_birth"]).split("-"))
        today = date.today()
        return str(today.year - y - ((today.month, today.day) < (m, d)))
    except (KeyError, ValueError):
        return ""


_SIGN_SECTION = re.compile(r"self[- ]?identif|signature|sign(ed)? (here|below)|declaration|attest|acknowledg|disclosure|consent|certif|e-?sign", re.I)


def _signed_date(p: dict[str, Any], f: dict[str, Any], t: str) -> Any:
    """The date next to a signature (Workday Self Identify "Name / Date", declarations): TODAY, never the date of birth (Nov 24: the AI's
    note said "DOB" for this box). A bare "Date" counts only inside a signature-type section; elsewhere it is left to the AI."""
    label = re.sub(r"[*:\s]+$", "", str(f.get("label") or t)).strip().lower()
    if label == "date" and not _SIGN_SECTION.search(f"{f.get('section', '')} {f.get('heading', '')}"):
        return None
    return _date({"personal": {"date_of_birth": date.today().isoformat()}}, f, t)


def _date(p: dict[str, Any], f: dict[str, Any], t: str) -> Any:
    iso = str(p["personal"].get("date_of_birth") or "")
    try:
        y, m, d = iso.split("-")
    except ValueError:
        return iso
    hint = f"{f.get('placeholder', '')} {f.get('hint', '')} {f.get('label', '')}".lower()
    if f.get("type") == "date":
        return iso
    if re.search(r"mm\s*[/.-]\s*dd", hint):
        return f"{m}/{d}/{y}"
    if re.search(r"dd\s*[/-]\s*mm|dd/mm", hint):
        return f"{d}/{m}/{y}"
    if re.search(r"dd\s*\.\s*mm", hint):
        return f"{d}.{m}.{y}"
    if re.search(r"yyyy\s*-\s*mm", hint):
        return iso
    if re.search(r"dd\s*-\s*mmm|dd mmm", hint):
        return f"{d}-{_MONTHS[int(m) - 1][:3].title()}-{y}"
    return f"{d}/{m}/{y}"


def _salutation(p: dict[str, Any], f: dict[str, Any], t: str) -> Any:
    return "Mr" if (p["personal"].get("gender") or "").lower().startswith("m") else ("Ms" if (p["personal"].get("gender") or "").lower().startswith("f") else "")


def _address_line(n: int) -> Callable[[dict[str, Any], dict[str, Any], str], Any]:
    def get(p: dict[str, Any], f: dict[str, Any], t: str) -> Any:
        pe = p["personal"]
        if n == 1:
            return pe.get("address") or pe.get("city") or ""
        return ""
    return get


def _initials(p: dict[str, Any], f: dict[str, Any], t: str) -> Any:
    pe = p["personal"]
    return "".join(x[0].upper() for x in (pe.get("first_name"), pe.get("middle_name"), pe.get("last_name")) if x)


def _middle_initial(p: dict[str, Any], f: dict[str, Any], t: str) -> Any:
    m = p["personal"].get("middle_name") or ""
    return m[:1].upper()


def _full_with_middle(p: dict[str, Any], f: dict[str, Any], t: str) -> Any:
    return p["personal"].get("full_name") or ""


def _no_foreign(fn: Callable[[dict[str, Any], dict[str, Any], str], Any]) -> Callable[[dict[str, Any], dict[str, Any], str], Any]:
    """Authorization/sponsorship/relocation questions about another country are not answered here (the AI + you decide)."""
    return lambda p, f, t: None if _FOREIGN.search(t) else fn(p, f, t)


def _yn(key: str) -> Callable[[dict[str, Any], dict[str, Any], str], Any]:
    """Their own yes / no on file; "" (never a default) when they were not asked."""
    return lambda p, f, t: who.yes_no(p, key)


def _none_of() -> Callable[[dict[str, Any], dict[str, Any], str], Any]:
    """Declarations (court cases, conflicts of interest, backlogs...): "No" only for someone who said none of them apply."""
    return lambda p, f, t: "No" if who.yes_no(p, "nothing_to_declare") == "Yes" else ""


def _mode(kind: str) -> Callable[[dict[str, Any], dict[str, Any], str], Any]:
    """Office / remote work, from the work mode they chose ("Any", "Remote only", "On-site or hybrid")."""
    def get(p: dict[str, Any], f: dict[str, Any], t: str) -> Any:
        m = who.pref(p, "work_mode").lower()
        if not m or "any" in m:
            return "Yes" if m else ""
        return "Yes" if re.search("remote|home" if kind == "remote" else "site|office|hybrid", m) else "No"
    return get


def _in_box(f: dict[str, Any], iso: str, text: str) -> str:
    """A date in the form this box takes: a month box YYYY-MM, a date box YYYY-MM-DD, else words."""
    t = str(f.get("type") or "").lower()
    return iso[:7] if t == "month" else iso if t in ("date", "datetime-local") else text


def _can_start(p: dict[str, Any], f: dict[str, Any], t: str) -> str:
    return _in_box(f, _start_date(p), who.pref(p, "notice_period"))


def _job_date(p: dict[str, Any], f: dict[str, Any], t: str) -> str | None:
    """From / to date of the most recent (or the previous) job in the work history; None = not on file."""
    rows = p.get("experience") or []
    row = next((e for e in rows if not e.get("current")), {}) if re.search(r"previous", t) else (rows or [{}])[0]
    end = bool(re.search(r"\b(end|leaving|relieving|to) (date|month)\b", t))
    if end and row.get("current"):
        return None
    m, y = (str(row.get(f"{'end' if end else 'start'}_{k}") or "") for k in ("month", "year"))
    return _in_box(f, f"{y}-{int(m):02d}-01", f"{int(m):02d}/{y}") if m.isdigit() and y.isdigit() else None


def _grad_month(p: dict[str, Any], f: dict[str, Any], t: str) -> str | None:
    e = (p.get("education") or [{}])[0]
    m, y = str(e.get("end_month") or ""), str(e.get("end_year") or "")
    return _in_box(f, f"{y}-{int(m):02d}-01", f"{int(m):02d}/{y}") if m.isdigit() and y.isdigit() else None


def _interview_slot(p: dict[str, Any], f: dict[str, Any], t: str) -> str:
    """Nobody writes this on a resume: a weekday at 11:00 (the default of the form rules)."""
    d = date.today() + timedelta(days=3)
    d += timedelta(days=max(0, 7 - d.weekday()) if d.weekday() > 4 else 0)
    typ = str(f.get("type") or "").lower()
    return "11:00" if typ == "time" else d.isoformat() if typ == "date" else f"{d.isoformat()}T11:00" if typ == "datetime-local" else "Weekdays at 11:00 AM"


def _cgpa(p: dict[str, Any], f: dict[str, Any], t: str) -> str:
    """The score. A form that wants it on another scale ("GPA out of 4") is the person's to answer."""
    asked = re.search(r"(?:out of|scale of|scale) (\d+)", t)
    scale = str(_edu("scale")(p, f, t) or "")
    return "" if asked and scale and float(asked[1]) != float(re.sub(r"[^\d.]", "", scale) or 0) else _edu("cgpa")(p, f, t)


def _start_date(p: dict[str, Any]) -> str:
    days = who.notice_days(p)
    return "" if days is None else (date.today() + timedelta(days=max(14, days))).isoformat()


def _notice_in(p: dict[str, Any], unit: int) -> str:
    """The notice period in months (30) or whole weeks (7), as a number: 45 days = 1.5 months."""
    days = who.notice_days(p)
    return "" if days is None else str(round(days / 7)) if unit == 7 else f"{days / unit:.1f}".removesuffix(".0")


def _studying(p: dict[str, Any]) -> str:
    m = re.search(r"(?:19|20)\d\d", who.pref(p, "graduation_year") or str((p.get("education") or [{}])[0].get("end_year") or ""))
    return "" if not m else ("Yes" if int(m.group(0)) > date.today().year else "No")


def _worked_there(p: dict[str, Any], t: str) -> str:
    """"Have you worked for <company> before?": Yes when the question names one of their own employers."""
    names = [_n(str(e.get("employer") or "")) for e in p.get("experience") or []]
    return "Yes" if any(len(n) > 2 and n in t for n in names) else "No"


def _adult(p: dict[str, Any], f: dict[str, Any], t: str) -> str:
    age = str(_age(p, f, t) or "")
    return "" if not age.isdigit() and not p.get("education") else ("No" if age.isdigit() and int(age) < 18 else "Yes")


# --- identity / contact (many wordings per field)
_r(r"^(today'?\s?s date|current date|date signed|signed date|signature date|date of signature|date of (this )?(application|declaration|signing)|date)\s*\*?$", _signed_date)
_r(r"\b(first|given|fore) ?name\b|^name \(?first\)?|^preferred (first )?name|^nickname|^name you (go|like to be called) by|^what should we call you", _p("personal", "first_name"))
_r(r"\bmiddle (name|initial)\b", lambda p, f, t: _middle_initial(p, f, t) if re.search(r"initial", t) else p["personal"].get("middle_name", ""))
_r(r"\b(last|family|sur) ?name\b|^name \(?last\)?|^second name", _p("personal", "last_name"))
_r(r"\binitials?\b", _initials)
_r(r"^(salutation|title|prefix|mr/?ms|honorific)$|^(salutation|title|prefix)\b", _salutation)
_r(r"^(your |candidate |applicant |legal |complete |full )*(full )?name( as (per|on|in) .*)?$|^full name|^legal name|^name of (the )?(candidate|applicant)|^candidate name|^applicant name|^name as per|^your name$|^name$|^complete name",
   _full_with_middle)
_r(r"e-?mail|mail id|email id|^mail$", _p("personal", "email"))
_r(r"(phone|mobile|contact|whatsapp|cell)[ -]?(number|no\b|num\b|#)?\b.*(country|dial|isd|std) ?code|^(country|dial|isd|std) ?code|^calling code|^phone code|country (phone |calling |dialing )?code|(phone|mobile|calling|dialing|dial|isd) country|(dial|dialing|calling|isd) code", _p("personal", "phone_country_code"))
_r(r"(phone|telephone|mobile|contact)? ?(extension|ext\.?)$|^ext\.?$", _const(""))   # an optional extension stays empty (it must never get the phone number)
_r(r"(phone|mobile|contact|telephone) ?(device )?(type|kind)\b|^device type|^type of (phone|number)", _const("Mobile"))
_r(r"^(alternate|alternative|secondary|emergency|parent|guardian|father|mother)\b.*(phone|mobile|contact|number)", _const(""))
_r(r"\b(phone|mobile|contact number|cell|whatsapp|telephone)\b", _p("personal", "phone"))
_r(r"linked ?in", _p("links", "linkedin"))
_r(r"git ?hub", _p("links", "github"))
_r(r"portfolio|personal (web)?site|^website|\bblog\b|other (url|link|website)|^url$|^link$|personal url", _p("links", "portfolio"))
_r(r"leet ?code|hacker ?rank|code ?forces|code ?chef", _p("links", "leetcode"))
_r(r"date of birth|\bdob\b|birth ?date|born on|d\.o\.b", _date)
_r(r"^age\b|your age|age in years|how old are you", _age)
_r(r"^(gender|sex)\b|gender identity|^what is your gender|^your gender|identify (my|your|as).{0,12}gender|gender (you )?identify|\bgender\b.{0,25}(identify|as)|i am (a )?(male|female)", _p("diversity", "gender"))
_r(r"disabilit|differently.?abled|\bpwd\b|handicap|impairment", _p("diversity", "disability"))
_r(r"veteran|armed forces|military (service|status)|ex.?servicem|protected veteran", _p("diversity", "veteran"))
_r(r"hispanic|latin[oa]", _p("diversity", "hispanic_latino"))
_r(r"\brace\b|ethnicit|identify.{0,20}(race|ethnic)", _p("diversity", "race_ethnicity"))
_r(r"\bcaste\b|reservation category|^category$|social category|community category", _p("diversity", "caste_category"))
_r(r"(sexual orientation|lgbt|transgender|pronoun)", _const("Prefer not to say"))
_r(r"religion|religious", _const("Prefer not to say"))

_r(r"(are you|do you) (at least|over|above|older than) (18|eighteen)|18 years (of age )?or older|legal (working )?age|minimum age", lambda p, f, t: _adult(p, f, t))
_r(r"^nationality|^citizenship$|country of citizenship|citizen of which|^citizen$|which country are you a citizen|^country of (nationality|origin)", _p("personal", "nationality", default="India"))
_r(r"^place of birth|^birth ?place|^city of birth", _p("personal", "city"))
_r(r"^country of (residence)?$|^country( / region)?$|^country name$|country you (live|reside) in|^country of residence|current country|which country do you (live|reside)|^residing country|^resident country", _p("personal", "country"))
_r(r"^(current |your |home )?(state|province|region)( name| of residence)?$|^state of residence|state you (live|reside)", _p("personal", "state"))
_r(r"^(current |present |home )?(city|town)( of residence)?$|^city name|current city|city of residence|your city|which city (do|are)|^(current )?location$|^current location|where are you (currently )?(based|located|staying)|^present location|^home town|^hometown", _p("personal", "city"))
_r(r"pin ?code|postal ?code|post code|zip ?(code)?|\bpin\b", _p("personal", "pincode"))
_r(r"^address (line )?(1|one)\b|^street( address)?$|^address$|^current address|^present address|^residential address|^permanent address|^house|^address line$", _address_line(1))
_r(r"^address (line )?(2|two)\b|^apartment|^suite|^landmark", _address_line(2))

# --- work authorization / sponsorship / location preferences
# "Are you authorized to work ... WITHOUT requiring sponsorship" asks whether he is authorized (Yes); matching "sponsor" first answered No (Nov 20, Cigna).
# "only temporarily authorized ... anticipate requiring sponsorship" and "will you require sponsorship" stay No (below).
# Nov 24: "Do you have the RIGHT to work in India without sponsorship?" slipped past the old wording list into the "sponsor -> No" rule below and
# a wrong "No" was submitted (mock wd_v2). Any "can legally work ... without sponsorship / a visa" question is this question.
_r(r"\b(authori[sz]ed|eligible|permitted|legally able|entitled|right|permission|allowed|legally|lawfully|able)\b[^?]{0,60}\bwork\b[^?]{0,120}\bwithout\b[^?]{0,50}(sponsor|visa|immigration|work permit)",
   _no_foreign(_yn("authorized_to_work_in_india")))
_r(r"(sponsor|visa|work permit|employment pass|h-?1b|immigration)", _no_foreign(_yn("requires_visa_sponsorship")))
_r(r"(legally |lawfully )?(authori[sz]ed|eligible|permitted|entitled|allowed|right|legal right) .{0,25}work|work .{0,25}(authori[sz]ation|permit|eligib)|right to work|legally able to work",
   _no_foreign(_yn("authorized_to_work_in_india")))
_r(r"(willing|open|ready|happy|comfortable|able|fine|prepared|agree) .{0,15}(to )?(relocat|move|shift to)|relocation|ready to relocate|can you relocate",
   _no_foreign(_yn("willing_to_relocate")))
_r(r"(willing|open|ready|happy|comfortable|able|fine|prepared) .{0,20}(work|working).{0,15}(from )?(the )?(office|on-?site|onsite|hybrid|in[- ]person)|(work from|working from) (the )?office|on-?site (role|work)|hybrid (work|model|role)|\b(wfo|wfh)\b",
   _no_foreign(_mode("office")))
_r(r"(willing|open|ready|comfortable|able) .{0,20}(remote|work from home|wfh)|work from home|remote (work|role|position|job)", _no_foreign(_mode("remote")))
_r(r"preferred (work )?(location|city)|location preference|(desired|preferred) (job |work )?location|where would you like to work",
   _p("job_preferences", "preferred_locations"))
_r(r"(work|working) (mode|model|arrangement|preference|type)|preferred (work )?mode", _p("job_preferences", "work_mode"))
_r(r"(willing|open|ready|able) .{0,20}(travel)", _no_foreign(_yn("travel")))
_r(r"(willing|open|ready|able|comfortable) .{0,25}(shift|night|rotational|24 ?x ?7|weekend)", _yn("shifts"))

# --- written questions seen on "Application Questions" pages (Indian hiring forms)
_r(r"notice period.{0,25}\bmonths?\b|\bmonths?\b.{0,25}notice period", lambda p, f, t: _notice_in(p, 30))
_r(r"notice period.{0,25}\bweeks?\b|\bweeks?\b.{0,25}notice period", lambda p, f, t: _notice_in(p, 7))
_r(r"notice period.{0,25}(days|day)\b|(days|day).{0,25}notice period|how many days.{0,30}join|join.{0,25}(in )?(how many )?days", lambda p, f, t: "" if who.notice_days(p) is None else str(who.notice_days(p)))
_r(r"(primary|main|key|core|technical)( job| technical| tech)? skills?", lambda p, f, t: ", ".join(who.main_skills(p, 7)))
_r(r"(secondary|other|additional)( job| technical| tech)? skills?", lambda p, f, t: who.pref(p, "other_skills") or ", ".join(who.main_skills(p, 14)[7:]))
_r(r"current (location|city).{0,25}(city|state)|(city|state).{0,10}(and|&).{0,10}(state|city)", lambda p, f, t: ", ".join(x for x in (p["personal"].get("city"), p["personal"].get("state")) if x))
_r(r"current (annual )?(ctc|salary|compensation|package|pay)|present (annual )?(ctc|salary)", lambda p, f, t: "CTC:" + who.current_ctc(p))
_r(r"expected (annual )?(ctc|salary|compensation|package|pay)", lambda p, f, t: "CTC:" + str(p["job_preferences"].get("expected_ctc_lpa", "")))
_r(r"(start|joining|from|end|leaving|relieving|to) (date|month)\b.{0,20}\b(most recent|current|latest|last|present|previous) (job|role|position|company|employer|employment|organi[sz]ation)"
   r"|\b(most recent|current|latest|last|present|previous) (job|role|position|company|employer|employment)('?s)?.{0,12}\b(start|joining|from|end|leaving|relieving|to) (date|month)\b", _job_date)
_r(r"(current|present) (company|employer|organi[sz]ation)('?s)?( name)?|name of (your )?(current )?(company|employer)", lambda p, f, t: who.pref(p, "current_company") or who.current_job(p).get("employer") or ("Not applicable" if who.employed(p) == "No" else ""))
# Workday "Desired Annual Gross / Monthly Gross Salary" blocks (NCR, Nov 24: the AI picked US Dollar, 5000, and a start date in the past)
_r(r"salary currency|^currency\b|currency of (the )?salary", _const("Indian Rupee"))
_r(r"desired.{0,40}(annual|monthly).{0,25}gross|annual gross.{0,15}monthly gross|gross (annual|monthly) salary$", _const("Annual"))
_r(r"(please )?enter (the )?(salary|amount|ctc)( amount)?|salary amount|amount of (salary|ctc)", lambda p, f, t: str(int(float(re.search(r"[\d.]+", who.pref(p, "expected_ctc_lpa")).group(0)) * 100000)) if re.search(r"\d", who.pref(p, "expected_ctc_lpa")) else "")
# "When are you available to start?" (Genpact on Indeed, Nov 27: no rule matched and the AI typed 01/01/2026, a past date): a date box gets
# a real future date, a text box the notice period ("Immediate").
_r(r"when (are|will|would) you (be )?available|available to (start|begin|join|commence)|availability to start",
   _can_start)
_r(r"(preferred|convenient|suitable|best|available).{0,20}\b(interview|slot|time to (call|contact|talk))|interview (time|slot|date)", _interview_slot)
_r(r"when would you be able to start|able to start (employment|work|working)|start employment|earliest.{0,15}start|available start date|start date",
   lambda p, f, t: _start_date(p))
# --- job situation
_r(r"notice period|joining time|how (soon|quickly|fast) can you join|when can you (join|start)|earliest (start|joining|date)|availability to join|available to join|time to join|joining (date|availability)|date of joining|(start|available) (date|from)",
   _can_start)
_r(r"(currently|presently) (employed|working)|are you (employed|working)|employment status|current (employment|work) status|are you a (working )?professional", lambda p, f, t: who.employed(p))
_r(r"are you (a )?(fresher|fresh graduate|recent graduate|new graduate|student)|fresher or experienced|experience level|candidate type|applicant type|work status|experienced or fresher", lambda p, f, t: who.level_word(p))
_r(r"(currently|presently) (studying|pursuing|enrolled)|are you (still )?(a )?student|currently a student", lambda p, f, t: _studying(p))
_r(r"current (company|employer|organi[sz]ation)|present (company|employer)|last (company|employer)|most recent (company|employer)|employer name|name of (your )?(current )?employer", _p("job_preferences", "current_company"))
_r(r"(current|present|last) (job )?(title|designation|role|position)", lambda p, f, t: who.current_job(p).get("title") or ((p.get("experience") or [{}])[0].get("title") if not who.never_paid(p) else "Fresher") or "")
_r(r"current (ctc|salary|compensation|package|pay)|present (ctc|salary)|last drawn|(ctc|salary) (currently|at present)|existing (ctc|salary)|fixed ctc|annual (ctc|salary) (current|present)|what is your current (ctc|salary)",
   lambda p, f, t: "CTC:" + who.current_ctc(p))
_r(r"expected (ctc|salary|compensation|package|pay)|salary expectation|(ctc|salary|pay) expectation|desired (ctc|salary|compensation)|expected annual|expected remuneration|how much (do you )?(expect|want)",
   lambda p, f, t: "CTC:" + str(p["job_preferences"].get("expected_ctc_lpa", "")))
def _exp_months(p: dict, f: dict, t: str) -> str:
    """"Experience (Months)": the months the profile itself states ("About 8 months: ..."), never 0 next to them."""
    jp = p.get("job_preferences") or {}
    m = re.match(r"\D{0,12}(\d{1,2})\s*months?\b", str(jp.get("relevant_experience") or ""), re.I)
    return m.group(1) if m and (who.years(p) or 0) < 1 else (f"{who.years(p) * 12:.0f}" if who.years(p) is not None else "")


_r(r"(total|overall|relevant|work|professional) .{0,25}(experience|exp)\b.{0,12}\bmonths?\b|experience (in |\()months?", _exp_months)
_r(r"(total|overall) (years? of )?(work |professional |relevant |industry )?(experience|exp)\b|years of (professional |work |total |relevant )?experience$|how many years of (total |work |professional )?experience|total exp|(work|professional) experience in years",
   _p("job_preferences", "total_experience_years"))
_r(r"(any )?(previous|prior|past) (work )?experience$|do you have (any )?(prior |previous |work |professional )experience", lambda p, f, t: "" if who.years(p) is None else ("Yes" if who.years(p) >= 1 else "No"))
_r(r"(previously|ever|formerly) (been )?(employed|worked|work) (by|at|with|for)|(former|ex)[- ]?(employee|intern)|ever been (an )?(employee|employed)|worked (for|at|with) .{0,40} before|currently work(ing)? (for|at)",
   lambda p, f, t: _worked_there(p, t))
_r(r"(relative|relatives|family member|friend|referral|referred by|know anyone|acquaintance).{0,60}(work|employ|here|company)|employee referral|referred by (an )?employee|do you have a referral", _none_of())
# BOND / service agreement: willing to sign one = their own answer; a bond they are ALREADY under is a declaration
_r(r"(currently|already|presently|existing|previous|prior)\b.{0,30}\b(under|serving|bound (by|to)|have|has|any)\b.{0,25}\b(bond|service agreement)|"
   r"\b(under|serving) (a |an |any )?(bond|service agreement)\b(?!.{0,30}(willing|ok|okay|agree|accept|ready|comfortable))", _none_of())
_r(r"\b(bond|service (agreement|contract|commitment|period)|minimum (service|commitment|tenure)|lock[- ]?in( period)?|commit(ment)? (of )?\d+ ?(years?|yrs?|months?))\b", _yn("bond"))
_r(r"(owner|investor|shareholder|director|officer|partner|advisor|employee).{0,80}(affiliat|related|connected|associated)|(affiliat|related|connected|associated).{0,80}(owner|investor|shareholder|director|officer)|conflict of interest|"
   r"government (official|employee)|public official|politically exposed|(relative|spouse|family member|relation).{0,60}(employ|work|director|officer)|(currently )?bound by .{0,40}(non[- ]?compet|non[- ]?solicit|agreement|contract)|"
   r"restrictive covenant|non[- ]?solicit|non[- ]?disclosure agreement.{0,40}(current|previous) employer|any (legal|contractual) (restriction|obligation)|criminal|convicted|debarred|blacklisted|terminated from|dismissed|asked to resign", _none_of())
_r(r"(non[- ]?compete|notice served|serving notice|contractual obligation)", _none_of())
_r(r"^\W*(name of (the )?|which |specify (the )?)job (board|portal|site)|^\W*job (board|portal) name", _const("LinkedIn"))   # the follow-up of "How did you hear: Job Board" (Jefferies)
_r(r"how did you (hear|come to know|find|learn|get to know)|source of (application|hire|referral|information)|where did you (hear|find|see|learn)|^source$|hear about (us|this|the)|referral source|job source",
   _const("LinkedIn"))
_r(r"(convicted|conviction|criminal|felony|misdemeanou?r|pending (case|charges)|arrest)", _none_of())
_r(r"^(?!.*(programming|coding|code|framework|tech|skill|stack)).*(languages? (known|you speak|spoken|proficien)|spoken languages|mother tongue|^languages?$)", _p("job_preferences", "languages"))
_r(r"\benglish\b.*(proficien|level|fluen)|(proficien|level|fluen).*\benglish\b", _const("Fluent / Professional"))

def _degree_row(p: dict[str, Any], f: dict[str, Any]) -> str:
    """The page's own row for the highest degree ("Bachelor of Commerce (B.Com)"), '' when the options are unknown or none means it."""
    rank = ["doctorate", "master", "bachelor", "diploma"]
    have = [str(e.get("degree") or "") for e in p.get("education") or []]
    best = min((d for d in have if degrees.level_of(d) in rank), key=lambda d: rank.index(degrees.level_of(d)), default="")
    return degrees.match(best, [str(o) for o in f.get("options") or []]) if best else ""


# --- education
_r(r"^(highest )?(level of )?(education|qualification|degree)( level| completed| attained)?$|highest (level of )?(education|qualification|degree)|education level|qualification level|^qualification$|^degree( type| level)?$|^education$|level of education|^degree name|^education (degree|qualification)$",
   lambda p, f, t: _degree_row(p, f) or who.degree_level(p))
_r(r"^(field of study|branch|specialization|specialisation|major|stream|discipline|area of study)( of study| name)?$|^(course|program|programme)( name| of study)?$|^degree (specialization|branch|field)|branch of (study|engineering)|^what (did you|are you) study|^subject$|^education (field of study|major|speciali[sz]ation|discipline)$",
   _edu("field"))
def _university(p: dict[str, Any], f: dict[str, Any], t: str) -> Any:
    """The AFFILIATING university (education entry key `university`: an autonomous college still has one when a form asks). Entries without one give
    the institution."""
    u = _edu("university")(p, f, t)
    if u or re.search(r"\bboard\b", t or str(f.get("label") or ""), re.I):   # a school's BOARD is not its name
        return u
    return _edu("institution")(p, f, t)


# "Affiliated university", "University", "University name", "Name of the university" (no college / institute / school in the question)
_r(r"affiliat|^(?!.*(college|institut|school))(.*\b)?(name of (the )?university|university( name)?)\s*\*?$",
   _university)
_r(r"(college|university|institute|institution|school) (name|attended)|^(college|university|institution|institute)( name)?$|name of (the )?(college|university|institute|institution)|where (did|do) you (study|graduate)|alma mater|^education (institution|institute)|^school$",
   _edu("institution"))
_r(r"(graduation|passing|completion) month|month (and year )?of (graduation|passing|completion)", _grad_month)
_r(r"(year of|graduation|passing|passout|pass out|completion|degree completion|graduating|end) (year|date)|year of (passing|graduation|passout|completion)|when (did|will) you graduate|graduat(ed|ing|ion) in|batch( year)?$|^batch\b(?! size)|expected graduation|passing out",
   lambda p, f, t: who.pref(p, "graduation_year") or str((p.get("education") or [{}])[0].get("end_year") or ""))
_r(r"(start|joining|admission|enrol?lment|from) (year|date)\b.*(degree|college|graduation|education)|(degree|college|graduation|education).*(start|from) (year|date)", _edu("start_year"))
_r(r"\b(10th|tenth|ssc|x )\b.*(percent|%|marks|score|cgpa)|(percent|%|marks|score|cgpa).*\b(10th|tenth|ssc|std x)\b|class 10|class x\b|matric", _edu("10"))
_r(r"\b(12th|twelfth|hsc|xii|intermediate|higher secondary)\b.*(percent|%|marks|score|cgpa)|(percent|%|marks|score|cgpa).*\b(12th|twelfth|hsc|xii|intermediate)\b|class 12|class xii|plus two|\+2", _edu("12"))
_r(r"^(?!.*\b(maximum|max)\b).*\b(cgpa|gpa|cpi|spi|grade point)\b(?!.*(scale(?!( of)? \d)|out of(?! \d)|maximum|max))|graduation (cgpa|gpa)|degree (cgpa|gpa)|current (cgpa|gpa)|aggregate cgpa", _cgpa)
_r(r"(cgpa|gpa|cpi) (scale|out of|maximum|max)|scale of (cgpa|gpa)|(maximum|max) (cgpa|gpa)|out of how much", _edu("scale"))
_r(r"(graduation|degree|bachelor|b\.?e|b\.?tech|ug|under ?graduate|engineering|college|aggregate|overall|final|current).{0,20}(percentage|percent|%|marks|aggregate)|^(percentage|aggregate|overall percentage|aggregate percentage|marks)$",
   _edu("pct"))
_r(r"(active )?(backlog|arrear|atkt|kt)s?|(any )?(current|active|live) (backlog|arrear)|year ?gap|education gap|gap in (your )?(education|studies)", _none_of())

REVIEW_ONLY_EMPTY = True  # rules that return "" are for review (the user's own answer is unknown), never auto-fill


# Work-experience blocks (Taleo: "Employer . Required", "Job Title", "Current/Ending Salary"): the most recent job from the resume (profile.experience)
def _exp(key):
    """Work-history block k (field["block"], counted by the page reader) -> profile.experience[k]; a block with no profile entry = no answer."""
    def get(p, f, t):
        rows = p.get("experience") or []
        k = int(f.get("entry") or 0)
        return (rows[k] if k < len(rows) else {}).get(key, "")
    return get


_r(r"^(employer|employer name|company|company name|organi[sz]ation|organi[sz]ation name)( \.? ?required)?$", _exp("employer"))
_r(r"^(job )?title( \.? ?required)?$|^(position|designation|role)( held)?( \.? ?required)?$|^job title\b", _exp("title"))
_r(r"(current|ending|last)[ /]+(ending[ /]+)?(salary|ctc|pay|compensation)", lambda p, f, t: "CTC:" + who.current_ctc(p))


_MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _date_by_name(field: dict[str, Any], profile: dict[str, Any]) -> tuple[str, bool] | None:
    """Month / Year selects of an education or work-history block (Taleo: names like ..._education_startDate.month): the values come from the
    profile's education[0] / experience[0] (start_month, start_year, end_month, end_year). Unknown part -> no answer (never a guess)."""
    name = str(field.get("name") or "").lower()
    m = re.search(r"(educ\w*|exper\w*|employ\w*|work\w*)[^.]*?(start|end)date\.(month|year)", name)
    if not m:
        return None
    block = (profile.get("education") if m.group(1).startswith("educ") else profile.get("experience")) or [{}]
    val = str((block[0] or {}).get(f"{m.group(2)}_{m.group(3)}", "") or "").strip()
    if not val:
        return None
    if m.group(3) == "month":
        try:
            return _MONTHS[int(val) - 1], False
        except (ValueError, IndexError):
            return None
    return val, False


_THIRD_PARTY = re.compile(r"\b(references?|referee|referrer|referred by|emergency|father|mother|parent|spouse|guardian|husband|wife|manager|"
                          r"supervisor|recruiter|nominee|friend|relative|sibling|brother|sister|hr contact|reporting to|hiring manager)\b")
_IDENTITY = re.compile(r"\b(name|e-?mail|mail id|phone|mobile|contact|number|whatsapp|linked ?in|address|city|occupation|relationship)\b")


def bank_answer(field: dict[str, Any], profile: dict[str, Any]) -> tuple[str, bool] | None:
    """(value, needs_review) for a standard question, or None when the bank has no rule. Value "" = known question, no answer on file."""
    ftype = field.get("type")
    if ftype in ("checkbox", "file"):
        return None
    dated = _date_by_name(field, profile)
    if dated:
        return dated
    label = _n(field.get("label") or "")
    if not label or len(label) > 420:
        return None
    # A question about SOMEONE ELSE ("Reference's phone", "Father's name", "Emergency contact email", "Manager's name") is never answered with
    # the candidate's own details: known question, no answer on file (an optional field stays empty, a required one goes to the owner).
    if _THIRD_PARTY.search(label) and _IDENTITY.search(label):
        return ("", True)
    # an essay box is a real question for the AI, except short identity labels
    if ftype == "textarea" and len(label.split()) > 4 and len(label) > 130:
        return None
    text = label
    for rx, fn, review in RULES:
        if rx.search(label):
            try:
                value = fn(profile, field, text)
            except Exception:  # noqa: BLE001
                return None
            if value is None:
                return None  # a rule decided to leave it to the AI (e.g. a foreign-country question)
            value = str(value)
            if value and _wants_number(field) and not re.search(r"\d", value):
                # a NUMBER box (type=number, or the page refused the last value with a number hint: LinkedIn "Invalid input") never gets
                # words (Dec 4: "Immediate" was typed into LinkedIn's numeric "Notice Period" 20 times, overwriting the vision's "0")
                if re.match(r"(immediate|immediately|now|none|no|not applicable|n/?a|fresher)\b", value.strip(), re.I):
                    return ("0", review)
                return None   # the AI answers it with the page's error text
            return (value, review)   # value "" = a known question with no answer on file (left empty)
    return None


def _wants_number(field: dict[str, Any]) -> bool:
    hint = " ".join(str(field.get(k) or "") for k in ("error", "expects", "inputmode"))
    return str(field.get("type") or "").lower() == "number" or bool(re.search(r"only a number|numeric|whole number|decimal|digits? only|enter a number", hint, re.I))

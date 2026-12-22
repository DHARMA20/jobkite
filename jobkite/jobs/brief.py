"""The search brief: what ONE person wants, in any profession and at any level (made by apply/interview.py, saved as the pref "brief").

Every job is judged against it: job type, years, level, pay, place, words to avoid (all in code, below) and "is this the work they want" (the
AI, prompts below). There are no other search rules in the app: nothing about a profession, a level or a city belongs in this file.
The code rules are mirrored in cloud/src/index.js (briefTitle / briefBoard / briefDecide / briefPlace): keep them in sync.
"""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any

LEVELS = ["entry", "mid", "senior", "lead"]
TYPES = {"full_time": "full-time", "internship": "internship", "contract": "contract", "part_time": "part-time", "freelance": "freelance"}
_FACT_LEVEL = {"entry": 0, "mid": 1, "senior": 2, "lead_or_manager": 3}
_LI_TYPE = {"full_time": "F", "internship": "I", "contract": "C", "part_time": "P", "freelance": "C"}


def get() -> dict[str, Any]:
    """This user's brief; before the interview is finished an open one that rejects nothing (and searches nothing)."""
    from jobkite.core import users

    b = users.prefs().get("brief")
    return b if isinstance(b, dict) and b.get("roles") else OPEN


def exists() -> bool:
    return get() is not OPEN


def version(b: dict[str, Any]) -> str:
    """Part of the fit cache key: a changed brief judges every job again."""
    return hashlib.sha256(json.dumps(b, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:8]


def clean(b: dict[str, Any]) -> dict[str, Any]:
    """The AI's draft made safe: known values only, limits that cannot exclude the person's own level or their own job titles."""
    strs = lambda k, n: list(dict.fromkeys(str(x).strip() for x in b.get(k) or [] if str(x).strip()))[:n]  # noqa: E731
    num = lambda k: max(0.0, float(b.get(k) or 0))  # noqa: E731
    roles = strs("roles", 15)
    years = num("years")
    levels = [x for x in LEVELS if x in (b.get("levels") or [])] or (["entry"] if years < 1 else ["entry", "mid"] if years < 3 else ["mid", "senior"])
    lo, hi = LEVELS.index(levels[0]), LEVELS.index(levels[-1])
    # the range of "minimum years" a job may ask. What the person said wins ("2+ but less than 5" = 2 to 4.9, whatever they have themselves)
    lo_y, hi_y = num("min_years"), num("max_years") or years
    hi_y = max(hi_y, lo_y, 0.9 if years < 1 else 0.0)   # a beginner may still take "6 months"
    own = " ".join(roles).lower()
    avoid = [w.lower() for w in strs("avoid_words", 150)]
    avoid = [w for w in avoid if not any(w != x and re.search(rf"(?<!\w){re.escape(w)}(?!\w)", x) for x in avoid)]   # "home" next to "home care": the phrase is meant
    return {
        "want": str(b.get("want") or "").strip()[:1600], "roles": roles, "headline": str(b.get("headline") or "").strip()[:120],
        "summary": str(b.get("summary") or "").strip()[:400], "years": years,
        "max_years": hi_y, "min_years": lo_y,
        "levels": LEVELS[lo:hi + 1],   # no holes: entry + senior means mid too
        "types": [t for t in TYPES if t in (b.get("types") or [])] or ["full_time"],
        "cities": strs("cities", 12), "remote": b.get("remote") if b.get("remote") in ("yes", "no", "only") else "yes",
        "min_pay_lpa": min(num("min_pay_lpa"), 200.0), "postgrad": bool(b.get("postgrad")),
        # a word that is part of a job title they asked for can never be an "avoid" word
        "avoid_words": [w for w in avoid if (len(w) > 2 or re.search(r"\d", w)) and not re.search(rf"(?<!\w){re.escape(w)}(?!\w)", own)],
        "keep_words": [w.lower() for w in strs("keep_words", 40)],   # optional: a title with one of these ignores the avoid words
        "points": strs("points", 8),
    }


OPEN: dict[str, Any] = clean({"levels": LEVELS, "types": list(TYPES), "max_years": 99, "postgrad": True})


# ---------------------------------------------------------------- free rules (no AI)

def title_pattern(b: dict[str, Any]) -> list[tuple[str, str]]:
    """[(category, regex)] for titles that are clearly out. Only plain cases: everything unsure goes to the AI."""
    own = " ".join(b["roles"]).lower()
    top = LEVELS.index(b["levels"][-1])
    word = lambda ws: r"(?<!\w)(?:" + "|".join(re.escape(w) for w in ws if w not in own) + r")(?!\w)" if [w for w in ws if w not in own] else ""  # noqa: E731
    out = [("off_target", word(b["avoid_words"]))]
    if "internship" not in b["types"]:
        out.append(("wrong_type", word(["intern", "internship", "apprentice", "apprenticeship"])))
    if "part_time" not in b["types"]:
        out.append(("wrong_type", word(["part time", "part-time"])))
    if top < 2:
        out.append(("too_senior", word(["senior", "sr", "principal"])))
    if top < 3:   # "manager" alone is a job, not a level (store manager, account manager): left to the AI
        out.append(("too_senior", word(["director", "vice president", "vp", "avp", "head of", "team lead", "tech lead", "chief"])))
    return [(c, p) for c, p in out if p]


# "Accountant (6-8 yrs)", "Engineer 5+ years": the years a title itself asks for
TITLE_YEARS = r"(\d+(?:\.\d+)?)\s*(?:\+\s*)?(?:(?:-|\u2013|to)\s*\d+\s*)?(?:yrs|years|year|yr)\b"


def keep_pattern(b: dict[str, Any]) -> str:
    return r"(?<![a-z])(?:" + "|".join(re.escape(w) for w in b["keep_words"]) + ")" if b.get("keep_words") else ""


def title_excluded(b: dict[str, Any], title: str) -> tuple[str, str] | None:
    t = re.sub(r"\s+", " ", re.sub(r"[(),|/]", " ", str(title or "").lower()))
    keep = keep_pattern(b)
    for category, pattern in title_pattern(b):
        m = re.search(pattern, t)
        if m and not (category == "off_target" and keep and re.search(keep, t)):
            return category, m.group(0)
    m = re.search(TITLE_YEARS, str(title or ""), re.I)
    if m and float(m.group(1)) > b["max_years"] and b["max_years"] < 40 and not (b["years"] < 1 and re.search("fresher", t)):
        return "needs_experience", m.group(0)
    return None


def top_pay(job: dict[str, Any]) -> float:
    """The HIGHEST salary the board's own pay field states, in lakhs a year; 0 = not stated or unreadable."""
    t = str(job.get("salary") or "").lower().replace(",", "")
    nums = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", t)]
    if not nums:
        return 0.0
    if re.search(r"lpa|lakh|lac", t):
        return max((n for n in nums if n <= 200), default=0.0)
    big = [n for n in nums if n >= 1000]
    if big and re.search(r"month|/mo\b", t):
        return max(big) * 12 / 100000
    if big and re.search(r"year|annum|\bpa\b|p\.a", t):
        return max(big) / 100000
    return 0.0


def place_ok(b: dict[str, Any], job: dict[str, Any]) -> bool:
    from jobkite.core import search_config as cfg
    from jobkite.jobs import apify_jobs as a

    loc = str(job.get("location") or "").lower()
    words = city_words(b, cfg.CITY_ALIASES)
    if a._FOREIGN.search(loc) and "india" not in loc and not any(w in loc for w in words):
        return False
    remote = bool(a._WFH.search(loc))
    if b["remote"] == "only":
        return remote or bool(a._VAGUE.match(loc))
    if remote:
        return b["remote"] == "yes" or any(w in loc for w in words)
    return not words or any(w in loc for w in words) or bool(a._VAGUE.match(loc) or a._STATE_ONLY.match(loc) or a._NATIONWIDE.search(loc))


def city_words(b: dict[str, Any], aliases: dict[str, list[str]]) -> list[str]:
    return sorted({w for c in b["cities"] for w in aliases.get(c.lower(), [c.lower()])})


def _platform_years(job: dict[str, Any]) -> float | None:
    m = re.match(r"\s*(\d+(?:\.\d+)?)\s*(?:-\s*\d+\s*|\+\s*)years", str(job.get("experience") or ""), re.I)
    return float(m.group(1)) if m else None


def _upper(text: Any) -> float | None:
    """The upper end of a range ("0-3 years" = 3). A "0-3 years" job is fine for someone who wants 2 to 5; "0-1 years" is not."""
    m = re.search(r"\d+(?:\.\d+)?\s*(?:-|\u2013|to)\s*(\d+(?:\.\d+)?)\s*\+?\s*(?:years|year|yrs|yr)", str(text or ""), re.I)
    return float(m.group(1)) if m else None


def board_reject(b: dict[str, Any], job: dict[str, Any], text_years: float | None, fresh_text: bool) -> tuple[str, str] | None:
    """Free rejects before any AI call (after the shared ones: blocklist, batch, age)."""
    hit = title_excluded(b, job.get("title", ""))
    if hit:
        return hit[0], f'Title contains "{hit[1]}"'
    pay = top_pay(job)
    if b["min_pay_lpa"] and pay and pay < b["min_pay_lpa"]:
        return "low_pay", f"Pays up to {pay:g} LPA; you want {b['min_pay_lpa']:g}+"
    beginner_ok = b["years"] < 1 and fresh_text   # "3+ years, but freshers with good projects welcome": the AI reads it
    asked, top = _platform_years(job), _upper(job.get("experience"))
    if asked is not None and asked > b["max_years"] and not beginner_ok:
        return "needs_experience", f"{job.get('source')} lists {job.get('experience')}"
    if top is not None and top < b["min_years"]:
        return "too_junior", f"{job.get('source')} lists {job.get('experience')}"
    if text_years is not None and text_years >= 3 and text_years > b["max_years"] and not beginner_ok:
        return "needs_experience", f"The post asks for {text_years:g}+ years"
    return None


_LEVEL_WORD = re.compile(r"senior|\bsr\b|lead|principal|staff|manager|head|director|architect|chief|\b(?:ii|iii|iv)\b", re.I)
_LEVEL_PROOF = re.compile(r"\d+\s*\+?\s*(?:-|\u2013|to)?\s*\d*\s*(?:years?|yrs?)|\bsenior\b|\blead\b|principal|experienced|expert|seasoned|mid[- ]level", re.I)


def decide(b: dict[str, Any], facts: dict[str, Any], job: dict[str, Any], text_years: float | None) -> tuple[str, str]:
    """The AI's facts against the brief -> (decision, category)."""
    kind = facts.get("employment_type")
    kind = "internship" if kind == "internship_then_full_time" or re.search("internship", str(job.get("experience") or ""), re.I) else kind
    if kind not in (None, "unclear") and kind not in b["types"]:
        return "reject", "wrong_type"
    years = facts.get("min_years_required")
    years = years if isinstance(years, (int, float)) else None
    beginner_ok = b["years"] < 1 and bool(facts.get("freshers_welcome"))
    if not beginner_ok:
        for asked in (years, _platform_years(job), text_years if years is None else None):
            if asked is not None and asked > b["max_years"]:
                return "reject", "needs_experience"
    lo, hi = LEVELS.index(b["levels"][0]), LEVELS.index(b["levels"][-1])
    level = _FACT_LEVEL.get(str(facts.get("seniority")))
    proof = str(facts.get("experience_evidence") or "")
    if years is None and level is not None:   # a stated number of years outranks the level word
        # a level with no word for it in the title and no quote is the model's guess from a short post
        if level > hi and not beginner_ok and (level == 3 or _LEVEL_WORD.search(str(job.get("title") or "")) or _LEVEL_PROOF.search(proof)):
            return "reject", "too_senior"
        if level < lo:
            return "reject", "too_junior"
    if years is None and hi == 0 and not beginner_ok and re.search("mid-senior", str(job.get("experience") or ""), re.I):
        return "reject", "too_senior"   # LinkedIn's own level field, for someone who only takes entry-level jobs
    if b["min_years"]:
        top = max((x for x in (_upper(job.get("experience")), _upper(proof)) if x is not None), default=None)
        if years < b["min_years"] and (top is None or top < b["min_years"]) if years is not None else b["min_years"] >= 2 and bool(facts.get("freshers_welcome")) and (top is None or top < b["min_years"]):
            return "reject", "too_junior"
    if facts.get("needs_postgrad") and not b["postgrad"]:
        return "reject", "needs_postgrad"
    return "keep", "ok"


def best_case(b: dict[str, Any]) -> dict[str, Any]:
    """The friendliest facts for this person: if even these are rejected, reading the rest of the post cannot help."""
    return {"employment_type": b["types"][0], "min_years_required": b["min_years"], "freshers_welcome": b["years"] < 1,
            "seniority": b["levels"][0], "needs_postgrad": False, "experience_evidence": "freshers welcome" if b["years"] < 1 else ""}


# ---------------------------------------------------------------- prompts

def describe(b: dict[str, Any]) -> str:
    types = ", ".join(TYPES[t] for t in b["types"])
    return (f"WANTS: {b['want']}\nJob titles: {', '.join(b['roles'])}. Type: {types}. Level: {' to '.join(dict.fromkeys([b['levels'][0], b['levels'][-1]]))}. "
            f"Experience: {b['years']:g} years; takes jobs asking for {b['min_years']:g} to {b['max_years']:g} years." + (f" AVOID: {', '.join(b['avoid_words'][:30])}." if b["avoid_words"] else ""))


WHY = {"level": "too_senior", "junior": "too_junior", "field": "off_target", "avoid": "off_target", "type": "wrong_type"}


def title_prompt(b: dict[str, Any]) -> str:
    return f"""Screen job titles for one person.
{describe(b)}
drop=true ONLY if the title ALONE makes it clear the job is not for them, with why:
level = clearly above the level they want; junior = clearly below it; type = a job type they do not want (internship, part-time...);
field = clearly a different line of work; avoid = something they asked to avoid.
Related, generic or unsure titles ("Executive", "Associate", "Officer", "Analyst", "Coordinator", "Trainee", "Manager"): drop=false, why="".
Dropping a good job is much worse than keeping a bad one."""


def fit_prompt(b: dict[str, Any], skills: str) -> str:
    return f"""Is each job the work this person wants and can realistically do? They can be in any profession.
PERSON: {b['summary']} Skills: {skills}
{describe(b)}

Judge the daily duties, never the title alone. Per job:
stack: the 2-4 main skills, tools or duties.
fit: strong = the work they asked for. partial = close to it, or one of the related kinds they accept, and their skills are a real part of it.
 none = a different line of work, something they asked to avoid, or it REQUIRES a licence, degree or main skill they do not have.
 A post too short to tell, with a fitting title = partial.
code: true for strong and partial, false for none.
why: max 8 words, the main work + why."""


SECOND_LOOK = """Second look: a quick check said this job is NOT for this person. Read the WHOLE post (duties, requirements, who it is for). Keep it (fit strong/partial, code=true) if the real daily work is what they want or a related kind they accept; reject only if the work, or a hard requirement, clearly isn't theirs. Same output."""


def degree(b: dict[str, Any]) -> str:
    return "a master's" if b["postgrad"] else "a bachelor's at most"


def linkedin_types(b: dict[str, Any]) -> str:
    """LinkedIn's f_JT filter."""
    return ",".join(dict.fromkeys(_LI_TYPE[t] for t in b["types"]))


def naukri_years(b: dict[str, Any]) -> list[str]:
    """Naukri shows the jobs open to someone with N years: their own years, plus the low end of a wide range they asked for."""
    own = int(min(max(b["years"], b["min_years"]), b["max_years"]))
    return list(dict.fromkeys([str(own)] + ([str(int(b["min_years"]))] if own - b["min_years"] >= 2 else [])))


def post_queries(b: dict[str, Any]) -> list[str]:
    """LinkedIn hiring-post searches (max 6 terms each, see li_posts.MAX_TERMS)."""
    return [f'"{r}" AND hiring' for r in b["roles"][:7]] + [f'"{b["roles"][0]}" AND "send your resume"']


def cloud(b: dict[str, Any]) -> dict[str, Any]:
    """What the Worker needs for the same decisions."""
    from jobkite.core import search_config as cfg

    return {**b, "title_patterns": title_pattern(b), "city_words": city_words(b, cfg.CITY_ALIASES), "keep_pattern": keep_pattern(b)}

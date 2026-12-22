"""What THIS person says about themselves, in the shape forms ask for it. Every prompt and answer rule reads it from here, so nothing about a
profession, a level, a salary or a country lives in the code. A fact they never gave is "" (= ask them), never a default.

Source: profile["job_preferences"] + experience + education (filled from the resume, the interview and the Profile page).
"""
from __future__ import annotations

import re
from typing import Any


def prefs(p: dict[str, Any]) -> dict[str, Any]:
    return p.get("job_preferences") or {}


def pref(p: dict[str, Any], key: str) -> str:
    return str(prefs(p).get(key) or "").strip()


def yes_no(p: dict[str, Any], key: str) -> str:
    """"Yes (any city)" -> "Yes"; "" when it was never answered."""
    v = pref(p, key).lower()
    return "Yes" if re.match(r"yes|true|open|willing", v) else ("No" if re.match(r"no\b|false|not ", v) else "")


def years(p: dict[str, Any]) -> float | None:
    m = re.search(r"\d+(?:\.\d+)?", pref(p, "total_experience_years"))
    return float(m.group(0)) if m else None


def current_job(p: dict[str, Any]) -> dict[str, Any]:
    return next((e for e in p.get("experience") or [] if e.get("current") is True), {})


def never_paid(p: dict[str, Any]) -> bool:
    """No full-time work so far: there is no current salary to state."""
    return years(p) == 0 and not current_job(p) and not pref(p, "current_company")


def employed(p: dict[str, Any]) -> str:
    return "Yes" if current_job(p) or pref(p, "current_company") else ("No" if years(p) is not None or p.get("experience") else "")


def current_ctc(p: dict[str, Any]) -> str:
    """Current pay in LPA. Portals refuse 0, so someone who never had a salary enters 1; everyone else must have told us."""
    v = pref(p, "current_ctc_lpa")
    m = re.search(r"\d+(?:\.\d+)?", v.replace(",", ""))
    if m and float(m.group(0)) > 0:
        return v
    return "1" if never_paid(p) else ""


def notice_days(p: dict[str, Any]) -> int | None:
    v = pref(p, "notice_period").lower()
    if re.search(r"immediate|right away|\bnow\b|no notice|\bnone\b", v):
        return 0
    m = re.search(r"(\d+)\s*(day|week|month)?", v)
    return int(m.group(1)) * {"week": 7, "month": 30}.get(m.group(2) or "day", 1) if m else None


def split(value: Any) -> list[str]:
    return [x.strip() for x in (value if isinstance(value, list) else str(value or "").split(",")) if str(x).strip()]


def main_skills(p: dict[str, Any], n: int = 12) -> list[str]:
    got = split(prefs(p).get("core_skills"))
    if not got:
        sk = p.get("skills")
        got = [i for r in (sk.get("rows") or []) for i in r.get("items", [])] if isinstance(sk, dict) else split(sk)
    return got[:n]


def degree_level(p: dict[str, Any]) -> str:
    """The highest FINISHED level of study in the words forms use ("Bachelor's degree")."""
    levels = [("Doctorate", r"ph\.?\s?d|doctor of phil"), ("Master's degree", r"master|post ?grad|\bm\.?\s?(tech|sc|e|a|com|ca|ba|ed|pharm|s|phil)\b|\bpgdm?\b"),
              ("Bachelor's degree", r"bachelor|\bb\.?\s?(tech|sc|e|a|com|ca|ba|ed|pharm|arch|ds|voc)\b|\bmbbs\b|\bll\.?b\b|graduat"),
              ("Diploma", r"diploma|polytechnic|\biti\b|\bgnm\b|\banm\b"), ("High School", r"\b(xii|12|hsc|higher secondary|x|10|ssc|secondary|matric)\b")]
    text = [f"{e.get('degree')}".lower() for e in p.get("education") or []]
    return next((name for name, rx in levels if any(re.search(rx, t) for t in text)), "")


def level_word(p: dict[str, Any]) -> str:
    y = years(p)
    return "" if y is None else ("Fresher" if y < 1 else "Experienced")


def rules(p: dict[str, Any]) -> str:
    """The lines every form-filling prompt gets next to the facts."""
    say = lambda key, what: f"{what}: {yes_no(p, key) or 'NOT STATED (ask when required)'}"  # noqa: E731
    ctc, skills, new = current_ctc(p), main_skills(p), never_paid(p)
    out = ["ABOUT THIS PERSON (their own answers; use them as they are):",
           "- Level: " + ("a fresher, no full-time experience yet; internships, projects and training count as experience with a skill" if new
                          else f"{pref(p, 'total_experience_years') or '?'} years of experience; the years with one tool or duty come from the work history, never more than the total"),
           ("- Salary: never had one, but portals refuse 0: for ANY current / last / fixed / variable salary field enter 1" if new
            else f"- Current salary: {ctc + ' LPA' if ctc else 'NOT STATED (ask when required, never guess)'}")
           + f"; expected salary: {pref(p, 'expected_ctc_lpa') + ' LPA' if pref(p, 'expected_ctc_lpa') else 'NOT STATED (ask when required)'}",
           f"- Notice period: {pref(p, 'notice_period') or 'NOT STATED (ask when required)'}; work mode: {pref(p, 'work_mode') or 'not stated'}",
           "- " + "; ".join((say("willing_to_relocate", "relocate"), say("shifts", "night / rotating shifts and weekends"), say("travel", "travel for work"),
                             say("bond", "service bond / minimum stay"))),
           "- Current employer / title when a form asks: " + ("the current entry of the work history" if employed(p) == "Yes" else
                                                                "the most recent work entry" + ('; with none, "Fresher"' if new else ""))]
    if skills:
        out.append(f"- MAIN SKILLS (rate these highest: 8 of 10, 4 of 5, Advanced): {', '.join(skills)}. Other skills on the resume: 7 of 10 / Intermediate.")
    if pref(p, "languages"):
        out.append(f"- Languages: {pref(p, 'languages')}")
    out.append("- Criminal record, court cases, conflicts of interest, relatives at the company, backlogs: "
               + ("none" if yes_no(p, "nothing_to_declare") == "Yes" else "NOT STATED (ask when required)"))
    return "\n".join(out)

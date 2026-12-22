"""Real AI on hard cases: three invented people, tricky posts, the answer we expect. Run: python -m scripts.check_filter [name]

Uses your AI key (about 30 short posts). Your own search and saved answers are not touched. Saw a wrong decision? Add it here first, then fix
`jobkite/jobs/brief.py` (what is accepted) or the prompts in `llm_filter.py` (what the AI reads out of a post)."""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

os.environ["FP_USERS_DIR"] = tempfile.mkdtemp(prefix="jobkite-check-")   # before the app is imported: its own empty data folder

from jobkite.apply import applicant  # noqa: E402
from jobkite.core import users  # noqa: E402
from jobkite.jobs import brief, llm_filter  # noqa: E402

FILLER = "Our culture values curiosity, inclusion and impact across teams worldwide. " * 45

PEOPLE: dict[str, tuple[dict, list[str], list[tuple[str, str, str, str]]]] = {
    "first job, code": (
        {"want": "A first full-time job as a Python, backend or AI developer", "headline": "Computer science graduate", "summary": "Graduate, no work experience. Python, FastAPI, SQL, machine learning projects.",
         "roles": ["Python Developer", "Backend Developer", "AI Engineer", "Data Scientist"], "years": 0, "min_years": 0, "max_years": 0.9, "levels": ["entry"], "types": ["full_time"]},
        ["Python", "FastAPI", "SQL", "Machine learning"], [
            ("keep", "Python Developer", "0-1 years", "Full-time role. Candidates with 6 months of internship experience preferred. Build Django APIs."),
            ("keep", "Backend Developer", "3-5 years", "3-5 years preferred, but if you have no experience and strong projects, apply anyway. Python and PostgreSQL. Full-time."),
            ("keep", "Python Developer", "", "We are a BPO company building internal tools. You will develop APIs in Django and automate workflows. Freshers can apply. Full-time."),
            ("reject", "Python Developer", "", "This is a 6-month internship with a stipend of 15k. Work on Flask APIs."),
            ("reject", "AI Engineer", "", "Join us to build AI products in Python. " + FILLER + " What you bring: 4+ years of experience building ML systems in production."),
            ("reject", "Technical Support Engineer (Python)", "", "Handle customer tickets over phone, rotational shifts, voice process, basic Python scripting knowledge a plus."),
            ("reject", "Senior Python Developer", "", "Build APIs in Python. Lead a team of five."),
            ("reject", "Python Developer", "", "We are a company with 15 years of experience in fintech. You need 2 years of professional experience in Django."),
        ]),
    "accountant, 2+ but under 5": (
        {"want": "Accounting and GST work", "headline": "Accountant, 3 years", "summary": "Accountant with 3 years in Tally, GST returns and bank reconciliation.",
         "roles": ["Accountant", "GST Accountant", "Accounts Executive"], "years": 3, "min_years": 2, "max_years": 4.9, "levels": ["entry", "mid"], "types": ["full_time"]},
        ["Tally", "GST", "Excel", "Bank reconciliation"], [
            ("keep", "Accountant", "", "Prepare GST returns and monthly books in Tally. 2 to 4 years of experience. Full-time."),
            ("keep", "Accounts Executive", "", "Minimum 3 years in accounts payable, reconciliation and TDS. Permanent position."),
            ("keep", "Accountant", "1-3 years", "1-3 years of experience in Tally and GST. Full-time, on-site."),
            ("reject", "Accountant", "", "Freshers only, 0-1 years. Basic Tally. Full-time."),
            ("reject", "Accountant", "", "At least 5 years of experience in manufacturing accounts. Full-time."),
            ("reject", "Finance Manager", "", "Lead the finance team of eight, own budgets and audits. 10+ years."),
            ("reject", "Accountant", "3 years", "Contract for 6 months, 3 years of experience in GST needed."),
            ("reject", "Sales Executive", "2-4 years", "Sell accounting software door to door. Monthly targets. 2-4 years in field sales."),
        ]),
    "nurse, 6 years": (
        {"want": "ICU or emergency nursing in a hospital", "headline": "ICU nurse, 6 years", "summary": "Registered nurse, B.Sc Nursing, 6 years in ICU and emergency.",
         "roles": ["Staff Nurse", "ICU Nurse", "Nurse In-charge"], "years": 6, "min_years": 0, "max_years": 9, "levels": ["entry", "mid", "senior"], "types": ["full_time"], "avoid_words": ["home care"]},
        ["ICU care", "Emergency care", "Ventilator care", "BLS"], [
            ("keep", "ICU Staff Nurse", "2-6 years", "Care for ventilated patients in a 20-bed ICU. GNM or B.Sc Nursing. Full-time, rotating shifts."),
            ("keep", "Senior Staff Nurse, Emergency", "", "5+ years in emergency care. Guide junior nurses on the shift. Full-time."),
            ("reject", "Nursing Superintendent", "", "Head all nursing services of the hospital. 15+ years, including 5 years in administration."),
            ("reject", "Home Care Nurse", "", "Visit patients at home for daily care. Full-time."),
            ("reject", "Medical Coder", "0-2 years", "Assign ICD-10 codes to patient records at a desk. Nursing graduates can apply. Full-time."),
            ("reject", "Nursing Tutor", "", "Teach GNM students in our college. M.Sc Nursing is mandatory. Full-time."),
        ]),
}


def main(only: str = "") -> int:
    users.set_current(users.session_user(users.register_local()))   # an account of its own, in the temporary folder
    resume = Path(os.environ["FP_USERS_DIR"]) / "resume.txt"
    applicant.resume_path = lambda *a, **k: resume
    bad = total = 0
    for who, (raw, skills, cases) in PEOPLE.items():
        if only and only not in who:
            continue
        prefs = {"brief": brief.clean(raw), "skills": skills}
        users.prefs = lambda p=prefs: p
        resume.write_text(f"{raw['headline']}\n{raw['summary']}\nSkills: {', '.join(skills)}", encoding="utf-8")
        jobs = [{"title": t, "experience": e, "description": d, "company": f"Example Co {i}", "location": "India", "source": "Test"} for i, (_, t, e, d) in enumerate(cases)]
        errors = llm_filter.judge_jobs(jobs)
        errors.update(llm_filter.judge_fit(jobs))
        print(f"\n{who}")
        for (want, title, exp, _), job in zip(cases, jobs):
            v = llm_filter.cached_verdict(job) or {}
            got = v.get("decision") or "no answer"
            total, bad = total + 1, bad + (got != want)
            print(f"  {'ok  ' if got == want else 'BAD '} want {want:6} got {got:9} {title[:36]:36} {exp[:9]:9} {v.get('category', '')}: {str(v.get('fit_reason') or v.get('reason') or errors.get(llm_filter.job_key(job)) or errors.get(llm_filter.fit_key(job), ''))[:80]}")
    print(f"\n{total - bad}/{total} as expected")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(" ".join(sys.argv[1:])))

"""`python main.py --demo`: the whole app with invented jobs, before adding any key or resume.

Everything lives in a temporary folder that is rebuilt on every start: your own account, keys and jobs are never opened.
Nothing is read from a job site, nothing is sent and nothing is applied to (`allowed` refuses everything that would leave the computer)."""
from __future__ import annotations

import json
import os
import shutil
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

PORT = "8010"
# what a visitor may change in the demo: marks on jobs, nothing that reaches a site, an AI or a mailbox
_SAFE_POSTS = {"/api/visited", "/api/application", "/api/account/prefs", "/api/failures/dismiss"}
_BLOCKED_GETS = ("/api/contacts", "/api/applykit", "/api/resume/tailored", "/api/setup/cloud", "/api/setup/local-ai", "/api/account/export")


def on() -> bool:
    return os.getenv("FP_DEMO") == "1"


def allowed(method: str, path: str) -> bool:
    if method in ("GET", "HEAD", "OPTIONS"):
        return not path.startswith(_BLOCKED_GETS)
    return path in _SAFE_POSTS


def prepare() -> None:
    """Before anything else is imported: an empty data folder and no real keys (an empty variable wins over .env)."""
    from dotenv import dotenv_values

    root = Path(__file__).resolve().parents[1]
    for name in [*dotenv_values(root / ".env"), *os.environ]:
        if name.upper().startswith(("GROQ_", "NVIDIA_", "APIFY_", "TELEGRAM_", "GMAIL_", "SERPER_", "GOOGLE_", "FP_CLOUD", "LOCAL_AI")):
            os.environ[name] = ""
    data = Path(tempfile.gettempdir()) / "jobkite-demo"
    shutil.rmtree(data, ignore_errors=True)
    (data / "users").mkdir(parents=True, exist_ok=True)
    os.environ.update(FP_DEMO="1", FP_MODE="local", FP_USERS_DIR=str(data / "users"), FP_HOST="127.0.0.1", FP_SECRET_KEY="", JF_NO_AUTOCHECK="1")
    os.environ["FP_PORT"] = os.getenv("FP_DEMO_PORT") or PORT


# title, company, place, asked experience, pay, source, minutes since posting, fit, why it fits, facts that differ from "a normal full-time job"
_JOBS = [
    ("Data Analyst", "Bluepeak Retail", "Pune", "2-4 years", "7-10 LPA", "LinkedIn", 14, "strong", "SQL, Power BI and sales reporting: the work you do now", {"min_years_required": 2}),
    ("Product Analyst", "Northwind Pay", "Bengaluru (Hybrid)", "2-5 years", "10-14 LPA", "Wellfound", 38, "strong", "Funnels, SQL and A/B tests, all on your resume", {"min_years_required": 2}),
    ("Business Analyst, Supply Chain", "Harbour Logistics", "Mumbai", "3+ years", "9 LPA", "Naukri", 55, "strong", "Demand reports in Excel and SQL match your last role", {"min_years_required": 3}),
    ("Marketing Analyst", "Kesari Foods", "Remote, India", "1-3 years", "6-8 LPA", "Indeed", 96, "partial", "SQL and dashboards match; Google Ads would be new", {"min_years_required": 1, "experience_evidence": "1-3 years of experience"}),
    ("BI Developer", "Lumen Health", "Hyderabad", "2-4 years", "8-12 LPA", "Careers", 130, "strong", "Power BI models and DAX, which you list as main skills", {"min_years_required": 2}),
    ("Reporting Analyst", "Citadel Homes", "Pune", "2+ years", "", "LinkedIn", 210, "strong", "Weekly reporting packs in Excel and Power BI", {"min_years_required": 2}),
    ("Data Analyst, Growth", "Tandem Learning", "Remote, India", "3-5 years", "12 LPA", "LinkedIn", 260, "strong", "Cohort analysis and SQL, close to your current work", {"min_years_required": 3}),
    ("Operations Analyst", "Quickcart", "Bengaluru", "2-3 years", "7 LPA", "Internshala", 340, "partial", "Reporting matches; warehouse operations would be new", {"min_years_required": 2}),
    ("Analytics Associate", "Meridian Insurance", "Mumbai", "2-4 years", "6-9 LPA", "Naukri", 700, "strong", "Claims dashboards in SQL and Power BI", {"min_years_required": 2}),
    ("Senior Data Analyst", "Orchid Media", "Pune", "7+ years", "", "LinkedIn", 45, "", "", {"min_years_required": 7, "seniority": "senior", "experience_evidence": "7+ years in analytics"}),
    ("Analytics Manager", "Fernhill Bank", "Mumbai", "10-14 years", "", "Naukri", 80, "", "", {"min_years_required": 10, "seniority": "lead_or_manager"}),
    ("Data Entry Executive", "Swift Records", "Nagpur", "0-1 years", "2 LPA", "Indeed", 120, "off", "Typing records into a form, no analysis", {"min_years_required": 0, "experience_evidence": "0-1 years"}),
    ("Data Analyst Intern", "Pebble Labs", "Remote, India", "Internship", "15k / month", "Internshala", 150, "", "", {"employment_type": "internship"}),
    ("Analyst, 6-month contract", "Vertex Staffing", "Hyderabad", "3 years", "", "Indeed", 300, "", "", {"employment_type": "contract", "min_years_required": 3}),
    ("Java Backend Developer", "Stackline", "Bengaluru", "2-4 years", "", "LinkedIn", 330, "off", "Backend programming in Java, not analysis", {"min_years_required": 2}),
]
_APPLIED = [("Data Analyst", "Riverstone Telecom", "interview", 6), ("BI Analyst", "Copperleaf Energy", "applied", 0), ("Data Analyst", "Papermill Books", "applied", 0), ("Reporting Analyst", "Saffron Hotels", "applied", 1),
            ("Business Analyst", "Greenway Mobility", "applied", 1), ("Product Analyst", "Hexa Games", "applied", 1), ("Data Analyst", "Coastline Pharma", "applied", 2), ("Insights Analyst", "Mosaic Fashion", "rejected", 3),
            ("Data Analyst", "Anvil Motors", "applied", 4), ("MIS Analyst", "Sunrise Agro", "applied", 4), ("Analyst", "Beacon Capital", "offer", 12)]
_TEXT = """{company} is looking for a {title} in {place}.

What you will do
- Turn questions from the business into clear reports and dashboards
- Write SQL to pull, clean and join data from several systems
- Explain what the numbers mean to people who are not analysts

What we ask for
- {exp} of relevant experience
- Good SQL and Excel; Power BI or Tableau is a plus
- Clear writing

(An invented job, made for the JobKite demo.)"""


def build() -> None:
    """One invented person, their search, and a day of jobs with the AI's answers."""
    from jobkite.apply import applicant
    from jobkite.core import users
    from jobkite.jobs import brief, llm_filter
    from jobkite.server import _normalize_job

    users.set_current(users.session_user(users.register_local()))
    b = brief.clean({"want": "Data and business analyst work with SQL and dashboards", "headline": "Data analyst, 3 years in retail", "summary": "Data analyst with 3 years in retail: SQL, Power BI, Excel.",
                     "roles": ["Data Analyst", "Business Analyst", "Product Analyst", "BI Developer"], "years": 3, "min_years": 2, "max_years": 4.9, "levels": ["entry", "mid"], "types": ["full_time"],
                     "cities": ["Pune", "Mumbai", "Bengaluru", "Hyderabad"], "remote": "yes", "avoid_words": ["data entry"]})
    users.save_prefs({"onboarded": True, "brief": b, "roles": [r.lower() for r in b["roles"]], "accept_cities": b.get("cities") or ["Pune"], "skills": ["SQL", "Power BI", "Excel", "Python", "Tableau"]})
    p = applicant.load_profile()
    p["personal"].update(full_name="Asha Rao", first_name="Asha", last_name="Rao", email="asha@example.com", phone="9000000000", city="Pune", state="Maharashtra", country="India")
    p["job_preferences"].update(total_experience_years="3", notice_period="30 days", current_ctc_lpa="7", expected_ctc_lpa="10", willing_to_relocate="Yes", core_skills="SQL, Power BI, Excel")
    p["experience"] = [{"employer": "Marigold Retail", "title": "Data Analyst", "start": "Jun 2023", "end": "Present", "current": True, "summary": "Sales dashboards in SQL and Power BI"}]
    p["education"] = [{"degree": "B.Com", "field": "Statistics", "institution": "City College", "end_year": "2023"}]
    applicant.save_profile(p)

    now = datetime.now(timezone.utc)
    jobs, verdicts, apps, seen = [], {}, {}, {}

    def add(n: int, title: str, company: str, place: str, exp: str, pay: str, source: str, minutes: int, fit: str, why: str, facts: dict) -> str:
        at = (now - timedelta(minutes=minutes)).isoformat()
        j = {"id": f"demo{n}", "source": source, "title": title, "company": company, "location": place, "experience": exp, "salary": pay, "posted": at, "posted_days": minutes // 1440, "skills": ["SQL", "Power BI"],
             "url": f"https://example.com/jobs/demo{n}", "description": _TEXT.format(company=company, title=title, place=place, exp=exp or "Some"), "work_type": "Full-time", "first_seen": at,
             "apply_mode": "easy" if source in ("LinkedIn", "Naukri", "Indeed", "Wellfound", "Internshala") else "site"}
        clean = _normalize_job(j)
        verdicts[llm_filter.job_key(clean)] = {"employment_type": "full_time", "min_years_required": None, "freshers_welcome": False, "seniority": "unclear", "needs_postgrad": False,
                                               "experience_evidence": f"{exp} of relevant experience", "reason": f"{title}, {exp or 'any experience'}, full-time", "model": "demo", **facts}
        verdicts[llm_filter.fit_key(clean)] = {"fit": fit if fit in ("strong", "partial") else "none", "main_stack": ["SQL", "Power BI", "Excel"], "is_target_role": fit != "off", "fits": fit != "off",
                                               "reason": why, "model": "demo"}
        jobs.append(j)
        return f"{source}:demo{n}"

    for i, row in enumerate(_JOBS):
        add(i, *row)
    for i, (title, company, status, days) in enumerate(_APPLIED):
        uid = add(100 + i, title, company, "Pune", "2-4 years", "", ("LinkedIn", "Naukri", "Indeed")[i % 3], days * 1440 + 300, "strong", "SQL and dashboards", {"min_years_required": 2})
        at = (datetime.now() - timedelta(days=days, minutes=20 + 7 * i)).isoformat(timespec="seconds")
        apps[uid], seen[uid] = {"applied_at": at, "status": status, "updated_at": at}, at
    for name, data in (("jobs_cache.json", {"fetched_at": now.isoformat(), "jobs": jobs}), ("llm_verdicts.json", verdicts), ("applications.json", apps), ("visited.json", seen)):
        users.write_atomic(users.path(name), json.dumps(data, ensure_ascii=False))

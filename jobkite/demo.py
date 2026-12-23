"""`python main.py --demo`: the whole app with invented jobs, before adding any key or resume.

Everything lives in a temporary folder that is rebuilt on every start: your own account, keys and jobs are never opened.
Nothing is read from a job site, nothing is sent and nothing is applied to (`allowed` refuses everything that would leave the computer).
"Find new jobs" and "Apply for me" are played out with the same invented jobs (`fetch`, `apply`), so you can see what a normal day looks like."""
from __future__ import annotations

import json
import os
import shutil
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

PORT = "8010"
# what a visitor may change in the demo: marks on jobs, nothing that reaches a site, an AI or a mailbox
_SAFE_POSTS = {"/api/setup/platforms", "/api/profile", "/api/visited", "/api/shortlist", "/api/application", "/api/account/prefs", "/api/failures/dismiss", "/api/fetch", "/api/autoapply", "/api/autoapply/command", "/api/power"}
_BLOCKED_GETS = ("/api/resume/tailored", "/api/setup/cloud", "/api/setup/local-ai")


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


# ---------------------------------------------------------------- the invented jobs
# title, company, place, asked experience, pay, source, minutes since posting, fit, why it fits, years asked, what you will do, what they ask for
_FITS = [
    ("Data Analyst", "Blue Tamarind Retail", "Pune", "2-4 years", "7-10 LPA", "LinkedIn", 14, "strong", "SQL, Power BI and sales reporting: the work you do now", 2,
     "Build the weekly sales dashboard 40 store managers open every Monday|Find out why a product stops selling, and say so in one page|Write the SQL that joins billing, stock and returns", "Strong SQL and Excel|Power BI or Tableau|You can explain a number to someone who dislikes numbers"),
    ("Product Analyst", "Monsoon Pay", "Bengaluru (Hybrid)", "2-5 years", "10-14 LPA", "Wellfound", 38, "strong", "Funnels, SQL and A/B tests, all on your resume", 2,
     "Follow each payment step and show where people give up|Set up A/B tests with the product team and read the results|Own the numbers in the Friday review", "SQL you would trust without a second look|A/B testing basics|Python is a plus"),
    ("Business Analyst, Supply Chain", "Harbourline Logistics", "Mumbai", "3+ years", "9 LPA", "Naukri", 55, "strong", "Demand reports in Excel and SQL match your last role", 3,
     "Forecast how many trucks each route needs next week|Turn delivery data into a report the operations head can act on|Sit with drivers and depots to check what the data misses", "Excel beyond pivot tables|SQL|Clear writing"),
    ("BI Developer", "Neem and Co Health", "Hyderabad", "2-4 years", "8-12 LPA", "Careers", 130, "strong", "Power BI models and DAX, which you list as main skills", 2,
     "Model hospital data so one report answers ten questions|Write DAX that stays fast on 50 million rows|Move old Excel reports into Power BI", "Power BI and DAX|Data modelling|SQL"),
    ("Reporting Analyst", "Terrace Homes", "Pune", "2+ years", "", "LinkedIn", 210, "strong", "Weekly reporting packs in Excel and Power BI", 2,
     "Prepare the weekly pack for the leadership team|Automate the parts people still copy by hand|Keep one definition for every number", "Excel and Power BI|An eye for a number that looks wrong|Calm on deadline days"),
    ("Data Analyst, Growth", "Chalkdust Learning", "Remote, India", "3-5 years", "12 LPA", "LinkedIn", 260, "strong", "Cohort analysis and SQL, close to your current work", 3,
     "Group learners by month and show who keeps coming back|Tell marketing which campaigns bring people who stay|Build the first version fast, then make it right", "SQL and spreadsheets|Cohort or funnel analysis|Comfortable working from home with a small team"),
    ("Analytics Associate", "Marigold Mutual", "Mumbai", "2-4 years", "6-9 LPA", "Naukri", 700, "strong", "Claims dashboards in SQL and Power BI", 2,
     "Track how long a claim takes and where it waits|Build dashboards for the claims team|Check data quality before every month end", "SQL|Power BI|Insurance knowledge helps but is not needed"),
    ("Marketing Analyst", "Saffron Street Foods", "Remote, India", "1-3 years", "6-8 LPA", "Indeed", 96, "partial", "SQL and dashboards match; Google Ads would be new", 1,
     "Report what each campaign cost and what it brought|Suggest where the next rupee should go|Keep the marketing dashboard honest", "Google Ads or Meta Ads|SQL basics|Good at Excel"),
    ("Operations Analyst", "Tiffin Trail", "Bengaluru", "2-3 years", "7 LPA", "Internshala", 340, "partial", "Reporting matches; kitchen operations would be new", 2,
     "Measure how long each kitchen takes per order|Plan staff for the lunch rush|Write the daily operations note", "Excel and some SQL|Happy to visit kitchens|Good with people"),
]
# jobs that "Find new jobs" brings in, one group per press
_LATER = [
    [("Senior Associate, Reporting", "Lantern Media", "Mumbai", "3-5 years", "11 LPA", "LinkedIn", 3, "strong", "Audience reports in SQL and Power BI, one step up from your role", 3,
      "Report what people watch and when they stop|Mentor one junior analyst|Present the numbers every Thursday", "SQL and Power BI|Storytelling with data|Three years with reports people relied on"),
     ("Data Analyst", "Banyan Cabs", "Pune", "2-3 years", "8-11 LPA", "Wellfound", 5, "strong", "Trip and pricing analysis in SQL, five minutes old", 2,
      "Find the hours when riders wait too long|Test price changes and read what happened|Own the city dashboards", "SQL|Basic statistics|Python is a plus"),
     ("Insights Analyst", "Copper Kettle Tea", "Remote, India", "2-4 years", "9 LPA", "Careers", 8, "partial", "Survey analysis matches; tea buying would be new", 2,
      "Read what customers say and count it properly|Turn it into one clear page a week|Work with the buyers", "Excel and SQL|Clear writing|Curiosity about tea")],
    [("Pricing Analyst", "Kitestring Travel", "Bengaluru", "2-4 years", "10-13 LPA", "Naukri", 2, "strong", "Pricing dashboards and SQL, the core of your last project", 2,
      "Watch fares and spot the ones that are off|Build the pricing dashboard|Explain a price to the support team", "SQL|Power BI or Tableau|Quick with numbers"),
     ("Business Intelligence Analyst", "Quiet Hours Bank", "Hyderabad", "3+ years", "12 LPA", "LinkedIn", 4, "strong", "Power BI and careful reporting, both on your resume", 3,
      "Keep the branch dashboards correct|Answer questions from 60 branches|Write down every definition", "Power BI|SQL|Careful by nature")],
]
# title, asked experience, facts, why the AI said it is another line of work ("" = the facts decide)
_OUT = [
    ("Senior Data Analyst", "7+ years", {"min_years_required": 7, "seniority": "senior"}, ""), ("Analytics Manager", "10-14 years", {"min_years_required": 10, "seniority": "lead_or_manager"}, ""),
    ("Data Analyst Intern", "Internship", {"employment_type": "internship"}, ""), ("Java Backend Developer", "2-4 years", {"min_years_required": 2}, "Backend programming in Java, not analysis"),
    ("Telecaller, Analytics Products", "0-1 years", {"min_years_required": 0}, "Selling by phone, no analysis"), ("Analyst, 6-month contract", "3 years", {"employment_type": "contract", "min_years_required": 3}, ""),
    ("Data Engineer", "6+ years", {"min_years_required": 6}, ""), ("Business Development Analyst", "1-3 years", {"min_years_required": 1}, "Sales calls and monthly targets, not data work"),
    ("Data Analyst", "6-9 years", {"min_years_required": 6}, ""), ("Financial Analyst", "3-5 years", {"min_years_required": 3}, "Company accounts and budgets, not the work you want"),
    ("QA Analyst", "2-4 years", {"min_years_required": 2}, "Testing software, not analysis"), ("Data Entry Executive", "0-1 years", {"min_years_required": 0}, "Typing records into a form"),
    ("Principal Data Scientist", "9+ years", {"min_years_required": 9, "seniority": "senior"}, ""), ("Operations Executive", "1-2 years", {"min_years_required": 1}, "Running a warehouse shift, no analysis"),
    ("Business Analyst Intern", "Internship", {"employment_type": "internship"}, ""), ("Lead, Business Intelligence", "8+ years", {"min_years_required": 8, "seniority": "lead_or_manager"}, ""),
    ("Security Analyst", "2-5 years", {"min_years_required": 2}, "Watching networks for attacks, another field"), ("Research Analyst, PhD", "3 years", {"min_years_required": 3, "needs_postgrad": True}, ""),
]
_FIRMS = ["Paperclip Finance", "Mango Lane Stores", "Old Harbour Shipping", "Silverline Motors", "Peepal Software", "Lotus Bridge Hotels", "Red Brick Realty", "Cloud Nine Mattresses", "Sunbird Airlines", "Clay Pot Kitchens", "Granite Peak Steel",
          "Firefly Energy", "Postcard Travels", "Velvet Loom Fashion", "Open Field Agro", "Tin Roof Studios", "Morning Tide Media", "Pebble Path Schools", "Coral Reef Foods", "Long Table Events", "Window Seat Tours", "Blue Umbrella Insurance"]
_SOURCES = ["LinkedIn", "Naukri", "Indeed", "LinkedIn", "Naukri", "Internshala", "Careers", "Wellfound"]
_CITIES = ["Pune", "Mumbai", "Bengaluru", "Hyderabad", "Remote, India"]
_APPLIED = [("Data Analyst", "Riverstone Telecom", "interview", 6), ("BI Analyst", "Copperleaf Energy", "applied", 0), ("Data Analyst", "Papermill Books", "applied", 0), ("Reporting Analyst", "Saffron Hotels", "applied", 1),
            ("Business Analyst", "Greenway Mobility", "applied", 1), ("Product Analyst", "Hexa Games", "applied", 1), ("Data Analyst", "Coastline Pharma", "applied", 2), ("Insights Analyst", "Mosaic Fashion", "rejected", 3),
            ("Data Analyst", "Anvil Motors", "applied", 4), ("MIS Analyst", "Sunrise Agro", "applied", 4), ("Analyst", "Beacon Capital", "offer", 12)]
_TEXT = """{company} is looking for a {title} in {place}.

What you will do
{do}

What we ask for
- {exp} of relevant experience
{ask}

What you get
- {pay}
- A laptop, health cover and 24 days off

(An invented job, made for the JobKite demo.)"""
_DO, _ASK = "Turn questions from the business into clear reports|Work with several teams|Keep the data tidy", "Good communication|Comfortable with deadlines"
_BOARDS = ["linkedin", "naukri", "indeed", "wellfound", "internshala", "careers"]
_n = 0          # a new number for every invented job
_round = 0      # how often "Find new jobs" was pressed


def _make(title: str, company: str, place: str, exp: str, pay: str, source: str, minutes: float, fit: str, why: str, facts: dict, do: str = _DO, ask: str = _ASK) -> tuple[dict, dict]:
    """One invented job and what the AI "said" about it -> (job, {cache key: answer})."""
    global _n
    from jobkite.jobs import llm_filter
    from jobkite.server import _normalize_job

    _n += 1
    at = (datetime.now(timezone.utc) - timedelta(minutes=minutes)).isoformat()
    bullets = lambda s: "\n".join("- " + x for x in s.split("|"))  # noqa: E731
    job = {"id": f"demo{_n}", "source": source, "title": title, "company": company, "location": place, "experience": exp, "salary": pay, "posted": at, "posted_days": int(minutes // 1440), "skills": ["SQL", "Power BI"],
           "url": f"https://example.com/jobs/demo{_n}", "work_type": "Full-time", "first_seen": at, "apply_mode": "site" if source == "Careers" else "easy",
           "description": _TEXT.format(company=company, title=title, place=place, exp=exp, do=bullets(do), ask=bullets(ask), pay=f"{pay} a year" if pay else "Pay in line with your experience")}
    clean = _normalize_job(job)
    return job, {llm_filter.job_key(clean): {"employment_type": "full_time", "min_years_required": None, "freshers_welcome": False, "seniority": "unclear", "needs_postgrad": False,
                                             "experience_evidence": f"{exp} of relevant experience", "reason": f"{title}, {exp}, full-time", "model": "demo", **facts},
                 llm_filter.fit_key(clean): {"fit": fit if fit in ("strong", "partial") else "none", "main_stack": ["SQL", "Power BI", "Excel"], "is_target_role": fit != "off", "fits": fit != "off", "reason": why, "model": "demo"}}


def _fit(row: tuple) -> tuple[dict, dict]:
    title, company, place, exp, pay, source, minutes, fit, why, years, do, ask = row
    return _make(title, company, place, exp, pay, source, minutes, fit, why, {"min_years_required": years}, do, ask)


def _out(i: int, minutes: float) -> tuple[dict, dict]:
    title, exp, facts, off = _OUT[i % len(_OUT)]
    return _make(title, _FIRMS[(i * 5) % len(_FIRMS)], _CITIES[i % len(_CITIES)], exp, "", _SOURCES[i % len(_SOURCES)], minutes, "off" if off else "", off, facts)


_RESUME = """Asha Rao
Data Analyst | Pune, India | asha@example.com | 90000 00000

PROFILE
Data analyst with 3 years in retail. I turn sales data into reports that store teams use every week.

SKILLS
Data: SQL, Python, Excel
Reporting: Power BI, Tableau, DAX

PROFESSIONAL EXPERIENCE
Data Analyst, Marigold Retail, Pune
06/2023 - Present
- Build the weekly sales dashboard in SQL and Power BI for 40 stores
- Found why repeat orders dropped in two cities and showed it on one page
- Replaced nine hand-made Excel reports with one Power BI model

EDUCATION
B.Com, Statistics, City College, Pune, 2023

(An invented person, made for the JobKite demo.)"""


def _resume(path: Path) -> None:
    import pymupdf as fitz  # PyMuPDF

    with fitz.open() as doc:
        page = doc.new_page()
        y = 64.0
        for i, line in enumerate(_RESUME.splitlines()):
            head = line.isupper()
            size = 22 if i == 0 else 12 if head else 10.5
            y += 10 if head else 0
            page.insert_text((56, y), line, fontsize=size, fontname="hebo" if i == 0 or head else "helv")
            y += size * 1.55
        doc.save(str(path))


def build() -> None:
    """One invented person, their search, and a day of jobs with the AI's answers."""
    from jobkite.apply import applicant
    from jobkite.core import users
    from jobkite.jobs import brief, live_poller

    users.set_current(users.session_user(users.register_local()))
    b = brief.clean({"want": "Data and business analyst work with SQL and dashboards", "headline": "Data analyst, 3 years in retail", "summary": "Data analyst with 3 years in retail: SQL, Power BI, Excel.",
                     "roles": ["Data Analyst", "Business Analyst", "Product Analyst", "BI Developer"], "years": 3, "min_years": 1, "max_years": 4.9, "levels": ["entry", "mid"], "types": ["full_time"],
                     "cities": ["Pune", "Mumbai", "Bengaluru", "Hyderabad"], "remote": "yes", "min_pay_lpa": 6, "avoid_words": ["data entry", "telecaller"]})
    users.save_prefs({"onboarded": True, "brief": b, "headline": b["headline"], "summary": b["summary"], "roles": [r.lower() for r in b["roles"]], "accept_cities": b.get("cities") or ["Pune"], "skills": ["SQL", "Power BI", "Excel", "Python", "Tableau"]})
    p = applicant.load_profile()
    p["personal"].update(full_name="Asha Rao", first_name="Asha", last_name="Rao", email="asha@example.com", phone="9000000000", city="Pune", state="Maharashtra", country="India")
    p["job_preferences"].update(total_experience_years="3", notice_period="30 days", current_ctc_lpa="7", expected_ctc_lpa="10", willing_to_relocate="Yes", core_skills="SQL, Power BI, Excel")
    p["experience"] = [{"employer": "Marigold Retail", "title": "Data Analyst", "start": "Jun 2023", "end": "Present", "current": True, "summary": "Sales dashboards in SQL and Power BI"}]
    p["education"] = [{"degree": "B.Com", "field": "Statistics", "institution": "City College", "end_year": "2023"}]
    p["resume_file"] = "Asha-Rao-resume.pdf"
    applicant.save_profile(p)
    _resume(users.path(p["resume_file"]))

    made = [_fit(r) for r in _FITS] + [_out(i, 25 + i * 24 + (i * i) % 17) for i in range(56)]
    apps, seen = {}, {}
    for i, (title, company, status, days) in enumerate(_APPLIED):
        job, said = _make(title, company, "Pune", "2-4 years", "", ("LinkedIn", "Naukri", "Indeed")[i % 3], days * 1440 + 1500, "strong", "SQL and dashboards", {"min_years_required": 2})
        made.append((job, said))
        uid, at = f"{job['source']}:{job['id']}", (datetime.now().astimezone() - timedelta(days=days, minutes=20 + 7 * i)).isoformat(timespec="seconds")
        apps[uid], seen[uid] = {"applied_at": at, "status": status, "updated_at": at}, at
    now = datetime.now(timezone.utc)
    for name, data in (("jobs_cache.json", {"fetched_at": now.isoformat(), "jobs": [j for j, _ in made]}), ("llm_verdicts.json", {k: v for _, said in made for k, v in said.items()}), ("applications.json", apps), ("visited.json", seen)):
        users.write_atomic(users.path(name), json.dumps(data, ensure_ascii=False))
    live_poller._always[users.current()] = {"running": True, "boards": {b: {"at": (now - timedelta(minutes=6 + 2 * i)).isoformat(), "added": (3, 2, 4, 1, 0, 1)[i], "busy": False} for i, b in enumerate(_BOARDS)}}


def _site(company: str) -> str:
    return "".join(c for c in company.lower() if c.isalnum()) + ".example"   # .example never belongs to anybody


def contacts(job: dict) -> dict:
    """Invented people for "Reach a person" (the real app searches the web for them; the demo never does)."""
    company, host = job.get("company") or "the company", _site(job.get("company") or "company")
    k = sum(map(ord, company))
    names = ["Meera Kulkarni", "Arjun Pillai", "Sana Qureshi", "Dev Malhotra", "Ritika Bose", "Kabir Menon", "Ira Deshmukh", "Joel Fernandes"]
    who, lead = names[k % len(names)], names[(k + 3) % len(names)]
    return {"from_description": {"emails": [f"careers@{host}"], "phones": [], "linkedin": []}, "status": "ok", "employer": company, "employer_evidence": "", "search_error": "", "provider": "demo",
            "company": {"name": company, "website": f"https://{host}", "emails": [{"value": f"{who.split()[0].lower()}@{host}", "source": f"https://{host}/team"}], "phones": [], "searches": [], "errors": [],
                        "people": [{"name": who, "role": "recruiter", "headline": f"Talent partner at {company}", "url": f"https://{host}/team"},
                                   {"name": lead, "role": "leader", "headline": f"Head of Analytics at {company}", "url": f"https://{host}/team"}]},
            "guessed": {"domain": "", "source": "", "mx": False, "emails": [], "people": []}}


def kit(job: dict) -> dict:
    """An example of "Letter and answers", written for the invented person."""
    title, company = job.get("title") or "this role", job.get("company") or "your company"
    return {"cover_letter": f"Hello {company} team,\n\nI'm a data analyst with 3 years in retail. At Marigold Retail I build the sales dashboards in SQL and Power BI that the store teams open every week.\n\n"
                            f"Your {title} role asks for exactly that: clear reports people act on. I'd like to do it for {company}.\n\nI can join within 30 days.\n\nAsha Rao",
            "why_hire_me": "I have done this work for 3 years: SQL, Power BI and Excel, for people who need an answer and not a chart.",
            "about_me": "Data analyst, 3 years at Marigold Retail. I turn sales data into reports that store teams use every week.",
            "relevant_project": "The weekly sales dashboard at Marigold Retail: SQL behind it, Power BI in front.",
            "why_this_company": f"The post says what the {title} is for and who uses the work. That is the kind of place I do my best in.",
            "linkedin_note": f"Hi! I'm a data analyst (SQL, Power BI, 3 years in retail) and I've just applied for {title} at {company}. Happy to share a sample dashboard. Thanks, Asha",
            "email_subject": f"{title}: Asha Rao, 3 years in SQL and Power BI", "email_body": f"Hello,\n\nI'd like to apply for {title} at {company}. I have 3 years with SQL, Power BI and Excel in retail. My resume is attached.\n\nThanks,\nAsha Rao",
            "generated_at": datetime.now(timezone.utc).isoformat(), "model": "demo"}


# ---------------------------------------------------------------- a normal day, played out

def fetch() -> bool:
    """"Find new jobs": the job sites are "read" one after the other, then the AI "checks" what came in. False = already running."""
    global _round
    from jobkite import server
    from jobkite.core import users
    from jobkite.jobs import apify_jobs, live_poller, llm_filter

    boards, check = live_poller._always[users.current()]["boards"], server._T()["check"]
    if check["running"] or any(b.get("busy") for b in boards.values()):
        return False
    rows = _LATER[_round] if _round < len(_LATER) else []
    made = [_fit(r) for r in rows] + ([_out(56 + _round * 13 + i, 2 + i) for i in range(11)] if rows else [])
    _round += 1
    share = {b: [m for m in made if m[0]["source"].lower() == b] for b in _BOARDS}

    def run() -> None:
        for i, name in enumerate(_BOARDS):
            boards[name]["busy"] = True
            time.sleep(1.1)
            if share[name]:
                with apify_jobs._CACHE_LOCK:
                    payload = apify_jobs.load_cache() or {"jobs": []}
                    payload["jobs"] = [j for j, _ in share[name]] + payload["jobs"]
                    users.write_atomic(apify_jobs._cache_path(), json.dumps(payload, ensure_ascii=False))
            boards[name].update(busy=False, added=len(share[name]), at=datetime.now(timezone.utc).isoformat())
        if made:
            check.update(running=True, stage="facts", done=0, total=len(made), error=None)
            for k, (_, said) in enumerate(sorted(made, key=lambda m: m[0]["id"], reverse=True)):   # the ones that fit come last
                time.sleep(0.45)
                llm_filter._update_cache(add=said)
                check["done"] = k + 1
        check.update(running=False, stage="idle")

    users.thread(run)
    return True


_STEPS = ["Opening the job", "Reading the form (9 fields)", "Filled name, e-mail, phone and city from your profile", "Answered 'Notice period': 30 days", "Answered 'Years with SQL': 3", "Attached your resume", "Pressing 'Submit application'", "Application sent. The page confirms it"]


def apply(uids: list[str]) -> dict:
    """"Apply for me": one invented application after the other, step by step. No browser is opened."""
    from jobkite.apply import applicant, autoapply
    from jobkite.core import users
    from jobkite.server import _jobs_by_uids

    jobs = [{**j, "uid": f"{j['source']}:{j['id']}"} for j in _jobs_by_uids(set(uids))][:10]
    st = autoapply.STATE
    if st["running"] or not jobs:
        raise RuntimeError("An application is already running." if st["running"] else "These jobs are gone.")
    st.update(running=True, queue=jobs, total=len(jobs), index=0, applied=0, skipped=0, failed=0, current=None, steps=[], paused=False, pending=None, ext_seen=time.time(), parked={})
    autoapply._log("start", None, "demo")

    def run() -> None:
        for i, job in enumerate(jobs):
            st.update(index=i + 1, current={k: job.get(k) for k in ("uid", "title", "company", "source")}, current_at=datetime.now(timezone.utc).isoformat())
            for text in _STEPS:
                if not st["running"]:
                    return
                st["steps"] = (st["steps"] + [{"at": datetime.now(timezone.utc).isoformat(), "uid": job["uid"], "who": "browser", "text": text}])[-60:]
                st["ext_seen"] = time.time()
                time.sleep(1.15)
            applicant.set_application(job["uid"], "applied")
            st["applied"] += 1
            autoapply._log("applied", job, "The page says: application sent")
        st.update(running=False, current=None)
        autoapply._log("finished", None, "")

    users.thread(run)
    return {"queue": [], "site_jobs": 0, "demo": True}


def stop() -> None:
    from jobkite.apply import autoapply

    if autoapply.STATE["running"]:
        autoapply.STATE.update(running=False, current=None)
        autoapply._log("finished", None, "stopped by you")

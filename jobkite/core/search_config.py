"""The job boards: how each one is read, what it may cost, and the empty settings every new account starts with.

WHAT to search for is never written here: titles, level, cities, pay, words to avoid... come from each person's resume and interview
(apply/interview.py) and live in users/<id>/search_prefs.json.
"""

import json
from urllib.parse import quote_plus

# How long a job stays in the list after it was first fetched.
KEEP_JOBS_DAYS = 21
POSTED_WITHIN_DAYS = 3
# After the app was off for a while, boards are read back to the last read (at most this many days),
# so nothing posted meanwhile is lost.
CATCHUP_DAYS = 7
# Wellfound charges ~$0.06 just to start a run: run it at most once per this many hours.
WELLFOUND_MIN_GAP_HOURS = 8  # Wellfound runs with the first fetch of each day (start fee per run)

# Safety caps per run (USD). Not result limits: a cap only stops a run that would cost more than this.
# The Apify free plan has $5/month, so these are set to stop a single run eating most of it.

# Naukri: blackfalcondata/naukri-jobs-feed (~$0.0004/job).
NAUKRI = {
    "actor": "blackfalcondata/naukri-jobs-feed",
    "input": {
        "searchQueries": [],        # the person's own job titles
        "experience": "0",          # their years: Naukri returns the jobs whose range includes them
        "freshness": POSTED_WITHIN_DAYS,
        "sortBy": "date",
        "fetchDetails": True,       # full description + department
        "maxResults": 0,            # no cap
        "descriptionFormat": "text",
        "excludeEmptyFields": True,
        "incremental": True,        # only new / changed jobs after the first run
        "stateKey": "jobfinder-naukri",
    },
    "max_charge_usd": 0.6,
}
def naukri_groups(prefs: dict) -> list[tuple[str, list[str], str | None]]:
    """[(group name, search terms, roleCategory or None)] for the Naukri runs: the job titles, then companies searched by name (if any)."""
    skip = {str(x).lower() for x in prefs.get("naukri_skip") or []}
    terms = [r for r in prefs["roles"] if r.lower() not in skip]
    groups: list[tuple[str, list[str], str | None]] = [("clean", terms, None)] if terms else []
    if prefs.get("naukri_companies"):
        groups.append(("companies", list(prefs["naukri_companies"]), None))
    return groups


# LinkedIn search links posted in the last 3 days (f_TPR in seconds; the actor's own time filter only
# offers 1, 7 or 30 days) and full-time only (f_JT=F). Tested: LinkedIn's entry-level filter (f_E) makes
# this actor return nothing, so experience is left to the AI filter.
_LI_SECONDS = POSTED_WITHIN_DAYS * 24 * 3600
# LinkedIn: valig/linkedin-jobs-scraper ($0.0004 per job, vs $0.0015 for the old one, which used 84%
# of the monthly Apify budget). One search for all titles (LinkedIn's OR syntax), full-time, India,
# and the excluded title words are dropped before they are charged.
LINKEDIN = {
    "actor": "valig/linkedin-jobs-scraper",
    "input": {
        "location": "India",
        # newest first, so a run stopped by its spending cap keeps the newest jobs
        "urlParam": [{"key": "f_JT", "value": "F"}, {"key": "f_TPR", "value": f"r{_LI_SECONDS}"}, {"key": "sortBy", "value": "DD"}],
        "titleExclude": [],         # the person's avoid words
        "limit": 1000,
    },
    "max_charge_usd": 0.4,  # per search
}

INDEED = {
    "actor": "deltaspider/indeed-scraper",
    # Last 3 days, full-time, sorted by relevance. Tested: Indeed India ignores its entry-level URL filter,
    # and newest-first sorting returns unrelated senior roles; "<role> fresher" queries are on target.
    "search_url": "https://in.indeed.com/jobs?q={query}&l=India&fromage=" + str(POSTED_WITHIN_DAYS) + "&jt=fulltime",
    # Plain titles: "<role> fresher" searches missed ~95% of jobs (33 vs 571 in a test), including
    # "Associate Software Engineer" / "Software Trainee Engineer". Seniors are dropped by title, free.
    "input": {"country": "IN", "maxItems": 1000},
    "max_charge_usd": 0.5,
}

WELLFOUND = {
    "actor": "abotapi/wellfound-jobs-scraper",
    "input": {
        "mode": "search",
        "locations": ["bangalore", "hyderabad", "pune", "chennai", "mumbai", "delhi", "gurgaon", "noida", "kolkata", "ahmedabad"],
        "keywords": [],
        "jobTypes": ["full-time"],
        "postedWithinDays": POSTED_WITHIN_DAYS,
        "maxItems": 500,
        "sortBy": "newest",
        "incrementalMode": True,  # later runs return only new / updated jobs
    },
    "max_charge_usd": 0.5,
}


# Google Jobs (litescrape/google-jobs, $0.25 per 1,000 searches, no start fee): a catch-all that finds
# jobs on sites we don't search (Glassdoor, Shine, company career sites...). Results have no full
# description. Apify's free plan allows 25 searches/day for this actor, so: one search per role,
# at most GOOGLE_RUNS_PER_DAY fetches a day, GOOGLE_MIN_GAP_HOURS apart.
GOOGLE_JOBS = {
    "actor": "litescrape/google-jobs",
    "input": {"gl": "in", "hl": "en", "maxPagesPerInput": 1, "maxConcurrency": 2, "datasetOutput": True},
    "max_charge_usd": 0.02,
}
GOOGLE_RUNS_PER_DAY = 2
GOOGLE_MIN_GAP_HOURS = 6


# Internshala's full-time "fresher jobs" section (not internships). Incremental mode: after the first
# run only new / updated listings are returned (and charged, ~$0.0004 each).
INTERNSHALA = {
    "actor": "blackfalcondata/internshala-scraper",
    "input": {
        "listingType": "job",
        "query": "[]",
        "country": "IN",
        "maxResults": 0,
        "maxPages": 3,
        "includeDetails": True,
        "descriptionFormat": "text",
        "excludeEmptyFields": True,
        "incrementalMode": True,
        "stateKey": "jobfinder-fresher-jobs",
    },
    "max_charge_usd": 0.3,
}

# Daily Apify budget: the credit left this billing cycle / days left (so the free $5 lasts the
# month), shared by all fetches of one day. Set APIFY_USD_PER_DAY to a number to fix it instead.
# Each board gets a share; every search is sorted newest first, so a board that reaches its share
# has already kept the newest jobs. Full coverage of all boards costs roughly $1/day.
APIFY_USD_PER_DAY: float | None = None
# LinkedIn and Indeed are fetched free first (free_boards.py) and use Apify only if that fails, so
# Naukri (no free source) gets most of the credit.
# Live poller (jobs/live_poller.py): these boards are read free, all the time, in the background,
# instead of in the scheduled fetch. LinkedIn takes turns through every title x city search (~1
# request / 2.5 s, so a new post shows up in 1-2 minutes); the others every LIVE_EVERY_MIN minutes.
LIVE_POLLER = True
# Nov 5 2026: the laptop can't stay on, so the 24/7 readers are the cloud (Telegram, Naukri on Apify, Internshala,
# Wellfound, career pages) and the GitHub reader (LinkedIn, Indeed). LIVE_AUTO = False: the laptop app reads only
# when you press "Fetch new jobs" (run_once), and while it's open it pulls everything the cloud found, with the
# cloud's AI verdicts (telegram_bot.cloud_sync). True = the old always-on laptop readers.
LIVE_AUTO = False
MANUAL_LI_HOURS = 2  # a manual LinkedIn round reads this far back (the cloud covers everything before)
# Nov 25 2026 (owner): freehire is switched off; every other board stays on. Add a name back to re-enable.
LIVE_BOARDS = {"linkedin", "indeed", "internshala", "wellfound", "telegram", "careers", "naukri"}
WANTED_SOURCES = {"LinkedIn", "Indeed", "Internshala", "Wellfound", "Telegram", "Careers", "Naukri"}
# Nov 24 2026: free sources read while the app is open, even in manual mode (LIVE_AUTO False): Naukri through its own
# JSON search (free_boards.naukri, no Apify credit) and freehire.me (company career sites + Hirist/Shine/Foundit...).
# The cloud keeps Naukri on Apify for the hours the laptop is off.
ALWAYS_BOARDS = ("naukri",)
# Goal: every new job in front of you within 5-10 minutes (openings like IBM's close in ~30 min). LinkedIn runs
# all the time (a full round of searches takes ~2-4 min); the others every few minutes. Telegram = one cheap
# page per channel. Careers = the company pages (Greenhouse/Lever/Ashby/SmartRecruiters APIs, free).
LIVE_EVERY_MIN = {"indeed": 10, "internshala": 10, "wellfound": 15, "telegram": 2, "careers": 10, "naukri": 10, "freehire": 5}
# Nov 25: all 37 Naukri terms every 5 min (~10 requests/min from the home address) made Naukri ask for a captcha (406) within hours. Now a
# rotating slice per round (every term about every 50 min; the cloud's Apify Naukri covers in between) and 4 s between requests: < 1 request/min.
NAUKRI_FREE_TERMS_PER_ROUND = 8
NAUKRI_BLOCK_PAUSE_MIN = 30  # Naukri asked for a captcha (HTTP 406): leave it alone this long (doubles while it repeats, max 4 h)
LIVE_CHECK_MIN = 2  # new jobs wait at most this long (or until 10 pile up) before the AI check runs
# Boards that may use Apify credit ($5/month). Naukri has no free route that works without a browser
# (the extension sweep is the free backup). Add "google", "internshala", ... here to turn them back on.
APIFY_BOARDS = {"naukri"}
SCHEDULED_FETCH_HOURS = 0.5  # the regular fetch (Naukri on Apify) runs this often. Nov 5: 30 min fits the
# ~$0.155/day left ($0.001 per run + ~200 new jobs/day x $0.0004); LinkedIn/Indeed on Apify are off (GitHub reader).
# (Naukri is "only new jobs" + pay per job, so hourly costs about the same as 2-hourly; the daily cap holds)
# LinkedIn free only: searches the free route can't finish (rate limit / time) run first on the next
# fetch instead of going to Apify. Set False to let Apify finish them (costs credit).
LINKEDIN_FREE_ONLY = True
LINKEDIN_FREE_MINUTES = 25  # time per fetch for the free LinkedIn search (~1 request / 2.5 s)
BUDGET_SHARE = {"naukri": 0.95, "internshala": 0.12, "wellfound": 0.08, "linkedin": 0.10, "indeed": 0.05, "google": 0.02}
MIN_RUN_USD = 0.02

# ---------------------------------------------------------------- company career pages (free)
# Public job boards of companies (Greenhouse / Lever / Ashby). Only India-based openings are used.
# Add a company: ("greenhouse" | "lever" | "ashby" | "smartrecruiters", "<board name in its jobs URL>", "<Company>").
# e.g. jobs.lever.co/cred -> ("lever", "cred", "CRED"); jobs.ashbyhq.com/sarvam -> ("ashby", "sarvam", "Sarvam AI")
CAREERS = {"runner": "careers"}

# Public Telegram job channels (free, read from the t.me/s/<channel> web preview). Each user lists
# their own in Settings; private channels can't be read this way.
TELEGRAM = {"runner": "telegram"}
TELEGRAM_FIRST_DAYS = 3
CAREERS_FIRST_DAYS = 21  # the first fetch takes openings from the last 3 weeks; later fetches only new ones
CAREER_PAGES = [
    # AI-first
    ("ashby", "sarvam", "Sarvam AI"),
    ("ashby", "composio", "Composio"),
    ("ashby", "atlan", "Atlan"),
    ("greenhouse", "observeai", "Observe.AI"),
    ("lever", "netomi", "Netomi"),
    ("greenhouse", "sigmoid", "Sigmoid"),
    ("greenhouse", "turing", "Turing"),
    ("ashby", "openai", "OpenAI"),
    ("greenhouse", "anthropic", "Anthropic"),
    ("greenhouse", "scaleai", "Scale AI"),
    ("ashby", "writer", "Writer"),
    ("greenhouse", "databricks", "Databricks"),
    ("ashby", "snowflake", "Snowflake"),
    # Indian product companies
    ("greenhouse", "groww", "Groww"),
    ("lever", "cred", "CRED"),
    ("lever", "meesho", "Meesho"),
    ("lever", "zeta", "Zeta"),
    ("lever", "paytm", "Paytm"),
    ("greenhouse", "inmobi", "InMobi"),
    ("greenhouse", "highradius", "HighRadius"),
    ("lever", "mindtickle", "Mindtickle"),
    ("lever", "hevodata", "Hevo Data"),
    ("greenhouse", "druva", "Druva"),
    ("greenhouse", "hackerrank", "HackerRank"),
    ("lever", "pocketfm", "Pocket FM"),
    ("greenhouse", "zetaglobal", "Zeta Global"),
    # Global companies with India teams
    ("greenhouse", "mongodb", "MongoDB"),
    ("greenhouse", "elastic", "Elastic"),
    ("greenhouse", "gitlab", "GitLab"),
    ("greenhouse", "stripe", "Stripe"),
    ("greenhouse", "airbnb", "Airbnb"),
    ("greenhouse", "coinbase", "Coinbase"),
    ("greenhouse", "datadog", "Datadog"),
    ("greenhouse", "twilio", "Twilio"),
    ("greenhouse", "figma", "Figma"),
    ("ashby", "notion", "Notion"),
    # SmartRecruiters (official Posting API; e.g. jobs.smartrecruiters.com/BoschGroup -> "BoschGroup")
    ("smartrecruiters", "BoschGroup", "Bosch"),
    ("smartrecruiters", "ServiceNow", "ServiceNow"),
    ("smartrecruiters", "NielsenIQ", "NielsenIQ"),
    ("smartrecruiters", "Freshworks", "Freshworks"),
    ("smartrecruiters", "Experian", "Experian"),
    ("smartrecruiters", "Continental", "Continental"),
    ("smartrecruiters", "WesternDigital", "Western Digital"),
    ("smartrecruiters", "Ubisoft2", "Ubisoft"),
    # Mass fresher hirers with a real assessment + interview process. Workday token =
    # "tenant|site|host" (NTT DATA's portal: nttlimited.wd3.myworkdayjobs.com/NTT_Careers, measured Nov 13: 261 India jobs,
    # real "Posted Today" dates). Capgemini's own feed was measured too: 691 of 720 jobs "Experienced", not useful.
    ("workday", "nttlimited|NTT_Careers|wd3", "NTT DATA"),
]


# ---------------------------------------------------------------- per-user search preferences
# Empty on purpose: each person's own values are made from their resume and interview, are editable in Settings, and are stored in
# users/<id>/search_prefs.json.
DEFAULT_PREFS = {
    "onboarded": True,
    "brief": {},                      # what this person wants, from the interview (jobs/brief.py): the filter works from this
    "boards_off": [],                 # job platforms switched off in the setup (linkedin, naukri, indeed, internshala, wellfound, telegram, careers)
    "passout_year": 0,                # graduation year (0 = this year): posts that name only other batches are dropped for beginners
    "headline": "",                   # "Staff nurse, 4 years"
    "summary": "",
    "experience_years": 0,
    "skills": [],                     # read from the resume
    # what each board is asked for (made from the brief)
    "roles": [],                      # Naukri / Indeed searches
    "linkedin_titles": [],
    "linkedin_queries": [],           # extra LinkedIn searches (its OR / AND syntax)
    "wellfound_keywords": [],
    "wellfound_roles": [],            # extra Wellfound role pages
    "internshala_queries": [],
    "locations": [],                  # cities the boards are searched in, e.g. ["Pune", "Remote"]; [] = all of India, filtered afterwards
    "accept_cities": [],              # the cities they would work in (the filter)
    # optional extras
    "blocked_companies": [],          # never shown, never applied to; matches when all words of an entry are in the company name
    "priority_companies": [],         # starred in alerts; shown even when they are in another city
    "priority_title": "",             # ...only for titles matching this pattern
    "far_min_lpa": 0,                 # another city is fine from this stated pay (LPA); 0 = never
    "naukri_companies": [],           # companies searched by name on Naukri
    "naukri_skip": [],                # job titles not sent to Naukri
    "linkedin_company_ids": [],       # [[name, LinkedIn company id], ...]
    "telegram_channels": [],          # public channels with job posts (names or t.me links)
    "watch_channel": "",              # a PRIVATE channel you are in: the extension reads it from your open Telegram Web tab
    "telegram_chat_id": "",           # the chat that gets the alerts, set by "Connect"
    "telegram_alerts": True,
}

# Other spellings of a city, used when checking a job's location text.
CITY_ALIASES = {
    "bangalore": ["bangalore", "bengaluru"], "bengaluru": ["bangalore", "bengaluru"],
    "pune": ["pune", "pimpri", "chinchwad", "hinjewadi", "hinjawadi"], "hyderabad": ["hyderabad", "secunderabad"],
    "ahmedabad": ["ahmedabad", "ahmadabad", "gandhinagar"],
    "gurgaon": ["gurgaon", "gurugram"], "gurugram": ["gurgaon", "gurugram"],
    "delhi": ["delhi", "ncr"], "new delhi": ["delhi", "ncr"], "ncr": ["delhi", "ncr", "noida", "gurgaon", "gurugram"],
    "mumbai": ["mumbai", "bombay", "thane"], "surat": ["surat"], "chennai": ["chennai", "madras"],
    "kolkata": ["kolkata", "calcutta"], "trivandrum": ["trivandrum", "thiruvananthapuram"],
}

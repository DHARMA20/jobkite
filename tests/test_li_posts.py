"""Offline tests for LinkedIn hiring-post parsing (jobkite/jobs/li_posts.py). Card texts copy the shape of real
search cards seen on Dec 7 2026 (names, addresses and numbers are invented). Run: python -m tests.test_li_posts"""

from jobkite.jobs import li_posts

ZW = "​"

INDIA_EMAIL = f"""Feed post

Priya Sharma

 • 3rd+

HR Executive at Brightcode Solutions | Talent Acquisition

2h •

Follow

🚀 We're Hiring: Python Developer (Freshers Welcome!)
📍 Location: Pune
🎓 Qualification: B.E./B.Tech 2025/2026
Skills: Python, Django, REST APIs, SQL
📩 Send your resume to hr.jobs@brightcodesol.in
#hiring #python #freshers
… more

3

1
{ZW}
{ZW}
"""

COMMENT_ONLY = f"""Feed post

Shrushti Gohil

 • 2nd

Business Development Executive

1h •

Follow

🚀 We're Hiring: Software Developer (Freshers Welcome!)
📩 Interested? Drop a comment below or send your resume via DM.

16

42
{ZW}
"""

US_STAFFING = f"""Feed post

Sweety Yadav

 • 2nd

Senior Technical Recruiter ll US staffing ll

1m •

Follow

Hiring: Junior AI Engineer, Irving, TX (Hybrid – 3 days onsite) on C2C/W2 (In person interview)
Share resumes at clara.s@qstaffingco.com
{ZW}
"""

PHONE_NOW = f"""Feed post

Nexa Labs

Follow

now •

Follow

Position: AI/ML Engineer
Experience: 0-1 years
Location: Hyderabad
WhatsApp your CV: +91 98765 43210
"""


def run() -> None:
    posts = [
        {"key": "k1", "raw": INDIA_EMAIL, "author_url": "https://www.linkedin.com/in/priya-x/", "links": []},
        {"key": "k2", "raw": COMMENT_ONLY, "author_url": "https://www.linkedin.com/in/shrushti-x/", "links": []},
        {"key": "k3", "raw": US_STAFFING, "author_url": "https://www.linkedin.com/in/sweety-x/", "links": []},
        {"key": "k4", "raw": PHONE_NOW, "author_url": "https://www.linkedin.com/company/nexa-labs/", "links": []},
    ]
    jobs, why = li_posts.to_jobs(posts, "test")
    by = {j["id"]: j for j in jobs}
    assert set(by) == {"lipost:k1", "lipost:k4"}, (set(by), why)
    assert why["no_contact"] == 1 and why["foreign"] == 1, why

    a = by["lipost:k1"]
    assert a["title"] == "Python Developer", a["title"]
    assert a["company"] == "Brightcode Solutions", a["company"]
    assert a["location"] == "Pune", a["location"]
    assert a["contact_emails"] == ["hr.jobs@brightcodesol.in"], a["contact_emails"]
    assert (a["reactions"], a["comments"]) == (3, 1), (a["reactions"], a["comments"])
    assert a["posted_within_min"] == 120
    assert a["source"] == li_posts.SOURCE and a["lipost"] is True
    assert "… more" not in a["description"]

    b = by["lipost:k4"]
    assert b["title"] == "AI/ML Engineer", b["title"]
    assert b["company"] == "Nexa Labs", b["company"]
    assert b["contact_phones"] == ["9876543210"], b["contact_phones"]
    assert b["posted_within_min"] == 0

    card = li_posts.parse_card(COMMENT_ONLY)
    assert card["author"] == "Shrushti Gohil" and (card["reactions"], card["comments"]) == (16, 42), card
    print("li_posts: all checks passed")


def test_li_posts_parse() -> None:
    run()


def t_query_terms() -> None:
    from jobkite.jobs import li_posts

    assert li_posts.query_terms('("AI engineer" OR "ML engineer") AND (fresher OR freshers) AND hiring') == 5
    assert li_posts.query_terms('(fresher OR freshers OR graduates OR trainee) AND ("AI engineer" OR "ML engineer") AND hiring') == 7
    from jobkite.jobs import brief

    for q in brief.post_queries({"roles": ["Senior Staff Nurse", "ICU Nurse"]}):
        assert li_posts.query_terms(q) <= li_posts.MAX_TERMS, q


def test_query_terms() -> None:
    t_query_terms()


def t_lipost_plan() -> None:
    """Every way a hiring post asks to apply is done (owner, Dec 8): e-mail, form, company page, board job; all at once."""
    from jobkite.apply import autoapply

    base = {"lipost": True, "source": "LinkedIn Post", "id": "lipost:x", "url": "https://www.linkedin.com/in/someone"}
    # e-mail only, read by the AI
    j = {**base, "description": "Hiring Python freshers. Send your resume to jobs@acme.in",
         "apply_instructions": {"summary": "mail CV", "send_cv_to": ["jobs@acme.in"], "links": []}, "contact_emails": ["jobs@acme.in"]}
    p = autoapply.lipost_plan(j)
    assert p["emails"] == ["jobs@acme.in"] and not (p["forms"] or p["sites"] or p["boards"]), p
    assert autoapply.lipost_actionable(j)
    # everything: e-mail + Google form + company careers page + LinkedIn job; the poster's profile is never a target
    j = {**base, "description": ("Hiring AI engineers! Fill https://forms.gle/AbC123 and apply at https://careers.acme.in/jobs/42 "
                                 "or https://www.linkedin.com/jobs/view/4012345678/ , resume to hr@acme.in "
                                 "https://www.linkedin.com/in/someone https://www.linkedin.com/company/acme"),
         "apply_instructions": {"summary": "all", "send_cv_to": ["hr@acme.in"], "links": ["https://forms.gle/AbC123"]},
         "contact_emails": ["hr@acme.in"]}
    p = autoapply.lipost_plan(j)
    assert p["emails"] == ["hr@acme.in"], p
    assert p["forms"] == ["https://forms.gle/AbC123"], p
    assert p["sites"] == ["https://careers.acme.in/jobs/42"], p
    assert p["boards"] == ["https://www.linkedin.com/jobs/view/4012345678/"], p
    # not read by the AI yet: an address the post asks a CV for counts, a support inbox never; not actionable for the live loop yet
    j = {**base, "description": "Freshers welcome. Share your CV at talent@acme.in. Queries: support@acme.in",
         "contact_emails": ["talent@acme.in", "support@acme.in"]}
    p = autoapply.lipost_plan(j)
    assert p["emails"] == ["talent@acme.in"], p
    assert not autoapply.lipost_actionable(j)
    # phone only: nothing to do automatically
    j = {**base, "description": "Hiring freshers, call 9876543210", "contact_phones": ["9876543210"],
         "apply_instructions": {"summary": "call", "send_cv_to": [], "links": []}}
    p = autoapply.lipost_plan(j)
    assert not (p["emails"] or p["forms"] or p["sites"] or p["boards"]) and p["phones"] == ["9876543210"], p
    assert not autoapply.lipost_actionable(j)
    print("li_posts: apply plan ok")


def test_lipost_plan() -> None:
    t_lipost_plan()


def t_link_only_posts() -> None:
    """Owner, Dec 8: a post with a form / careers page / job link and NO e-mail or phone is kept; 'DM me' posts are not."""
    from jobkite.jobs import li_posts

    raw = ("Asha Rao\nTalent Partner at Acme\n2h •\nWe are hiring Python developer freshers (2025 batch) in Pune.\n"
           "Apply here: https://forms.gle/AbC123\n12\n3")
    jobs, why = li_posts.to_jobs([{"key": "f1", "raw": raw, "author_url": "https://www.linkedin.com/in/asha", "links": []}])
    assert len(jobs) == 1 and jobs[0]["apply_links"] == ["https://forms.gle/AbC123"], (jobs, why)
    raw2 = raw.replace("Apply here: https://forms.gle/AbC123", "Apply: https://careers.acme.in/jobs/42")
    jobs, why = li_posts.to_jobs([{"key": "f2", "raw": raw2, "author_url": "", "links": ["https://www.linkedin.com/in/asha"]}])
    assert len(jobs) == 1 and jobs[0]["apply_links"] == ["https://careers.acme.in/jobs/42"], (jobs, why)
    raw3 = raw.replace("Apply here: https://forms.gle/AbC123", "Comment interested and DM me")
    jobs, why = li_posts.to_jobs([{"key": "f3", "raw": raw3, "author_url": "", "links": ["https://www.linkedin.com/in/asha",
                                                                                         "https://www.linkedin.com/company/acme/"]}])
    assert not jobs and why["no_contact"] == 1, (jobs, why)
    print("li_posts: link-only posts ok")


def test_link_only_posts() -> None:
    t_link_only_posts()


if __name__ == "__main__":
    run()
    t_query_terms()
    print("li_posts: query terms ok")
    t_lipost_plan()
    t_link_only_posts()

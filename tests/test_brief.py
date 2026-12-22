"""The search brief (any profession, any level): rules, limits, prompts and the interview's own "am I sure?" logic. Offline."""
from __future__ import annotations

import json

import pytest

from jobkite.apply import applicant, interview
from jobkite.core import users
from jobkite.jobs import brief, llm_filter

NURSE = brief.clean({"want": "ICU nursing", "roles": ["Staff Nurse", "ICU Nurse"], "years": 4, "min_years": 1, "max_years": 5, "levels": ["entry", "mid"],
                     "types": ["full_time"], "cities": ["Nagpur", "Pune"], "remote": "no", "min_pay_lpa": 3, "avoid_words": ["night", "nurse"], "headline": "Staff nurse"})
CFO = brief.clean({"want": "finance leadership", "roles": ["Finance Manager", "Senior Accountant"], "years": 12, "min_years": 7, "max_years": 15,
                   "levels": ["senior", "lead"], "types": ["full_time", "contract"], "cities": [], "remote": "yes", "postgrad": True})
NEW = brief.clean({"want": "sales", "roles": ["Sales Executive"], "years": 0, "min_years": 0, "max_years": 0, "levels": ["entry"], "types": ["full_time", "internship"], "remote": "only"})
F = {"employment_type": "full_time", "min_years_required": None, "freshers_welcome": False, "seniority": "unclear", "needs_postgrad": False, "role_type": "other_non_developer"}


@pytest.fixture
def use(monkeypatch):
    return lambda b: monkeypatch.setattr(users, "prefs", lambda: {"brief": b, "reject_from_years": 1})


def test_own_job_words_are_never_avoided():
    assert NURSE["avoid_words"] == ["night"]


@pytest.mark.parametrize("b, facts, job, want", [
    (NURSE, {}, {}, "ok"),                                                       # not a developer role, still fine
    (NURSE, {"min_years_required": 5}, {}, "ok"),
    (NURSE, {"min_years_required": 8}, {}, "needs_experience"),
    (NURSE, {}, {"experience": "10 - 15 years"}, "needs_experience"),
    (NURSE, {"employment_type": "internship"}, {}, "wrong_type"),
    (NURSE, {"seniority": "lead_or_manager"}, {}, "too_senior"),
    (NURSE, {"seniority": "senior", "min_years_required": 4}, {}, "ok"),         # stated years outrank the level word
    (NURSE, {"freshers_welcome": True}, {}, "ok"),                               # beginner jobs are among the levels they accept
    (CFO, {"freshers_welcome": True}, {}, "too_junior"),
    (NURSE, {"needs_postgrad": True}, {}, "needs_postgrad"),
    (CFO, {"seniority": "lead_or_manager", "min_years_required": 12}, {}, "ok"),
    (CFO, {"needs_postgrad": True, "employment_type": "contract"}, {}, "ok"),
    (CFO, {"min_years_required": 2}, {}, "too_junior"),
    (NEW, {"employment_type": "internship"}, {}, "ok"),
    (NEW, {"min_years_required": 3, "freshers_welcome": True}, {}, "ok"),
    (NEW, {"min_years_required": 1}, {}, "needs_experience"),
])
def test_decide(use, b, facts, job, want):
    use(b)
    assert llm_filter.decide({**F, **facts}, job)[1] == want


@pytest.mark.parametrize("b, title, want", [
    (NURSE, "Staff Nurse (ICU)", None), (NURSE, "Night Duty Nurse", "off_target"), (NURSE, "Senior Nurse", "too_senior"), (NURSE, "Nursing Internship", "wrong_type"),
    (CFO, "Senior Accountant", None), (CFO, "Finance Director", None), (CFO, "Head of Finance", None),
    (NEW, "Sales Intern", None), (NEW, "Store Manager", None), (NEW, "Sales Director", "too_senior"),
])
def test_titles(use, b, title, want):
    use(b)
    assert (llm_filter.title_excluded(title) or (None,))[0] == want


@pytest.mark.parametrize("b, loc, ok", [
    (NURSE, "Nagpur, Maharashtra", True), (NURSE, "Chennai", False), (NURSE, "Remote", False), (NURSE, "", True), (NURSE, "PAN India", True),
    (CFO, "Chennai", True), (CFO, "Remote", True), (CFO, "London", False), (NEW, "Remote, India", True), (NEW, "Pune", False),
])
def test_places(b, loc, ok):
    assert brief.place_ok(b, {"location": loc}) is ok


@pytest.mark.parametrize("salary, lpa", [("3-10 Lacs PA", 10), ("₹ 20,000 - 40,000 /month", 4.8), ("₹3,00,000 - 6,00,000 a year", 6), ("Not disclosed", 0), ("Competitive", 0)])
def test_top_pay(salary, lpa):
    assert brief.top_pay({"salary": salary}) == pytest.approx(lpa)


def test_before_the_interview_nothing_is_rejected(monkeypatch):
    monkeypatch.setattr(users, "prefs", lambda: {})
    assert llm_filter.decide(F, {})[1] == "ok" and llm_filter.title_excluded("Senior Nurse (8+ years)") is None
    assert not brief.exists()


# "2+ but less than 5 years": the edge cases
MID = brief.clean({"want": "accounts", "roles": ["Accountant"], "years": 3, "min_years": 2, "max_years": 4.9, "levels": ["entry", "mid"], "types": ["full_time"]})


@pytest.mark.parametrize("facts, job, want", [
    ({"min_years_required": 2}, {}, "ok"), ({"min_years_required": 4}, {}, "ok"), ({"min_years_required": 4.5}, {}, "ok"),
    ({"min_years_required": 5}, {}, "needs_experience"), ({}, {"experience": "5 - 8 years"}, "needs_experience"),
    ({"min_years_required": 0}, {}, "too_junior"), ({"min_years_required": 1}, {}, "too_junior"), ({"freshers_welcome": True}, {}, "too_junior"),
    ({"min_years_required": 1, "experience_evidence": "1-3 years of experience"}, {}, "ok"),       # the ranges overlap
    ({"min_years_required": 0}, {"experience": "0 - 3 years"}, "ok"), ({"min_years_required": 0}, {"experience": "0 - 1 years"}, "too_junior"),
    ({}, {}, "ok"), ({"seniority": "senior"}, {"title": "Accountant"}, "ok"), ({"seniority": "senior"}, {"title": "Senior Accountant"}, "too_senior"),
    ({"seniority": "lead_or_manager"}, {"title": "Accountant"}, "too_senior"),
])
def test_two_to_less_than_five(use, facts, job, want):
    use(MID)
    assert llm_filter.decide({**F, **facts}, job)[1] == want


def test_two_to_less_than_five_free_rules(use):
    use(MID)
    for exp, want in (("5 - 8 years", "needs_experience"), ("0 - 1 years", "too_junior"), ("0 - 3 years", None), ("2 - 5 years", None), ("4 - 9 years", None)):
        assert (llm_filter._board_reject({"title": "Accountant", "experience": exp, "source": "Naukri"}) or (None,))[0] == want, exp
    for title, want in (("Accountant (6-8 yrs)", "needs_experience"), ("Accountant 5+ years", "needs_experience"), ("Accountant 2-4 years", None), ("Accountant, 3 yrs", None)):
        assert (llm_filter.title_excluded(title) or (None,))[0] == want, title


@pytest.mark.parametrize("said, want", [
    ("2+ but less than 5 years", (2, 4.9)), ("2+ years, under 5", (2, 4.9)), ("at least 3 and below 8 years", (3, 7.9)), ("less than 3 years", (None, 2.9)),
    ("more than 2 years but not more than 6 years", (2, 6)), ("I have 5 years", (None, None)), ("1-3 years", (None, None)), ("7+ years", (None, None)), ("First job / fresher", (None, None)),
])
def test_range_in_their_own_words(said, want):
    assert interview.said_range({"qa": [{"topic": "level", "answer": said}]}) == pytest.approx(want) if None not in want else interview.said_range({"qa": [{"topic": "level", "answer": said}]})[0] == want[0]


def test_a_later_correction_of_the_range_wins():
    qa = [{"topic": "level", "answer": "7+ years"}, {"topic": "pay", "answer": "less than 5 LPA"}, {"topic": "correction", "answer": "jobs asking 2+ but less than 4 years please"}]
    assert interview.said_range({"qa": qa}) == pytest.approx((2, 3.9))
    assert interview.said_range({"qa": qa[:2]}) == (None, None)


def test_nobody_elses_facts_in_the_prompts():
    from applybot import agent, answers, brain, plan

    for name, text in (("mail", applicant.EMAIL_RULES), ("fill", applicant.AUTOFILL_RULES), ("agent", agent.SYSTEM), ("answers", answers.AI_SYSTEM), ("brain", brain.SYSTEM), ("plan", plan.SYSTEM),
                       ("facts", llm_filter.facts_prompt())):
        for word in ("Python", "B.E. Info", "2026", "FastAPI", "fresher candidate", "core stack", "Indian\n  citizen"):
            assert word not in text, (name, word)


def _person(**jp):
    return {"personal": {"city": "Nagpur"}, "job_preferences": jp, "experience": [], "education": []}


NURSE_P = {**_person(total_experience_years="4", notice_period="30 days", current_ctc_lpa="3.6", expected_ctc_lpa="5", work_mode="On-site or hybrid", shifts="No", graduation_year="2021", languages="Marathi, Hindi"),
           "education": [{"degree": "B.Sc Nursing", "field": "Nursing", "end_year": "2021"}],
           "experience": [{"employer": "City Hospital", "title": "Staff Nurse", "current": True}]}
STUDENT = {**_person(total_experience_years="0", graduation_year="2031"), "education": [{"degree": "XII", "field": "Science", "end_year": "2025"}]}


@pytest.mark.parametrize("p, q, want", [
    (NURSE_P, "Notice period in days", "30"), (NURSE_P, "Current CTC (LPA)", "CTC:3.6"), (NURSE_P, "Are you currently employed?", "Yes"), (NURSE_P, "Fresher or experienced", "Experienced"),
    (NURSE_P, "Are you willing to work in night shifts?", "No"), (NURSE_P, "Are you open to work from office?", "Yes"), (NURSE_P, "Are you okay with remote work?", "No"),
    (NURSE_P, "Highest qualification", "Bachelor's degree"), (NURSE_P, "Languages known", "Marathi, Hindi"), (NURSE_P, "Current designation", "Staff Nurse"),
    (NURSE_P, "Have you previously worked for City Hospital?", "Yes"), (NURSE_P, "Have you previously worked for Apex?", "No"), (NURSE_P, "Do you have any prior experience?", "Yes"),
    (STUDENT, "Current CTC", "CTC:1"), (STUDENT, "Are you currently pursuing a degree?", "Yes"), (STUDENT, "Highest qualification", "High School"), (STUDENT, "Fresher or experienced", "Fresher"),
    # never answered = left for them, never a default
    (STUDENT, "Notice period", ""), (STUDENT, "Are you willing to relocate?", ""), (NURSE_P, "Are you okay with a 2 year bond?", ""), (NURSE_P, "Any criminal conviction?", ""),
    (NURSE_P, "Are you authorized to work in India?", ""), (NURSE_P, "Will you require visa sponsorship?", ""), (NURSE_P, "Willing to travel?", ""),
])
def test_form_answers_are_their_own(p, q, want):
    from applybot import answerbank

    got = answerbank.bank_answer({"label": q, "type": "text"}, p)
    assert got and got[0] == want


def test_resume_becomes_a_full_profile():
    from jobkite.apply import onboarding

    r = {"full_name": "Asha Rao", "experience_years": 4, "current_company": "City Hospital", "main_skills": ["ICU care", "BLS"], "skills": ["ICU care", "BLS", "Triage"], "languages": ["Hindi"],
         "education": [{"degree": "B.Sc Nursing", "field": "Nursing", "end_year": "2021"}],
         "experience": [{"employer": "City Hospital", "title": "Staff Nurse", "start_month": "6", "start_year": "2021", "end_month": "", "end_year": "Present", "summary": "ICU", "current": True}]}
    p = onboarding._profile_from(r, json.loads(json.dumps(applicant.DEFAULT_PROFILE)))
    jp = p["job_preferences"]
    assert (jp["graduation_year"], jp["current_company"], jp["core_skills"], jp["other_skills"], jp["languages"]) == ("2021", "City Hospital", "ICU care, BLS", "Triage", "Hindi")
    assert p["experience"][0] == {"employer": "City Hospital", "title": "Staff Nurse", "start": "Jun 2021", "end": "Present", "start_month": "06", "start_year": "2021", "end_month": "", "end_year": "",
                                  "current": True, "summary": "ICU"}


# ---------------------------------------------------------------- the interview is finished only when every topic is settled

@pytest.fixture
def talk(tmp_path, monkeypatch):
    monkeypatch.setattr(users, "path", lambda n: tmp_path / n)
    monkeypatch.setattr(users, "write_atomic", lambda p, t: p.write_text(t, encoding="utf-8"))
    monkeypatch.setattr(users, "prefs", lambda: {})
    say = {"unclear": [], "resume_shows_level": False, "never_had_a_salary": False}

    def ask(messages, schema, name):
        if name == "search_brief":
            return {"want": "x", "roles": ["Nurse"], "points": ["Look"], "years": 1, "max_years": 2, "types": ["full_time"], "levels": ["entry"]}
        return {**say, "topic": "work", "question": "What work do you want next?", "options": ["A", "B"], "several": False}
    monkeypatch.setattr(interview, "_ask", ask)
    return say


def test_every_topic_is_asked_before_it_is_sure(talk):
    v, seen = interview.start(), []
    while v["question"]:
        assert v["sure"] < 100
        seen.append(v["question"]["topic"])
        v = interview.answer("something")
    assert seen == list(interview.TOPICS) and v["draft"] and v["sure"] == 100


def test_unclear_answers_get_one_follow_up_and_never_loop(talk):
    talk["unclear"] = list(interview.TOPICS)
    v, n = interview.start(), 0
    while v["question"]:
        v, n = interview.answer("dunno"), n + 1
        assert n < 20
    assert v["draft"] and n == interview.MAX_QUESTIONS


def test_ai_failure_loses_nothing(talk, monkeypatch):
    v = interview.start()
    ok = interview._ask
    monkeypatch.setattr(interview, "_ask", lambda *a: (_ for _ in ()).throw(RuntimeError("down")))
    v = interview.answer("nursing")
    assert v["question"]["topic"] == "related" and v["question"]["text"] == interview.TOPICS["related"][1]
    monkeypatch.setattr(interview, "_ask", ok)
    assert interview.back()["question"] == {"topic": "work", "text": "What work do you want next?", "options": ["A", "B"], "several": True}
    assert json.loads((users.path("interview.json")).read_text(encoding="utf-8"))["qa"] == []


def test_no_preference_is_a_clear_answer(talk):
    talk["unclear"] = ["avoid", "pay"]
    v, seen = interview.start(), []
    while v["question"]:
        seen.append(v["question"]["topic"])
        v = interview.answer("No preference")
    assert seen.count("avoid") == 1 and seen.count("pay") == 1


def test_a_phrase_beats_its_single_word():
    assert brief.clean({"roles": ["Nurse"], "avoid_words": ["home", "home care"]})["avoid_words"] == ["home care"]


def test_a_first_job_seeker_is_not_asked_for_a_current_salary(talk):
    talk["never_had_a_salary"] = True
    v, seen = interview.start(), []
    while v["question"]:
        seen.append(v["question"]["topic"])
        v = interview.answer("something")
    assert "current_pay" not in seen and "notice" in seen and "moving" in seen


def test_accept_saves_search_and_form_answers(talk, monkeypatch):
    saved, prof = {}, {}
    monkeypatch.setattr(users, "save_prefs", lambda d: saved.update(d))
    monkeypatch.setattr(applicant, "load_profile", lambda: json.loads(json.dumps(applicant.DEFAULT_PROFILE)))
    monkeypatch.setattr(applicant, "save_profile", lambda p: prof.update(p))
    monkeypatch.setattr(llm_filter, "forget_prescreens", lambda: None)
    ask = interview._ask
    monkeypatch.setattr(interview, "_ask", lambda m, s, n: {**ask(m, s, n), "expected_pay_lpa": 6, "min_pay_lpa": 4, "current_pay_lpa": 0, "notice_period": "30 days", "relocate": "Yes", "travel": "No",
                                                            "shifts": "", "cities": ["Nagpur"], "remote": "no"} if n == "search_brief" else ask(m, s, n))
    v = interview.start()
    while v["question"]:
        v = interview.answer("2+ but less than 5 years")
    interview.accept()
    jp = prof["job_preferences"]
    assert (saved["brief"]["min_years"], saved["brief"]["max_years"], saved["roles"], saved["accept_cities"]) == (2, 4.9, ["nurse"], ["Nagpur"])
    assert (jp["expected_ctc_lpa"], jp["current_ctc_lpa"], jp["notice_period"], jp["willing_to_relocate"], jp["travel"], jp["shifts"], jp["work_mode"]) == ("6", "", "30 days", "Yes", "No", "", "On-site or hybrid")

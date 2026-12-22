"""A tailored resume for anyone: the facts come from the person's own resume (no AI, no browser here)."""
from jobkite.apply import resume_facts as rf

TEXT = """Asha Rao, Pune
Senior Staff Nurse, ICU - Lotus Valley Hospital, Pune (Mar 2021 - Present)
- Care for ventilated patients in a 20-bed medical ICU.
- Reduced central line infections from 3.1 to 1.2 per 1000 line days by running a daily checklist.
Staff Nurse, Emergency - Riverbend Care Centre, Nashik (Jul 2018 - Feb 2021)
- Triaged about 60 patients per shift.
SKILLS: Ventilator care, Triage, ECG
Nursing Council registration XX-10101
B.Sc Nursing, Sahyadri College of Nursing, 2018"""
ANSWER = {
    "experience": [
        {"employer": "Lotus Valley Hospital, Pune", "title": "Senior Staff Nurse, ICU", "dates": "Mar 2021 - Present", "bullets": [
            "Care for ventilated patients in a 20-bed medical ICU.", "Reduced central line infections from 3.1 to 1.2 per 1000 line days by running a daily checklist.",
            "Managed a budget of Rs 40 lakh.", "Cut infections by 61%."]},
        {"employer": "Riverbend Care Centre, Nashik", "title": "Staff Nurse, Emergency", "dates": "Jul 2018 - Feb 2021", "bullets": ["Triaged about 60 patients per shift."]},
        {"employer": "Invented Hospital", "title": "Matron", "dates": "", "bullets": ["Ran everything."]}],
    "projects": [], "skill_rows": [{"label": "Clinical", "items": ["Ventilator care", "Triage", "ECG", "Dialysis"]}],
    "achievements": ["Nursing Council registration XX-10101", "Best Nurse of India 2020"],
    "education": [{"degree": "B.Sc Nursing", "place": "Sahyadri College of Nursing", "year": "2018"}],
    "titles": ["ICU Nurse", "Nursing Manager"], "about": "caring for ventilated patients in a 20-bed medical ICU."}
PROFILE = {"education": [], "links": {}, "personal": {"full_name": "Asha Rao", "email": "asha@example.com", "phone": "9800000001", "phone_country_code": "+91", "city": "Pune"},
           "experience": [{"employer": "Lotus Valley Hospital", "title": "Senior Staff Nurse, ICU", "start": "Mar 2021", "end": "Present"},
                          {"employer": "Riverbend Care Centre", "title": "Staff Nurse, Emergency", "start": "Jul 2018", "end": "Feb 2021"}],
           "job_preferences": {"total_experience_years": "6", "core_skills": "Triage"}}
PREFS = {"brief": {"roles": ["ICU Nurse", "Staff Nurse"]}, "skills": ["ECG", "BLS"]}


def made():
    return {**PROFILE, **rf.from_answer(ANSWER, TEXT, PROFILE, PREFS)}


def test_only_what_the_resume_says():
    d = made()
    assert [len(e["bullets"]) for e in d["experience"]] == [2, 1]   # the invented budget, percentage and hospital are gone
    assert d["skills"]["rows"] == [{"label": "Clinical", "items": ["Ventilator care", "Triage", "ECG"]}] and d["skills"]["also_know"] == ["BLS"]
    assert [a["text"] for a in d["achievements"]] == ["Nursing Council registration XX-10101"]
    assert "Nursing Manager" not in d["resume"]["roles_allowed"] and "ICU Nurse" in d["resume"]["roles_allowed"]
    assert d["resume"]["default"]["summary"] == "ICU Nurse (6 years) caring for ventilated patients in a 20-bed medical ICU."


def test_a_job_never_loses_its_points():
    answer = {**ANSWER, "experience": []}
    prof = {**PROFILE, "experience": [{**PROFILE["experience"][1], "summary": "Triaged about 60 patients per shift."}]}
    assert rf.from_answer(answer, TEXT, prof, PREFS)["experience"][0]["bullets"] == ["Triaged about [[60 patients]] per shift."] or \
        "60 patients" in rf.from_answer(answer, TEXT, prof, PREFS)["experience"][0]["bullets"][0]
    assert rf.coverage(made(), TEXT) > 0.8 and rf.coverage({"x": "nothing"}, TEXT) == 0


def test_numbers_are_locked_with_what_they_count():
    lock = rf.lock_numbers
    assert lock("Prepare GSTR-1 for 12 entities in Tally.") == "Prepare [[GSTR-1]] for [[12 entities]] in Tally."
    assert lock("Cut closing from 11 days to 6 days by standardising.") == "Cut closing from [[11 days to 6 days]] by standardising."
    assert lock("Grew sales 35%, saved 4 hours") == "Grew sales [[35%]], saved [[4 hours]]"
    assert lock("No numbers here.") == "No numbers here."


def test_the_result_builds():
    from jobkite.apply import resume_builder as rb
    d = made()
    data, warn = rb.clean({}, d)
    page = rb.render_html(data)
    assert warn == [] and "Lotus Valley Hospital" in page and "Achievements and Certificates" in page
    assert "Technical" not in page and ">Projects<" not in page   # an empty section is left out
    bad, warn = rb.clean({"experience": {"e1": [{"from": 1, "text": "Reduced infections by 80% with a daily checklist."}]}, "terms": ["Triage", "Dialysis"]}, d)
    assert "80%" not in rb.render_html(bad) and any("Dialysis" in w for w in warn)

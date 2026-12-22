"""Dec 17 fixes: bond = Yes, 2026-only batch filter, job-seeker posts, membership forms. Run: python -m pytest tests/test_fixes_2026_12_17.py"""
import json
from pathlib import Path

from applybot import answerbank
from jobkite.jobs import li_posts, llm_filter

PROFILE = {"job_preferences": {"bond": "Yes", "nothing_to_declare": "Yes"}, "personal": {}}


def _ans(q):
    r = answerbank.bank_answer({"label": q, "type": "radio"}, PROFILE)
    return r[0] if r else None


def test_bond_is_yes():
    assert _ans("Are you okay with a 2 years bond?") == "Yes"
    assert _ans("Are you willing to sign a service agreement of 2 years?") == "Yes"
    assert _ans("Are you comfortable with a 1 year lock-in period?") == "Yes"
    assert _ans("Are you currently under any bond or service agreement?") == "No"
    assert _ans("Do you have a non-compete agreement?") == "No"


def test_batch_filter():
    wb = lambda t: llm_filter.wrong_batch({"description": t})
    assert wb("2027 batch freshers wanted")
    assert wb("B.Tech 2027 graduates only")
    assert wb("2024, 2025 pass-out only")
    assert not wb("Hiring 2026 and 2027 passouts")
    assert not wb("2024-2026 batch eligible")
    assert not wb("Freshers 2025/2026 batch")
    assert not wb("5 years experience, founded in 2019")
    assert not wb("see https://x.in/cognizant-jobs-2027/ for details")
    assert llm_filter._board_reject({"title": "Python Developer", "description": "2027 batch only", "company": "X"})[0] == "wrong_batch"


def test_job_seeker_posts():
    s = lambda t: bool(li_posts._SEEKER.search(t) and not li_posts._HIRING_WORDS.search(t))
    assert s("I am looking for a Python developer role, any opportunity please mail me a@b.com")
    assert s("My friend is a BCA graduate and fresher actively looking for a job")
    assert not s("We are hiring Python developers. I am looking for freshers. Send CV a@b.com")


def test_extension_has_gform_upload():
    src = (Path(__file__).resolve().parents[1] / "extension" / "background.js").read_text(encoding="utf-8")
    assert "gformUploadResume" in src


def test_mail_last_check():
    from jobkite.outreach import messages as M
    assert M.safe_role("OPPORTUNITY IS HERE") == ""
    assert M.safe_role("ALERT! | ENGINEERS - FRESHERS | 2026 GRADUATES") == ""
    assert M.safe_role("Software Test Engineer") == "Software Test Engineer"
    body = "Dear Hiring Team,\n\nI am writing to apply for the open position.\n\n" + "I build Python backends and APIs. " * 6 + "\nResume attached.\n\nRegards,\nAsha Rao"
    assert M.mail_problems("hr@x.com", "Application - Python Developer", body, True, "me@x.com", "Asha Rao") == []
    assert M.mail_problems("hr@x.com", "Application - Python Developer", body, False, "me@x.com", "Asha Rao")
    assert M.mail_problems("hr@x.com", "Application - Unknown", body, True, "me@x.com", "Asha Rao")
    assert M.mail_problems("hr@x.com", "Application", body.replace("open position", "{role} position"), True, "me@x.com", "Asha Rao")
    assert M.mail_problems("me@x.com", "Application", body, True, "me@x.com", "Asha Rao")


def test_free_mail_blocked():
    from jobkite.outreach import messages as M
    body = "Dear Hiring Team,\n\nI am writing to apply for the open position.\n\n" + "I build Python backends and APIs. " * 6 + "\nResume attached.\n\nRegards,\nAsha Rao"
    for a in ("hr@gmail.com", "x@yahoo.co.in", "x@outlook.com", "x@Hotmail.com", "x@rediffmail.com"):
        assert any("free-mail" in p for p in M.mail_problems(a, "Application - Python Developer", body, True, "me@x.com", "Asha Rao")), a
    assert M.mail_problems("hr@ptokenlabs.com", "Application - Python Developer", body, True, "me@x.com", "Asha Rao") == []

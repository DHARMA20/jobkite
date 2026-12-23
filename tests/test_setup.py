"""The setup app: weights, platform switches, wording that follows the profile, local AI address, connection checks (offline)."""
from __future__ import annotations

import pytest
from fastapi import HTTPException

from jobkite import setup_api
from jobkite.apply import applicant, onboarding
from jobkite.core import users
from jobkite.jobs import llm_filter


def test_weights_make_100():
    assert sum(setup_api.WEIGHTS.values()) == 100


@pytest.mark.parametrize("notice, moves, line", [
    ("Immediate", "Yes", "I am an immediate joiner and open to relocation."),   # the owner's wording, unchanged
    ("Immediate", "No", "I am an immediate joiner."),
    ("30 days", "Yes", "My notice period is 30 days and I am open to relocation."),
    ("", "Yes", "I am open to relocation."),
    ("", "", ""),
])
def test_mail_says_only_what_the_profile_says(notice, moves, line):
    assert applicant.availability_line({"job_preferences": {"notice_period": notice, "willing_to_relocate": moves}}) == line


def test_platform_switch(monkeypatch):
    monkeypatch.setattr(users, "prefs", lambda: {"boards_off": ["linkedin"]})
    assert not users.board_on("linkedin") and not users.board_on("LinkedIn Post")
    assert users.board_on("Naukri") and users.board_on("something new")


def test_batch_year_is_the_users(monkeypatch):
    monkeypatch.setattr(users, "prefs", lambda: {"passout_year": 2027})
    assert llm_filter.passout_year() == 2027
    monkeypatch.setattr(users, "prefs", lambda: {})
    assert llm_filter.passout_year() == 2026


def test_passout_from_resume_ignores_school():
    edu = [{"degree": "Class XII", "end_year": "2023"}, {"degree": "B.Tech", "field": "CSE", "end_year": "2027"}]
    assert onboarding._passout({"education": edu}) == 2027


@pytest.mark.parametrize("url", ["http://192.168.1.5:11434", "https://evil.example/v1", "http://localhost.evil.example", "file:///c:/x", "http://localhost@evil.example"])
def test_local_ai_only_on_this_computer(url):
    with pytest.raises(HTTPException):
        setup_api._loopback(url)


def test_local_ai_address_is_completed():
    assert setup_api._loopback("localhost:11434") == "http://localhost:11434/v1"
    assert setup_api._loopback("http://127.0.0.1:1234/v1/") == "http://127.0.0.1:1234/v1"


def test_cloud_log_hides_secrets(monkeypatch):
    monkeypatch.setitem(setup_api.CLOUD, "log", [])
    setup_api._say("token 123456789:" + "A" * 35 + " key gsk_abc123")
    assert "gsk_" not in setup_api.CLOUD["log"][0] and "AAAA" not in setup_api.CLOUD["log"][0]


def test_signed_in_sites_are_counted(monkeypatch):
    """The Chrome part is complete when every chosen site is signed in (it once counted something else and never reached 100 %)."""
    from jobkite.outreach import messages, telegram_bot

    monkeypatch.setattr(users, "prefs", lambda: {"onboarded": True})
    for obj, name in ((users, "has_ai"), (setup_api, "_knows_you"), (setup_api, "_has_cloud"), (messages, "email_configured"), (telegram_bot, "_token"), (telegram_bot, "chat_id")):
        monkeypatch.setattr(obj, name, lambda: True)
    need = [b for b, login in setup_api.PLATFORMS.items() if login]
    st = {"extension": "1.0", "platforms_chosen": True, "logins": {b: {"ok": True} for b in need}}
    assert set(setup_api._parts(st).values()) == {1.0}
    st["logins"] = {b: {"ok": i < 2} for i, b in enumerate(need)}
    assert setup_api._parts(st)["hands"] == pytest.approx(0.4 + 0.6 * 2 / len(need))
    st["extension"] = ""
    assert setup_api._parts(st)["hands"] == 0

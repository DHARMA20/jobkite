"""The short messages to a person at the company: natural sentences, and nothing left blank ("GitHub: " with nothing after it)."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from jobkite.outreach import messages

ROOT = Path(__file__).resolve().parents[1]
FULL = {"name": "Meera", "role": "Staff Nurse", "company": "Neem Hospital", "skills": "ICU care, triage and charting", "who": "a staff nurse with 4 years of experience", "headline": "Staff nurse, 4 years", "my_name": "Kabir Rao",
        "first_name": "Kabir", "phone": "90000 00000", "email": "kabir@example.com", "linkedin": "https://example.com/in/kabir", "github": "", "portfolio": "", "job_link": "https://example.com/job", "availability": "I can join in 15 days."}


def test_empty_blanks_leave_no_holes():
    text = messages.render(messages.DEFAULT_SETTINGS["email_body"], FULL)
    assert "GitHub" not in text and "Portfolio" not in text and "LinkedIn: https://example.com/in/kabir" in text
    assert "I am a staff nurse with 4 years of experience. My main skills are ICU care, triage and charting." in text
    assert "I can join in 15 days. Please find my resume attached." in text
    bare = messages.render(messages.DEFAULT_SETTINGS["email_body"], {**FULL, "skills": "", "who": "", "availability": "", "linkedin": ""})
    assert "main skills" not in bare and "I am" not in bare and "\nPlease find my resume attached." in bare and "LinkedIn" not in bare
    assert "{" not in text + bare and "\n\n\n" not in text + bare


@pytest.mark.parametrize("headline, said", [
    ("Staff nurse, 4 years", "a staff nurse with 4 years of experience"),
    ("Data analyst, 3 years in retail", "a data analyst with 3 years in retail"),
    ("AI/ML Engineer", "an AI/ML Engineer"),
    ("HR executive, 2 years", "an HR executive with 2 years of experience"),
    ("Accountant", "an accountant"),
    ("Java developer, 1 year", "a Java developer with 1 year of experience"),
    ("2025 B.Com graduate", "a 2025 B.Com graduate"),
    ("University lecturer, 11 years", "a university lecturer with 11 years of experience"),
    ("UX designer", "a UX designer"),
    ("Senior accountant moving into teaching", "a senior accountant moving into teaching"),
    ("", ""),
])
def test_headline_in_a_sentence(monkeypatch, headline, said):
    from jobkite.apply import applicant
    from jobkite.core import users

    monkeypatch.setattr(users, "prefs", lambda *a, **k: {"headline": headline, "skills": ["Java", "Spring"]})
    monkeypatch.setattr(applicant, "load_profile", lambda *a, **k: {"experience": []})
    assert messages._who() == said


def test_the_page_shows_what_is_sent():
    """outreach.js draws the preview, messages.py sends: the same text."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node isn't installed")
    js = (ROOT / "web/js/outreach.js").read_text(encoding="utf-8")
    code = "\n".join(re.search(rf"^  const {name} = .*$", js, re.M).group(0) for name in ("part", "fill"))
    cases = [(t, v) for t in (messages.DEFAULT_SETTINGS["email_body"], messages.DEFAULT_SETTINGS["whatsapp_body"], messages.DEFAULT_SETTINGS["email_subject"], "Hi {name}!  \n\n\n\n{unknown} {github}\nBye. {skills}? Yes")
             for v in (FULL, {**FULL, "skills": "", "linkedin": "", "availability": ""}, {**FULL, "github": "https://example.com/gh", "who": ""})]
    out = subprocess.run([node, "-e", code + "\nconst c = JSON.parse(require('fs').readFileSync(0, 'utf8')); console.log(JSON.stringify(c.map(([t, v]) => fill(t, v))));"],
                         input=json.dumps(cases), capture_output=True, text=True, encoding="utf-8", check=True).stdout
    assert json.loads(out) == [messages.render(t, v) for t, v in cases]

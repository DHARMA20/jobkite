"""The invented person (tests/fixtures/sample_me.json) that tests and the mock job sites use, in a temporary data folder."""
from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path

FILE = Path(__file__).parent / "fixtures" / "sample_me.json"


def me() -> dict:
    return json.loads(FILE.read_text(encoding="utf-8"))


def folder() -> Path:
    """A new data folder holding this person's me.json and its mirror."""
    d = Path(tempfile.mkdtemp(prefix="jobkite-sample-"))
    shutil.copy(FILE, d / "me.json")
    (d / "applicant_profile.json").write_text(json.dumps(profile(), ensure_ascii=False), encoding="utf-8")
    return d


def profile() -> dict:
    """What the form filler reads."""
    from jobkite.apply import me as me_file

    m = me()
    return {k: m[k] for k in (*me_file.PROFILE_KEYS, "skills", "projects", "achievements")}


def resume_pdf(path: Path) -> str:
    """This person's resume as a PDF; its text."""
    import pymupdf as fitz

    m = me()
    lines = [m["resume"]["name"], *(f"{e['title']}, {e['employer']} ({e['dates']})\n" + "\n".join(e["bullets"]) for e in m["experience"]),
             *(f"{p['name']} ({p['tech']})\n" + "\n".join(p["bullets"]) for p in m["projects"]), *(f"{r['label']}: {', '.join(r['items'])}" for r in m["skills"]["rows"]),
             *(f"{e['degree']} {e['field']}, {e['institution']}, {e['end_year']}" for e in m["education"])]
    text = "\n".join(lines).replace("**", "").replace("[[", "").replace("]]", "")
    with fitz.open() as doc:
        doc.new_page().insert_textbox(fitz.Rect(36, 36, 560, 806), text, fontsize=8)
        doc.save(str(path))
    return text


def use() -> None:
    """Every test run gets a data folder of its own with this person's account: no test reads or changes your files, or needs your keys."""
    import os

    home = Path(tempfile.mkdtemp(prefix="jobkite-tests-"))
    os.environ["FP_USERS_DIR"] = str(home)   # before jobkite.core.users is imported
    from jobkite.core import users
    from jobkite.jobs import brief

    users.set_current(users.session_user(users.register_local()))
    shutil.copy(FILE, users.path("me.json"))
    users.path("applicant_profile.json").write_text(json.dumps(profile(), ensure_ascii=False), encoding="utf-8")
    resume_pdf(users.path("resume.pdf"))
    m = me()
    users.save_prefs({"onboarded": True, "passout_year": 2026, "experience_years": 0, "skills": [i for r in m["skills"]["rows"] for i in r["items"]][:40],
                      "brief": brief.clean({"want": "A first full-time job as a Python, backend or AI developer", "headline": "Computer science graduate",
                                            "summary": "Graduate with internships. Python, FastAPI, SQL, machine learning.", "roles": ["Python Developer", "Backend Developer", "AI Engineer"],
                                            "years": 0, "min_years": 0, "max_years": 0.9, "levels": ["entry"], "types": ["full_time"]})})

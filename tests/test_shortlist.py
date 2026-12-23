"""Jobs you keep while reviewing: kept once, undone at once, never packed away with the old ones."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from jobkite.apply import applicant
from jobkite.core import users
from jobkite.jobs import apify_jobs, archive, llm_filter, shortlist
from jobkite.outreach import messages


def test_keep_and_undo(tmp_path, monkeypatch):
    monkeypatch.setattr(users, "path", lambda n: tmp_path / n)
    assert shortlist.load() == {}
    assert shortlist.mark(["a", "b"], True) == 2
    first = shortlist.load()["a"]
    assert shortlist.mark(["a"], True) == 0 and shortlist.load()["a"] == first   # kept twice: the first time stays
    assert shortlist.mark(["a", "unknown"], False) == 1 and list(shortlist.load()) == ["b"]
    (tmp_path / "shortlist.json").write_text("{broken", encoding="utf-8")
    assert shortlist.load() == {}


def test_a_kept_job_stays_on_the_list(tmp_path, monkeypatch):
    monkeypatch.setattr(users, "path", lambda n: tmp_path / n)
    old = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat()
    jobs = [{"id": i, "source": "Careers", "title": t, "company": "Blue Tamarind Retail", "first_seen": old} for i, t in (("1", "Data Analyst"), ("2", "Store Manager"))]
    monkeypatch.setattr(apify_jobs, "load_cache", lambda: {"jobs": jobs})
    monkeypatch.setattr(applicant, "applications", dict)
    monkeypatch.setattr(messages, "log", list)
    monkeypatch.setattr(llm_filter, "cached_verdict", lambda job: {"decision": "keep", "category": "", "reason": ""})
    assert archive.run(dry_run=True)["archived"] == 2
    shortlist.mark(["Careers:1"], True)
    assert archive.run(dry_run=True)["archived"] == 1

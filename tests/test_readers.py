"""A board that drops the connection was not "read": the jobs posted in that time must still arrive with the next read."""
from __future__ import annotations

import sys
from types import SimpleNamespace

import pandas as pd
import pytest

from jobkite.jobs import free_boards, live_poller


def _table(*ids, error=""):
    df = pd.DataFrame([{"id": f"in-{i}", "title": "Staff Nurse", "company": "City Hospital", "location": "Pune", "job_url": f"https://example.com/{i}"} for i in ids])
    df.attrs = {"errors": {"indeed": error} if error else {}}
    return df


@pytest.fixture
def board(monkeypatch):
    """jobspy with prepared answers, one per call."""
    answers, asked = [], []
    monkeypatch.setitem(sys.modules, "jobspy", SimpleNamespace(scrape_jobs=lambda **kw: (asked.append((kw["search_term"], kw["location"])), answers.pop(0))[1]))
    monkeypatch.setattr(free_boards.time, "sleep", lambda s: None)
    return SimpleNamespace(answers=answers, asked=asked)


def test_a_dropped_connection_is_tried_again(board):
    board.answers += [_table(error="Connection aborted"), _table("1", "2")]
    assert [j["id"] for j in free_boards.indeed(["nurse"], ["Pune"], 24)] == ["1", "2"]


def test_no_new_jobs_is_not_an_error(board):
    board.answers.append(_table())
    assert free_boards.indeed(["nurse"], ["Pune"], 24) == []


def test_what_arrived_is_kept_and_the_failure_is_told(board):
    board.answers += [_table("1"), _table(error="timed out"), _table(error="timed out")]
    with pytest.raises(free_boards.PartialRead, match="timed out") as e:
        free_boards.indeed(["nurse"], ["Pune", "Mumbai"], 24)
    assert [j["id"] for j in e.value.jobs] == ["1"]


def test_offline_stops_early(board):
    board.answers += [_table(error="offline") for _ in range(40)]
    with pytest.raises(free_boards.PartialRead):
        free_boards.indeed(["nurse", "teacher", "clerk"], ["Pune", "Mumbai", "Nashik"], 24)
    assert len(board.asked) == 6   # three searches, each tried twice


def test_the_read_time_stays_after_a_failure(monkeypatch):
    added = []
    monkeypatch.setattr(live_poller, "_add", lambda s, board, jobs: added.extend(jobs))

    def broken(s, since_h):
        raise free_boards.PartialRead("timed out", [{"id": "1"}])

    monkeypatch.setitem(live_poller._SLOW, "indeed", broken)
    with pytest.raises(free_boards.PartialRead):   # the reader's loop notes the error and leaves read_at alone
        live_poller._read({}, "indeed", 1.0)
    assert added == [{"id": "1"}]


def test_no_answer_is_not_no_jobs(monkeypatch):
    """Offline: Internshala and Wellfound say so instead of "read, nothing new"."""
    def offline(*a, **kw):
        raise free_boards.requests.ConnectionError("no network")

    monkeypatch.setattr(free_boards.requests.Session, "get", offline)
    monkeypatch.setattr(free_boards.time, "sleep", lambda s: None)
    for read in (lambda: free_boards.internshala(["nursing"], set(), pages=1), lambda: free_boards.wellfound(["nurse"], ["Pune"], set())):
        with pytest.raises(RuntimeError, match="didn't answer"):
            read()
    assert free_boards.internshala([], set()) == [] and free_boards.wellfound([], [], set()) == []   # nothing asked, nothing wrong


def test_career_pages_read_the_window_again_when_most_failed(monkeypatch):
    from jobkite.core import search_config as cfg
    from jobkite.jobs import ats_jobs

    monkeypatch.setattr(live_poller, "_known", lambda s, source: set())
    failed = [f"Company {i}: ConnectionError" for i in range(len(cfg.CAREER_PAGES))]
    monkeypatch.setattr(ats_jobs, "fetch", lambda hours: ([{"id": "7"}], failed))
    with pytest.raises(free_boards.PartialRead) as e:
        live_poller._careers({}, 1.0)
    assert e.value.jobs == [{"id": "7"}]
    monkeypatch.setattr(ats_jobs, "fetch", lambda hours: ([{"id": "7"}], failed[:1]))   # one page that moved: a normal read
    assert live_poller._careers({}, 1.0) == [{"id": "7"}]

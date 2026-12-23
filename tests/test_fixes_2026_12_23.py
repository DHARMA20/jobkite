"""python -m pytest tests/test_fixes_2026_12_23.py: faults the form lab showed once its person was not the author."""
import pytest

from applybot import actions as act
from applybot.answerbank import bank_answer
from tests import sample

NONE = "No results found"


class Page:
    """A search list that answers after `late` looks; before that it shows what the last search showed."""

    def __init__(self, old, new, late):
        self.old, self.new, self.late, self.looks = old, new, late, 0

    def wait_for_timeout(self, _ms):
        pass

    def rows(self):
        self.looks += 1
        return self.new if self.looks > self.late else self.old


def read(old, new, late, hit=None, limit=0.3):
    act.start_budget(30)
    p = Page(old, new, late)
    return act.fresh_rows(p, p.rows, str, old, hit, limit), p.looks


def test_waits_for_the_new_search():
    assert read([NONE], ["College, Allahabad"], 5)[0] == ["College, Allahabad"]      # the last search's "No results" is not this search's
    assert read(["Pune", "Puri"], ["Nagpur"], 5)[0] == ["Nagpur"]
    assert read([], ["Nagpur"], 0) == (["Nagpur"], 1)                               # an instant list costs nothing


def test_same_rows_are_taken_when_they_hold_the_answer():
    assert read(["Pune", "Mumbai"], ["Pune", "Mumbai"], 0, hit=lambda n: "Pune" in n)[1] == 1
    assert read(["Pune"], ["Pune"], 0)[0] == ["Pune"]                               # nothing new came: what is there, after the wait


@pytest.mark.parametrize("label, want", [("Notice period (months)", "1"), ("Notice period in weeks", "4"), ("Notice period (in days)", "30"), ("Notice period", "30 days")])
def test_notice_period_in_the_unit_asked(label, want):
    assert bank_answer({"label": label, "type": "text"}, sample.profile())[0] == want


@pytest.fixture(scope="module")
def page():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        yield b.new_page()
        b.close()


def test_counter_with_buttons(page):
    page.set_content("""<div><input id=n readonly value=3><button aria-label=Decrease onclick="n.value=+n.value-1">-</button><button aria-label=Increase onclick="n.value=+n.value+1">+</button></div>
        <div><input id=o readonly value=3><input id=p><button>+</button><button>-</button></div>""")
    assert act.set_text(page, page.locator("#n"), "1") and page.input_value("#n") == "1"
    assert act.set_text(page, page.locator("#n"), "4") and page.input_value("#n") == "4"
    assert not act.step_to(page, page.locator("#o"), "1")   # two boxes share the buttons: whose are they? leave them


def test_picking_a_second_row_keeps_the_first(page):
    from applybot import observe, tools

    class Run:
        clicks, resume = {}, ""
        log = staticmethod(lambda *_a: None)

    run = Run()
    run.page, run.ctx = page, page.context
    page.set_content("<label for=s>Places</label><select id=s multiple><option>Pune<option>Mumbai<option>Delhi</select>")
    for city in ("Pune", "Mumbai"):
        ref = next(n.ref for n in observe.parse(observe.tree(page)) if n.role == "option" and city in (n.name or n.value))
        assert tools.click(run, ref, city, [])["ok"]
    assert page.evaluate("[...s.selectedOptions].map(o => o.text)") == ["Pune", "Mumbai"]


@pytest.mark.parametrize("label, kind, want", [
    ("CGPA (out of 10)", "text", "7.8"), ("CGPA on a scale of 10", "text", "7.8"), ("CGPA", "text", "7.8"), ("GPA (out of 4)", "text", ""),
    ("CGPA scale", "text", "10"), ("Maximum CGPA", "text", "10"),
    ("Start date of your most recent job", "text", "01/2026"), ("Current company start date", "month", "2026-01"),
    ("Start date", "text", None), ("Available from", "text", "30 days"), ("Preferred interview time", "time", "11:00"),
])
def test_standard_questions(label, kind, want):
    hit = bank_answer({"label": label, "type": kind}, sample.profile())
    if want is None:   # when can you begin: a day still to come
        from datetime import date
        assert date.fromisoformat(hit[0]) > date.today()
    else:
        assert hit[0] == want


def test_a_date_box_gets_a_date():
    from datetime import date
    for q in ("Available from", "When are you available to start?", "Notice period start date"):
        assert date.fromisoformat(bank_answer({"label": q, "type": "date"}, sample.profile())[0]) > date.today()


def test_graduation_year_is_checked():
    from applybot.agent import Agent

    class Run:
        profile = sample.profile()

    a = Agent.__new__(Agent)
    a.run = Run()
    assert not a._fact_ok("Graduation month", "2022-08") and a._fact_ok("Graduation month", "2025-06")
    assert a._fact_ok("Preferred interview time", "2026-12-28 11:00")

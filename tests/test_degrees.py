"""python -m pytest tests/test_degrees.py: the row of a degree list that means a person's degree, for any profession."""
import pytest

from applybot import choose, degrees
from applybot.answerbank import alias_match
from applybot.workday import _degree_option
from tests.mock_portals.lab_spec import DEGREES

LEVELS = ["High School", "Diploma", "Bachelor's Degree", "Master's Degree", "Doctorate"]
SHORT = ["B.A", "B.Com", "B.Sc", "B.E/B.Tech", "BCA", "BBA", "M.Tech", "MBA/PGDM", "MBBS", "Ph.D"]


@pytest.mark.parametrize("value, options, want", [
    ("B.Tech", DEGREES, "Bachelor of Technology (B.Tech)"),
    ("B. Tech", DEGREES, "Bachelor of Technology (B.Tech)"),
    ("B.E.", DEGREES, "Bachelor of Engineering (B.E.)"),
    ("BE", DEGREES, "Bachelor of Engineering (B.E.)"),
    ("B.E. IT", DEGREES, "Bachelor of Engineering (B.E.)"),
    ("B.Com", DEGREES, "Bachelor of Commerce (B.Com)"),
    ("Bachelor of Commerce", DEGREES, "Bachelor of Commerce (B.Com)"),
    ("B.Sc Nursing", DEGREES, "Bachelor of Science (B.Sc)"),
    ("MBA", DEGREES, "Master of Business Administration (MBA)"),
    ("Ph.D.", DEGREES, "PhD"),
    ("M.Tech", DEGREES, "Master of Engineering (M.E.)"),   # the sister degree, only because M.Tech itself is not offered
    ("BCA", DEGREES, ""),   # not offered, and no plain "Bachelor's" row: never a neighbour
    ("MBBS", DEGREES, ""),
    ("B.Com", LEVELS, "Bachelor's Degree"),
    ("MBBS", LEVELS, "Bachelor's Degree"),
    ("M.Sc", LEVELS, "Master's Degree"),
    ("GNM", LEVELS, "Diploma"),
    ("Doctor of Philosophy", LEVELS, "Doctorate"),
    ("B.Tech", SHORT, "B.E/B.Tech"),
    ("B.E.", SHORT, "B.E/B.Tech"),
    ("PGDM", SHORT, "MBA/PGDM"),
    ("Bachelor of Medicine and Bachelor of Surgery", SHORT, "MBBS"),
    ("B.Com", ["Bachelor of Arts", "Bachelor of Science"], ""),
    ("B.Sc", ["B.Sc Agriculture", "B.Sc Nursing"], ""),
    ("B.Sc Nursing", ["B.Sc Agriculture", "B.Sc Nursing"], "B.Sc Nursing"),
    ("B.Tech", ["B.Tech + M.Tech (Dual)", "B.Tech"], "B.Tech"),
    ("B.Tech", ["Bachelors in Engineering / Technology", "Bachelors in Arts"], "Bachelors in Engineering / Technology"),
])
def test_degree_row(value, options, want):
    assert choose.match_option(value, options) == want
    assert _degree_option(options, value) == want


def test_not_a_degree():
    for v in ("India", "Yes", "Python", "30 days", "Pune"):
        assert degrees.level_of(v) == "" and degrees.match(v, DEGREES) == ""
    assert alias_match("MA", ["Maharashtra", "Massachusetts"]) == ""


def test_unknown_degree_is_never_high_school():
    assert _degree_option(LEVELS, "Chartered Accountant") == ""
    assert _degree_option(["High School", "Bachelor's"], "Class XII") == "High School"

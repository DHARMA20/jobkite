"""What recruiters want (jobkite/jobs/insights.py): the counting is plain code, so the same facts always give the same report."""

from datetime import date

from jobkite.jobs import insights

TODAY = date(2026, 12, 20)


def _job(i, must, nice=(), years=None, degree="none", day="2026-12-18", **more):
    return f"Board:{i}", {"must": list(must), "nice": list(nice), "soft": more.get("soft", []), "years": years, "degree": degree,
                          "field": more.get("field", ""), "certs": more.get("certs", []), "other": more.get("other", []),
                          "unusual": more.get("unusual", []), "company": f"Company {i}", "title": more.get("title", "Accountant"),
                          "url": f"https://example.com/{i}", "first_seen": day + "T10:00:00+00:00"}


def test_clean_entry_keeps_only_known_shapes():
    e = insights.clean_entry({"must": ["Tally", "tally ", 7, "GST Filing", "x" * 90], "nice": ["GST filing", "Excel"],
                              "years": "3", "degree": "Doctorate-ish", "unusual": [{"what": "Must own a two-wheeler", "quote": "own vehicle"}, "bad"]})
    assert e["must"] == ["Tally", "GST Filing"]           # spellings of one skill once, too long dropped, non-text dropped
    assert e["nice"] == ["Excel"]                         # also required -> counted as required only
    assert e["years"] == 3.0 and e["degree"] == "none"    # an unknown degree word is "not stated", never guessed
    assert e["unusual"] == [{"what": "Must own a two-wheeler", "quote": "own vehicle"}]
    assert insights.clean_entry({"years": 99})["years"] is None


def test_skill_spellings_count_as_one():
    jobs = dict([_job(1, ["Node.js"]), _job(2, ["NodeJS"]), _job(3, ["node js", "C++"]), _job(4, ["C#"])])
    r = insights.summarize(jobs, today=TODAY)
    by = {s["name"].lower().replace(".", "").replace(" ", ""): s for s in r["skills"]}
    assert by["nodejs"]["jobs"] == 3 and by["nodejs"]["pct"] == 75
    assert "c++" in by and "c#" in by                     # the signs keep C++ and C# apart


def test_report_counts_and_resume_match():
    jobs = dict([
        _job(1, ["Tally", "Excel"], ["SAP"], years=2, degree="bachelor", field="Commerce", other=["Immediate joiner"]),
        _job(2, ["Tally"], years=3, degree="any", other=["immediate joiner"], certs=["CA Inter"]),
        _job(3, ["Patient Care"], ["Excel"], years=0.5, title="Staff Nurse", field="Nursing"),
        _job(4, ["Tally", "Payroll"]),
    ])
    r = insights.summarize(jobs, resume="Skills: Tally ERP, MS Excel", my_skills=["Payroll"], today=TODAY)
    s = {x["name"]: x for x in r["skills"]}
    assert r["jobs"] == 4 and r["companies"] == 4
    assert s["Tally"] == {"name": "Tally", "jobs": 3, "pct": 75, "must": 3, "nice": 0, "have": True}
    assert s["Excel"]["must"] == 1 and s["Excel"]["nice"] == 1 and s["Excel"]["have"]
    assert s["Payroll"]["have"] and not s["SAP"]["have"]
    assert [g["name"] for g in r["gaps"]] == ["Patient Care"]   # required, asked often, not in the resume (SAP is only nice to have)
    assert {y["name"]: y["jobs"] for y in r["years"]} == {"0-1": 1, "2-3": 2, "not stated": 1}
    assert r["years_median"] == 2
    assert r["other"][0]["jobs"] == 2                        # "Immediate joiner" in two spellings
    assert {d["name"] for d in r["degree"]} == {"none", "any", "bachelor"}
    assert r["niche"] == []                                  # too few posts to call anything rare


def test_niche_and_unusual():
    jobs = dict(_job(i, ["Excel"]) for i in range(40))
    jobs.update([_job(99, ["Excel", "Sanskrit Typing"], title="Clerk", day="2026-12-19",
                      unusual=[{"what": "Night shifts in a museum", "quote": "night shifts at the museum"}])])
    r = insights.summarize(jobs, today=TODAY)
    assert [x["name"] for x in r["niche"]] == ["Sanskrit Typing"]
    assert r["niche"][0]["asked_by"][0]["company"] == "Company 99"
    assert r["unusual"][0]["what"] == "Night shifts in a museum" and r["unusual"][0]["company"] == "Company 99"


def test_trend_needs_enough_posts_on_both_sides():
    old = [_job(i, ["Excel"], day="2026-12-01") for i in range(12)]
    new = [_job(100 + i, ["Excel", "Power BI"], day="2026-12-19") for i in range(12)]
    r = insights.summarize(dict(old + new), today=TODAY)
    assert r["trend"]["rising"][0] == {"name": "Power BI", "now": 100, "before": 0, "change": 100}
    assert insights.summarize(dict(new), today=TODAY)["trend"]["rising"] == []


def test_lines_with_invented_numbers_are_dropped():
    facts = '{"Tally": "75%", "median years asked": 2.0} 40'
    got = insights.keep_true_lines({"summary": "Most of the 40 posts want Tally (75%).",
                                    "points": ["Tally is in 75% of posts", "About 2 years is typical", "90% want Excel", 5],
                                    "notable": ["Night shifts stand out"]}, facts)
    assert got["summary"].startswith("Most of the 40")
    assert got["points"] == ["Tally is in 75% of posts", "About 2 years is typical"]
    assert got["notable"] == ["Night shifts stand out"]

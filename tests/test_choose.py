"""python -m tests.test_choose : the option-choosing logic (no browser)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from applybot import choose as c  # noqa: E402

PROFILE = {"education": [{"institution": "Government Engineering College, Prayagraj", "degree": "B.E.", "field": "Information Technology"}],
           "experience": [{"employer": "Acme Technologies", "title": "Backend Intern"}], "personal": {"city": "Bangalore", "state": "Karnataka", "country": "India"}}
cities = ["Ahmedabad", "Pune", "Nagpur", "Allahabad", "Indore"]
rows = [f"Government Engineering College, {x}" for x in cities] + ["Institute of Technology, Allahabad", "Other", "Python", "Python (Programming Language)"]
fails = 0


def check(name, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f"  got={got!r} want={want!r}"))


def run_checks() -> int:
    global fails
    fails = 0
    c.set_facts(PROFILE)
    # 1. a truncated AI answer is widened to the profile fact, never "first of many"
    check("expand truncated", c.expand_to_fact("Government Engineering College"), PROFILE["education"][0]["institution"])
    check("no expand when unrelated", c.expand_to_fact("Python"), "Python")
    # 2. the renamed place finds the old-name row
    f = c.forms_for("Government Engineering College, Prayagraj")
    check("alias row", c.pick(rows, f).text, "Government Engineering College, Allahabad")
    # 3. no row for the place at all: nothing qualifies (the caller goes to the next rung / Other), NOT Ahmedabad
    rows2 = [r for r in rows if "Allahabad" not in r]
    p = c.pick(rows2, c.forms_for("Government Engineering College, Prayagraj"))
    check("never first of many", p.text, "")
    check("other when allowed", c.pick(rows2, c.forms_for("Government Engineering College, Prayagraj"), allow_other=True).text, "Other")
    # 3b. Dec 5 'virtual' mock: a virtualized list shows ~10 rows; ONE other-city row is visible -> the cut form ("Government Engineering College")
    #     must not take it (it names a DIFFERENT place where ours was dropped); a row with nothing extra still matches
    window = ["Government Engineering College, Ahmedabad", "College of Engineering, Pune", "Polytechnic, Surat"]
    check("cut form never takes another place", c.pick(window, c.forms_for("Government Engineering College, Prayagraj")).text, "")
    check("match_option same", c.match_option("Government Engineering College, Prayagraj", window), "")
    check("cut form, bare row ok", c.pick(["Government Engineering College", "College of Engineering, Pune"], c.forms_for("Government Engineering College, Prayagraj")).text, "Government Engineering College")
    check("renamed short form (DataArt lists only Bengaluru)", c.match_option("Bangalore, Karnataka, India", ["Bengaluru", "Pune"]), "Bengaluru")
    check("renamed short form never takes a different place", c.match_option("Bangalore, Karnataka, India", ["Bengaluru Rural", "Mumbai"]), "")
    check("leading words make another thing (Actuarial Science != Science)", c.match_option("Science", ["Actuarial Science", "Agronomy"]), "")
    check("trailing words qualify", c.match_option("Python", ["Python (Programming Language)", "Java"]), "Python (Programming Language)")
    check("leading words of the value itself are fine", c.match_option("Computer Science", ["B.E. Computer Science", "Mechanical"]), "B.E. Computer Science")
    check("bracket cut never takes another field", c.pick(["Bachelor of Engineering - Computer Science"], c.forms_for("Bachelor of Engineering (Information Technology)")).text, "")
    # 4. an ambiguous short answer with no fact behind it is ambiguous, not a guess
    c.FACTS[:] = []
    p = c.pick(rows, c.forms_for("Government Engineering College"))
    check("ambiguous", (p.text, len(p.ambiguous) >= 4), ("", True))
    c.set_facts(PROFILE)
    # 5. exact text wins, then the fewest extra words
    check("exact", c.pick(rows, ["Python"]).text, "Python")
    check("fewest extra words", c.pick(["Python (Programming Language)", "Python Developer Advanced Level Senior"], ["Python"]).text, "Python (Programming Language)")
    # 6. read-back
    check("readback same", c.same_choice("Government Engineering College, Allahabad", "Government Engineering College, Allahabad"), True)
    check("readback wrong row", c.same_choice("Government Engineering College, Ahmedabad", "Government Engineering College, Allahabad"), False)
    # 7. ladder has no duplicates and ends with Other
    q = c.queries_for("Government Engineering College, Prayagraj")
    check("queries unique", len({c.norm(x) for x in q}), len(q))
    check("Other comes before the single-word searches", q.index("Other") < min([i for i, x in enumerate(q) if x.lower() in ("government", "engineering", "college", "chhatrapati", "sambhajinagar")] or [99]), True)
    # 8. ledger
    L = c.Ledger()
    L.note("college", "Allahabad", "no rows")
    check("ledger", (L.seen("college", "allahabad"), L.seen("college", "pune")), (True, False))
    print("FAILED" if fails else "all passed")
    return 1 if fails else 0


def test_choose() -> None:
    assert run_checks() == 0


if __name__ == "__main__":
    sys.exit(run_checks())

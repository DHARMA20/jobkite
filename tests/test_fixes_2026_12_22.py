"""Career-site failures of Dec 7-18 (89 runs): submit proof, no second application, hidden waits, trusted sites, link checks, retry codes.
Offline; `python -m tests.test_fixes_2026_12_22` or pytest."""
import http.server
import os
import threading
import time
import json
import types

import pytest

from applybot import proof, trust
from jobkite.apply import attempts, links


def test_proof_words():
    popup = "Apply for Position Associate Engineer Application Submitted! Thank you for applying to Associate Engineer. Our HR team will reach out"
    assert proof.find(popup, "Apply Now Full Name * Email *")
    assert not proof.find(popup, popup)                                                   # was there before the click
    assert not proof.find("Once your application has been submitted you will get a mail")
    assert not proof.find("Your application could not be submitted. Application not submitted")
    assert not proof.find("Thank you for your interest")
    assert proof.find("Your response has been recorded.")


def _run(labels, errors=()):
    return types.SimpleNamespace(_cur_page_snap={"fields": [{"label": x} for x in labels], "errors": list(errors)})


def test_same_form_is_not_sent_twice():
    page = types.SimpleNamespace(url="https://x.com/careers.html?a=1")
    run = _run(["Full Name", "Email", "Phone"])
    assert not proof.sent_before(run, page, "Submit Application")
    proof.note_submit(run, page, "Submit Application 🚀")
    assert not proof.sent_before(run, page, "Submit Application 🚀")   # still open: a corrected second press is allowed
    proof.note_look(run, ["Apply Now"])
    assert proof.form_gone(run) and proof.sent_before(run, page, "Submit Application 🚀")
    run._cur_page_snap["fields"] = [{"label": "Notice period"}, {"label": "Salary"}]
    assert not proof.sent_before(run, page, "Submit Application")      # another step with the same button name
    run2 = _run(["Full Name", "Email"], ["Phone is invalid"])
    proof.note_submit(run2, page, "Submit")
    proof.note_look(run2, ["Home"])
    assert not proof.sent_before(run2, page, "Submit")                 # the page brought it back with an error


def test_trusted_sites():
    ok = lambda c, h, uid="LinkedIn Post:1", url="https://a.b/c": trust.may_have_account(h, {"company": c, "uid": uid, "url": url})
    for c, h in [("Infosys", "intapidm.infosysapps.com"), ("Amazon", "passport.amazon.jobs"), ("Tata Consultancy Services", "ibegin.tcs.com"), ("GE Vernova", "jobs.gevernova.com"),
                 ("Anyone", "x.wd5.myworkdayjobs.com"), ("NIIT", "career44.sapsf.com")]:
        assert ok(c, h), (c, h)
    for c, h in [("Freshers", "jobseager.com"), ("Firstsource solution", "codelura.com"), ("Amazon", "amazonjobsalert.in"), ("TheLoanCart.com", "jobseager.com"), ("Capgemini", "dream-job-portal.vercel.app"), ("", "random.com")]:
        assert not ok(c, h), (c, h)
    assert ok("CVY", "kaydaly.com", "LinkedIn:44", "https://www.kaydaly.com/vacancy.html")   # the board named this site
    assert not ok("CVY", "other.com", "LinkedIn:44", "https://www.kaydaly.com/vacancy.html")


def test_link_choice():
    base = "https://jobalert.in/post/1"
    a = lambda *x: "".join(f'<a href="{u}">{t}</a>' for u, t in x)
    wd = "https://calix.wd1.myworkdayjobs.com/ext/job/1"
    assert links.choose(a(("/other", "Apply"), (wd, "Apply Now")), base, "Calix") == {"url": wd}
    assert links.choose(a((wd, "Job 1"), ("https://z.wd1.myworkdayjobs.com/a/job/2", "Job 2")), base, "Acme") == {}          # a job list: no guessing
    assert links.choose(a(("https://jobseager.com/register", "Apply now"),), base, "Acme") == {"next": "https://jobseager.com/register"}
    assert links.choose(a(("https://www.linkedin.com/jobs/view/123/", "Apply"),), base, "Acme") == {"board": "https://www.linkedin.com/jobs/view/123/"}
    assert links.choose(a(("https://t.me/abc", "Apply updates"),), base, "Acme") == {}


def test_known_dead_ends(monkeypatch):
    pages = {"https://atoz.amazon.work/jobs/1": "<p>Sign in</p>", "https://linkcutly.com/abc": "<p>wait</p>", "https://dream-job-portal.vercel.app/j/1": "<p>job</p>",
             "https://smallfirm.in/jobs/dev": "<form>Name</form>"}
    monkeypatch.setattr(links, "_get", lambda u: (u, pages[u]))
    for u in list(pages)[:3]:
        assert not links.resolve(u, "Amazon")["url"], u
    assert links.resolve("https://smallfirm.in/jobs/dev", "Acme")["url"]


def test_google_form_sent_page():
    from jobkite.apply import verify
    base = {"url": "https://docs.google.com/forms/u/3/d/e/abc/formResponse", "fields": 0, "text": "TalentConnect: thank you, our team will call you", "items": [{"text": "Submit another response", "tag": "a"}]}
    att = {"submitted": True, "clicks": 1}
    assert verify.confirmed("LinkedIn", base, att)
    assert not verify.confirmed("LinkedIn", base, {"submitted": False, "clicks": 0})
    for change in ({"items": [{"text": "Back"}, {"text": "Next"}]}, {"fields": 2}, {"text": "", "full_text": ""}, {"busy": True}, {"url": "https://docs.google.com/forms/d/e/abc/viewform"}):
        assert not verify.confirmed("LinkedIn", {**base, **change}, att), change


def test_resume_params_with_odd_shapes():
    from jobkite.apply import resume_builder as rb
    r = rb._tidy({"projects": [{"id": ["p1"], "bullets": []}, ["p2"], "p3", {"id": {}}, {"id": []}], "achievements": [["a1"], {"id": "a2"}, "a3"]})
    assert [x["id"] for x in r["projects"]] == ["p1", "p2", "p3"] and r["achievements"] == ["a1", "a2", "a3"]


def test_state_of_prefix_and_accents():
    from applybot import choose
    from applybot.agent import Agent
    rows = ["Please Select", "State of Bihar", "State of Mah\u0101r\u0101shtra", "State of Madhya Pradesh", "Union Territory of Puducherry"]
    assert choose.match_option("Maharashtra", rows) == rows[2] and choose.match_option("Puducherry", rows) == rows[4]
    assert choose.match_option("Goa", rows) == ""
    a = Agent.__new__(Agent)
    a.run, a._facts_lc = types.SimpleNamespace(profile={"personal": {"city": "Pune"}}), "state: maharashtra city: pune"
    assert a._fact_ok("State", rows[2]) and not a._fact_ok("State", rows[1])


def test_ai_cannot_contradict_a_standing_yes_no():
    from tests import sample
    from applybot.agent import Agent
    a = Agent.__new__(Agent)
    a.run = types.SimpleNamespace(profile=sample.profile())
    q = "Were you previously employed at Streamline Healthcare?*"
    assert a._yes_no_conflict(q, "Yes") == "No" and a._yes_no_conflict(q, "No") == ""
    assert a._yes_no_conflict("Are you legally authorized to work in India?", "No") == "Yes"
    assert a._yes_no_conflict("Will you now or in the future require visa sponsorship?", "Yes") == "No"
    assert a._yes_no_conflict("Do you enjoy puzzles?", "Yes") == "" and a._yes_no_conflict("Yes", "Yes") == ""


def test_phone_beside_a_country_code_list():
    from jobkite.apply import applicant
    phone = {"id": "p", "label": "Mobile phone number*", "type": "text", "required": True}
    code = {"id": "c", "label": "Phone country code*", "type": "select", "options": ["India (+91)", "Italy (+39)"], "required": True}
    val = lambda fields, page="": next(a["value"] for a in applicant.autofill(fields, "", None, page) if a["id"] == "p")
    assert len(val([code, phone])) == 10 and val([code, phone]).isdigit()
    assert val([phone], "Phone country code* India (+91)").isdigit()                       # the retry sends only the refused box
    assert val([dict(phone, error="Enter digits only. Do not include the country code")]).isdigit()
    assert val([phone]).startswith("+91")                                                  # a box of its own keeps the full number


def test_education_answers_follow_the_school_on_screen():
    from jobkite.apply import applicant
    opts = ["Bachelor of Science (B.S.)", "Bachelor of Engineering or Architecture", "Bachelor of Engineering", "High School (HS)", "Higher Diploma (Intermediate)"]
    fields = [{"id": "a", "label": "I currently attend this institution", "type": "checkbox", "options": []},
              {"id": "d", "label": "Education Degree*", "type": "select", "options": opts, "required": True},
              {"id": "f", "label": "Education Field of Study", "type": "select", "options": ["Technology Education", "Information Technology", "Science"]}]
    def ask(name):
        return {a["id"]: a["value"] for a in applicant.autofill(fields, "", None, "", [["School", name]])}
    assert ask("Greenfield International School") == {"a": "false", "d": "High School (HS)", "f": ""}
    assert ask("Lakeside junior college")["d"] == "High School (HS)"
    assert ask("Government College of Engineering Allahabad") == {"a": "false", "d": "Bachelor of Engineering", "f": "Information Technology"}
    from applybot.answerbank import bank_answer
    prof = applicant.load_profile()
    assert bank_answer({"label": "Education Field of Study", "type": "select"}, prof)[0] == "Information Technology"
    fields[2]["options"] = ["Engineering Mechanics", "Technology Education"]
    assert ask("Lakeside junior college")["f"] == ""                       # no row means this field: nothing is invented
    assert applicant.school_shown([["School", "Delhi Public School"]], applicant.load_profile()) is None


def test_lost_handover_is_offered_again(monkeypatch):
    from jobkite.apply import autoapply as aa
    from jobkite.core import power
    monkeypatch.setattr(power, "is_on", lambda: True)
    monkeypatch.setattr(aa, "_site_busy", lambda: False)
    old = dict(aa.STATE)
    clock = [1000.0]
    monkeypatch.setattr(aa.time, "time", lambda: clock[0])
    try:
        aa.STATE.update(running=True, pending={"run_id": "r"}, ext_seen=0.0, handed=None)
        assert aa.take_pending() == {"run_id": "r"} and aa.take_pending() is None
        clock[0] += 10
        assert aa.take_pending() == {"run_id": "r"}          # nobody checked in: offered again
        clock[0] += 1
        aa.STATE["ext_seen"] = clock[0]                       # the extension reported
        clock[0] += 20
        assert aa.take_pending() is None
    finally:
        aa.STATE.clear()
        aa.STATE.update(old)


def test_three_schools_in_a_row_are_not_a_loop():
    from jobkite.apply import autoapply as aa
    h = ["fill form", "click Next"] * 3
    aa._FILLS.pop("t:1", None)
    for n in ("Greenfield", "Lakeside", "GCE"):
        aa.note_fill("t:1", [["School", n]])
    assert aa._fills_move_on("t:1", h) and not aa._fills_move_on("t:1", h * 2)
    aa.note_fill("t:1", [["School", "GCE"]])
    assert not aa._fills_move_on("t:1", h)
    aa._FILLS.pop("t:1")


def test_one_page_cannot_eat_the_whole_run(monkeypatch):
    from applybot import engine
    r = engine.Run.__new__(engine.Run)
    clock = [0.0]
    monkeypatch.setattr(engine.time, "time", lambda: clock[0])
    def snap(*empty, url="https://x.com/a"):
        return {"host": "x.com", "url": url, "headings": ["My Information"], "errors": [], "fields": [{"label": e, "required": True, "value": "", "kind": "text"} for e in empty]}
    assert r._no_progress(snap("State", "City"), "form") == ""
    clock[0] = 150
    assert r._no_progress(snap("State"), "form") == ""            # one answered: the clock starts again
    clock[0] = 340
    assert r._no_progress(snap("State"), "form") == ""
    clock[0] = 360
    assert "still empty: State" in r._no_progress(snap("State"), "form")
    assert r._no_progress(snap("Skills", url="https://x.com/b"), "form") == ""


def test_guard_reports_only_real_trouble():
    from datetime import datetime, timezone
    from jobkite.core import guard
    now = time.time()
    def row(uid, ev, detail="", ago=600):
        return {"at": datetime.fromtimestamp(now - ago, timezone.utc).isoformat(), "uid": uid, "event": ev, "detail": detail, "title": "T<1>", "company": "C"}
    loop = "two steps repeat in a loop and the page does not move on"
    bad = [row(f"Indeed:{i}", "skipped", loop, 900 - i) for i in range(3)]
    assert "Indeed" in guard.breaking_sources(bad, now)
    assert not guard.breaking_sources(bad + [row("Indeed:9", "applied", ago=10)], now)          # it works again
    assert not guard.breaking_sources([row("Indeed:1", "skipped", loop)] * 5, now)               # one job is not a pattern
    assert not guard.breaking_sources([row(f"Naukri:{i}", "skipped", "Job posting is no longer accepting applications") for i in range(5)], now)
    assert [k for k, _ in guard.problems([], now, True, now - 1000, now - 5000)] == ["extension"]
    assert guard.problems([], now, True, now - 20, now - 5000) == [] == guard.problems([], now, False, 0, 0)
    s = guard.summary([row("a:1", "applied"), row("a:2", "skipped", "needs you: Sign in by hand"), row("a:1", "skipped", "already applied")])
    assert len(s["applied"]) == 1 and len(s["you"]) == 1
    assert "T&lt;1&gt;" in guard.summary_text(s) and "Sign in by hand" in guard.summary_text(s)


def test_no_equals_no():
    from applybot.choose import same_choice as sc
    assert sc("No", "No") and sc("No *", "No") and sc("No Required", "No") and sc("Yes", "Yes") and sc("C", "C")
    assert not sc("Yes", "No") and not sc("No", "Yes") and not sc("Select One", "No") and not sc("", "No") and not sc("Not sure", "No")
    assert not sc("Yes, I am authorized", "No, I am not authorized") and not sc("Actuarial Science", "Science")


def test_account_registered_on_another_host(monkeypatch):
    from applybot import cloud, engine
    monkeypatch.setenv("GOOGLE_PASSWORD", "own-secret")
    monkeypatch.setenv("APPLY_PW_SECRET", "k")
    r = engine.Run.__new__(engine.Run)
    r.accounts = {"career.x.com", "login:sso.xapps.com=career.x.com"}
    assert r._pws("sso.xapps.com") == [cloud.password_for("career.x.com")]     # the registering host's password, never the owner's own
    assert r._pws("career.x.com")[0] == "own-secret"                              # saved before Dec 22
    r.accounts.add("derived:sso.xapps.com")                                       # a reset was done on the sign-in host
    assert r._pws("sso.xapps.com") == [cloud.password_for("sso.xapps.com")]


def test_late_form_is_read_again():
    from types import SimpleNamespace as N
    from applybot.agent import Agent
    form = [N(role="textbox"), N(role="textbox"), N(role="button")]
    assert Agent._drew_late({"fields": []}, form) and not Agent._drew_late({"fields": [{}]}, form) and not Agent._drew_late({"fields": []}, form[1:])


def test_linkedin_company_site_link():
    from jobkite.apply import autoapply as A
    items = [{"key": f"k{i}", "text": f"b{i}", "label": "", "tag": "button"} for i in range(100)] + [{"key": "ap", "text": "Apply", "label": "Apply on company website", "tag": "a"}]
    snap = {"url": "https://www.linkedin.com/jobs/view/1/", "text": "", "full_text": "", "dialog": False}
    d = A._playbook(snap, items, False, False, "LinkedIn", [])
    assert d["key"] == "ap" and "company site button" in d["reason"]
    assert not A._playbook(snap, items, False, False, "LinkedIn", ["click: playbook: company site button on LinkedIn"])   # once
    assert A._playbook(snap, items + [{"key": "ea", "text": "Easy Apply", "label": "Easy Apply to this job", "tag": "button"}], False, False, "LinkedIn", [])["key"] == "ea"
    kept = A._keep_apply(items, 70)
    assert len(kept) == 70 and any(i["key"] == "ap" for i in kept)


def test_site_queue_survives_a_restart(tmp_path, monkeypatch):
    from jobkite.apply import attempts, site_apply as S
    from jobkite.core import users
    done = []
    monkeypatch.setattr(users, "path", lambda n: tmp_path / n)
    monkeypatch.setattr(users, "thread", lambda f: types.SimpleNamespace(is_alive=lambda: True))   # no real worker in a test
    monkeypatch.setattr(attempts, "allowed", lambda uid: (True, ""))
    monkeypatch.setattr(S, "_within_daily_cap", lambda uid: True)
    monkeypatch.setattr(S, "_finish", lambda it, st, d: done.append((it["uid"], st)))
    for k, v in {"QUEUE": [], "SEEN": {}, "_worker": None, "_now": None}.items():
        monkeypatch.setattr(S, k, v)
    assert S.enqueue({"uid": "a:1", "title": "Dev", "company": "Acme"}, "https://acme.com/jobs/1") == "queued"
    assert S.enqueue({"uid": "a:2", "title": "QA", "company": "Beta"}, "https://beta.com/jobs/2") == "queued"
    S._save_queue(S.QUEUE.pop(0))                 # a:1 is being applied to when the app dies
    S.QUEUE.clear(); S.SEEN.clear()
    assert S.restore() == 1 and [q["uid"] for q in S.QUEUE] == ["a:2"]
    assert done == [("a:1", "needs_you")]        # never applied to twice by itself


def test_parked_tabs_do_not_block_the_site_queue():
    from jobkite.apply.site_apply import _only_waiting_for_you as w
    base = {"running": True, "starting": False, "total": 8, "applied": 2, "skipped": 4, "failed": 0, "parked": {"a": {}, "b": {}}}
    assert w(base)
    assert not w({**base, "skipped": 3}) and not w({**base, "starting": True}) and not w({**base, "parked": {}, "skipped": 6})


def test_single_apply_control_and_no_openings():
    from types import SimpleNamespace as N
    from applybot import agent
    def nd(name, role="button", ref="e1"):
        return N(name=name, role=role, ref=ref, value="", extra={}, depth=0)
    one = agent.Agent._one_apply
    assert one([nd("Apply Now"), nd("Sign in"), nd("Apply with LinkedIn")]).name == "Apply Now"
    assert one([nd("Apply Now"), nd("Apply Now")]) is None and one([nd("Apply filters")]) is None
    assert agent._NO_JOBS.search("Currently, we do not have any relevant opportunities as per your selection")
    assert not agent._NO_JOBS.search("We have many open positions for engineers")


def test_passwords_never_reach_the_model():
    from playwright.sync_api import sync_playwright
    from applybot import observe
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, channel="chrome")
        g = b.new_page()
        g.set_content("<label>Choose Password<input type=password value='Ab3_x-Zq9aA1!'></label><label>City<input value=Pune></label>")
        t = observe.tree(g)
        b.close()
    assert "Ab3_x" not in t and observe.PW_MASK in t and "Pune" in t


def test_experience_in_months():
    from applybot.answerbank import bank_answer
    p = {"job_preferences": {"total_experience_years": "0", "relevant_experience": "About 8 months: 6 months of internships"}, "personal": {}}
    q = lambda l: bank_answer({"kind": "text", "type": "text", "label": l, "options": []}, p)[0]
    assert q("Total Work Experience (Months)") == "8" == q("Total Relevant Experience(Months)") == q("Total experience in months")
    assert q("Total Work Experience (Years)*") == "0"


def test_a_turning_spinner_is_not_a_loading_page():
    from playwright.sync_api import sync_playwright
    from applybot.understand import wait_ready
    controls = "<input><input><button>Next</button><a href=x>y</a>"
    spin = "<div class='loading-spinner' style='width:20px;height:20px'><i>x</i></div><script>setInterval(()=>{document.querySelector('.loading-spinner i').style.transform='rotate('+Date.now()%360+'deg)'},100)</script>"
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, channel="chrome")
        g = b.new_page()
        g.set_content(controls + spin)
        t0 = time.time()
        assert wait_ready(g, 10000) == "ready" and time.time() - t0 < 5.5
        g.set_content("<div class=spinner style='width:20px;height:20px'>x</div>")        # nothing but a spinner: really loading
        assert wait_ready(g, 2000).startswith("timeout")
        g.set_content(controls + spin + "<div id=o></div><script>setInterval(()=>{const d=document.createElement('p');d.textContent='row';o.append(d)},300)</script>")
        assert wait_ready(g, 5500).startswith("timeout")                                   # rows still arriving
        b.close()


def test_board_links_never_reach_the_site_runner():
    from jobkite.apply import site_apply as S
    j = {"uid": "Naukri:1", "title": "Analyst", "company": "EY"}
    assert S.enqueue(j, "https://www.naukri.com/myapply/showAcp?file=1", manual=True) == "skipped"
    assert S.enqueue(j, "https://in.linkedin.com/jobs/view/1", manual=True) == "skipped"


def test_outcome_codes():
    c = lambda d: attempts.classify_detail("skipped", d)
    assert c("needs you: x.com: today's sign-in budget (2) is used up: not trying again") == "signin_budget"
    assert c("The Chrome window was closed before the application finished") == "window_closed"
    assert c(proof.UNPROVEN + ": check your mail") == "submitted_unproven"
    for code in attempts.BUDGET:
        assert code in attempts.CODES, code   # an unknown code is stored as "other" and its retry rule never applies


def test_new_accounts_never_get_the_google_password(monkeypatch):
    from applybot import cloud, engine
    monkeypatch.setenv("GOOGLE_PASSWORD", "own-secret")
    monkeypatch.setenv("APPLY_PW_SECRET", "k")
    assert "own-secret" not in cloud.passwords_for("a.com")
    r = types.SimpleNamespace(accounts={"old.com", "new.com", "derived:new.com"}, _made_now=set(), _login_of=lambda h: "")
    f = engine.Run._pws
    assert "own-secret" in f(r, "old.com") and "own-secret" not in f(r, "new.com") and "own-secret" not in f(r, "unknown.com")


def test_too_large_goes_to_the_next_model():
    from jobkite.jobs import llm_filter as L

    class Big(Exception):
        status_code = 413
    def boom(**_):
        raise Big("Request too large")
    cl = types.SimpleNamespace(chat=types.SimpleNamespace(completions=types.SimpleNamespace(create=boom)))
    log, L._log_fail = L._log_fail, lambda *a, **k: None
    try:
        assert L._create_one(cl, "groq", "test413", [{"role": "user", "content": "x"}], {}, "t", ["openai/gpt-oss-120b"], None) is None
    finally:
        L._log_fail = log


def test_location_is_where_he_lives():
    from applybot.agent import Agent
    a = Agent.__new__(Agent)
    a.run = types.SimpleNamespace(profile={"personal": {"city": "Pune"}, "job_preferences": {"preferred_locations": ["Bengaluru", "Remote"]}})
    for q in ("Location (City)*", " Location (City)", "Current location", "City *", "Where are you based?"):
        assert a._other_city(q, "Bengaluru") and not a._other_city(q, "Pune, Maharashtra, India"), q
    for q in ("Preferred location", "Job location", "Are you willing to relocate? City", "University city"):
        assert not a._other_city(q, "Bengaluru"), q


FORM = """<h2>Apply</h2><label for=n>Full Name</label><input id=n><label for=c>Country*</label>
<div id=c role=combobox tabindex=0 aria-expanded=false aria-haspopup=listbox>Select...</div><div id=l></div>
<div id=u><label for=f>Resume</label><input type=file id=f></div>
<script>c.onclick=()=>{c.setAttribute('aria-expanded','true');l.innerHTML='<ul role=listbox>'+['France','India','Spain'].map(x=>`<li role=option>${x}</li>`).join('')+'</ul>';
l.querySelectorAll('li').forEach(o=>o.onclick=()=>{c.textContent=o.textContent;l.innerHTML='';c.setAttribute('aria-expanded','false')})};
f.onchange=()=>{const n=f.files[0].name;setTimeout(()=>{u.innerHTML='<span class=spinner style="display:block;width:9px;height:9px"></span>';setTimeout(()=>{u.innerHTML='<p>'+n+'</p>'},1500)},50)}</script>"""
POPUP = """<button onclick="m.style.display='block'">Apply Now</button><div id=m style="display:none"><div id=b><label for=n>Full Name</label><input id=n>
<button onclick="b.innerHTML='<h3>Application Submitted!</h3><p>Thank you for applying</p>';fetch('/sent')">Submit Application 🚀</button></div></div>"""


ALERT = """<h1>Engineer</h1><button>I'm interested</button><section><h2>Get notified for similar jobs</h2><label>Email address <input></label>
<label><input type=checkbox>I consent to messages</label><button>Submit</button></section>
<form><h2>Apply</h2><label>First name <input></label><label>Resume <input type=file></label><label><input type=checkbox>Send me job alerts</label></form>"""
RS = "".join(f"""<div class=select><label for={i}>{n}</label><div class=select__control><div class=select__value-container>{v}<input id={i} role=combobox aria-required=true></div></div>
{'' if v else '<input required tabindex=-1 aria-hidden=true value="">'}</div>""" for i, n, v in (("s", "School", "<div class=select__single-value>Other</div>"), ("d", "Degree", ""))) \
    + "".join(f"<label><input type=checkbox required name='{g}[]' {c}>{t}</label>" for g, t, c in (("a", "A1", ""), ("a", "A2", "checked"), ("b", "B1", ""), ("b", "B2", "")))


@pytest.fixture(scope="module")
def web():
    hits = []

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            hits.append(self.path)
            port = self.server.server_address[1]
            body = {"/outer": f"<h1>Company</h1><div style='height:300px'></div><iframe src='http://localhost:{port}/form' width=700 height=500></iframe>", "/form": FORM, "/popup": POPUP, "/rs": RS, "/alert": ALERT}.get(self.path, "")
            self.send_response(200); self.send_header("content-type", "text/html; charset=utf-8"); self.end_headers()
            self.wfile.write(("<!doctype html>" + body).encode())

        def log_message(self, *a):
            pass
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        c = b.new_context(viewport={"width": 1200, "height": 800})
        c.set_default_timeout(5000)
        yield c, f"http://127.0.0.1:{s.server_address[1]}", hits
        b.close()
    s.shutdown()


def test_embedded_form_dropdown_and_upload(web, tmp_path):
    """The Databricks case: the form sits in an iframe and its file box is replaced after the upload."""
    from applybot import actions as act
    from applybot.snap import locate, snapshot
    ctx, base, _ = web
    pg = ctx.new_page()
    pg.goto(base + "/outer")
    pg.wait_for_timeout(600)
    s = snapshot(pg)
    combo = next(f for f in s["fields"] if f["kind"] == "combo")
    t = time.time()
    act.start_budget(12)
    assert act.set_combo(pg, locate(s, combo["id"]), "India")
    cv = tmp_path / "My_Resume.pdf"
    cv.write_bytes(b"%PDF-1.4")
    f = next(f for f in s["fields"] if f["kind"] == "file")
    assert act.upload(pg, locate(s, f["id"]), str(cv))
    assert time.time() - t < 15, "a hidden wait is back"
    pg.close()


def test_lost_click_is_delivered_once(web):
    """Chrome gave the click to the outer page's iframe element: the form saw nothing. A click that did arrive must not be repeated."""
    from applybot import actions as act
    ctx, base, _ = web
    pg = ctx.new_page()
    pg.goto(base + "/outer")
    pg.wait_for_timeout(500)
    fr = pg.frames[1]
    fr.evaluate("document.body.insertAdjacentHTML('beforeend', '<input type=checkbox id=t><button id=k onclick=window.goes=(window.goes||0)+1>Go</button>')")

    class Lost:
        def __init__(self, loc):
            self.loc = loc

        def hover(self, **_):
            pass

        def click(self, **_):
            raise AssertionError("a real click would be lost and close the open list")

        def __getattr__(self, name):
            return getattr(self.loc, name)
    act.mouse(pg, Lost(fr.locator("#t")))
    assert fr.evaluate("t.checked")
    act.mouse(pg, Lost(fr.locator("#k")))
    assert fr.evaluate("window.goes") == 1
    fr.evaluate("window.__fpLost = 0")
    pg.mouse.move(1, 1)
    act.mouse(pg, fr.locator("#k"))
    assert fr.evaluate("window.goes") == 2
    pg.close()


def test_filled_react_select_is_not_empty(web):
    from applybot import observe, tools
    ctx, base, _ = web
    pg = ctx.new_page()
    pg.goto(base + "/rs")
    nodes = observe.parse(observe.tree(pg))
    observe.enrich(pg, nodes)
    assert [n.name for n in observe.empty_required(nodes)] == ["Degree", "B1"]
    ref = next(n.ref for n in nodes if n.name == "School")
    assert tools._read_value(pg, ref, tools.info(pg, ref)) == "Other"
    pg.close()


def test_job_alert_box_is_not_the_application(web):
    from applybot import observe, tools
    ctx, base, _ = web
    pg = ctx.new_page()
    pg.goto(base + "/alert")
    refs = {n.name: n.ref for n in observe.parse(observe.tree(pg)) if n.ref}
    for name in ("Email address", "I consent to messages", "Submit"):
        assert tools.in_alert_box(pg, refs[name]), name
    for name in ("I'm interested", "First name", "Send me job alerts"):
        assert not tools.in_alert_box(pg, refs[name]), name
    pg.close()


def test_popup_confirmation_is_kept(web):
    """The Phoenix case: the popup confirms while 'Apply Now' is still on the page behind it."""
    from applybot import observe, tools
    ctx, base, hits = web
    pg = ctx.new_page()
    pg.goto(base + "/popup")
    pg.click("text=Apply Now")
    log = []
    run = types.SimpleNamespace(page=pg, ctx=ctx, clicks={}, dry=False, seen_job=False, resume="", job={}, _act="", log=log.append, _real_pages=lambda: [pg],
                                _cur_page_snap={"fields": [{"label": "Full Name", "kind": "text"}], "errors": []})
    ref = next(n.ref for n in observe.parse(observe.tree(pg)) if n.role == "button" and "Submit" in n.name)
    r = tools.click(run, ref, "Submit Application 🚀", [])
    assert r.get("final", ("",))[0] == "applied", r
    assert hits.count("/sent") == 1
    pg.close()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))

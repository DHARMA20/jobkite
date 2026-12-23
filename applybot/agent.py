"""THE LOOP (Dec 5 2026): one decider, the browser's own view, one short batch of actions, read back, look again.

Replaces, for application pages (form / unknown / job_detail), the old stack of deciders (Workday code that pressed Next, plan cache replay,
the batch planner on a flat snapshot, the brain, the rules filler, the regex clicker, vision only at give-up points). Research and the
Dec 4 audit behind it: reports/Career site agent parity with Claude.md.

Each turn (`Agent.turn`, called by engine.Run._run for every look at such a page):
  1. OBSERVE  the accessibility tree with refs (observe.py), enriched with required / error / type; what changed since the last turn
              (diff) and what each action of the last turn did; the model's own memory note.
  2. CODE     once per new page: `workday.fill_known` types what the profile answers for sure (never clicks Next / Submit).
  3. DECIDE   one model call returns {evaluation_previous_goal, memory, next_goal, actions[]}. Free models only:
                tier 0  Groq gpt-oss-120b (low)  -> 20b -> qwen -> NVIDIA text (llm_filter fallback chain)
                tier 1  the same, reasoning medium, told it is stuck
                tier 2  NVIDIA vision (nemotron super VL) with a screenshot whose elements carry their ref labels
                tier 3  Google Gemini (only with GEMINI_API_KEY in .env; free-tier data may be used by Google) else vision again
                then    the owner (needs_you; the window stays open, the run continues in it after the answer)
              A turn whose page state (observe.signature) did not change moves one tier up; any change drops back to tier 0.
  4. ACT      tools.py: fills first, at most ONE page-changing action (click / upload / key) and it is last. After every action the tree is
              read again (3-5 ms): the batch stops when the address or the open dialog changed or the next target is gone.
  5. VERIFY   "applied" is never the model's word: only classify() == submitted (the page confirms) counts; a dry run stops at the
              final Submit. Hard gates live in tools.gate.
"""
from __future__ import annotations

import base64
import json
import os
import re
import time

import requests

from . import observe, tools

SCHEMA = {"type": "object", "additionalProperties": False, "required": ["r"], "properties": {"r": {"type": "array", "items": {
    "type": "object", "additionalProperties": False, "required": ["evaluation_previous_goal", "memory", "next_goal", "actions"],
    "properties": {
        "evaluation_previous_goal": {"type": "string"},
        "memory": {"type": "string"},
        "next_goal": {"type": "string"},
        "actions": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["tool", "ref", "value"],
            "properties": {"tool": {"type": "string", "enum": tools.TOOLS}, "ref": {"type": "string"}, "value": {"type": "string"}}}}}}}}}

SYSTEM = """You operate a web browser to finish ONE job application on a company career site for the candidate, like a careful person who has done this hundreds of times.

EACH TURN you get: the candidate FACTS, the GOAL job, your MEMORY note, what your LAST ACTIONS did, and the CURRENT PAGE as an accessibility tree. In the tree every element you can use has a ref in brackets, e.g. textbox "First name" [required] [e12] (empty). [required] = must be filled; [INVALID: ...] = the page's own error for that field; text after ':' is the current value; [checked]/[pressed]/[selected] show state; options of a list are listed under it.

REPLY with JSON {"r":[{"evaluation_previous_goal": "did the last actions work? (read LAST ACTIONS and the page)", "memory": "short notes for yourself: what is done, what is next, counts of entries added", "next_goal": "what this turn does", "actions": [{"tool": "...", "ref": "e12", "value": "..."}]}]}

TOOLS:
- fill {ref, value}: type into a text box, or CHOOSE in a dropdown / combobox / searchable list (value = the option text or the fact; the system opens the list, searches and picks the row that means it, and reports the rows it saw if none matches). Dates: as the box asks (placeholder).
- check {ref, value "true"/"false"}: tick or untick a checkbox / switch. For a radio button use click.
- click {ref}: buttons, links, radio buttons, Yes/No pills, tabs, an option row of an OPEN list.
- upload {ref, value "resume"}: attach the resume PDF to a file input or to its own Upload/Attach/Select-file button.
- key {ref (optional), value: any key or combination ("Enter", "Escape", "Tab", "Shift+Tab", "ArrowDown", "ArrowUp", "Home", "End", "PageDown", "Space", "Backspace", "Control+A"), a repeat ("ArrowDown x5"), or "type:<text>" to type without clearing (jump inside an open list)}. Use it when fill/click cannot do it (a list that moves only with arrow keys, a widget that confirms on Enter).  scroll {ref or "", value "down"|"up"}.  wait {value seconds 1-10}: page still loading.
- ask_owner {value: the question}: a REQUIRED fact that is not in FACTS and has no default below. The owner answers; never invent.
- done {}: ONLY when the page says the application was submitted / received.   give_up {value: reason}: CAPTCHA / page broken / posting closed.

HOW TO WORK:
- One turn = fill every field you can see that needs a value (as many fill/check actions as you like), then AT MOST ONE click/upload/key as the LAST action (Next / Continue / Save and Continue / Submit / Add / open a list). The page changes after a click: you see it next turn. Clicks that only ANSWER (a radio, a checkbox, a switch, a Yes/No pill button) are not that one click: answer ALL such questions in the same turn.
- Always read LAST ACTIONS first. If something failed or changed nothing, do something DIFFERENT (click the list then click the option ref; type a shorter form; use the page's own wording from 'rows offered'; check an error text). Never repeat an action that did not work.
- Values that are already filled may be wrong (saved profile, autofill): compare with FACTS and correct them.
- Required fields first. Optional fields only when FACTS answer them. Read-only fields are left alone.
- An OPTIONAL field (no 'required') that failed once is SKIPPED: leave it empty and move on. Never spend a second try or a turn on an optional field; never let it stop you from pressing Next / Submit.
- Errors ([INVALID ...] or alerts): fix exactly what they say, then press Next/Submit again in the SAME turn. Many forms refresh their error messages only when the button is pressed, so an old error can still be showing after you fixed the field: if the field now holds a value, press the button.
- Make each turn count: fill EVERY empty field you can answer on the page in this one turn, then end with the click that moves on. Do not do one field per turn.
- Dropdowns / lists / search boxes: use fill with the answer (the system opens the list, searches, scrolls and picks the matching row; long lists included). Do NOT open and scroll lists yourself unless fill failed twice for that field; then click the option ref you see. If a salary, degree, or option dropdown fails because the format differs (e.g. '4 LPA' vs monthly '31,000 - 40,000', or 'B.E.' vs 'Bachelor'), pick directly from the 'rows offered' in LAST ACTIONS or click the dropdown to read its rows.
- Skills / tags boxes: in ONE turn add at most 5 of the candidate's MAIN SKILLS (FACTS), one fill per skill on the same ref. A skill the list does not offer is skipped. Never spend a second turn on a skills box.
- Repeatable sections (work experience, education...): the page marks them "block 1 of N". Block k gets FACTS entry k (most recent first), every field of it (title, company, from/to month + year). Fill ALL fields of the existing blocks first; click 'Add ...' only when every block is filled AND there are fewer blocks than entries in FACTS (one Add per turn). Never more blocks than entries. Dates come only from FACTS. Delete/Remove only to undo something wrong.
- Education sections: enter the college degree(s) only (B.E./B.Tech, Master's...); school rows (Class XII / X, HSC / SSC) only when the form asks for school specifically or the degree list offers High School as a required separate entry.
- A form that only asks to "join our talent community", subscribe to job alerts or create a general profile is NOT the application: do not submit it; find this job's Apply.
- Apply ONLY to the GOAL job. If the page shows another job, do not apply there.
- Ways in: prefer "Autofill with resume" / "Apply with resume" (then upload the resume) over "Use my last application", over "Apply manually". Never "Apply with LinkedIn/Indeed/Google". Sign-in and account pages are handled by the system.
- Never click: Cancel, Withdraw, Sign out, Save as draft, privacy/terms/help/accommodation links, ads, other jobs.
- Cookie / location / notification prompts: accept or allow and carry on.
- The final Submit only when no required field is empty and no error is shown.

FACT RULES:
- Facts only: never invent employers, schools, dates, numbers, links, IDs, certificates or legal answers. The job's own city/company are not facts about the candidate.
- Choices must MEAN the fact (Bengaluru = Bangalore, B.E. = Bachelor of Engineering); a merely similar row is wrong (Kerala is not Karnataka). No row means it: a required field takes 'Other' if offered, else ask_owner; an optional one stays empty.
- A field marked `profile answer: "..."` already has the vetted answer from the candidate's profile: use exactly it (only change its FORM to fit the field: date format, option wording). Dates for the future (start / availability) are never in the past: today + 14 days unless a profile answer says otherwise.
- Defaults (never ask for these): salary, notice period, level, shifts, travel, relocation, bond, work mode, declarations and self-ratings = ABOUT THIS PERSON in FACTS (what it marks NOT STATED is ask_owner when required, else left empty); years of professional experience with a tool = what the work history shows (0 when none; if 0 is refused, 1); "how did you hear" = Company website / Job board; start date from the notice period; marketing opt-ins (newsletters, job alerts, SMS, talent community) = No; preferred interview time / slot = a weekday at 11:00; preferred interview mode = Online; consents to privacy / terms / "information is true" = tick; diversity questions = the FACTS answers.
- A required free-text question with no fact: 2-4 honest, specific sentences from their real projects and skills."""


def _required(nd, label: str = "") -> bool:
    """Required = the page says so, or its name / question ends with '*' (Dec 5 overlay mock: "Country *" was taken for optional)."""
    return bool(nd.extra.get("req")) or bool(re.search(r"\*\s*$", (nd.name or "").strip()) or re.search(r"\*\s*$", (label or "").strip()))


def _q_key(q: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(q or "").lower()).strip()[:80]


def _fmt_results(rows: list[str]) -> str:
    return "\n".join(f"- {r}" for r in rows[-14:]) or "- (none yet: this is the first turn on this application)"


class Agent:
    MAX_TURNS = 80          # per job
    MAX_PAGE_TURNS = 22     # per page (address + main heading)

    def __init__(self, run):
        self.run = run
        self.memory = ""
        self.results: list[str] = []     # what the last turn's actions did (shown next turn)
        self.history: list[str] = []     # older turns, one line each
        self.prev_nodes: list[observe.Node] = []
        self.prev_url = ""
        self.last_sig = "-"
        self.stalls = 0
        self.turns = 0
        self.page_turns: dict[str, int] = {}
        self.code_filled: set[str] = set()
        self.tier_used = 0
        self.asked: list[str] = []
        self.late_looks = 0
        self.forward_n = 0                         # Save / Next / Continue / Submit clicks so far (an error still shown after one is a real refusal)
        self.fill_at: dict[str, int] = {}          # question -> forward_n when it was last filled
        self.filled: dict[str, tuple] = {}         # question -> (value asked, what the field showed after it): the same fill is not run again
        self.optional_failed: set[str] = set()   # questions of optional fields that failed once: never tried again
        self.vision_ok = bool(_nvidia_keys()) and os.environ.get("APPLYBOT_NO_VISION") != "1"
        self.gemini_ok = bool(os.environ.get("GEMINI_API_KEY")) and os.environ.get("APPLYBOT_NO_GEMINI") != "1"

    # ------------------------------------------------------------------------------------------------ one turn
    def turn(self, snap: dict, kind: str):
        run = self.run
        page = run.page
        self.turns += 1
        if self.turns > self.MAX_TURNS:
            return "needs_you", f"Took {self.MAX_TURNS} turns without finishing: finish it in the open window"
        run._cur_page_snap = snap
        if kind == "job_detail":
            run.seen_job = True
        nodes = self._look(page)
        if not nodes:
            page.wait_for_timeout(1500)
            return None
        if self._drew_late(snap, nodes) and self.late_looks < 3:
            # EY, Dec 22: the page was read while it said "Loading..."; its sign-in form drew a second later, so the AI got a login page the
            # sign-in code never saw and asked the owner for a password
            self.late_looks += 1
            run.log("the page drew its form after it was read: reading it again")
            page.wait_for_timeout(700)
            return None
        from . import proof
        proof.note_look(run, [n.name for n in nodes if n.role == "button" and n.name])
        # 2. CODE: what the profile answers for sure, once per page structure (never clicks forward)
        if kind == "form":
            pkey = self._page_struct(snap)
            if pkey not in self.code_filled:
                self.code_filled.add(pkey)
                t0 = time.time()
                try:
                    from . import workday
                    r = workday.fill_known(run, snap)
                except Exception as exc:  # noqa: BLE001
                    r = ""
                    run.log(f"code fill skipped ({str(exc)[:80]})")
                if r == "added":
                    self.results.append("the system added a new empty block for the next work/education entry")
                    return None
                if r:
                    n2 = self._look(page)
                    filled = observe.diff(nodes, n2, page.url, page.url)
                    self.results.append(f"the system filled known answers from the profile in {time.time() - t0:.0f} s"
                                        + (": " + "; ".join(filled[:12]) if filled else ""))
                    nodes = n2
        if kind == "job_detail" and self.turns <= 2 and not self.__dict__.get("_opened"):
            nd = self._one_apply(nodes)
            if nd is not None and run._same_job(snap):   # nothing to think about: one Apply control on this job's own page (saves an AI call of 2-10 s)
                self._opened = True
                r = tools.click(run, nd.ref, nd.name or "", [])
                run.log(f"one Apply control on the job page: pressed by code -> {'ok' if r.get('ok') else 'FAILED'}")
                if r.get("final"):
                    return r["final"]
                self.results.append(f"the system pressed '{nd.name}' -> {'OK' if r.get('ok') else 'FAILED'}: {r.get('detail', '')[:200]}")
                return None
        # 1. OBSERVE: what changed, stall detection, tier
        sig = observe.signature(nodes, page.url)
        if self.prev_nodes:
            ch = observe.diff(self.prev_nodes, nodes, self.prev_url, page.url)
            if ch:
                self.results.append("page after your actions: " + "; ".join(ch[:10]))
        if self.last_sig == "":
            self.last_sig = sig   # set by _give_up: keep the raised stall level, do not add to it
        elif sig == self.last_sig:
            self.stalls += 1
            self.results.append("NOTHING CHANGED on the page since your last turn: do something different")
        else:
            if self.stalls:
                run.log("agent: the page changed, back to the fast model")
            self.stalls = 0
        self.last_sig = sig
        pk = re.sub(r"[?#].*$", "", page.url)[:120] + "|" + next((n.name or n.value for n in nodes if n.role == "heading"), "")[:60]
        self.page_turns[pk] = self.page_turns.get(pk, 0) + 1
        if self.page_turns[pk] > self.MAX_PAGE_TURNS:
            return "needs_you", f"Spent {self.MAX_PAGE_TURNS} turns on one page without moving on: finish it in the open window"
        tier = self._tier()
        if tier is None:
            return "needs_you", ("Stuck: the page did not change after several different tries by every model"
                                 + (f" ({self.results[-2][:160]})" if len(self.results) > 1 else ""))
        # 3. DECIDE
        view = observe.render(nodes, max_chars=12000 if tier else 9000)
        empty_req = observe.empty_required(nodes)
        user = self._prompt(view, empty_req, snap, tier)
        t0 = time.time()
        global NET_FAIL
        NET_FAIL = False
        dec, model = self._decide(user, tier, nodes)
        dt = time.time() - t0
        if not dec and NET_FAIL:
            # no model could be REACHED: that is not a try on the page. Dec 5 Knowledgesprint: a one-minute internet drop climbed the whole tier
            # ladder in 50 s and ended the run as "stuck after tries by every model" on a page no model had seen. Wait for the network instead.
            self.last_sig = ""   # the next look must not count as a stall
            t_off = time.time()
            while not _online() and time.time() - t_off < 180:
                time.sleep(5)
            if not _online():
                return "needs_you", "No internet connection for 3 minutes (the AI could not be reached): the form is left as it is in the open window"
            run.log(f"agent: AI unreachable (connection error), waited {time.time() - t_off:.0f} s for the network, trying again")
            return None
        if not dec:   # no answer: the next look sees the same page (a stall) and moves up one tier
            self.results.append(f"(the {self._tier_name(tier)} model gave no usable answer)")
            run.log(f"agent: no answer from tier {tier} ({dt:.0f} s)")
            return None
        self.tier_used = max(self.tier_used, tier)
        self.memory = str(dec.get("memory") or "")[:600]
        run.mem["notes"] = self.memory[:300]
        acts = [a for a in (dec.get("actions") or []) if isinstance(a, dict)][:30]
        run.log(f"agent t{tier} {model.split('/')[-1][:22]} {dt:.0f}s: {str(dec.get('evaluation_previous_goal') or '')[:110]} | next: {str(dec.get('next_goal') or '')[:110]} | "
                + ", ".join(f"{a.get('tool')} {a.get('ref', '')}" for a in acts)[:200])
        self.history.append(f"turn {self.turns}: {str(dec.get('next_goal') or '')[:120]}")
        self.prev_nodes, self.prev_url = nodes, page.url
        self.results = []
        # 4. ACT
        return self._execute(acts, nodes, empty_req)

    # ------------------------------------------------------------------------------------------------ acting
    _FACT_Q = re.compile(r"\b(postal|post code|postcode|pin ?code|zip|address|street|city|town|state|province|country|location|phone|mobile|e-?mail|"
                         r"first name|last name|surname|full name|middle name|date of birth|birth ?date|dob|pan\b|aadha?r|passport|national id|"
                         r"company|employer|organi[sz]ation|school|university|college|institution|field of study|area of study|branch|speciali[sz]ation|stream|major|job title|position title|"
                         r"linkedin|github|portfolio|website)", re.I)

    _FORWARD = re.compile(r"\b(save|next|continue|submit|apply|send|review|proceed|finish)\b", re.I)
    _MONEY_Q = re.compile(r"salary|ctc|compensation|\bpay\b|amount|stipend|lpa|lakh|budget|income|package|expected|current", re.I)

    def _full_name_beside_surname(self, nd, value: str, nodes: list) -> bool:
        """'Name' + 'Surname' on one form: the code had put the first name in, the model replaced it with the full name (form lab, Dec 9 and 22)."""
        pers = (self.run.profile or {}).get("personal") or {}
        first, last = str(pers.get("first_name") or "").lower(), str(pers.get("last_name") or "").lower()
        v = str(value or "").lower().split()
        return bool(first and last and re.fullmatch(r"\W*name\W*", nd.name or "", re.I) and v and first in v and last in v and (nd.value or "").strip().lower() == first
                    and any(n is not nd and re.match(r"\W*(surname|last name|family name)\b", n.name or "", re.I) for n in nodes if n.role == "textbox"))

    _HOME_Q = re.compile(r"^\W*(your |current |present |home |candidate )*(location|city|town)( ?\(city\)|,? ?(city|state|country))*\W*$|current(ly)? (location|city|residing|based|living)|where (do|are) you (live|living|based|located)|"
                         r"city of residence|residential city", re.I)

    def _other_city(self, question: str, v: str) -> bool:
        """"Location (City)" asks where the candidate LIVES. His preferred job cities are facts too, so 'Bengaluru' passed for a Bengaluru job
        (Databricks, Dec 22) although he lives in Pune. True = the value names one of his other cities instead of his own."""
        if not self._HOME_Q.search(re.sub(r"\s+", " ", question or "").strip()) or re.search(r"prefer|relocat|office|job location|work location|interview", question or "", re.I):
            return False
        prof = self.run.profile or {}
        home = str((prof.get("personal") or {}).get("city") or "").lower()
        low = v.lower()
        if not home or home in low:
            return False
        names = {"bengaluru", "bangalore", "mumbai", "bombay", "hyderabad", "chennai", "delhi", "gurgaon", "gurugram", "noida", "kolkata", "ahmedabad", "surat", "pune"}
        names |= {str(c).lower() for c in re.findall(r"[A-Za-z]{4,}", str((prof.get("job_preferences") or {}).get("preferred_locations") or ""))}
        return any(re.search(rf"\b{re.escape(n)}\b", low) for n in names - {"remote", "india", "anywhere"})

    def _fact_ok(self, question: str, value: str) -> bool:
        """A short answer to a question about the candidate's own facts must be in those facts (words, or the digits for numbers).
        ANY answer holding a long number (7+ digits: a phone, an ID) must be one of the facts' numbers, whatever the question says
        (Dec 5 Knowledgesprint: "ALTERNATE CONTACT NUMBER" got an invented number one digit off the real one; money and dates excepted)."""
        v = str(value or "").strip()
        dg = re.sub(r"\D", "", v)
        if re.search(r"graduat|passing (year|month|out)|year of passing|completion (year|month)", question or "", re.I) and not re.search(r"post ?grad|master|12|10|school", question or "", re.I):
            years = {str(e.get("end_year")) for e in (self.run.profile or {}).get("education") or [] if e.get("end_year")}   # Dec 23 form lab: the START of the course was typed
            said = re.findall(r"\b(?:19|20)\d\d\b", v)
            if years and said and not set(said) & years:
                return False
        if re.fullmatch(r"\s*\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}([ T]\d{1,2}:\d{2}(:\d{2})?( ?[ap]m)?)?\s*", v, re.I):   # a date: only a birth date is a fact to compare (same day / month / year)
            if re.search(r"birth|dob", question or "", re.I):
                dob = str(((self.run.profile or {}).get("personal") or {}).get("date_of_birth") or "")
                return sorted(int(x) for x in re.findall(r"\d+", v)) == sorted(int(x) for x in re.findall(r"\d+", dob))
            return True
        if len(dg) >= 7 and len(v) <= 30 and not self._MONEY_Q.search(question or ""):   # a NUMBER answer, not a sentence holding numbers
            if not getattr(self, "_facts_lc", ""):
                self._fact_ok("city", "x")   # builds the facts text
            nums = set(re.findall(r"\d{5,}", re.sub(r"[\s()+-]", "", getattr(self, "_facts_lc", ""))))
            return any(dg.endswith(n) or n.endswith(dg) for n in nums)
        if self._other_city(question, v):
            return False
        if tools._OTHER.match(v) and re.search(r"school|university|college|institut|discipline|field of study|major", question or "", re.I):
            return True   # "Other" claims nothing about him: it is the list's own row for a college it does not know
        if not v or len(v) > 80 or not self._FACT_Q.search(question or "") or v.lower() in ("fresher", "n/a", "na", "none", "not applicable", "nil", "-"):
            return True
        if re.match(r"^(yes|no)\b", v, re.I):   # a Yes / No choice ("Yes - I hold citizenship") is an answer, not a personal fact to look up
            return True
        if not getattr(self, "_facts_lc", ""):
            from .plan import facts_text
            try:
                self._facts_lc = facts_text(self.run.profile, 6000).lower()
                from .actions import PLACE_ALIASES   # the other names of the candidate's own places / degrees count as his facts
                self._facts_lc += " " + " ".join(y for x, y in PLACE_ALIASES if x in self._facts_lc)
            except Exception:  # noqa: BLE001
                return True   # no facts to compare with: the prompt's own rule stands
        facts = self._facts_lc
        from . import choose
        flat = choose.plain_place(v)   # the list's own spelling: "State of Mah\u0101r\u0101shtra" is his state
        if len(flat) >= 4 and re.search(rf"\b{re.escape(flat)}\b", choose.norm(facts)):
            return True
        digits = re.sub(r"\D", "", v)
        if len(digits) >= 5:   # a number (pincode, phone, id): its digits must be one of the facts' numbers ("+91 ..." prefixes allowed)
            nums = set(re.findall(r"\d{5,}", re.sub(r"[\s()+-]", "", facts)))
            return any(digits.endswith(n) or n.endswith(digits) for n in nums)
        def has(x: str) -> bool:
            return all(w in facts for w in re.findall(r"[a-z0-9]{3,}", x.lower()))
        if has(v):
            return True
        try:   # another written form of a fact (Allahabad = Prayagraj, Bengaluru = Bangalore) is the same fact
            from .actions import value_variants
            return any(has(x) for x in value_variants(v))
        except Exception:  # noqa: BLE001
            return False

    _SCHOOL = re.compile(r"\b(xii|x|hsc|ssc|10th|12th|class|school|secondary|junior college|intermediate|matric)\b", re.I)

    def _school_add(self, nd, nodes: list[observe.Node], label: str = "") -> bool:
        """True for an 'Add (another) education' click when the page already holds one education block per college degree of the candidate."""
        name = f"{nd.name or ''} {nd.extra.get('q') or ''} {label or ''}"
        if not re.search(r"\beducation\b", name, re.I) or not re.search(r"\badd\b|^\s*education\s*$", name, re.I):
            return False
        edu = (self.run.profile or {}).get("education") or []
        degrees = [e for e in edu if not self._SCHOOL.search(f"{e.get('degree', '')} {e.get('level', '')} {e.get('institution', '')}")]
        blocks = sum(1 for n in nodes if n.role in observe.FILLABLE
                     and re.search(r"school|university|college|institution", f"{n.name} {n.extra.get('q') or ''}", re.I))
        return blocks >= max(1, len(degrees))

    def _yes_no_conflict(self, question: str, chosen: str) -> str:
        """The candidate's own standing answer ('Yes' / 'No') when the AI is about to give the opposite one, else ''. Streamline (Dec 22):
        "Were you previously employed at ...?" was clicked Yes although the answer bank says No: clicks never went through the bank."""
        c = re.match(r"\s*(yes|no)\b", chosen or "", re.I)
        q = re.sub(r"\s+", " ", question or "").strip(" *")
        if not c or len(q) < 8 or re.match(r"(yes|no)\b", q, re.I):
            return ""
        from .answerbank import bank_answer
        try:
            hit = bank_answer({"label": q, "type": "radio", "options": ["Yes", "No"], "required": True}, self.run.profile or {})
        except Exception:  # noqa: BLE001
            return ""
        w = re.match(r"\s*(yes|no)\s*$", str(hit[0]) if hit else "", re.I)
        return w.group(1).capitalize() if w and w.group(1).lower() != c.group(1).lower() else ""

    def _option_ok(self, nd, nodes: list[observe.Node]) -> bool:
        """A list row clicked by hand: its text must pass the facts check for the question of the list it belongs to (the open control)."""
        try:
            opener = next((i for i, n in enumerate(nodes) if n.role in ("combobox", "button", "listbox") and "expanded" in n.attrs), None)
            if opener is None:   # no control says "expanded": the list the row sits in (form lab nested list: "Computer Science" slipped through)
                p = nd.parent
                while p >= 0 and nodes[p].role not in ("listbox", "combobox", "menu", "tree"):
                    p = nodes[p].parent
                opener = p if p >= 0 else None
            q = observe.question_of(nodes, opener) if opener is not None else ""
            if opener is not None and not q:
                q = f"{nodes[opener].name or ''} {nodes[opener].extra.get('q') or ''}".strip()
            return self._fact_ok(q, nd.name or nd.value or "") if q else True
        except Exception:  # noqa: BLE001
            return True

    def _execute(self, acts: list[dict], nodes: list[observe.Node], empty_req: list[observe.Node]):
        run, page = self.run, self.run.page
        refs = observe.by_ref(nodes)
        # at most ONE page-changing action, and it goes last (a click in the middle would act on a page the later actions never saw)
        def _answer_click(a: dict) -> bool:
            """A click that only ANSWERS (a radio, a checkbox, a switch, a Yes/No pill): it never changes the page, so several may go in one turn
            like fills (form lab: 5 radio questions took 5 turns of ~7 s because each click was 'the one click of the turn')."""
            if a.get("tool") != "click":
                return False
            n = refs.get(str(a.get("ref") or "").strip().strip("[]"))
            if n is None:
                return False
            if n.role in ("radio", "checkbox", "switch"):
                return True
            if n.role == "option":   # a row of a pick-several list drawn on the page (<select multiple>): one more answer, the page stays
                box = refs.get(nodes[n.parent].ref) if 0 <= n.parent < len(nodes) else None
                return bool(box is not None and box.role == "listbox" and box.extra.get("multi") and box.extra.get("tag") == "select")
            if n.role == "button" and ("pressed" in n.attrs or "pressed=mixed" in n.attrs or any(x.startswith("pressed") for x in n.attrs)):
                return True
            par = nodes[n.parent] if 0 <= n.parent < len(nodes) else None
            return bool(n.role == "button" and par is not None and par.role in ("group", "radiogroup") and re.match(r"^(yes|no)\b", n.name or "", re.I))

        def _ref(a: dict) -> str:
            return str(a.get("ref") or "").strip().strip("[]")

        # "fill the list, then click the same list": the fill already chose the row; the click opens it again and the next turn picks another one
        # (form lab 'nested', Dec 9 and 22: Information Technology became Computer Science)
        filled = {_ref(a) for a in acts if a.get("tool") == "fill" and str(a.get("value") or "").strip()}
        acts = [a for a in acts if not (a.get("tool") == "click" and _ref(a) in filled and (n := refs.get(_ref(a))) is not None and n.role in ("combobox", "listbox", "textbox"))]
        answers_first = [a for a in acts if _answer_click(a)]
        acts = [a for a in acts if not _answer_click(a)]
        changers = [a for a in acts if a.get("tool") in tools.CHANGES_PAGE]
        if len(changers) > 1:
            first = changers[0]
            acts = [a for a in acts if a.get("tool") not in tools.CHANGES_PAGE] + [first]
            self.results.append(f"only one click/upload/key per turn: did '{first.get('tool')} {first.get('ref')}' and dropped the other {len(changers) - 1}")
        else:
            acts = [a for a in acts if a.get("tool") not in tools.CHANGES_PAGE] + changers
        acts = answers_first + acts   # answer clicks (radios, ticks, Yes/No pills) go with the fills, before the one page-changing click
        url0 = page.url
        dialog0 = observe.dialog_open(nodes)
        cur_nodes = nodes
        req_failed: list[str] = []   # required fields whose fill / check failed in THIS turn: no forward click after them
        for i, a in enumerate(acts):
            tool, ref, value = str(a.get("tool") or ""), str(a.get("ref") or "").strip().strip("[]"), str(a.get("value") or "")
            if tool == "done":
                txt = ""
                try:
                    txt = page.inner_text("body", timeout=3000)[:6000]
                except Exception:  # noqa: BLE001
                    pass
                from . import proof
                if proof.find(txt) and not proof.still_asking(page):
                    return "applied", "Submitted (the page confirms it)"
                if proof.form_gone(run):   # Submit was pressed and the form is gone: more looks at this page cannot prove more (Electronica, Dec 18: 11 minutes)
                    return "needs_you", f"{proof.UNPROVEN}: check your mail for the company's reply"
                self.results.append("done refused: the page does not say the application was received; look again")
                continue
            if tool == "give_up":
                return self._give_up(value)
            if tool == "ask_owner":
                q = value.strip() or "a required question the facts do not answer"
                if re.search(r"\b(resume|cv)\b", q, re.I) and re.search(r"upload|attach|file|path", q, re.I) and not re.search(r"link|url|drive|public", q, re.I):
                    # Kyndryl, Dec 11: the run ended with "resume file required but no file path provided"; the system holds the file
                    self.results.append("the system HAS the resume file: use the upload tool on the file button / box with value 'resume' (no path needed)")
                    continue
                if re.search(r"\bpass(word|code)\b", q, re.I) and self.late_looks < 6:
                    self.late_looks += 1
                    self.results.append("never ask for a password: the system signs in / creates the account by itself on the sign-in page")
                    return None   # the page is read again: its sign-in form then goes to the sign-in code
                if q in self.asked:   # asked before and answered: the answer is in the facts now
                    self.results.append(f"'{q[:60]}' was already answered by the owner: see FACTS (Saved answers)")
                    continue
                self.asked.append(q)
                return "needs_you", f"Needs a fact I don't have: {q[:200]}"
            if tool == "wait":
                self.results.append(f"wait: {tools.wait(run, value)['detail']}")
                continue
            if tool == "scroll":
                self.results.append(f"scroll: {tools.scroll(run, ref if ref in refs else '', value)['detail']}")
                continue
            if i > 0:   # look again before every further action: the page may have redrawn
                cur_nodes = observe.parse(observe.tree(page))
                # keep what enrich() learned (question, required, type...) for elements that are still there: refs are stable while an
                # element lives. Without it the 2nd action of a batch saw no question and an unlabelled-box rule refused a real field.
                learned = {n.ref: n.extra for n in nodes if n.ref and n.extra}
                need_enrich = False
                for n in cur_nodes:
                    if n.ref in learned:
                        n.extra = dict(learned[n.ref])
                    elif n.role in observe.FILLABLE:
                        need_enrich = True
                if need_enrich:
                    observe.enrich(page, cur_nodes)
                if page.url != url0 or observe.dialog_open(cur_nodes) != dialog0:
                    self.results.append(f"stopped before '{tool} {ref}': the page changed under the batch (look at it again)")
                    break
                refs = observe.by_ref(cur_nodes)
            nd = refs.get(ref)
            if tool in ("fill", "check", "click", "upload") and not nd:
                self.results.append(f"{tool} [{ref}]: no such element on the page now (use a ref from the CURRENT PAGE)")
                continue
            label = (observe.question_of(cur_nodes, cur_nodes.index(nd)) if nd else "") or (nd.name if nd else "")
            if tool == "fill" and not (nd.name or "").strip() and not str(nd.extra.get("q") or "").strip() and not (label or "").strip() \
                    and not _required(nd, label):
                # a box with NO question at all is never filled (what would the answer mean?): form lab traps page, the model put the first
                # name into an unlabelled optional box. A required one stays allowed (the model may read its meaning from the page around it).
                r = {"ok": False, "detail": "this box has no question (no label): an optional box without a question is left empty"}
            elif tool == "fill" and nd.extra.get("type") == "password":
                r = {"ok": bool(nd.value), "detail": "password boxes are filled by the system: leave them alone"}
            elif tool == "click" and nd.role == "combobox" and nd.value and not observe.PLACEHOLDER.match(nd.value) and not nd.extra.get("multi") \
                    and (ref, nd.value) not in self.__dict__.setdefault("_kept", set()):
                self._kept.add((ref, nd.value))   # told once; a second click goes through
                r = {"ok": True, "detail": f"not opened: this list already holds {nd.value[:50]!r}. Leave it and move on (an old error clears on Submit / Next); to CHANGE it use fill"}
            elif tool == "click" and nd.role == "button" and not req_failed and _q_key(label or nd.name) in self.filled and not str(nd.extra.get("err") or "").strip() \
                    and self.fill_at.get(_q_key(label or nd.name)) == self.forward_n and _q_key(label or nd.name) not in self.__dict__.setdefault("_kept_btn", set()):
                # a dropdown drawn as a button (form lab "nested", Dec 22): right after a good fill the model clicked it "to pick the option", which
                # reopened the list, lost the answer and cost 90 s
                self._kept_btn.add(_q_key(label or nd.name))   # told once; a second click goes through
                r = {"ok": True, "detail": f"not opened: it already holds {str(self.filled[_q_key(label or nd.name)][1])[:50]!r} from your fill. Leave it and move on; to CHANGE it use fill"}
            elif tool in ("fill", "check", "click") and tools.in_alert_box(page, ref):
                r = {"ok": False, "detail": "this belongs to a 'get job alerts / similar jobs' sign-up, NOT to the application: leave that whole box alone and press the "
                                            "page's own Apply / I'm interested button"}
                self.results.append(f"{tool} [{ref}]: {r['detail']}")
                run.log(f"  {tool} \"{(nd.name or '')[:50]}\" [{ref}] -> skipped: a job-alert sign-up, not the application")
                continue
            elif (yn := self._yes_no_conflict(label, value) if tool == "fill" else
                  self._yes_no_conflict(label, nd.name or nd.value or "") if tool in ("click", "check") and nd.role in ("radio", "button", "option", "switch") else ""):
                r = {"ok": False, "detail": f"not done: the candidate's answer to this question is {yn}. Choose {yn}"}
            elif tool == "fill" and self._full_name_beside_surname(nd, value, nodes):
                r = {"ok": False, "detail": "this form has its own box for the surname: 'Name' takes the FIRST name only (it holds it already; leave it)"}
            elif tool == "fill" and not self._fact_ok(f"{nd.name} {label}", value):
                # Dec 5 Ensemble: the model typed Postal Code "411030" with no pincode in the profile (the old runner's facts guard was never
                # wired into the loop). A personal / factual answer must be the candidate's own.
                r = {"ok": False, "detail": f"{value[:40]!r} is not in the candidate's facts: never invent it (use ask_owner if it is required, "
                                            f"leave it empty if it is optional)"}
            elif tool == "fill" and not _required(nd, label) and (_q_key(label or nd.name) + "=" + _q_key(value) in self.optional_failed
                                                                 or sum(1 for k in self.optional_failed if k.startswith(_q_key(label or nd.name) + "=")) >= 2) \
                    and not re.search(r"skill|technolog|tools?\b", label or nd.name or "", re.I):
                # owner, Dec 5: "if you are stuck on a form field that is not compulsory, skip it"
                r = {"ok": False, "detail": "optional field that already failed once: skipped (leave it empty and move on)"}
            elif tool == "fill" and nd.value and self.filled.get(_q_key(label or nd.name)) == (value, nd.value) \
                    and str(nd.extra.get("err") or "").strip() and self.forward_n > self.fill_at.get(_q_key(label or nd.name), 10 ** 6):
                # the page refused THIS value even after Save / Next (Dec 5 Bosch: "Description contains a semicolon"): the same text again
                # cannot work. Say what the page wants.
                r = {"ok": False, "detail": f"the page refuses this value: {str(nd.extra.get('err'))[:120]} -- send a DIFFERENT value that fixes exactly that"}
            elif tool == "fill" and nd.value and self.filled.get(_q_key(label or nd.name)) == (value, nd.value):
                # Dec 5 wd_other: the field already held 'Other - India' from this exact fill, the page's OLD error was still showing, and the
                # same fill ran 4 times (~40 s each). The error refreshes when Save / Next is pressed.
                r = {"ok": True, "detail": f"already holds {nd.value[:50]!r} from this same answer: not filled again (an old error refreshes on Save / Next)"}
            elif tool == "fill":
                r = tools.fill(run, ref, value, required=_required(nd, label), label=f"{nd.name} {label}")
                if not r.get("ok") and not _required(nd, label):   # one value that failed is not tried again; a 3rd different value is not tried
                    self.optional_failed.add(_q_key(label or nd.name) + "=" + _q_key(value))
                if r.get("ok"):
                    try:
                        now = observe.by_ref(observe.parse(observe.tree(page))).get(ref)
                        if now is not None and not now.value and now.role == "button" and r.get("detail", "").startswith("chose "):
                            self.filled[_q_key(label or nd.name)] = (value, r["detail"][6:].strip("'"))
                            self.fill_at[_q_key(label or nd.name)] = self.forward_n
                        if now is not None and now.value:
                            self.filled[_q_key(label or nd.name)] = (value, now.value)
                            self.fill_at[_q_key(label or nd.name)] = self.forward_n
                    except Exception:  # noqa: BLE001
                        pass
            elif tool == "check":
                r = tools.check(run, ref, value)
            elif tool == "click" and self._school_add(nd, cur_nodes, label):
                # Dec 5 Ensemble: the model added Class XII / X blocks to a Workday education section that only needs the degree; the school
                # "Field of Study" list had no "Science" row and the page then refused the step for good.
                r = {"ok": False, "detail": "the education section already has a block for every college degree in FACTS: school rows (XII / X) are "
                                            "not added unless the form asks for school specifically. Fill the existing block(s) and move on"}
            elif tool == "click" and nd.role == "option" and not self._option_ok(nd, cur_nodes):
                # a row picked by hand is an ANSWER: the same facts check as a typed one (form lab: "Computer Science" clicked for Area of study)
                r = {"ok": False, "detail": f"'{(nd.name or '')[:40]}' does not match the candidate's facts for this question: choose the row that means the fact, "
                                            f"or use fill with the fact (the system opens sub-lists and searches)"}
            elif tool == "click" and req_failed and self._FORWARD.search(nd.name or ""):
                # Dec 5 Knowledgesprint: "APPLY FOR JOB" failed to change from a draft's "Java Developer" to the real job, and the SAME turn
                # pressed Next: the page moved on with the wrong job chosen. A forward click waits until the model has seen the failure.
                r = {"ok": False, "detail": f"not pressed: the required field(s) {req_failed[:3]} FAILED in this same turn. Look at the page: fix them "
                                            f"(click the list, then click the option ref) or ask_owner; press '{(nd.name or '')[:20]}' only after that"}
            elif tool == "click":
                er = [(n.name or n.role)[:40] for n in observe.empty_required(self._look(page))] if tools.FINAL_RX.match(nd.name or "") else []
                r = tools.click(run, ref, nd.name or nd.value or "", er)
                if r.get("ok") and re.search(r"\b(save|next|continue|submit|apply|send|review)\b", nd.name or "", re.I):
                    self.forward_n += 1
            elif tool == "upload":
                r = tools.upload(run, ref, value)
            elif tool == "key":
                r = tools.key(run, ref if ref in refs else "", value)
            else:
                r = {"ok": False, "detail": f"unknown tool {tool!r}"}
            if r.get("final"):
                return r["final"]
            if tool in ("fill", "check") and not r.get("ok") and _required(nd, label) \
                    and not re.search(r"skill|technolog|tools?\b", f"{label} {nd.name}", re.I):   # one skill the list lacks does not block the others
                req_failed.append((label or nd.name or "")[:40])
            what = f'{tool} "{label[:50]}" [{ref}]' + (f" = {value[:50]!r}" if tool in ("fill",) else (f" {value[:10]}" if tool == "check" else ""))
            self.results.append(f"{what} -> {'OK' if r.get('ok') else 'FAILED'}: {r.get('detail', '')[:300]}")
            run.log(f"  {what[:110]} -> {'ok' if r.get('ok') else 'FAILED'} {r.get('detail', '')[:120]}")
        return None

    def _give_up(self, why: str):
        w = why or "no reason given"
        if re.search(r"captcha|robot|human verification|verify you are human|security check", w, re.I):
            return "blocked", f"Bot check / CAPTCHA: needs you ({w[:120]})"
        if re.search(r"closed|no longer (accepting|available)|expired|not found|404|filled", w, re.I):
            from .classify import CLOSED
            try:
                txt = self.run.page.inner_text("body", timeout=3000)[:5000]
            except Exception:  # noqa: BLE001
                txt = ""
            if CLOSED.search(txt):
                return "closed", f"The posting is closed: {w[:150]}"
        if re.search(r"not (currently |actually )?(listed|available|found|exist)|does(n't| not) exist|no longer|no (matching|relevant)", w, re.I):
            try:
                txt = self.run.page.inner_text("body", timeout=3000)[:8000]
            except Exception:  # noqa: BLE001
                txt = ""
            if _NO_JOBS.search(txt):   # Digile, Dec 22: the careers page itself says it has no such opening
                return "closed", f"The company's site no longer lists this job: {w[:140]}"
        self.stalls = max(self.stalls + 1, 2)   # a stronger tier looks before anyone gives up
        self.last_sig = ""                       # (its next look must not count as one more stall)
        self.results.append(f"the previous model wanted to give up ({w[:100]}); look for a different approach")
        if self._tier() is None:
            return "needs_you", f"Stuck: {w[:200]}"
        return None

    # ------------------------------------------------------------------------------------------------ seeing
    def _look(self, page) -> list[observe.Node]:
        nodes = observe.parse(observe.tree(page))
        if nodes:
            observe.enrich(page, nodes)
            self._hints(nodes)
        return nodes

    def _hints(self, nodes: list[observe.Node]) -> None:
        """The answer bank's answer for every field whose question it knows (start date = today + 14 days, notice period, CTC = 1, EEO answers,
        name / e-mail / phone...): shown next to the field as `profile answer: "..."`, so the model copies a vetted answer instead of improvising one
        (Dec 5 OpenAI dry run: the model typed a start date in the past)."""
        from .answerbank import bank_answer
        for i, n in enumerate(nodes):
            if n.role not in ("textbox", "searchbox", "combobox", "spinbutton", "listbox", "switch") and not (n.role in ("group", "radiogroup") and n.name):
                continue
            q = observe.question_of(nodes, i) if n.role not in ("group", "radiogroup") else n.name
            if not q or re.match(r"^(search|type|select|enter|start typing)\b", q, re.I):
                continue
            typ = {"combobox": "combobox", "listbox": "combobox", "spinbutton": "number"}.get(n.role, "text")
            if n.extra.get("type") in ("date", "number", "email", "tel", "month", "time", "datetime-local"):
                typ = n.extra["type"]
            if n.role in ("group", "radiogroup", "switch"):
                typ = "radio"
            blk = n.extra.get("block") or (0, 0, "")
            try:
                hit = bank_answer({"id": n.ref, "name": "", "type": typ, "label": q, "options": [], "placeholder": str(n.extra.get("ph") or ""),
                                   "maxlength": None, "hint": "", "required": bool(n.extra.get("req")), "expects": "", "error": str(n.extra.get("err") or ""),
                                   "entry": max(int(blk[0]) - 1, 0) if blk[0] else 0, "section": ""}, self.run.profile)
            except Exception:  # noqa: BLE001
                hit = None
            if hit and hit[0] and not hit[0].startswith("CTC:"):
                n.extra["hint"] = hit[0]
            elif hit and hit[0].startswith("CTC:"):
                n.extra["hint"] = "1" if re.search(r"current|present|last", q, re.I) else ""

    @staticmethod
    def _one_apply(nodes: list):
        """The page's only Apply control, or None (several, a dialog open, a disabled one: the AI looks)."""
        if observe.dialog_open(nodes):
            return None
        hits = [n for n in nodes if n.ref and n.role in ("button", "link") and _ONE_APPLY.match((n.name or "").strip())]
        return hits[0] if len(hits) == 1 else None

    @staticmethod
    def _drew_late(snap: dict, nodes: list) -> bool:
        """The page reader found nothing to fill, but the browser's own view (read a moment later) has a form: the page was still drawing."""
        return not snap.get("fields") and sum(1 for n in nodes if n.role in ("textbox", "combobox", "radio", "checkbox", "searchbox")) >= 2

    @staticmethod
    def _page_struct(snap: dict) -> str:
        return re.sub(r"[?#].*$", "", snap.get("url", ""))[:100] + "|" + "|".join(sorted(f.get("label", "")[:20] for f in snap.get("fields", [])))[:400]

    def _prompt(self, view: str, empty_req: list[observe.Node], snap: dict, tier: int) -> str:
        from .plan import facts_text
        run = self.run
        need_resume = bool(re.search(r"textarea|skill|project|describe|why|tell us|summary|cover letter|about you|experience (with|in)|years of",
                                     view, re.I)) or tier > 0
        facts = facts_text(run.profile, 2500 if need_resume else 0)
        import datetime as _dt
        goal = (f"Apply to '{run.job.get('title', '') or '(title not given: the job this link opened)'}' at '{run.job.get('company', '')}'. "
                f"TODAY is {_dt.date.today():%d %B %Y} ({_dt.date.today().isoformat()}).")
        if run.dry:
            goal += " TEST RUN: fill everything; the system stops at the final Submit by itself."
        sysnotes = []
        if getattr(run, "_uploaded", None):
            sysnotes.append("the resume was already uploaded on this application")
        if run.created:
            sysnotes.append("an account was created / signed in by the system")
        stuck = ""
        if tier:
            stuck = (f"\nYOU ARE STUCK: the page did not change for {self.stalls} turns. Look at the whole page again, read every error, and try a "
                     "DIFFERENT way (another control, the list's own row text, scroll to a hidden field, a different button). If a required fact is "
                     "missing use ask_owner; if the page truly cannot be completed use give_up with the reason.\n")
        return (f"FACTS:\n{facts}\n\nGOAL: {goal}\n"
                + (f"SYSTEM: {'; '.join(sysnotes)}\n" if sysnotes else "")
                + f"\nMEMORY: {self.memory or '(empty)'}\nEARLIER TURNS: {' | '.join(self.history[-6:]) or '(none)'}\n"
                + f"\nLAST ACTIONS:\n{_fmt_results(self.results)}\n{stuck}"
                + (f"\nREQUIRED AND STILL EMPTY: {', '.join((n.name or n.role)[:40] + ' [' + n.ref + ']' for n in empty_req[:15])}\n" if empty_req else "")
                + f"\nCURRENT PAGE: {run.page.url[:160]}  title: {snap.get('title', '')[:80]}\n{view}")

    # ------------------------------------------------------------------------------------------------ deciding
    @staticmethod
    def _tier_name(t: int) -> str:
        return ["fast text", "careful text", "vision", "gemini"][t] if 0 <= t < 4 else "?"

    def _ladder(self) -> list[int]:
        """Tier per stall count: 0 = fast text, 1 stall = careful text, 2-3 = vision, then Gemini (if configured). Past the end = the owner."""
        return [0, 1] + ([2, 2] if self.vision_ok else [1]) + ([3] if self.gemini_ok else [])

    def _tier(self):
        lad = self._ladder()
        return lad[self.stalls] if self.stalls < len(lad) else None

    def _decide(self, user: str, tier: int, nodes: list[observe.Node]) -> tuple[dict | None, str]:
        if tier <= 1:
            return _text_call(SYSTEM, user, strong=tier == 1)
        img = _marked_screenshot(self.run.page, nodes)
        if not img:
            return _text_call(SYSTEM, user, strong=True)
        note = ("\n\nA SCREENSHOT of the visible part of the page is attached; each usable element has a small red label with its ref "
                "(e.g. e12). Use the screenshot to understand the layout and what is really shown; act on refs.")
        if tier == 3 and self.gemini_ok:
            d, m = _gemini_call(SYSTEM, user + note, img)
            if d:
                return d, m
        d, m = _vision_call(SYSTEM, user + note, img)
        return (d, m) if d else _text_call(SYSTEM, user, strong=True)


# ================================================================================================ model calls (free only)
def _first(res) -> dict | None:
    item = res[0] if isinstance(res, list) and res else (res if isinstance(res, dict) else None)
    if isinstance(item, dict) and "r" in item and isinstance(item["r"], list):
        item = item["r"][0] if item["r"] else None
    return item if isinstance(item, dict) and isinstance(item.get("actions"), list) else None


_ONE_APPLY = re.compile(r"^(apply|apply now|apply here|apply online|apply for (this |the )?(job|position|role)( now| online)?|apply to (this )?job|i'?m interested)$", re.I)
_NO_JOBS = re.compile(r"(do not|don'?t) (currently )?have any (relevant |open |matching |current )?(opportunit|opening|position|vacanc|job)|no (open|current|matching|relevant) "
                      r"(positions?|openings?|opportunities|vacancies|jobs?)( (found|available|match)| at (this|the) (time|moment)|\.)|0 (jobs|openings|results) found", re.I)


def _text_call(system: str, user: str, strong: bool = False) -> tuple[dict | None, str]:
    from jobkite.jobs import llm_filter

    msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    # Mock runs (Dec 5): with 20b / qwen as fallbacks the loop added skills one per turn, invented dates and over-added work blocks. The decider
    # is the strong free models only: gpt-oss-120b on every Groq key, then NVIDIA (nemotron ultra...) when Groq's per-minute limit is used up.
    models = [m.strip() for m in os.getenv("APPLYBOT_AGENT_MODELS", "openai/gpt-oss-120b").split(",") if m.strip()]
    try:
        content, model = llm_filter._create(llm_filter._client(), msgs, schema=SCHEMA, name="apply_agent", models=models,
                                            effort="medium" if strong else "low", prefer=os.getenv("APPLYBOT_PREFER") or None)
        return _first(json.loads(content).get("r")), model
    except Exception as exc:  # noqa: BLE001
        global NET_FAIL
        print(f"   agent text call failed: {type(exc).__name__}: {str(exc)[:120]}", flush=True)
        if re.search(r"connect|network|getaddrinfo|resolve|unreachable", f"{type(exc).__name__} {exc}", re.I):
            NET_FAIL = True
        return None, ""


NET_FAIL = False   # the last decide failed because no model could be REACHED (laptop offline), not because the models had no answer


def _online(timeout: float = 4.0) -> bool:
    import socket
    for host in ("api.groq.com", "integrate.api.nvidia.com"):
        try:
            socket.create_connection((host, 443), timeout=timeout).close()
            return True
        except OSError:
            continue
    return False


def _nvidia_keys() -> list[str]:
    return [k for k in (os.getenv("NVIDIA_API_KEY"), os.getenv("NVIDIA_API_KEY1"), os.getenv("NVIDIA_API_KEY2")) if k]


VISION_MODELS = [m.strip() for m in os.getenv("APPLYBOT_VISION_MODELS", "nvidia/nemotron-3.5-super-vl-120b-a12b,nvidia/nemotron-3-nano-omni-30b-a3b-reasoning").split(",") if m.strip()]


def _parse_json(text: str) -> dict | None:
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        return None
    try:
        return _first(json.loads(m.group(0)))
    except Exception:  # noqa: BLE001
        return None


def _log(step: str, model: str, ok: bool, t0: float, chars: int, usage: dict | None = None) -> None:
    try:
        from jobkite.jobs import llm_filter
        rec = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "step": step, "model": model, "secs": round(time.time() - t0, 1), "in_chars": chars}
        if usage:
            rec.update({"in": usage.get("prompt_tokens"), "out": usage.get("completion_tokens"), "total": usage.get("total_tokens")})
        if not ok:
            rec["failed"] = "no usable answer"
        with llm_filter._lock, llm_filter._usage_path().open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")
    except Exception:  # noqa: BLE001
        pass


_VISION_SLOW: dict[str, float] = {}   # model -> when it last did not answer in time (skipped for 10 minutes)
VISION_TIMEOUT, VISION_TOTAL = 35, 60   # seconds: one call / one decision. Before Dec 22 one overloaded model cost 90 s on each of 3 keys = 285 s of silence


def _vision_call(system: str, user: str, img_b64: str) -> tuple[dict | None, str]:
    """NVIDIA's free vision-language models (OpenAI-compatible). Plain JSON in the prompt."""
    prompt = user + "\n\nReply with JSON only, exactly this shape: " + json.dumps(SCHEMA["properties"]["r"]["items"]["properties"]["actions"]["items"]["properties"]) \
        + ' inside {"r":[{"evaluation_previous_goal":"","memory":"","next_goal":"","actions":[...]}]}'
    t_all = time.time()
    for model in VISION_MODELS:
        if time.time() - _VISION_SLOW.get(model, 0) < 600:
            continue
        for key in _nvidia_keys():
            t0 = time.time()
            left = VISION_TOTAL - (t0 - t_all)
            if left < 8:
                return None, ""
            try:
                r = requests.post("https://integrate.api.nvidia.com/v1/chat/completions", headers={"Authorization": f"Bearer {key}"}, timeout=(8, min(VISION_TIMEOUT, left)), json={
                    "model": model, "temperature": 0, "max_tokens": 2500,
                    "chat_template_kwargs": {"thinking": False, "enable_thinking": False},
                    "messages": [{"role": "system", "content": system},
                                 {"role": "user", "content": [{"type": "text", "text": prompt},
                                                              {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + img_b64}}]}]})
            except requests.Timeout:   # the model is overloaded, not the key: the next key would wait just as long
                _log("apply_agent_vision", model, False, t0, len(prompt))
                _VISION_SLOW[model] = time.time()
                break
            except requests.RequestException:
                _log("apply_agent_vision", model, False, t0, len(prompt))
                continue
            if r.status_code >= 500:   # the provider is down for this model (Dec 21-22: "content safety screening is temporarily unavailable"):
                _log("apply_agent_vision", model, False, t0, len(prompt))   # the other keys get the same answer
                print(f"   vision: {model.split('/')[-1]} HTTP {r.status_code} {r.text[:110]}", flush=True)
                _VISION_SLOW[model] = time.time() - 420   # skipped for 3 minutes
                break
            if r.status_code in (401, 403, 404, 410, 429):
                _log("apply_agent_vision", model, False, t0, len(prompt))
                continue
            try:
                body = r.json()
                msg = body["choices"][0]["message"]
                d = _parse_json((msg.get("content") or "") or (msg.get("reasoning_content") or ""))
            except Exception:  # noqa: BLE001
                body, d = {}, None
            _log("apply_agent_vision", model, bool(d), t0, len(prompt), (body or {}).get("usage"))
            if d:
                return d, model
            break   # this model answered but not usefully: the next model, not the next key
    return None, ""


def _gemini_call(system: str, user: str, img_b64: str) -> tuple[dict | None, str]:
    """Google Gemini (free tier, OpenAI-compatible endpoint). Only used when GEMINI_API_KEY is set. Free-tier inputs may be used by Google
    to improve its products: the owner decides whether to set the key."""
    key = os.environ.get("GEMINI_API_KEY", "")
    model = os.environ.get("GEMINI_MODEL", "gemini-flash-lite-latest")
    t0 = time.time()
    try:
        r = requests.post("https://generativelanguage.googleapis.com/v1beta/openai/chat/completions", headers={"Authorization": f"Bearer {key}"},
                          timeout=60, json={"model": model, "temperature": 0, "response_format": {"type": "json_object"},
                                            "messages": [{"role": "system", "content": system},
                                                         {"role": "user", "content": [{"type": "text", "text": user + "\n\nReply with the JSON only."},
                                                                                      {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + img_b64}}]}]})
        body = r.json() if r.status_code == 200 else {}
        d = _parse_json(body["choices"][0]["message"]["content"]) if body else None
    except Exception:  # noqa: BLE001
        body, d = {}, None
    _log("apply_agent_gemini", model, bool(d), t0, len(user), (body or {}).get("usage"))
    return d, model


_MARK_JS = """(boxes) => {
  const root = document.createElement('div'); root.id = '__fp_marks'; root.style.cssText = 'position:fixed;inset:0;pointer-events:none;z-index:2147483647';
  for (const b of boxes) {
    const r = document.createElement('div');
    r.style.cssText = `position:fixed;left:${b.x}px;top:${b.y}px;width:${b.w}px;height:${b.h}px;outline:2px solid #e00;`;
    const t = document.createElement('div'); t.textContent = b.ref;
    t.style.cssText = `position:fixed;left:${Math.max(0, b.x)}px;top:${Math.max(0, b.y - 13)}px;background:#e00;color:#fff;font:bold 11px/13px Arial;padding:0 2px`;
    root.appendChild(r); root.appendChild(t);
  }
  document.documentElement.appendChild(root);
}"""


def _marked_screenshot(page, nodes: list[observe.Node]) -> str:
    """Viewport JPEG with a red ref label on every visible actionable element (set-of-marks keyed by the SAME refs the model acts on)."""
    boxes = []
    vp = page.viewport_size or {"width": 1366, "height": 850}
    for n in nodes:
        if not n.ref or n.role not in observe.ACTIONABLE or n.role == "option" and len(boxes) > 80:
            continue
        try:
            bb = page.locator(f"aria-ref={n.ref}").bounding_box(timeout=600)
        except Exception:  # noqa: BLE001
            bb = None
        if not bb or bb["width"] < 2 or bb["height"] < 2 or bb["y"] > vp["height"] or bb["y"] + bb["height"] < 0:
            continue
        boxes.append({"ref": n.ref, "x": bb["x"], "y": bb["y"], "w": bb["width"], "h": bb["height"]})
        if len(boxes) >= 90:
            break
    try:
        page.evaluate(_MARK_JS, boxes)
        img = page.screenshot(type="jpeg", quality=60, timeout=6000)
    except Exception:  # noqa: BLE001
        img = b""
    finally:
        try:
            page.evaluate("() => { const m = document.getElementById('__fp_marks'); if (m) m.remove(); }")
        except Exception:  # noqa: BLE001
            pass
    return base64.b64encode(img).decode() if img else ""

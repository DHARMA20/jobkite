"""Regression & feature tests for the 2026-12-09 robustness fixes."""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def test_doctor_checks_and_no_secret_leak() -> None:
    from jobkite.core import doctor

    rep = doctor.run_checks(include_network=False)
    assert isinstance(rep["ok"], bool)
    assert "checks" in rep and len(rep["checks"]) >= 6
    names = {c["name"] for c in rep["checks"]}
    assert {"python_deps", "system_power", "extension_manifest", "ai_keys"}.issubset(names)
    text = doctor.format_report(rep)
    assert "JobKite Doctor" in text
    assert "gsk_" not in text and "nvapi-" not in text and "apify_api_" not in text


def test_eyes_consent_vs_info_link() -> None:
    from jobkite.apply import eyes

    marks = [
        {"n": 1, "tag": "input", "type": "checkbox", "text": "I agree to the privacy policy", "q": ""},
        {"n": 2, "tag": "a", "type": "", "text": "Privacy Policy", "q": ""},
        {"n": 3, "tag": "button", "type": "", "text": "Terms of Service", "q": ""},
    ]
    real_ask, real_keys = eyes._ask_model, eyes._keys
    try:
        eyes._keys = lambda: ["fake"]
        eyes._ask_model = lambda *a, **k: {"action": "tick", "box": 1}
        assert eyes.decide({"job": {"title": "t"}, "marks": marks, "image": "x"})["action"] == "tick"

        eyes._ask_model = lambda *a, **k: {"action": "click", "box": 2}
        assert eyes.decide({"job": {"title": "t"}, "marks": marks, "image": "x"})["action"] == "none"

        eyes._ask_model = lambda *a, **k: {"action": "click", "box": 3}
        assert eyes.decide({"job": {"title": "t"}, "marks": marks, "image": "x"})["action"] == "none"
    finally:
        eyes._ask_model, eyes._keys = real_ask, real_keys


def test_apply_site_cdp_helpers() -> None:
    from applybot.engine import Run
    from scripts import apply_site

    # Unused high port must cleanly report False rather than raising
    assert apply_site._cdp_ready(59997) is False
    if sys.platform == "win32":
        chrome = apply_site._find_chrome()
        assert chrome == "" or Path(chrome).exists()
    src = (ROOT / "scripts" / "apply_site.py").read_text(encoding="utf-8")
    for flag in ("--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding", "--disable-background-timer-throttling"):
        assert flag in src

    # _real_pages ignores earlier parked tabs in _foreign_pages
    class _Pg:
        def __init__(self, url):
            self.url = url
        def is_closed(self):
            return False

    old_tab, own_tab = _Pg("https://parked.example/job"), _Pg("https://current.example/form")
    r = Run.__new__(Run)
    r.ctx = type("C", (), {"pages": [old_tab, own_tab]})()
    r._foreign_pages = {old_tab}
    assert r._real_pages() == [own_tab]


def test_cloud_worker_syntax_and_mark_sync() -> None:
    src = (ROOT / "cloud" / "src" / "index.js").read_text(encoding="utf-8")
    assert "editMessageReplyMarkup" in src
    assert "tgEdited" in src
    if shutil.which("node"):
        res = subprocess.run(["node", "--check", str(ROOT / "cloud" / "src" / "index.js")], capture_output=True, text=True)
        assert res.returncode == 0, res.stderr


def test_autoapply_default_indeed_opt_in() -> None:
    from jobkite.apply import autoapply

    prefs = autoapply.load_prefs()
    assert "live_indeed" in prefs
    js = (ROOT / "web" / "js" / "apply.js").read_text(encoding="utf-8")
    assert '["Internshala", "Indeed"]' in js


def test_error_demands_doc_gates() -> None:
    from applybot import brain, plan, tools

    assert plan.error_demands_doc(["Please read the Privacy Notice."], "Privacy Notice.") is True
    assert plan.error_demands_doc([], "Privacy Notice.") is False
    assert plan.error_demands_doc(["Please read the Privacy Notice."], "Delete account") is False

    snap_err = {"buttons": [{"id": "b1", "text": "Privacy Notice.", "disabled": False}], "errors": ["Please read the Privacy Notice."]}
    snap_clean = {"buttons": [{"id": "b1", "text": "Privacy Notice.", "disabled": False}], "errors": []}
    ok_err, _ = brain.validate({"action": "click", "button": "Privacy Notice."}, snap_err, {"history": []})
    ok_clean, _ = brain.validate({"action": "click", "button": "Privacy Notice."}, snap_clean, {"history": []})
    assert ok_err is True and ok_clean is False

    class _DummyRun:
        dry = False
        seen_job = False
        _cur_page_snap = snap_err

    assert tools.gate(_DummyRun(), "Privacy Notice.", {"tag": "a", "text": "Privacy Notice."}, []) is None
    _DummyRun._cur_page_snap = snap_clean
    assert tools.gate(_DummyRun(), "Privacy Notice.", {"tag": "a", "text": "Privacy Notice."}, [])["ok"] is False


def test_tools_fill_rejects_plain_button() -> None:
    from playwright.sync_api import sync_playwright
    from applybot import observe, tools

    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True)
        pg = b.new_page()
        pg.set_content('<html><body><button id="save">Save and Continue</button></body></html>')
        nodes = observe.parse(observe.tree(pg))
        btn = next(n for n in nodes if n.role == "button" and "Save" in n.name)

        class _R:
            page = pg
            profile = {"personal": {"country": "India"}}

        res = tools.fill(_R(), btn.ref, "Asha")
        assert res["ok"] is False and "not a text box" in res["detail"]

        # Native <select multiple> inside a modal must NEVER trigger an Escape that closes the modal before filling another combobox
        pg.set_content('''<html><body>
            <dialog open id="dlg">
              <select multiple><option>Pune</option><option>Mumbai</option></select>
              <input id="cb" role="combobox" aria-autocomplete="list" />
            </dialog>
            <script>document.addEventListener('keydown', e => { if (e.key === 'Escape') document.getElementById('dlg').removeAttribute('open'); });</script>
        </body></html>''')
        n2 = observe.parse(observe.tree(pg))
        cb = next(n for n in n2 if n.role == "combobox")
        tools.fill(_R(), cb.ref, "India")
        assert pg.locator("dialog[open]").count() == 1
        b.close()


def test_agent_school_add_and_ladder() -> None:
    from applybot import agent, observe

    ag = agent.Agent.__new__(agent.Agent)
    ag.run = type("R", (), {"profile": {"education": [
        {"degree": "B.E.", "institution": "GEC"},
        {"degree": "HSC", "level": "Class XII", "institution": "Junior College"},
    ]}})()
    ag.vision_ok = True
    ag.gemini_ok = False
    assert ag._ladder()[:4] == [0, 1, 2, 2]

    nd_btn = observe.Node(role="button", name="Add Another", ref="e614")
    nd_school = observe.Node(role="textbox", name="School or University*", ref="e400")
    assert ag._school_add(nd_btn, [nd_school, nd_btn], label="Education") is True
    assert ag._school_add(nd_btn, [nd_school, nd_btn], label="Work Experience") is False


def test_extension_google_account_no_refresh_loop() -> None:
    if not shutil.which("node"):
        return
    bg = ROOT / "extension" / "background.js"
    res_chk = subprocess.run(["node", "--check", str(bg)], capture_output=True, text=True)
    assert res_chk.returncode == 0, res_chk.stderr

    src = bg.read_text(encoding="utf-8")
    # Extract the Google-account routing block and simulate Google Forms redirecting ?authuser=... -> /u/2/... (stripping authuser)
    start = src.index("const GOOGLE_APP =")
    end = src.index("async function openJobTabRaw")
    snippet = src[start:end]
    harness = f"""
let GOOGLE_ACCOUNT = "me@example.com";
const updates = [];
let onUpdatedCb = null;
const chrome = {{
  tabs: {{
    onCreated: {{ addListener() {{}} }},
    onRemoved: {{ addListener() {{}} }},
    onUpdated: {{ addListener(fn) {{ onUpdatedCb = fn; }} }},
    update(id, opts) {{ updates.push({{ id, url: opts.url }}); return Promise.resolve(); }},
  }},
}};
async function openJobTabRaw(url) {{ return 101; }}
{snippet}
(async () => {{
  const opened = withGoogleAccount("https://docs.google.com/forms/d/e/1FAIpQLAbc/viewform", true);
  if (!opened.includes("authuser=me%40example.com")) throw new Error("expected authuser on open: " + opened);
  // Google redirects to /u/2/ and strips authuser
  await openJobTab("https://docs.google.com/forms/d/e/1FAIpQLAbc/viewform", true);
  onUpdatedCb(101, {{ url: "https://docs.google.com/forms/u/2/d/e/1FAIpQLAbc/viewform" }});
  onUpdatedCb(101, {{ url: "https://docs.google.com/forms/d/e/1FAIpQLAbc/viewform" }});
  if (updates.length !== 0) throw new Error("infinite refresh loop after openJobTab: " + JSON.stringify(updates));

  // Tab opened via shortlink forms.gle -> arrives on /forms/u/0/... -> switched ONCE -> redirects to /u/2/... -> stops
  ourTabs.add(202);
  onUpdatedCb(202, {{ url: "https://docs.google.com/forms/u/0/d/e/1FAIpQLXyz/viewform" }});
  if (updates.length !== 1 || !updates[0].url.includes("authuser=me%40example.com") || updates[0].url.includes("/u/0/")) {{
    throw new Error("expected single rewrite from /u/0/: " + JSON.stringify(updates));
  }}
  onUpdatedCb(202, {{ url: "https://docs.google.com/forms/u/2/d/e/1FAIpQLXyz/viewform" }});
  if (updates.length !== 1) throw new Error("looped after /u/2/ redirect: " + JSON.stringify(updates));
  console.log("ok");
}})();
"""
    res = subprocess.run(["node", "-e", harness], capture_output=True, text=True)
    assert res.returncode == 0 and "ok" in res.stdout, res.stderr + res.stdout

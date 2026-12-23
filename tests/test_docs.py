"""The guides say what is true: one setup prompt everywhere, links and pictures that exist, start scripts that start the same thing."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DOCS = [p for p in ("README.md", "AGENTS.md", "CONTRIBUTING.md", "llms.txt", "extension/README.md", "docs/ARCHITECTURE.md", "docs/DEPLOY.md", "docs/SETUP_WITH_AI.md")]
REPO = "https://github.com/Rugvedrc/jobkite"


def read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8").replace("\r\n", "\n")


def slug(title: str) -> str:
    """The anchor GitHub makes for a heading."""
    return re.sub(r"[^\w\- ]", "", re.sub(r"[`*]", "", title).strip().lower()).replace(" ", "-")


def anchors(text: str) -> set[str]:
    return {slug(m) for m in re.findall(r"^#{1,6} (.+)$", re.sub(r"```.*?```", "", text, flags=re.S), re.M)}


def test_one_setup_prompt():
    """README, the guide and the copy button in the app give the same text."""
    in_app = re.search(r"FP\.SETUP_PROMPT = `(.+?)`;", read("web/js/help.js"), re.S).group(1).replace("${REPO}", REPO)
    for name in ("README.md", "docs/SETUP_WITH_AI.md"):
        assert re.search(r"```text\n(Set up JobKite.+?)\n```", read(name), re.S).group(1) == in_app, name
    assert "docs/SETUP_WITH_AI.md" in in_app and (ROOT / "docs/SETUP_WITH_AI.md").exists()


@pytest.mark.parametrize("name", DOCS)
def test_links_lead_somewhere(name):
    text, here = read(name), (ROOT / name).parent
    for target in re.findall(r"\]\(([^)\s]+)\)", text) + re.findall(r'(?:src|srcset|href)="([^"]+)"', text):
        if target.startswith(("http", "mailto:")):
            m = re.match(re.escape("https://raw.githubusercontent.com/Rugvedrc/jobkite/main/") + r"(\S+)", target)
            assert not m or (ROOT / m.group(1)).exists(), f"{name}: {target}"
            continue
        path, _, anchor = target.partition("#")
        page = here / path if path else ROOT / name
        assert page.exists(), f"{name}: {target}"
        if anchor:
            assert anchor in anchors(page.read_text(encoding="utf-8")), f"{name}: no heading for {target}"


def test_files_the_app_sends_people_to():
    """Links from the app into the README point at headings that exist."""
    have = anchors(read("README.md"))
    for js in (ROOT / "web/js").glob("*.js"):
        for anchor in re.findall(r"(?:jobkite|\$\{REPO\})#([\w-]+)", js.read_text(encoding="utf-8")):
            assert anchor in have, f"{js.name}: #{anchor}"


def test_start_scripts():
    bat, sh = (ROOT / "start.bat").read_bytes(), (ROOT / "start.sh").read_bytes()
    assert b"\r\n" in bat and b"\r" not in sh   # cmd and bash each need their own line endings
    for text in (bat.decode(), sh.decode()):
        assert "(3, 11)" in text and "main.py --open" in text and "installed.txt" in text and "requirements.txt" in text


def test_modules_named_in_the_guides_exist():
    for name in DOCS:
        for mod in re.findall(r"python -m ((?:tests|scripts)\.\w+)", read(name)):
            assert (ROOT / (mod.replace(".", "/") + ".py")).exists(), f"{name}: {mod}"
        for path in re.findall(r"`((?:jobkite|applybot|web|cloud|extension|docs|deploy|scripts|tests)/[\w./-]+\.\w+)`", read(name)):
            if path not in ("cloud/src/config.json", "cloud/wrangler.toml"):   # made on the user's computer
                assert (ROOT / path).exists(), f"{name}: {path}"

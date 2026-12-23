"""Non-destructive system diagnostics (`python main.py --doctor` and `GET /api/doctor`).

Checks dependencies, user profile completeness, key presence (never prints values),
browser/extension readiness, cloud config sync, and disk/cache sizes. The report holds states and versions only (no name, key,
file name or path), so it can be pasted into an AI chat.
"""
from __future__ import annotations

import importlib
import json
import os
import shutil
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]


def _check_pkg(mod: str) -> bool:
    try:
        importlib.import_module(mod)
        return True
    except Exception:  # noqa: BLE001
        return False


def _find_chrome_bin() -> str:
    candidates: list[Path] = []
    if sys.platform == "win32":
        for env_var in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
            base = os.environ.get(env_var)
            if base:
                candidates.append(Path(base) / "Google" / "Chrome" / "Application" / "chrome.exe")
    elif sys.platform == "darwin":
        candidates.append(Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"))
    for cand in candidates:
        if cand.exists():
            return str(cand)
    for name in ("google-chrome", "chromium", "chromium-browser", "chrome"):
        hit = shutil.which(name)
        if hit:
            return hit
    return ""


def _dir_mb(path: Path) -> float:
    total = 0
    if not path.exists():
        return 0.0
    for p in path.rglob("*"):
        if p.is_file():
            try:
                total += p.stat().st_size
            except OSError:
                pass
    return round(total / (1024 * 1024), 2)


def _split_count(raw: str | None) -> int:
    return len([x for x in (raw or "").split(",") if x.strip()])


def run_checks(include_network: bool = False) -> dict[str, Any]:
    """Run all system readiness checks and return a structured report."""
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
    from jobkite.core import power, users

    checks: list[dict[str, str]] = []

    def add(name: str, status: str, detail: str) -> None:
        checks.append({"name": name, "status": status, "detail": detail})

    # 1. Core packages
    req_mods = ("fastapi", "uvicorn", "playwright", "groq", "openai", "fitz", "cryptography", "orjson")
    missing = [m for m in req_mods if not _check_pkg(m)]
    if not missing:
        add("python_deps", "ok", f"Python {sys.version.split()[0]}, all core packages importable")
    else:
        add("python_deps", "fail" if any(m in ("fastapi", "uvicorn", "playwright") for m in missing) else "warn",
            f"missing packages: {', '.join(missing)}")

    # 2. Power switch & disk/cache size
    pwr = power.is_on()
    add("system_power", "ok" if pwr else "warn", "ON" if pwr else "PAUSED (logs/power.json: fetching, AI check & apply are paused)")
    free_gb = round(shutil.disk_usage(ROOT).free / (1024 ** 3), 2)
    add("disk_free", "ok" if free_gb >= 2.0 else "warn", f"{free_gb} GB free on workspace drive")

    # 3. Chrome + Playwright + Extension manifest
    chrome = _find_chrome_bin()
    add("chrome_binary", "ok" if chrome else "warn", "found" if chrome else "Chrome executable not found in standard paths")
    try:
        manifest = json.loads((ROOT / "extension" / "manifest.json").read_text(encoding="utf-8"))
        add("extension_manifest", "ok", f"v{manifest.get('version', '?')}")
    except (OSError, ValueError) as exc:
        add("extension_manifest", "fail", f"unreadable manifest.json: {exc}")

    # 4. User / profile / resume / cache footprint
    uid = users.current() or users.owner_id()
    if not uid:
        add("user_account", "warn", "No user account found in users/; start app once to create owner")
    else:
        ud = users.USERS_DIR / uid
        me_path = ud / "me.json"
        prof_path = ud / "applicant_profile.json"
        prof: dict[str, Any] = {}
        for p in (me_path, prof_path):
            if p.exists():
                try:
                    prof = json.loads(p.read_text(encoding="utf-8"))
                    break
                except (OSError, ValueError):
                    pass
        personal = prof.get("personal") or {}
        gaps = [k for k in ("first_name", "last_name", "email", "phone", "city") if not str(personal.get(k) or "").strip()]
        resume = (ud / str(prof.get("resume_file") or "resume.pdf")).exists() or any("resume" in p.name.lower() for p in ud.glob("*.pdf"))
        if gaps or not resume:
            msg = []
            if gaps:
                msg.append(f"missing personal fields: {', '.join(gaps)}")
            if not resume:
                msg.append("no resume yet")
            add("profile_and_resume", "warn", "; ".join(msg))
        else:
            add("profile_and_resume", "ok", "profile complete, resume saved")   # no names: people paste this report into an AI chat

        jobs_mb = round((ud / "jobs_cache.json").stat().st_size / (1024 * 1024), 2) if (ud / "jobs_cache.json").exists() else 0.0
        verdicts_mb = round((ud / "llm_verdicts.json").stat().st_size / (1024 * 1024), 2) if (ud / "llm_verdicts.json").exists() else 0.0
        add("local_cache_size", "ok" if jobs_mb < 120 else "warn", f"jobs_cache={jobs_mb} MB, llm_verdicts={verdicts_mb} MB, logs={_dir_mb(ROOT / 'logs')} MB")
        cdp_dir = ud / "chrome_profile"
        add("runner_chrome_profile", "ok" if cdp_dir.exists() else "warn",
            f"{'present' if cdp_dir.exists() else 'not initialized yet'} ({_dir_mb(cdp_dir)} MB)")

    # 5. Keys & cloud config presence (counts only — never print secrets)
    groq_n = _split_count(os.getenv("GROQ_API_KEY")) + sum(1 for i in range(1, 21) if (os.getenv(f"GROQ_API_KEY{i}") or "").strip())
    nv_n = _split_count(os.getenv("NVIDIA_API_KEY")) + sum(1 for i in range(1, 10) if (os.getenv(f"NVIDIA_API_KEY{i}") or "").strip())
    apify_n = _split_count(os.getenv("APIFY_API_KEY")) + sum(1 for i in range(1, 10) if (os.getenv(f"APIFY_API_KEY{i}") or "").strip())
    tg_ok = bool(os.getenv("TELEGRAM_BOT_TOKEN"))
    gmail_ok = bool(os.getenv("GMAIL_APP_PASSWORD"))
    local_ai = bool((os.getenv("LOCAL_AI_URL") or "").strip())
    if uid:
        if not users.current() and users.local_mode():
            try:
                users.session_user(users.local_token())
            except Exception:  # noqa: BLE001
                pass
        tok = users.set_current(uid)
        try:
            groq_n = max(groq_n, _split_count(users.key("GROQ_API_KEY")))
            nv_n = max(nv_n, _split_count(users.key("NVIDIA_API_KEY")))
            apify_n = max(apify_n, _split_count(users.key("APIFY_API_KEY")))
            local_ai = local_ai or bool(users.key("LOCAL_AI_URL"))
            tg_ok = tg_ok or bool(users.key("TELEGRAM_BOT_TOKEN"))
            gmail_ok = gmail_ok or bool(users.key("GMAIL_APP_PASSWORD"))
        finally:
            users._current.reset(tok)
    add("ai_keys", "ok" if (groq_n or nv_n or local_ai) else "fail", f"Groq keys={groq_n}, NVIDIA keys={nv_n}, AI on this computer={'yes' if local_ai else 'no'}, Apify keys={apify_n}")
    add("messaging_keys", "ok" if (tg_ok and gmail_ok) else "warn", f"Telegram={'set' if tg_ok else 'missing'}, Gmail app pw={'set' if gmail_ok else 'missing'}")

    cloud_url = (os.getenv("FP_CLOUD_URL") or "").strip().rstrip("/")
    cloud_cfg = ROOT / "cloud" / "src" / "config.json"
    if cloud_url:
        add("cloud_config", "ok" if cloud_cfg.exists() else "warn",
            f"FP_CLOUD_URL set; cloud/src/config.json {'present' if cloud_cfg.exists() else 'missing (run python cloud/deploy.py --config)'}")
    else:
        add("cloud_config", "warn", "FP_CLOUD_URL not set (running local-only mode)")

    if include_network and cloud_url:
        try:
            import requests

            r = requests.get(f"{cloud_url}/api/health", timeout=4)
            add("cloud_health", "ok" if r.ok else "warn", f"HTTP {r.status_code}")
        except Exception as exc:  # noqa: BLE001
            add("cloud_health", "warn", f"unreachable: {str(exc)[:80]}")

    counts = {s: sum(1 for c in checks if c["status"] == s) for s in ("ok", "warn", "fail")}
    return {"ok": counts["fail"] == 0, "summary": counts, "checks": checks}


def format_report(report: dict[str, Any]) -> str:
    tag = {"ok": "[OK]  ", "warn": "[WARN]", "fail": "[FAIL]"}
    lines = ["JobKite Doctor", "=" * 40]
    for c in report.get("checks") or []:
        lines.append(f"{tag.get(c['status'], '[?]   ')} {c['name']}: {c['detail']}")
    s = report.get("summary") or {}
    lines.append("-" * 40)
    lines.append(f"Summary: {s.get('ok', 0)} ok, {s.get('warn', 0)} warn, {s.get('fail', 0)} fail")
    return "\n".join(lines)

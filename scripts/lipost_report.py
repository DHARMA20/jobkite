"""LinkedIn post search quality, per query: how many posts arrive, how fresh they are, how many carry a contact, and how
many the AI approved. Reads users/<id>/li_posts_log.jsonl (written by every /api/lipost/ingest) + the AI verdicts.

    python -m scripts.lipost_report [--hours 48] [--samples]
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from jobkite.core import users


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hours", type=float, default=48)
    ap.add_argument("--samples", action="store_true", help="show the first words of rejected posts per query")
    a = ap.parse_args()

    from jobkite import server
    from jobkite.jobs import apify_jobs, llm_filter

    users.session_user(users.local_token())
    since = datetime.now(timezone.utc) - timedelta(hours=a.hours)
    rows: dict[tuple[str, str], dict] = {}
    try:
        lines = users.path("li_posts_log.jsonl").read_text(encoding="utf-8").splitlines()
    except OSError:
        print("no li_posts_log.jsonl yet: press Read posts first")
        return
    for ln in lines:
        try:
            r = json.loads(ln)
        except ValueError:
            continue
        if datetime.fromisoformat(r["t"]) < since:
            continue
        rows[(r["query"], r["key"])] = r          # the same post read twice by one query counts once

    jobs = {j.get("id"): j for j in ((apify_jobs.load_cache() or {}).get("jobs") or []) if j.get("source") == "LinkedIn Post"}
    verdict: dict[str, str] = {}
    for jid, j in jobs.items():
        v = llm_filter.cached_verdict(server._normalize_job(j)) or {}
        verdict[jid] = "keep" if v.get("decision") == "keep" or v.get("keep") is True else ("reject" if v else "unrated")

    per: dict[str, dict] = defaultdict(lambda: {"posts": 0, "contact": 0, "job": 0, "keep": 0, "unrated": 0, "ages": [],
                                                 "out": defaultdict(int), "kept": [], "rej": []})
    keys_by_q: dict[str, set] = defaultdict(set)
    for (q, key), r in rows.items():
        s = per[q]
        s["posts"] += 1
        keys_by_q[q].add(key)
        if r.get("minutes") is not None:
            s["ages"].append(r["minutes"])
        s["contact"] += bool(r.get("email") or r.get("phone"))
        s["out"][r["out"]] += 1
        if r["out"] == "job":
            s["job"] += 1
            v = verdict.get(r.get("id"), "unrated")
            s["keep"] += v == "keep"
            s["unrated"] += v == "unrated"
            j = jobs.get(r.get("id")) or {}
            (s["kept"] if v == "keep" else s["rej"]).append(f"{(j.get('title') or r['head'])[:60]}")

    print(f"LinkedIn post searches, last {a.hours:.0f} h ({len(rows)} query x post rows)\n")
    print("newest/oldest = age of the newest and oldest post a search reached (oldest < time since the last read = gap)\n")
    print(f"{'posts':>5} {'newest':>7} {'oldest':>7} {'contact':>7} {'jobs':>4} {'AI ok':>5} {'unique':>6}  query")

    def age(m: float | None) -> str:
        return "-" if m is None else f"{m:.0f}m" if m < 60 else f"{m / 60:.0f}h"

    for q, s in sorted(per.items(), key=lambda kv: (-kv[1]["keep"], -kv[1]["job"])):
        others = set().union(*(keys_by_q[o] for o in keys_by_q if o != q)) if len(keys_by_q) > 1 else set()
        unique = len(keys_by_q[q] - others)
        lo, hi = (min(s["ages"]), max(s["ages"])) if s["ages"] else (None, None)
        print(f"{s['posts']:>5} {age(lo):>7} {age(hi):>7} {s['contact']:>7} {s['job']:>4} {s['keep']:>5} {unique:>6}  {q}"
              + (f"  ({s['unrated']} not rated yet)" if s["unrated"] else ""))
        if a.samples:
            for t in s["kept"]:
                print(f"        + {t}")
            for t in s["rej"][:6]:
                print(f"        - {t}")


if __name__ == "__main__":
    main()

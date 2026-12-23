"""Jobs you kept while reviewing, to apply to next. One small file per user: {uid: when}."""
from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from typing import Iterable

from jobkite.core import users

_lock = threading.Lock()


def load() -> dict[str, str]:
    try:
        data = json.loads(users.path("shortlist.json").read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def mark(uids: Iterable[str], on: bool) -> int:
    """Keep or drop these jobs. A job kept twice keeps its first time (the list stays in the order you made it)."""
    with _lock:
        store, now, n = load(), datetime.now(timezone.utc).isoformat(), 0
        for uid in uids:
            if on and uid not in store:
                store[uid] = now
                n += 1
            elif not on and store.pop(uid, None):
                n += 1
        if n:
            users.write_atomic(users.path("shortlist.json"), json.dumps(store, indent=1))
        return n

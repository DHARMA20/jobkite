"""Where is a quiet run? The runner prints a line for every step; when it has printed nothing for a while this thread prints the Python stack of
the code that is running, INCLUDING the greenlets Playwright's sync API parks (sys._current_frames shows only its event loop). It never stops
anything: site_apply decides that. Dec 22: 10 runs were killed as "went silent" and nothing showed what they were doing."""
from __future__ import annotations

import gc
import os
import sys
import threading
import time
import traceback

QUIET_S = float(os.environ.get("APPLYBOT_QUIET_S", "75"))
_last = [time.time()]
_done = [False]


def finished() -> None:
    """The result is out; a window kept open for you is not a stall."""
    _done[0] = True


def beat() -> None:
    _last[0] = time.time()


def where(limit: int = 6) -> str:
    """The deepest frames of OUR code (applybot / scripts / jobkite), one short line."""
    stacks = [traceback.extract_stack(f) for tid, f in sys._current_frames().items() if tid != threading.get_ident()]
    try:
        import greenlet

        for g in gc.get_objects():
            if isinstance(g, greenlet.greenlet) and g.gr_frame is not None:
                stacks.append(traceback.extract_stack(g.gr_frame))
    except Exception:  # noqa: BLE001
        pass
    best: list[str] = []
    for st in stacks:
        ours = [f"{os.path.basename(f.filename)}:{f.lineno} {f.name}" for f in st
                if any(p in f.filename.replace("\\", "/") for p in ("/applybot/", "/jobkite/")) and "stall.py" not in f.filename]
        if len(ours) > len(best):
            best = ours
    return " > ".join(best[-limit:])


def watch() -> None:
    def loop() -> None:
        while True:
            time.sleep(5)
            if _done[0]:
                return
            quiet = time.time() - _last[0]
            if quiet >= QUIET_S:
                try:   # plain stdout, NOT a beat for the app's idle rule: it starts with "STALL"
                    print(f"STALL {quiet:.0f}s quiet at: {where()}", flush=True)
                except Exception:  # noqa: BLE001
                    pass
                _last[0] = time.time() - QUIET_S + 45   # again in 45 s
    threading.Thread(target=loop, daemon=True).start()

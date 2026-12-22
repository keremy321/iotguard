"""Small process-control helpers shared by the long-running testbed programs.

A *stop file* is the portable way to ask a background process for a clean shutdown on Windows
(where sending Ctrl+C to a process in another console is unreliable): the process polls for the
file and, when it appears, runs its normal shutdown path (the monitor, for example, closes open
incidents and publishes the retained "offline (shutdown)" alarm state).
"""

from __future__ import annotations

import threading
import time
from pathlib import Path


def watch_stop_file(path: str | Path | None, stop: threading.Event, poll_s: float = 0.5) -> threading.Thread | None:
    """Set `stop` once `path` exists. Returns the daemon watcher thread (None when no path)."""
    if not path:
        return None
    p = Path(path)

    def run():
        while not stop.is_set():
            if p.exists():
                stop.set()
                return
            stop.wait(poll_s)

    th = threading.Thread(target=run, name="stop-file-watch", daemon=True)
    th.start()
    return th


def run_until_stopped(stop: threading.Event, duration_s: float = 0.0, tick_s: float = 5.0, on_tick=None) -> None:
    """Block until `stop` is set, `duration_s` elapsed (0 = no limit) or Ctrl+C; calls on_tick periodically."""
    t0 = time.monotonic()
    try:
        while not stop.is_set():
            left = duration_s - (time.monotonic() - t0) if duration_s else tick_s
            if left <= 0:
                break
            if stop.wait(min(tick_s, left)):
                break
            if on_tick:
                on_tick()
    except KeyboardInterrupt:
        pass

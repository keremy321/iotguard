"""Per-device sliding-window features (pure functions; shared by the live monitor and offline replay).

A window for device d ending at t_end contains the device's feature-eligible messages with
receive time in (t_end - window_s, t_end]. Window ends are aligned to multiples of step_s.

Features (edge cases are defined so every window yields finite numbers):
    message_count            n
    total_payload_bytes      sum of payload sizes
    mean_payload             mean payload size                         (0 if n == 0)
    std_payload              population std of payload sizes           (0 if n < 2)
    mean_iat                 mean inter-arrival time within the window (window_s if n < 2)
    std_iat                  population std of inter-arrival times     (0 if n < 3)
    unique_topics            number of distinct topics
    unexpected_topic_ratio   share of messages on non-allowlisted topics (0 if n == 0)
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

FEATURE_NAMES = (
    "message_count", "total_payload_bytes", "mean_payload", "std_payload",
    "mean_iat", "std_iat", "unique_topics", "unexpected_topic_ratio",
)


@dataclass(frozen=True)
class Msg:
    t: float          # monitor receive time (s, epoch)
    topic: str
    size: int         # payload bytes
    allowed: bool     # topic is on the device's allowlist


def _mean_std(xs: Sequence[float]) -> tuple[float, float]:
    n = len(xs)
    m = math.fsum(xs) / n
    var = math.fsum((x - m) ** 2 for x in xs) / n
    return m, math.sqrt(var)


def window_features(msgs: Sequence[Msg], window_s: float) -> dict[str, float]:
    """Features of one device's messages inside one window (msgs must already be filtered)."""
    n = len(msgs)
    if n == 0:
        return {"message_count": 0.0, "total_payload_bytes": 0.0, "mean_payload": 0.0, "std_payload": 0.0,
                "mean_iat": float(window_s), "std_iat": 0.0, "unique_topics": 0.0,
                "unexpected_topic_ratio": 0.0}
    sizes = [float(m.size) for m in msgs]
    times = sorted(m.t for m in msgs)
    mean_p, std_p = _mean_std(sizes) if n >= 2 else (sizes[0], 0.0)
    if n >= 2:
        iats = [b - a for a, b in zip(times, times[1:])]
        mean_i = math.fsum(iats) / len(iats)
        std_i = _mean_std(iats)[1] if n >= 3 else 0.0
    else:
        mean_i, std_i = float(window_s), 0.0
    return {
        "message_count": float(n),
        "total_payload_bytes": math.fsum(sizes),
        "mean_payload": mean_p,
        "std_payload": std_p,
        "mean_iat": mean_i,
        "std_iat": std_i,
        "unique_topics": float(len({m.topic for m in msgs})),
        "unexpected_topic_ratio": sum(1 for m in msgs if not m.allowed) / n,
    }


def align_down(t: float, step_s: float) -> float:
    return math.floor(t / step_s) * step_s


def window_ends(t_start: float, t_stop: float, step_s: float) -> list[float]:
    """Aligned window ends e with t_start <= e <= t_stop (rounded to avoid float drift)."""
    first = math.ceil(t_start / step_s)
    last = math.floor(t_stop / step_s)
    return [round(k * step_s, 6) for k in range(first, last + 1)]


def in_window(msgs: Iterable[Msg], t_end: float, window_s: float) -> list[Msg]:
    lo = t_end - window_s
    return [m for m in msgs if lo < m.t <= t_end]


def compute_windows(messages: dict[str, list[Msg]], first_seen: dict[str, float], ends: Iterable[float],
                    window_s: float) -> list[dict]:
    """Offline replay: features for every device (once first seen) at every window end."""
    rows = []
    sorted_msgs = {d: sorted(ms, key=lambda m: m.t) for d, ms in messages.items()}
    for t_end in ends:
        for device in sorted(sorted_msgs):
            if first_seen[device] > t_end:
                continue
            feats = window_features(in_window(sorted_msgs[device], t_end, window_s), window_s)
            rows.append({"device_id": device, "t_end": t_end, **feats})
    return rows

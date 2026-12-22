"""MQTT topic schema and attribution.

    iotguard/dev/<device_id>/<suffix>       device traffic (features are computed from this)
    iotguard/control/<device_id>/scenario   ground-truth scenario start/end (NEVER a feature input)
    iotguard/alarm/state                    alarm state published by the monitor (NEVER a feature input)
    anything else                           attributed to the pseudo-device "unattributed"

Attribution trusts the topic (subscriber-level monitoring cannot see client identities).
"""

from __future__ import annotations

from dataclasses import dataclass

UNATTRIBUTED = "unattributed"

KIND_DEVICE = "device"
KIND_CONTROL = "control"
KIND_ALARM = "alarm"
KIND_UNATTRIBUTED = "unattributed"

FEATURE_KINDS = frozenset({KIND_DEVICE, KIND_UNATTRIBUTED})


@dataclass(frozen=True)
class TopicSchema:
    device_prefix: str = "iotguard/dev"
    control_prefix: str = "iotguard/control"
    alarm_topic: str = "iotguard/alarm/state"
    allowed_suffixes: tuple[str, ...] = ("telemetry", "status")

    @classmethod
    def from_config(cls, cfg: dict) -> "TopicSchema":
        t = cfg["topics"]
        return cls(t["device_prefix"].rstrip("/"), t["control_prefix"].rstrip("/"), t["alarm_topic"],
                   tuple(t["allowed_suffixes"]))

    # ---- builders ----
    def device_topic(self, device_id: str, suffix: str) -> str:
        return f"{self.device_prefix}/{device_id}/{suffix}"

    def control_topic(self, device_id: str) -> str:
        return f"{self.control_prefix}/{device_id}/scenario"

    # ---- parsing ----
    def parse(self, topic: str) -> tuple[str, str | None, str]:
        """Return (kind, device_id, suffix)."""
        if topic == self.alarm_topic or topic.startswith(self.alarm_topic.rsplit("/", 1)[0] + "/"):
            return KIND_ALARM, None, ""
        for prefix, kind in ((self.control_prefix, KIND_CONTROL), (self.device_prefix, KIND_DEVICE)):
            if topic.startswith(prefix + "/"):
                rest = topic[len(prefix) + 1:]
                device, _, suffix = rest.partition("/")
                if device:
                    return kind, device, suffix
        return KIND_UNATTRIBUTED, UNATTRIBUTED, topic

    def is_allowed(self, topic: str) -> bool:
        kind, _, suffix = self.parse(topic)
        return kind == KIND_DEVICE and suffix in self.allowed_suffixes

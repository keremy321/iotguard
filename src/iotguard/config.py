"""Configuration loading (TOML, stdlib only) and project path helpers."""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _merge(base: dict, over: dict) -> dict:
    out = dict(base)
    for k, v in over.items():
        out[k] = _merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def load_config(path: str | Path, _depth: int = 0) -> dict[str, Any]:
    """Load a TOML config file. Relative paths are resolved against the project root.

    A file may start with `include = "other.toml"` (relative to its own folder): the other file is
    loaded first and this file's tables override it key by key (used by configs/testbed.hw.toml)."""
    p = Path(path)
    if not p.is_absolute():
        p = PROJECT_ROOT / p
    with p.open("rb") as fh:
        cfg = tomllib.load(fh)
    inc = cfg.pop("include", None)
    if inc:
        if _depth > 3:
            raise ValueError("config include nesting too deep")
        base = load_config(p.parent / inc, _depth + 1)
        base.pop("_config_path", None)
        cfg = _merge(base, cfg)
    cfg["_config_path"] = str(p)
    return cfg


def project_path(rel: str | Path) -> Path:
    """Resolve a path relative to the project root (absolute paths are returned unchanged)."""
    p = Path(rel)
    return p if p.is_absolute() else PROJECT_ROOT / p

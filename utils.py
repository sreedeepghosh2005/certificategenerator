"""Shared helpers."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable

INVALID_FN = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def safe_filename(name: str, replacement: str = "_") -> str:
    """Replace filesystem-invalid characters and trim."""
    cleaned = INVALID_FN.sub(replacement, name).strip().strip(".")
    return cleaned or "certificate"


def ensure_dir(path: str | Path) -> Path:
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def dedupe_preserve(items: Iterable[str]) -> list[str]:
    seen = set()
    out = []
    for x in items:
        if x in seen:
            continue
        seen.add(x)
        out.append(x)
    return out


def format_eta(seconds: float) -> str:
    if seconds < 0 or seconds != seconds:
        return "--:--"
    m, s = divmod(int(seconds), 60)
    h, m = divmod(m, 60)
    if h:
        return f"{h:02d}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"

"""Persist app settings to JSON."""
from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Dict, List, Optional

DEFAULT_PATH = Path(__file__).parent / "settings.json"


@dataclass
class FieldConfig:
    """One text field mapped to an Excel column."""
    column: str
    x: int = 0
    y: int = 0
    font_name: str = ""
    font_path: str = ""
    font_size: int = 72
    color: List[int] = field(default_factory=lambda: [20, 20, 80])
    alignment: str = "center"  # left | center | right
    min_size: int = 28
    max_size: int = 90


@dataclass
class AppSettings:
    template_path: str = ""
    excel_path: str = ""
    output_folder: str = ""
    output_format: str = "PNG"  # PNG | PDF | Both
    theme: str = "dark"
    last_folder: str = ""
    fields: List[FieldConfig] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        return d

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "AppSettings":
        raw_fields = d.get("fields", []) or []
        fields = [FieldConfig(**f) for f in raw_fields]
        d = {k: v for k, v in d.items() if k != "fields"}
        return cls(fields=fields, **d)


def load_settings(path: Optional[Path] = None) -> AppSettings:
    p = Path(path or DEFAULT_PATH)
    if not p.exists():
        return AppSettings()
    try:
        with p.open("r", encoding="utf-8") as f:
            return AppSettings.from_dict(json.load(f))
    except Exception:
        return AppSettings()


def save_settings(s: AppSettings, path: Optional[Path] = None) -> None:
    p = Path(path or DEFAULT_PATH)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8") as f:
        json.dump(s.to_dict(), f, indent=2, ensure_ascii=False)

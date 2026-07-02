"""System font discovery utilities."""
from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Dict, List

from PIL import ImageFont


def _font_dirs() -> List[Path]:
    dirs: List[Path] = []
    if sys.platform.startswith("win"):
        win = os.environ.get("WINDIR", "C:/Windows")
        dirs.append(Path(win) / "Fonts")
        local = os.environ.get("LOCALAPPDATA")
        if local:
            dirs.append(Path(local) / "Microsoft/Windows/Fonts")
    elif sys.platform == "darwin":
        dirs += [Path("/Library/Fonts"), Path("/System/Library/Fonts"),
                 Path.home() / "Library/Fonts"]
    else:
        dirs += [Path("/usr/share/fonts"), Path("/usr/local/share/fonts"),
                 Path.home() / ".fonts", Path.home() / ".local/share/fonts"]
    return [d for d in dirs if d.exists()]


def list_system_fonts() -> Dict[str, str]:
    """Return {display_name: absolute_font_path} for installed .ttf/.otf fonts."""
    fonts: Dict[str, str] = {}
    exts = {".ttf", ".otf", ".ttc"}
    for d in _font_dirs():
        for root, _, files in os.walk(d):
            for f in files:
                if Path(f).suffix.lower() in exts:
                    path = Path(root) / f
                    name = path.stem
                    fonts[name] = str(path)
    if not fonts:
        fonts["default"] = ""
    return dict(sorted(fonts.items(), key=lambda x: x[0].lower()))


def load_font(path: str, size: int) -> ImageFont.FreeTypeFont:
    """Load a TrueType font; fall back to default if missing."""
    try:
        if path and os.path.exists(path):
            return ImageFont.truetype(path, size=size)
    except Exception:
        pass
    return ImageFont.load_default()

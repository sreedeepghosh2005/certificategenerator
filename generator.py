"""Certificate rendering + batch generation with threading."""
from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Callable, List, Optional

import pandas as pd
from PIL import Image, ImageDraw

from fonts import load_font
from settings import AppSettings, FieldConfig
from utils import ensure_dir, safe_filename


def _fit_font(draw: ImageDraw.ImageDraw, text: str, cfg: FieldConfig,
              max_width: int) -> tuple:
    """Shrink font until text fits within max_width. Returns (font, size)."""
    size = cfg.font_size
    while size >= cfg.min_size:
        font = load_font(cfg.font_path, size)
        bbox = draw.textbbox((0, 0), text, font=font)
        if (bbox[2] - bbox[0]) <= max_width:
            return font, size
        size -= 2
    return load_font(cfg.font_path, cfg.min_size), cfg.min_size


def render_certificate(template_path: str, row: dict,
                        fields: List[FieldConfig]) -> Image.Image:
    """Render a single certificate image (RGB)."""
    img = Image.open(template_path).convert("RGB")
    draw = ImageDraw.Draw(img)
    W, _ = img.size

    for cfg in fields:
        text = str(row.get(cfg.column, "")).strip()
        if not text:
            continue
        # Available horizontal space based on alignment/anchor
        if cfg.alignment == "center":
            max_w = min(cfg.x, W - cfg.x) * 2 - 20
        elif cfg.alignment == "right":
            max_w = cfg.x - 10
        else:
            max_w = W - cfg.x - 10
        max_w = max(max_w, 100)

        font, _ = _fit_font(draw, text, cfg, max_w)
        color = tuple(cfg.color)
        anchor = {"left": "la", "center": "ma", "right": "ra"}.get(
            cfg.alignment, "ma")
        draw.text((cfg.x, cfg.y), text, font=font, fill=color, anchor=anchor)
    return img


def save_certificate(img: Image.Image, out_dir: Path, filename: str,
                     fmt: str) -> List[Path]:
    """Save image as PNG, PDF, or both. Returns list of written paths."""
    written: List[Path] = []
    base = out_dir / filename
    if fmt in ("PNG", "Both"):
        p = base.with_suffix(".png")
        img.save(p, "PNG", dpi=(300, 300), compress_level=1)
        written.append(p)
    if fmt in ("PDF", "Both"):
        p = base.with_suffix(".pdf")
        img.save(p, "PDF", resolution=300.0)
        written.append(p)
    return written


class BatchGenerator:
    """Threaded certificate batch generator."""

    def __init__(self, settings: AppSettings, df: pd.DataFrame,
                 name_column: Optional[str] = None,
                 workers: int = 4) -> None:
        self.settings = settings
        self.df = df
        self.name_column = name_column or (
            settings.fields[0].column if settings.fields else df.columns[0])
        self.workers = max(1, workers)
        self._cancel = threading.Event()

    def cancel(self) -> None:
        self._cancel.set()

    def is_cancelled(self) -> bool:
        return self._cancel.is_set()

    def _process_row(self, idx: int, row: dict, out_dir: Path,
                     seen: set, lock: threading.Lock) -> Optional[str]:
        if self._cancel.is_set():
            return None
        name = str(row.get(self.name_column, f"row_{idx}")).strip() or f"row_{idx}"
        filename = safe_filename(name.replace(" ", "_"))
        with lock:
            if filename in seen:
                return None  # skip duplicates
            seen.add(filename)
        img = render_certificate(self.settings.template_path, row,
                                  self.settings.fields)
        save_certificate(img, out_dir, filename, self.settings.output_format)
        return filename

    def run(self, progress_cb: Callable[[int, int, float, str], None]) -> int:
        """Generate certificates. progress_cb(done, total, eta_seconds, current)."""
        out_dir = ensure_dir(self.settings.output_folder or "Output")
        total = len(self.df)
        done = 0
        seen: set = set()
        lock = threading.Lock()
        start = time.time()

        with ThreadPoolExecutor(max_workers=self.workers) as pool:
            futures = {
                pool.submit(self._process_row, i, r.to_dict(), out_dir,
                            seen, lock): i
                for i, r in self.df.iterrows()
            }
            for fut in as_completed(futures):
                if self._cancel.is_set():
                    for f in futures:
                        f.cancel()
                    break
                try:
                    name = fut.result() or ""
                except Exception as e:
                    name = f"error: {e}"
                done += 1
                elapsed = time.time() - start
                eta = (elapsed / done) * (total - done) if done else 0
                progress_cb(done, total, eta, name)
        return done

"""Interactive preview window: click to place, drag, scroll to resize."""
from __future__ import annotations

import tkinter as tk
from tkinter import colorchooser, ttk
from typing import Callable, Dict, List, Optional

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageTk

from fonts import load_font, list_system_fonts
from settings import FieldConfig


class PreviewWindow(ctk.CTkToplevel):
    """Preview + interactive field placement."""

    def __init__(self, master, template_path: str, columns: List[str],
                 fields: List[FieldConfig], sample_row: Dict[str, str],
                 on_save: Callable[[List[FieldConfig]], None]) -> None:
        super().__init__(master)
        self.title("Certificate Preview - Click to place fields")
        self.geometry("1200x800")

        self.template_path = template_path
        self.columns = columns
        self.fields: List[FieldConfig] = [FieldConfig(**f.__dict__) for f in fields]
        self.sample_row = sample_row
        self.on_save = on_save
        self.system_fonts = list_system_fonts()
        self.font_names = list(self.system_fonts.keys())

        self.original = Image.open(template_path).convert("RGB")
        self.zoom = 1.0
        self._fit_zoom()

        self.active_field_idx: Optional[int] = 0 if self.fields else None
        self._drag_start: Optional[tuple] = None
        self._show_guides = tk.BooleanVar(value=True)

        self._build_ui()
        self._render()

    # ---------- layout ----------
    def _fit_zoom(self) -> None:
        w, h = self.original.size
        max_w, max_h = 900, 700
        self.zoom = min(max_w / w, max_h / h, 1.0)

    def _build_ui(self) -> None:
        side = ctk.CTkFrame(self, width=280)
        side.pack(side="right", fill="y", padx=8, pady=8)

        ctk.CTkLabel(side, text="Fields", font=("Segoe UI", 14, "bold")).pack(pady=6)

        self.field_list = tk.Listbox(side, height=8, bg="#1e1e1e", fg="white",
                                      selectbackground="#3b82f6")
        self.field_list.pack(fill="x", padx=8)
        self.field_list.bind("<<ListboxSelect>>", self._on_select_field)

        row = ctk.CTkFrame(side, fg_color="transparent")
        row.pack(fill="x", padx=8, pady=6)
        self.column_var = tk.StringVar(value=self.columns[0] if self.columns else "")
        ctk.CTkOptionMenu(row, values=self.columns or [""],
                           variable=self.column_var, width=160).pack(side="left")
        ctk.CTkButton(row, text="+ Add", width=70,
                       command=self._add_field).pack(side="right")
        ctk.CTkButton(side, text="Remove selected",
                       command=self._remove_field).pack(fill="x", padx=8)

        ctk.CTkLabel(side, text="Font").pack(pady=(12, 2))
        self.font_var = tk.StringVar(value=self.font_names[0] if self.font_names else "")
        ctk.CTkOptionMenu(side, values=self.font_names or [""],
                           variable=self.font_var,
                           command=lambda _: self._apply_font()).pack(fill="x", padx=8)

        ctk.CTkLabel(side, text="Size").pack(pady=(8, 2))
        self.size_var = tk.IntVar(value=72)
        self.size_slider = ctk.CTkSlider(side, from_=20, to=200,
                                          variable=self.size_var,
                                          command=lambda _: self._apply_size())
        self.size_slider.pack(fill="x", padx=8)

        ctk.CTkButton(side, text="Pick Color",
                       command=self._pick_color).pack(fill="x", padx=8, pady=6)

        ctk.CTkLabel(side, text="Alignment").pack(pady=(8, 2))
        self.align_var = tk.StringVar(value="center")
        ctk.CTkOptionMenu(side, values=["left", "center", "right"],
                           variable=self.align_var,
                           command=lambda _: self._apply_align()).pack(fill="x", padx=8)

        ctk.CTkCheckBox(side, text="Show guides", variable=self._show_guides,
                         command=self._render).pack(pady=6)

        zoom_row = ctk.CTkFrame(side, fg_color="transparent")
        zoom_row.pack(fill="x", padx=8, pady=6)
        ctk.CTkButton(zoom_row, text="-", width=40,
                       command=lambda: self._zoom_by(0.9)).pack(side="left")
        self.zoom_label = ctk.CTkLabel(zoom_row, text="100%")
        self.zoom_label.pack(side="left", expand=True)
        ctk.CTkButton(zoom_row, text="+", width=40,
                       command=lambda: self._zoom_by(1.1)).pack(side="right")

        self.coord_label = ctk.CTkLabel(side, text="X: 0   Y: 0")
        self.coord_label.pack(pady=4)

        ctk.CTkButton(side, text="Save Positions",
                       fg_color="#16a34a", hover_color="#15803d",
                       command=self._save).pack(fill="x", padx=8, pady=(12, 4))
        ctk.CTkButton(side, text="Close",
                       command=self.destroy).pack(fill="x", padx=8)

        # Canvas
        canvas_frame = ctk.CTkFrame(self)
        canvas_frame.pack(side="left", fill="both", expand=True, padx=8, pady=8)
        self.canvas = tk.Canvas(canvas_frame, bg="#111", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Button-1>", self._on_click)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<MouseWheel>", self._on_wheel)
        self.canvas.bind("<Button-4>", lambda e: self._wheel(1))
        self.canvas.bind("<Button-5>", lambda e: self._wheel(-1))
        self.canvas.bind("<Motion>", self._on_hover)

        self._refresh_field_list()
        self._sync_controls_from_field()

    # ---------- field management ----------
    def _add_field(self) -> None:
        col = self.column_var.get()
        if not col:
            return
        w, h = self.original.size
        self.fields.append(FieldConfig(
            column=col, x=w // 2, y=h // 2,
            font_name=self.font_var.get(),
            font_path=self.system_fonts.get(self.font_var.get(), ""),
            font_size=int(self.size_var.get()),
        ))
        self.active_field_idx = len(self.fields) - 1
        self._refresh_field_list()
        self._render()

    def _remove_field(self) -> None:
        if self.active_field_idx is None:
            return
        del self.fields[self.active_field_idx]
        self.active_field_idx = 0 if self.fields else None
        self._refresh_field_list()
        self._render()

    def _refresh_field_list(self) -> None:
        self.field_list.delete(0, tk.END)
        for i, f in enumerate(self.fields):
            self.field_list.insert(tk.END, f"{i+1}. {f.column} @({f.x},{f.y})")
        if self.active_field_idx is not None and self.fields:
            self.field_list.selection_clear(0, tk.END)
            self.field_list.selection_set(self.active_field_idx)

    def _on_select_field(self, _evt) -> None:
        sel = self.field_list.curselection()
        if sel:
            self.active_field_idx = sel[0]
            self._sync_controls_from_field()
            self._render()

    def _current(self) -> Optional[FieldConfig]:
        if self.active_field_idx is None or not self.fields:
            return None
        return self.fields[self.active_field_idx]

    def _sync_controls_from_field(self) -> None:
        f = self._current()
        if not f:
            return
        if f.font_name in self.font_names:
            self.font_var.set(f.font_name)
        self.size_var.set(f.font_size)
        self.align_var.set(f.alignment)

    # ---------- appearance changes ----------
    def _apply_font(self) -> None:
        f = self._current()
        if not f:
            return
        f.font_name = self.font_var.get()
        f.font_path = self.system_fonts.get(f.font_name, "")
        self._render()

    def _apply_size(self) -> None:
        f = self._current()
        if not f:
            return
        f.font_size = int(self.size_var.get())
        self._render()

    def _apply_align(self) -> None:
        f = self._current()
        if not f:
            return
        f.alignment = self.align_var.get()
        self._render()

    def _pick_color(self) -> None:
        f = self._current()
        if not f:
            return
        rgb, _ = colorchooser.askcolor(parent=self,
                                        initialcolor=tuple(f.color))
        if rgb:
            f.color = [int(c) for c in rgb]
            self._render()

    # ---------- mouse ----------
    def _to_img(self, x: int, y: int) -> tuple:
        return int(x / self.zoom), int(y / self.zoom)

    def _to_canvas(self, x: int, y: int) -> tuple:
        return int(x * self.zoom), int(y * self.zoom)

    def _on_click(self, evt) -> None:
        ix, iy = self._to_img(evt.x, evt.y)
        f = self._current()
        if not f:
            return
        # If near current field, start drag; else move field here.
        cx, cy = self._to_canvas(f.x, f.y)
        if abs(evt.x - cx) < 40 and abs(evt.y - cy) < 40:
            self._drag_start = (evt.x, evt.y, f.x, f.y)
        else:
            f.x, f.y = ix, iy
            self._refresh_field_list()
            self._render()

    def _on_drag(self, evt) -> None:
        if not self._drag_start:
            return
        f = self._current()
        if not f:
            return
        sx, sy, ox, oy = self._drag_start
        dx = int((evt.x - sx) / self.zoom)
        dy = int((evt.y - sy) / self.zoom)
        f.x, f.y = ox + dx, oy + dy
        self._render()

    def _on_release(self, _evt) -> None:
        self._drag_start = None
        self._refresh_field_list()

    def _on_wheel(self, evt) -> None:
        # Windows/Mac
        step = 1 if evt.delta > 0 else -1
        self._wheel(step, ctrl=(evt.state & 0x0004) != 0)

    def _wheel(self, step: int, ctrl: bool = False) -> None:
        if ctrl:
            self._zoom_by(1.1 if step > 0 else 0.9)
            return
        f = self._current()
        if not f:
            return
        f.font_size = max(10, min(300, f.font_size + step * 2))
        self.size_var.set(f.font_size)
        self._render()

    def _zoom_by(self, factor: float) -> None:
        self.zoom = max(0.1, min(3.0, self.zoom * factor))
        self.zoom_label.configure(text=f"{int(self.zoom*100)}%")
        self._render()

    def _on_hover(self, evt) -> None:
        ix, iy = self._to_img(evt.x, evt.y)
        self.coord_label.configure(text=f"X: {ix}   Y: {iy}")

    # ---------- rendering ----------
    def _render(self) -> None:
        img = self.original.copy()
        draw = ImageDraw.Draw(img)
        for f in self.fields:
            text = str(self.sample_row.get(f.column, f.column))
            font = load_font(f.font_path, f.font_size)
            anchor = {"left": "la", "center": "ma", "right": "ra"}.get(
                f.alignment, "ma")
            draw.text((f.x, f.y), text, font=font,
                       fill=tuple(f.color), anchor=anchor)

        if self._show_guides.get():
            w, h = img.size
            draw.line([(w // 2, 0), (w // 2, h)], fill=(255, 0, 0, 80), width=1)
            draw.line([(0, h // 2), (w, h // 2)], fill=(255, 0, 0, 80), width=1)

        # scale
        w, h = img.size
        disp = img.resize((int(w * self.zoom), int(h * self.zoom)),
                          Image.LANCZOS)
        self._tk_img = ImageTk.PhotoImage(disp)
        self.canvas.delete("all")
        self.canvas.create_image(0, 0, image=self._tk_img, anchor="nw")
        self.canvas.configure(scrollregion=(0, 0, disp.width, disp.height))

        # Highlight active field
        f = self._current()
        if f:
            cx, cy = self._to_canvas(f.x, f.y)
            r = 8
            self.canvas.create_oval(cx - r, cy - r, cx + r, cy + r,
                                     outline="#3b82f6", width=2)

    def _save(self) -> None:
        self.on_save(self.fields)
        self.destroy()

"""Certificate Generator Pro - main GUI."""
from __future__ import annotations

import os
import subprocess
import sys
import threading
from pathlib import Path
from tkinter import colorchooser, filedialog, messagebox
from typing import Optional

import customtkinter as ctk

from excel_reader import read_table
from fonts import list_system_fonts
from generator import BatchGenerator, render_certificate, save_certificate
from preview import PreviewWindow
from settings import AppSettings, FieldConfig, load_settings, save_settings
from utils import ensure_dir, format_eta, safe_filename

APP_NAME = "Certificate Generator Pro"


class CertificateApp(ctk.CTk):
    """Main application window."""

    def __init__(self) -> None:
        super().__init__()
        self.title(APP_NAME)
        self.geometry("980x720")
        self.minsize(880, 640)

        self.settings: AppSettings = load_settings()
        ctk.set_appearance_mode(self.settings.theme)
        ctk.set_default_color_theme("blue")

        self.system_fonts = list_system_fonts()
        self.font_names = list(self.system_fonts.keys())
        self._generator: Optional[BatchGenerator] = None
        self._gen_thread: Optional[threading.Thread] = None

        self._build_ui()
        self._sync_from_settings()
        self._bind_shortcuts()

    # ---------- UI ----------
    def _build_ui(self) -> None:
        header = ctk.CTkFrame(self, corner_radius=0, height=64)
        header.pack(fill="x")
        ctk.CTkLabel(header, text=APP_NAME,
                      font=("Segoe UI", 22, "bold")).pack(side="left", padx=20, pady=14)
        self.theme_btn = ctk.CTkButton(header, text="🌙 / ☀", width=90,
                                        command=self._toggle_theme)
        self.theme_btn.pack(side="right", padx=14)

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=16, pady=10)
        body.grid_columnconfigure(0, weight=1)
        body.grid_columnconfigure(1, weight=1)

        # LEFT: files
        left = ctk.CTkFrame(body)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self._file_row(left, "Certificate Template",
                        "template_entry", self._pick_template)
        self._file_row(left, "Excel / CSV File",
                        "excel_entry", self._pick_excel)
        self._file_row(left, "Output Folder",
                        "output_entry", self._pick_output, folder=True)

        # RIGHT: style
        right = ctk.CTkFrame(body)
        right.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        ctk.CTkLabel(right, text="Default Font",
                      anchor="w").pack(fill="x", padx=14, pady=(14, 2))
        self.font_var = ctk.StringVar(
            value=self.font_names[0] if self.font_names else "")
        ctk.CTkOptionMenu(right, values=self.font_names or [""],
                           variable=self.font_var).pack(fill="x", padx=14)

        ctk.CTkLabel(right, text="Default Font Size",
                      anchor="w").pack(fill="x", padx=14, pady=(10, 2))
        self.size_var = ctk.IntVar(value=72)
        self.size_lbl = ctk.CTkLabel(right, text="72 px")
        self.size_lbl.pack(anchor="e", padx=14)
        ctk.CTkSlider(right, from_=20, to=200, variable=self.size_var,
                       command=lambda v: self.size_lbl.configure(
                           text=f"{int(float(v))} px")).pack(fill="x", padx=14)

        ctk.CTkLabel(right, text="Default Color",
                      anchor="w").pack(fill="x", padx=14, pady=(10, 2))
        col_row = ctk.CTkFrame(right, fg_color="transparent")
        col_row.pack(fill="x", padx=14)
        self.color_swatch = ctk.CTkLabel(col_row, text="   ", width=40,
                                          fg_color="#141450", corner_radius=6)
        self.color_swatch.pack(side="left")
        ctk.CTkButton(col_row, text="Pick Color", width=120,
                       command=self._pick_color).pack(side="left", padx=8)
        self._color = [20, 20, 80]

        ctk.CTkLabel(right, text="Output Format",
                      anchor="w").pack(fill="x", padx=14, pady=(10, 2))
        self.fmt_var = ctk.StringVar(value="PNG")
        fmt_row = ctk.CTkFrame(right, fg_color="transparent")
        fmt_row.pack(fill="x", padx=14)
        for v in ("PNG", "PDF", "Both"):
            ctk.CTkRadioButton(fmt_row, text=v, variable=self.fmt_var,
                                value=v).pack(side="left", padx=6)

        # Action buttons
        actions = ctk.CTkFrame(self, fg_color="transparent")
        actions.pack(fill="x", padx=16, pady=(6, 4))
        ctk.CTkButton(actions, text="👁 Preview", width=140,
                       command=self._open_preview).pack(side="left", padx=4)
        self.gen_btn = ctk.CTkButton(actions, text="⚡ Generate Certificates",
                                      width=200, fg_color="#16a34a",
                                      hover_color="#15803d",
                                      command=self._start_generate)
        self.gen_btn.pack(side="left", padx=4)
        self.cancel_btn = ctk.CTkButton(actions, text="✕ Cancel", width=100,
                                         fg_color="#dc2626", hover_color="#b91c1c",
                                         command=self._cancel_generate,
                                         state="disabled")
        self.cancel_btn.pack(side="left", padx=4)
        ctk.CTkButton(actions, text="💾 Save Settings", width=130,
                       command=self._save_settings).pack(side="left", padx=4)
        ctk.CTkButton(actions, text="📂 Load Settings", width=130,
                       command=self._load_settings).pack(side="left", padx=4)
        ctk.CTkButton(actions, text="↻ Reset", width=90,
                       command=self._reset).pack(side="left", padx=4)
        ctk.CTkButton(actions, text="📁 Open Output", width=130,
                       command=self._open_output).pack(side="right", padx=4)

        # Search + progress
        bottom = ctk.CTkFrame(self)
        bottom.pack(fill="x", padx=16, pady=10)
        ctk.CTkLabel(bottom, text="Search:").pack(side="left", padx=(10, 4))
        self.search_var = ctk.StringVar()
        ctk.CTkEntry(bottom, textvariable=self.search_var, width=200,
                      placeholder_text="Filter names…").pack(side="left")
        ctk.CTkButton(bottom, text="Preview selected", width=140,
                       command=self._preview_generated).pack(side="left", padx=8)

        self.progress = ctk.CTkProgressBar(self)
        self.progress.set(0)
        self.progress.pack(fill="x", padx=16, pady=(4, 2))
        self.status = ctk.CTkLabel(self, text="Ready.", anchor="w")
        self.status.pack(fill="x", padx=20, pady=(0, 12))

    def _file_row(self, parent, label: str, attr: str, cb, folder: bool = False) -> None:
        wrap = ctk.CTkFrame(parent, fg_color="transparent")
        wrap.pack(fill="x", padx=14, pady=8)
        ctk.CTkLabel(wrap, text=label, anchor="w").pack(fill="x")
        row = ctk.CTkFrame(wrap, fg_color="transparent")
        row.pack(fill="x", pady=2)
        entry = ctk.CTkEntry(row, placeholder_text="Not selected")
        entry.pack(side="left", fill="x", expand=True)
        ctk.CTkButton(row, text="Browse", width=90,
                       command=cb).pack(side="left", padx=(6, 0))
        setattr(self, attr, entry)

    # ---------- helpers ----------
    def _bind_shortcuts(self) -> None:
        self.bind_all("<Control-o>", lambda _e: self._pick_template())
        self.bind_all("<Control-s>", lambda _e: self._save_settings())
        self.bind_all("<Control-g>", lambda _e: self._start_generate())

    def _toggle_theme(self) -> None:
        new = "light" if ctk.get_appearance_mode().lower() == "dark" else "dark"
        ctk.set_appearance_mode(new)
        self.settings.theme = new

    def _set_entry(self, entry, value: str) -> None:
        entry.delete(0, "end")
        entry.insert(0, value)

    def _sync_from_settings(self) -> None:
        s = self.settings
        self._set_entry(self.template_entry, s.template_path)
        self._set_entry(self.excel_entry, s.excel_path)
        self._set_entry(self.output_entry, s.output_folder)
        self.fmt_var.set(s.output_format or "PNG")
        if s.fields:
            f = s.fields[0]
            if f.font_name in self.font_names:
                self.font_var.set(f.font_name)
            self.size_var.set(f.font_size)
            self.size_lbl.configure(text=f"{f.font_size} px")
            self._color = list(f.color)
            self._update_swatch()

    def _update_swatch(self) -> None:
        r, g, b = self._color
        self.color_swatch.configure(fg_color=f"#{r:02x}{g:02x}{b:02x}")

    def _collect_settings(self) -> AppSettings:
        s = self.settings
        s.template_path = self.template_entry.get().strip()
        s.excel_path = self.excel_entry.get().strip()
        s.output_folder = self.output_entry.get().strip()
        s.output_format = self.fmt_var.get()
        # Update default styling on all existing fields; if none, seed one.
        if not s.fields:
            s.fields = [FieldConfig(column="Name")]
        for f in s.fields:
            if not f.font_name:
                f.font_name = self.font_var.get()
            if not f.font_path:
                f.font_path = self.system_fonts.get(f.font_name, "")
        return s

    # ---------- file pickers ----------
    def _pick_template(self) -> None:
        initial = self.settings.last_folder or str(Path.home())
        path = filedialog.askopenfilename(
            title="Select certificate template",
            initialdir=initial,
            filetypes=[("Images", "*.png *.jpg *.jpeg *.bmp"), ("All", "*.*")])
        if path:
            self._set_entry(self.template_entry, path)
            self.settings.last_folder = str(Path(path).parent)

    def _pick_excel(self) -> None:
        path = filedialog.askopenfilename(
            title="Select Excel or CSV file",
            initialdir=self.settings.last_folder or str(Path.home()),
            filetypes=[("Data", "*.xlsx *.xls *.csv"), ("All", "*.*")])
        if path:
            self._set_entry(self.excel_entry, path)
            self.settings.last_folder = str(Path(path).parent)

    def _pick_output(self) -> None:
        path = filedialog.askdirectory(
            title="Select output folder",
            initialdir=self.settings.last_folder or str(Path.home()))
        if path:
            self._set_entry(self.output_entry, path)

    def _pick_color(self) -> None:
        rgb, _ = colorchooser.askcolor(parent=self, initialcolor=tuple(self._color))
        if rgb:
            self._color = [int(c) for c in rgb]
            self._update_swatch()

    # ---------- preview ----------
    def _open_preview(self) -> None:
        s = self._collect_settings()
        if not s.template_path or not os.path.exists(s.template_path):
            messagebox.showerror("Missing template", "Please choose a valid certificate template image.")
            return
        try:
            df = read_table(s.excel_path) if s.excel_path else None
        except Exception as e:
            messagebox.showerror("Excel error", f"Could not read data file:\n{e}")
            return

        columns = list(df.columns) if df is not None else ["Name"]
        sample_row = df.iloc[0].to_dict() if df is not None and len(df) else {c: c for c in columns}

        # If no fields yet, initialise with first column
        if not s.fields:
            s.fields = [FieldConfig(
                column=columns[0],
                x=0, y=0,
                font_name=self.font_var.get(),
                font_path=self.system_fonts.get(self.font_var.get(), ""),
                font_size=int(self.size_var.get()),
                color=list(self._color),
            )]

        def on_save(fields):
            self.settings.fields = fields
            save_settings(self.settings)
            self.status.configure(text=f"Saved {len(fields)} field position(s).")

        PreviewWindow(self, s.template_path, columns, s.fields, sample_row, on_save)

    # ---------- generation ----------
    def _start_generate(self) -> None:
        if self._gen_thread and self._gen_thread.is_alive():
            return
        s = self._collect_settings()
        if not s.template_path or not os.path.exists(s.template_path):
            messagebox.showerror("Missing template", "Please select a certificate template.")
            return
        if not s.excel_path or not os.path.exists(s.excel_path):
            messagebox.showerror("Missing data", "Please select an Excel or CSV file.")
            return
        if not s.output_folder:
            s.output_folder = str(Path(s.template_path).parent / "Output")
            self._set_entry(self.output_entry, s.output_folder)
        try:
            df = read_table(s.excel_path)
        except Exception as e:
            messagebox.showerror("Excel error", f"Could not read data:\n{e}")
            return
        if df.empty:
            messagebox.showwarning("Empty file", "No rows found.")
            return
        if not s.fields:
            messagebox.showerror("No fields", "Open Preview and place at least one field first.")
            return
        # filter by search
        q = self.search_var.get().strip().lower()
        if q:
            name_col = s.fields[0].column
            if name_col in df.columns:
                df = df[df[name_col].str.lower().str.contains(q, na=False)]
        ensure_dir(s.output_folder)

        self._generator = BatchGenerator(s, df, workers=4)
        self.gen_btn.configure(state="disabled")
        self.cancel_btn.configure(state="normal")
        self.progress.set(0)

        def worker():
            def cb(done, total, eta, name):
                self.after(0, lambda: self._update_progress(done, total, eta, name))
            try:
                self._generator.run(cb)
                self.after(0, lambda: self._finish_generate(True))
            except Exception as e:
                self.after(0, lambda: messagebox.showerror("Generation error", str(e)))
                self.after(0, lambda: self._finish_generate(False))

        self._gen_thread = threading.Thread(target=worker, daemon=True)
        self._gen_thread.start()

    def _update_progress(self, done: int, total: int, eta: float, name: str) -> None:
        self.progress.set(done / max(total, 1))
        self.status.configure(
            text=f"{done}/{total}  •  ETA {format_eta(eta)}  •  {name}")

    def _finish_generate(self, ok: bool) -> None:
        self.gen_btn.configure(state="normal")
        self.cancel_btn.configure(state="disabled")
        if ok:
            self.status.configure(text="✅ Done.")
            messagebox.showinfo("Complete", "Certificate generation finished.")

    def _cancel_generate(self) -> None:
        if self._generator:
            self._generator.cancel()
            self.status.configure(text="Cancelling…")

    # ---------- misc ----------
    def _save_settings(self) -> None:
        save_settings(self._collect_settings())
        self.status.configure(text="Settings saved.")

    def _load_settings(self) -> None:
        self.settings = load_settings()
        self._sync_from_settings()
        self.status.configure(text="Settings loaded.")

    def _reset(self) -> None:
        if not messagebox.askyesno("Reset", "Clear all fields and settings?"):
            return
        self.settings = AppSettings()
        self._sync_from_settings()

    def _open_output(self) -> None:
        p = self.output_entry.get().strip()
        if not p or not os.path.exists(p):
            messagebox.showwarning("No folder", "Output folder does not exist yet.")
            return
        if sys.platform.startswith("win"):
            os.startfile(p)  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", p])
        else:
            subprocess.Popen(["xdg-open", p])

    def _preview_generated(self) -> None:
        p = self.output_entry.get().strip()
        if not p or not os.path.exists(p):
            messagebox.showwarning("No output", "Nothing generated yet.")
            return
        q = self.search_var.get().strip().lower()
        matches = [f for f in os.listdir(p)
                    if f.lower().endswith((".png", ".pdf")) and q in f.lower()]
        if not matches:
            messagebox.showinfo("No match", "No matching files.")
            return
        target = os.path.join(p, matches[0])
        if sys.platform.startswith("win"):
            os.startfile(target)  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", target])
        else:
            subprocess.Popen(["xdg-open", target])

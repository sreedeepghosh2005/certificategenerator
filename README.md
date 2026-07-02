# Certificate Generator Pro

Generate hundreds or thousands of certificates from a single template image and
an Excel / CSV list of names — all through a modern dark-themed GUI. No code
editing required.

## Features

- Modern CustomTkinter dark/light UI
- Browse for **template image**, **Excel/CSV**, and **output folder**
- **Preview window** — click on the template to place each field, drag to move,
  scroll wheel to resize, live font/color/alignment updates, guides, zoom, X/Y
  coordinates
- Map **multiple Excel columns** (Name, College, Department, Event, Position,
  Date, …) — click once per field to remember its position forever
- **Smart text**: auto-center, shrink-to-fit (min 28 / max 90), Unicode
  including Bengali & Hindi (when the chosen font supports the script)
- Output as **PNG**, **PDF**, or **both** at **300 DPI**
- **Multithreaded generation** with progress bar, ETA, cancel, duplicate skip,
  and safe filenames
- **Save / load settings** to `settings.json`
- Search, open output folder, preview generated certificates
- Keyboard shortcuts: `Ctrl+O` open template, `Ctrl+S` save settings,
  `Ctrl+G` generate
- Dark / light theme toggle

## Install

```bash
pip install -r requirements.txt
python main.py
```

## Typical workflow

1. Click **Browse** and pick your certificate template image.
2. Pick your Excel / CSV file (first row = column headers).
3. Pick an output folder.
4. Click **Preview** — click on the template where each field should appear.
   Use the sidebar to add more fields, change font/size/color/alignment.
   Click **Save Positions**.
5. Back on the home screen click **Generate Certificates**.

Next time just steps 1–3 and click Generate — positions are remembered in
`settings.json`.

## Project structure

```
CertificateGenerator/
├── main.py            # entry point
├── gui.py             # main window
├── preview.py         # interactive preview + placement
├── generator.py       # rendering + threaded batch
├── settings.py        # JSON settings persistence
├── excel_reader.py    # xlsx/csv loader
├── fonts.py           # system font discovery
├── utils.py           # helpers
├── assets/
├── settings.json      # created at runtime
├── requirements.txt
└── README.md
```

## Notes on non-Latin scripts

Bengali / Hindi rendering requires a font that ships those glyphs (e.g.
`Noto Sans Bengali`, `Noto Sans Devanagari`). Pick that font in the Preview
window and it will be used for that field.

# MD Converter

Convert Markdown files to PDF, optimized for **Supernote Nomad** e-ink display.

---

## Getting Started

### First Time Setup (one time only)

Double-click **`setup.command`** and wait for it to finish.

Requires internet connection.

### Usage

Double-click **`Apps/MD Converter.app`**

- Drag & drop your `.md` files
- Choose format (PDF / HTML)
- Choose font size (Normal / Small / Compact)
- Choose orientation (Portrait / Landscape)
- Click Convert

Output is saved next to the original file.

---

## Features

- Optimized for 10.2" e-ink display (227 PPI)
- Page size: 157mm × 210mm (Nomad aspect ratio)
- ASCII art boxes → clean HTML tables
- Table headers repeat on page breaks
- High contrast black & white
- Multiple font sizes for dense documents

---

## Folder Structure

```
Converter/
├── README.md
├── setup.command        ← Run this first (new Mac)
├── Apps/
│   ├── MD Converter.app ← The app
│   └── main.swift       ← Swift source
├── src/                 ← Python package
│   ├── cli.py
│   ├── core.py
│   └── styles/nomad.css
├── venv/                ← Python environment
└── pyproject.toml
```

---

## CLI Usage

```bash
source venv/bin/activate
converter pdf document.md
converter pdf document.md -s compact -l --toc
converter html document.md
converter batch *.md -f pdf
```

**Options:** `-s normal|small|compact` · `-l` landscape · `--toc` · `-o FILE`

---

## Rebuild App

```bash
cd Apps
swiftc -parse-as-library -O \
    -o "MD Converter.app/Contents/MacOS/MDConverter" \
    main.swift -framework SwiftUI -framework AppKit -framework UniformTypeIdentifiers
```

---

## Dependencies

**System (via Homebrew):**
```bash
brew install pango cairo glib
```

**Python (in venv):**
click, markdown, weasyprint, pygments, beautifulsoup4

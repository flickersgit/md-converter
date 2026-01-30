# MD Converter

Markdown to HTML/PDF converter optimized for Supernote Nomad e-ink device.

## Features

- Convert Markdown to PDF/HTML with e-ink optimized styling
- Convert HTML to PDF
- AI-powered document restructuring (`--restructure` flag)
- Batch conversion support
- Custom CSS support
- Table of contents generation
- Multiple font sizes (normal, small, compact)
- Portrait/landscape orientation

## Environment Setup

### Required
- Python 3.9+
- Virtual environment at `./venv`

### For AI Restructure
Set the Anthropic API key:
```bash
export ANTHROPIC_API_KEY="your-key-here"
```

## CLI Usage

```bash
# Activate virtual environment
source venv/bin/activate

# Basic conversion
converter pdf document.md
converter html document.md

# With AI restructuring (requires ANTHROPIC_API_KEY)
converter pdf document.md --restructure

# Options
converter pdf document.md -o output.pdf --toc -s compact -l
  # -o: output path
  # --toc: include table of contents
  # -s: font size (normal, small, compact)
  # -l: landscape orientation

# HTML to PDF
converter html2pdf webpage.html

# Batch conversion
converter batch *.md -f pdf --toc
```

## Architecture

### Core Modules

| File | Purpose |
|------|---------|
| `src/cli.py` | Click-based command-line interface |
| `src/core.py` | Main conversion logic (md → html → pdf) |
| `src/restructure.py` | AI-powered document restructuring |
| `src/styles/nomad.css` | E-ink optimized CSS |

### AI Restructure Pipeline

```
Input Markdown
    ↓
[1] Markdown → HTML (existing pipeline)
    ↓
[2] Document Analysis (BeautifulSoup)
    ↓
[3] AI Restructuring (Claude API)
    - Reorganize content flow
    - Fix heading hierarchy
    - Simplify tables (max 4 columns)
    - Break long sections
    ↓
[4] PDF Validation (PyMuPDF)
    - Detect orphaned headings
    - Fix heading+table breaks
    ↓
[5] WeasyPrint → PDF
```

### Mac App

Located at `Apps/main.swift`. SwiftUI app that wraps the CLI:
- Drag-and-drop file selection
- Format/size/orientation options
- AI Restructure toggle

Build with Xcode: `Apps/MD Converter.xcodeproj`

## Target Device

Supernote Nomad specifications:
- Display: 10.2" e-ink
- Resolution: 1872 x 1404 px (227 PPI)
- Page size: 157mm x 210mm with 12mm margins

## Dependencies

- `click` - CLI framework
- `markdown` - Markdown parsing
- `weasyprint` - PDF generation
- `pymupdf` - PDF analysis
- `beautifulsoup4` - HTML parsing
- `anthropic` - Claude API (for restructure)
- `pygments` - Code syntax highlighting

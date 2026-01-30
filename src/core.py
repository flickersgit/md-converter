"""Core conversion logic for Markdown to HTML/PDF."""

import os
import re
from pathlib import Path
from typing import Optional, List, Tuple, Literal

import markdown
from markdown.extensions.toc import TocExtension
from weasyprint import HTML, CSS

# Get the styles directory
STYLES_DIR = Path(__file__).parent / "styles"
DEFAULT_CSS = STYLES_DIR / "nomad.css"
PYMUPDF_CSS = STYLES_DIR / "nomad_pymupdf.css"

# Box-drawing characters
BOX_CHARS = "┌┐└┘─│├┤┬┴┼"

# Supernote Nomad page dimensions in points (1 inch = 72 points, 1 mm = 2.835 points)
# Portrait: 157mm x 210mm
# Landscape: 210mm x 157mm
NOMAD_PORTRAIT_WIDTH = 445  # 157mm in points
NOMAD_PORTRAIT_HEIGHT = 595  # 210mm in points
NOMAD_LANDSCAPE_WIDTH = 595  # 210mm in points
NOMAD_LANDSCAPE_HEIGHT = 445  # 157mm in points
NOMAD_MARGIN = 36  # ~12.7mm margins

# PDF backend types
PDFBackend = Literal["pymupdf", "weasyprint"]


def parse_ascii_table(lines: List[str]) -> str:
    """
    Parse ASCII art table/box and convert to HTML.

    Handles patterns like:
    ┌─────────────────────┐
    │  TITLE              │
    ├─────────────────────┤
    │  Content            │
    └─────────────────────┘
    """
    if not lines:
        return ""

    html_parts = []
    current_section = []
    in_table = False
    table_rows = []

    for line in lines:
        # Strip the outer box characters if present
        stripped = line.strip()
        if not stripped:
            continue

        # Check if this is a separator line (all box chars)
        is_separator = all(c in BOX_CHARS + ' ' for c in stripped)

        # Check if this line contains a table structure (multiple │)
        pipe_count = stripped.count('│')

        if is_separator and ('┬' in stripped or '┼' in stripped or '┴' in stripped):
            # This is a table header/row separator
            if table_rows:
                # We have accumulated rows, this might be ending a section
                pass
            continue
        elif is_separator:
            # Box border line, skip
            continue

        # Extract content between outer pipes
        if stripped.startswith('│') and stripped.endswith('│'):
            content = stripped[1:-1]

            # Check if this line has inner table structure
            inner_pipes = content.count('│')
            if inner_pipes >= 2:
                # This is a table row
                cells = [c.strip() for c in content.split('│')]
                cells = [c for c in cells if c]  # Remove empty cells
                if cells:
                    table_rows.append(cells)
            else:
                # This is regular content
                if table_rows:
                    # Flush accumulated table
                    html_parts.append(build_html_table(table_rows))
                    table_rows = []

                content = content.strip()
                if content:
                    # Check if this looks like a title (centered, possibly uppercase)
                    if content == content.upper() and len(content) > 3:
                        html_parts.append(f'<div class="box-title">{content}</div>')
                    elif ':' in content and not content.startswith('•') and not content.startswith('-'):
                        # Key-value pair
                        parts = content.split(':', 1)
                        if len(parts) == 2:
                            key, value = parts[0].strip(), parts[1].strip()
                            html_parts.append(f'<div class="box-row"><span class="box-key">{key}:</span> <span class="box-value">{value}</span></div>')
                        else:
                            html_parts.append(f'<div class="box-content">{content}</div>')
                    elif content.startswith('•') or content.startswith('-') or content.startswith('✓') or content.startswith('✗') or content.startswith('⚠'):
                        html_parts.append(f'<div class="box-item">{content}</div>')
                    else:
                        html_parts.append(f'<div class="box-content">{content}</div>')

    # Flush any remaining table
    if table_rows:
        html_parts.append(build_html_table(table_rows))

    if html_parts:
        return f'<div class="info-box">\n' + '\n'.join(html_parts) + '\n</div>'
    return ""


def build_html_table(rows: List[List[str]]) -> str:
    """Build HTML table from rows of cells."""
    if not rows:
        return ""

    html = ['<table class="ascii-table">']

    # First row is header if it looks like one
    first_row = rows[0]
    is_header = any(cell and (cell == cell.upper() or cell.lower() in ['item', 'cost', 'notes', 'plan', 'price', 'usage', 'model', 'factor', 'metric', 'channel', 'risk', 'month', 'clients', 'revenue', 'total']) for cell in first_row)

    if is_header and len(rows) > 1:
        html.append('<thead><tr>')
        for cell in first_row:
            html.append(f'<th>{cell}</th>')
        html.append('</tr></thead>')
        data_rows = rows[1:]
    else:
        data_rows = rows

    if data_rows:
        html.append('<tbody>')
        for row in data_rows:
            html.append('<tr>')
            for cell in row:
                html.append(f'<td>{cell}</td>')
            html.append('</tr>')
        html.append('</tbody>')

    html.append('</table>')
    return '\n'.join(html)


def is_multicolumn_layout(content: str) -> bool:
    """
    Check if content has true multi-column side-by-side layout.

    True multi-column = separate boxes side by side (like Business Model Canvas)
    NOT multi-column = single box with nested tables/boxes inside
    """
    lines = content.split('\n')

    # Count lines where separate box structures appear side by side
    side_by_side_indicators = 0

    for line in lines:
        # True side-by-side: closing box next to opening box with space
        # e.g., "│  └───┘  ┌───┐  │" or "┘  ┌"
        if re.search(r'┘\s{2,}┌', line):
            side_by_side_indicators += 1

        # True side-by-side: multiple top-left corners on same line (not nested)
        # But only if they're separated by spaces (not part of nested table)
        top_left_matches = list(re.finditer(r'┌', line))
        if len(top_left_matches) >= 2:
            # Check if they're separated by significant space (not nested)
            for i in range(len(top_left_matches) - 1):
                pos1 = top_left_matches[i].start()
                pos2 = top_left_matches[i + 1].start()
                between = line[pos1:pos2]
                # If there's a lot of content between them, it's side-by-side
                if '│' in between and len(between) > 30:
                    side_by_side_indicators += 1

    # Only true multi-column if we see multiple clear indicators
    return side_by_side_indicators >= 3


def is_business_canvas(content: str) -> bool:
    """Check if this is a Business Model Canvas type layout."""
    canvas_keywords = [
        'KEY PARTNERS', 'KEY ACTIVITIES', 'VALUE PROPOSITIONS',
        'CUSTOMER RELATIONSHIPS', 'CUSTOMER SEGMENTS', 'KEY RESOURCES',
        'CHANNELS', 'COST STRUCTURE', 'REVENUE STREAMS',
        'BUSINESS MODEL CANVAS'
    ]
    upper_content = content.upper()
    matches = sum(1 for kw in canvas_keywords if kw in upper_content)
    return matches >= 4


def extract_canvas_sections(content: str) -> str:
    """
    Extract Business Model Canvas content cleanly.
    Groups content by detecting section headers (ALL CAPS patterns).
    """
    lines = content.split('\n')

    # Known BMC section headers
    bmc_headers = {
        'KEY PARTNERS', 'KEY ACTIVITIES', 'KEY RESOURCES',
        'VALUE PROPOSITIONS', 'VALUE PROPOSITION',
        'CUSTOMER RELATIONSHIPS', 'CUSTOMER RELATIONSHIP',
        'CHANNELS', 'CUSTOMER SEGMENTS', 'CUSTOMER SEGMENT',
        'COST STRUCTURE', 'REVENUE STREAMS', 'REVENUE STREAM'
    }

    # First pass: extract all clean text items
    all_items = []
    seen = set()

    for line in lines:
        # Clean box characters
        cleaned = line
        for char in BOX_CHARS + '─━═┃':
            cleaned = cleaned.replace(char, ' ')

        # Split by double+ spaces
        parts = re.split(r'\s{2,}', cleaned)

        for part in parts:
            part = part.strip()
            if not part or len(part) < 2 or part in seen:
                continue

            # Skip partial words (likely split across columns)
            if len(part) < 4 and not part.startswith(('•', '-')):
                continue

            seen.add(part)

            # Check if this is a BMC header
            part_upper = part.upper()
            is_header = any(h in part_upper for h in bmc_headers)

            if is_header:
                # Extract just the header name
                for h in bmc_headers:
                    if h in part_upper:
                        all_items.append(('header', h))
                        break
            elif part.startswith(('•', '- ', '✓', '✗', '⚠', '* ')):
                all_items.append(('item', part))
            elif ':' in part and not part.startswith('http'):
                colon_pos = part.find(':')
                key = part[:colon_pos].strip()
                val = part[colon_pos + 1:].strip()
                if 2 < len(key) < 40 and any(c.isalpha() for c in key):
                    all_items.append(('keyvalue', key, val))
                else:
                    all_items.append(('text', part))
            elif len(part) > 3:
                all_items.append(('text', part))

    # Build HTML - organize by headers
    html_parts = ['<div class="info-box canvas-box">']

    # Normalize headers (remove duplicates, keep order of first appearance)
    header_order = []
    header_map = {
        'VALUE PROPOSITION': 'VALUE PROPOSITIONS',
        'CUSTOMER RELATIONSHIP': 'CUSTOMER RELATIONSHIPS',
        'CUSTOMER SEGMENT': 'CUSTOMER SEGMENTS',
        'REVENUE STREAM': 'REVENUE STREAMS'
    }

    for item in all_items:
        if item[0] == 'header':
            h = header_map.get(item[1], item[1])
            if h not in header_order:
                header_order.append(h)

    # Add content under each header (or as general content)
    current_header = None
    content_by_header = {h: [] for h in header_order}
    general_content = []

    for item in all_items:
        if item[0] == 'header':
            current_header = header_map.get(item[1], item[1])
        elif current_header:
            content_by_header[current_header].append(item)
        else:
            general_content.append(item)

    # Output headers with their content
    output_seen = set()

    for header in header_order:
        items = content_by_header[header]
        if items:
            html_parts.append(f'<h4 class="section-title">{header}</h4>')
            for item in items:
                item_str = str(item)
                if item_str in output_seen:
                    continue
                output_seen.add(item_str)

                if item[0] == 'item':
                    html_parts.append(f'<div class="box-item">{item[1]}</div>')
                elif item[0] == 'keyvalue':
                    html_parts.append(f'<div class="box-row"><span class="box-key">{item[1]}:</span> <span class="box-value">{item[2]}</span></div>')
                elif item[0] == 'text':
                    html_parts.append(f'<div class="box-content">{item[1]}</div>')

    # Add any remaining general content
    for item in general_content:
        item_str = str(item)
        if item_str in output_seen:
            continue
        output_seen.add(item_str)

        if item[0] == 'item':
            html_parts.append(f'<div class="box-item">{item[1]}</div>')
        elif item[0] == 'keyvalue':
            html_parts.append(f'<div class="box-row"><span class="box-key">{item[1]}:</span> <span class="box-value">{item[2]}</span></div>')
        elif item[0] == 'text':
            html_parts.append(f'<div class="box-content">{item[1]}</div>')

    html_parts.append('</div>')
    return '\n'.join(html_parts)


def extract_multicolumn_content(content: str) -> str:
    """
    Extract content from multi-column ASCII art.
    Returns HTML with organized sections.
    """
    # Special handling for Business Model Canvas
    if is_business_canvas(content):
        return extract_canvas_sections(content)

    # For other multi-column layouts, use simple extraction
    lines = content.split('\n')
    return extract_simple_multicolumn(lines)


def extract_simple_multicolumn(lines: List[str]) -> str:
    """
    Simple extraction for multi-column content without clear boundaries.
    """
    all_items = []
    seen = set()

    for line in lines:
        # Clean box characters
        cleaned = line
        for char in BOX_CHARS + '─━═┃':
            cleaned = cleaned.replace(char, ' ')

        # Split by double+ spaces (column separators)
        parts = re.split(r'\s{2,}', cleaned)

        for part in parts:
            part = part.strip()
            if not part or part in seen:
                continue
            if len(part) < 2:
                continue

            seen.add(part)

            # Categorize the content
            if part == part.upper() and len(part) > 3 and not part.startswith(('•', '-')):
                all_items.append(('title', part))
            elif part.startswith(('•', '- ', '✓', '✗', '⚠')):
                all_items.append(('item', part))
            elif ':' in part and len(part.split(':')[0]) < 40:
                key, val = part.split(':', 1)
                all_items.append(('keyvalue', key.strip(), val.strip()))
            elif len(part) > 3:
                all_items.append(('text', part))

    # Build HTML
    html_parts = []
    for item in all_items:
        if item[0] == 'title':
            html_parts.append(f'<h4 class="section-title">{item[1]}</h4>')
        elif item[0] == 'item':
            html_parts.append(f'<div class="box-item">{item[1]}</div>')
        elif item[0] == 'keyvalue':
            html_parts.append(f'<div class="box-row"><span class="box-key">{item[1]}:</span> <span class="box-value">{item[2]}</span></div>')
        elif item[0] == 'text':
            html_parts.append(f'<div class="box-content">{item[1]}</div>')

    if html_parts:
        return '<div class="info-box canvas-box">\n' + '\n'.join(html_parts) + '\n</div>'
    return ""


def extract_text_from_ascii(content: str) -> str:
    """
    Extract clean text content from ASCII art, removing all box-drawing characters.
    Convert to structured HTML based on content patterns.
    """
    # First, check for Business Model Canvas (special handling)
    if is_business_canvas(content):
        return extract_canvas_sections(content)

    # Then check if this is a multi-column layout
    if is_multicolumn_layout(content):
        return extract_multicolumn_content(content)

    lines = content.split('\n')
    extracted = []
    table_data = []
    seen_content = set()  # Avoid duplicates

    # Characters that indicate graph/chart visualization (skip these)
    GRAPH_CHARS = set('↑↓←→/\\│─━═┃')

    for line in lines:
        original_line = line

        # Remove all box-drawing characters
        cleaned = line
        for char in BOX_CHARS + '─━═┃':
            cleaned = cleaned.replace(char, ' ')

        # Remove multiple spaces
        cleaned = ' '.join(cleaned.split())
        cleaned = cleaned.strip()

        if not cleaned:
            continue

        # Skip pure graph/decoration lines
        if all(c in GRAPH_CHARS or c == ' ' for c in cleaned):
            continue

        # Skip lines that are mostly graph characters with some text labels
        non_graph_chars = [c for c in cleaned if c not in GRAPH_CHARS and c != ' ']
        if len(non_graph_chars) < len(cleaned) * 0.5 and len(cleaned) < 20:
            continue

        # Skip duplicate content
        if cleaned in seen_content:
            continue
        seen_content.add(cleaned)

        # Detect table rows (look for pipe-separated content in original line)
        if '│' in original_line:
            parts = original_line.split('│')
            cells = []
            for p in parts:
                cell = p.strip()
                # Clean box chars from cell
                for char in BOX_CHARS + '─━═┃':
                    cell = cell.replace(char, ' ')
                cell = ' '.join(cell.split()).strip()
                if cell and len(cell) > 0:
                    cells.append(cell)

            if len(cells) >= 3:  # Real table has 3+ columns
                # Check if this looks like a table row (not just nested box structure)
                if any(len(c) > 2 for c in cells):
                    table_data.append(cells)
                    continue

        # If we have accumulated table data and this line doesn't look like a table, flush
        if table_data and '│' not in original_line:
            # Filter out tables that are just noise
            if len(table_data) >= 2 and len(table_data[0]) >= 2:
                extracted.append(('table', table_data.copy()))
            table_data = []

        # Detect section titles (ALL CAPS, reasonable length)
        if cleaned == cleaned.upper() and 3 < len(cleaned) < 60:
            if not cleaned.startswith(('•', '-', '✓', '✗', '⚠', '=')):
                if not any(c.isdigit() for c in cleaned[:3]):  # Not starting with numbers
                    extracted.append(('title', cleaned))
                    continue

        # Detect key-value pairs (Key: Value format)
        if ':' in cleaned and not cleaned.startswith(('•', '-', '✓', '✗', '⚠', 'http')):
            colon_pos = cleaned.find(':')
            key = cleaned[:colon_pos].strip()
            value = cleaned[colon_pos+1:].strip()

            # Valid key-value: key is not too long, has letters
            if 0 < len(key) < 50 and any(c.isalpha() for c in key):
                extracted.append(('keyvalue', key, value))
                continue

        # Detect list items
        if cleaned.startswith(('•', '- ', '✓', '✗', '⚠', '* ')):
            extracted.append(('item', cleaned))
            continue

        # Regular content (skip graph elements)
        if len(cleaned) > 5 or any(c.isalpha() for c in cleaned):
            # Skip graph-related content
            graph_patterns = ['Revenue', 'Clients', 'Costs', '← ', '→ ', '↑', '↓', ' /', '/ ']
            is_graph_element = any(p in cleaned for p in graph_patterns) and len(cleaned) < 30
            # Skip axis labels (just numbers)
            is_axis_label = all(c.isdigit() or c == ' ' for c in cleaned)
            # Skip short lines with special chars
            is_short_special = len(cleaned) < 15 and any(c in cleaned for c in '●○◆◇★☆')

            if not is_graph_element and not is_axis_label and not is_short_special:
                extracted.append(('text', cleaned))

    # Flush remaining table
    if table_data and len(table_data) >= 2:
        extracted.append(('table', table_data))

    # Convert to HTML
    html_parts = []
    for item in extracted:
        if item[0] == 'title':
            html_parts.append(f'<div class="box-title">{item[1]}</div>')
        elif item[0] == 'keyvalue':
            html_parts.append(f'<div class="box-row"><span class="box-key">{item[1]}:</span> <span class="box-value">{item[2]}</span></div>')
        elif item[0] == 'item':
            html_parts.append(f'<div class="box-item">{item[1]}</div>')
        elif item[0] == 'text':
            html_parts.append(f'<div class="box-content">{item[1]}</div>')
        elif item[0] == 'table':
            html_parts.append(build_html_table(item[1]))

    if html_parts:
        return '<div class="info-box">\n' + '\n'.join(html_parts) + '\n</div>'
    return ""


def preprocess_ascii_boxes(md_content: str) -> str:
    """
    Preprocess markdown content to convert ALL ASCII art boxes to proper HTML.

    Finds code blocks containing box-drawing characters and converts them
    to structured HTML (tables, divs, lists).
    """
    # Pattern to match fenced code blocks
    code_block_pattern = re.compile(r'```\s*\n(.*?)\n```', re.DOTALL)

    def replace_code_block(match):
        content = match.group(1)

        # Check if this code block contains box-drawing characters
        if any(c in content for c in BOX_CHARS):
            # Use the smart text extractor for ALL ASCII art
            html = extract_text_from_ascii(content)
            if html:
                return f'\n{html}\n'

            # Fallback to simple parser
            lines = content.split('\n')
            html = parse_ascii_table(lines)
            if html:
                return f'\n{html}\n'

        # Return original code block
        return match.group(0)

    return code_block_pattern.sub(replace_code_block, md_content)


def preprocess_orientation_markers(md_content: str) -> str:
    """
    Preprocess markdown to handle orientation markers.

    Converts:
    - <!-- landscape --> to landscape section start
    - <!-- portrait --> to portrait section start
    - <!-- page-break --> to page break
    """
    # Replace orientation markers with HTML divs
    md_content = re.sub(
        r'<!--\s*landscape\s*-->',
        '\n<div class="landscape-section">\n',
        md_content,
        flags=re.IGNORECASE
    )
    md_content = re.sub(
        r'<!--\s*portrait\s*-->',
        '\n</div>\n<div class="portrait-section">\n',
        md_content,
        flags=re.IGNORECASE
    )
    md_content = re.sub(
        r'<!--\s*page-break\s*-->',
        '\n<div class="page-break"></div>\n',
        md_content,
        flags=re.IGNORECASE
    )

    return md_content


def get_markdown_extensions():
    """Get the list of Markdown extensions to use."""
    return [
        "extra",  # Includes tables, fenced_code, footnotes, etc.
        "codehilite",  # Syntax highlighting
        "smarty",  # Smart quotes and dashes
        "sane_lists",  # Better list handling
        TocExtension(
            permalink=False,
            toc_depth=3,
        ),
    ]


def get_extension_configs():
    """Get configuration for Markdown extensions."""
    return {
        "codehilite": {
            "css_class": "highlight",
            "guess_lang": False,
            "noclasses": True,  # Inline styles for code highlighting
        },
    }


def convert_md_to_html(
    md_content: str,
    title: Optional[str] = None,
    include_toc: bool = False,
    custom_css: Optional[str] = None,
    font_size: Optional[str] = None,
    orientation: Optional[str] = None,
    embed_css: bool = True,
) -> str:
    """
    Convert Markdown content to HTML.

    Args:
        md_content: The Markdown content to convert.
        title: Optional title for the HTML document.
        include_toc: Whether to include a table of contents.
        custom_css: Optional custom CSS to include.
        font_size: Font size variant ('normal', 'small', 'compact').
        orientation: Page orientation ('portrait', 'landscape').
        embed_css: Whether to embed CSS in the HTML (False for PyMuPDF).

    Returns:
        The converted HTML content.
    """
    # Preprocess ASCII art boxes
    md_content = preprocess_ascii_boxes(md_content)

    # Preprocess orientation markers
    md_content = preprocess_orientation_markers(md_content)

    md = markdown.Markdown(
        extensions=get_markdown_extensions(),
        extension_configs=get_extension_configs(),
    )

    html_body = md.convert(md_content)

    # Build TOC if requested and available
    toc_html = ""
    if include_toc and hasattr(md, "toc") and md.toc:
        toc_html = f'<nav class="toc"><h2>Contents</h2>{md.toc}</nav>'

    # Load CSS only if embedding is requested
    css_content = ""
    if embed_css:
        css_content = DEFAULT_CSS.read_text() if DEFAULT_CSS.exists() else ""

        # Add custom CSS if provided
        if custom_css:
            css_content += f"\n\n/* Custom CSS */\n{custom_css}"

    # Build body classes
    body_classes = []
    if font_size == "small":
        body_classes.append("font-small")
    elif font_size == "compact":
        body_classes.append("font-compact")

    if orientation == "landscape":
        body_classes.append("orientation-landscape")

    body_class = f' class="{" ".join(body_classes)}"' if body_classes else ""

    # Build complete HTML document
    html_title = title or "Document"
    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{html_title}</title>
    <style>
{css_content}
    </style>
</head>
<body{body_class}>
    {toc_html}
    {html_body}
</body>
</html>
"""
    return html_doc


def prepare_html_for_pagination(html_content: str) -> str:
    """
    Prepare HTML for intelligent page breaks by organizing content into sections.

    This function:
    1. Wraps content into hierarchical sections based on headings
    2. Marks major sections (h1, h2) to prefer page breaks before them
    3. Keeps short sections together on same page
    4. Groups headings with their immediate content

    Section hierarchy:
    - h1 creates a new major section (page-break-before: auto)
    - h2 creates a subsection (page-break-before: auto)
    - h3-h6 create minor sections (kept together when possible)
    """
    from bs4 import BeautifulSoup, NavigableString

    soup = BeautifulSoup(html_content, "html.parser")
    body = soup.find("body")
    if not body:
        return html_content

    def get_heading_level(tag_name: str) -> int:
        """Get numeric level from heading tag name (h1=1, h2=2, etc.)."""
        if tag_name and tag_name.startswith("h") and len(tag_name) == 2:
            try:
                return int(tag_name[1])
            except ValueError:
                pass
        return 0

    def estimate_content_size(elements: list) -> int:
        """Estimate content size (rough character count for sizing)."""
        total = 0
        for elem in elements:
            if hasattr(elem, "get_text"):
                total += len(elem.get_text())
            elif isinstance(elem, str):
                total += len(elem)
        return total

    # Collect all direct children of body
    children = list(body.children)

    # Build sections: each section starts with a heading
    sections = []
    current_section = {"heading": None, "level": 0, "content": []}

    for child in children:
        if isinstance(child, NavigableString):
            # Skip whitespace-only strings
            if child.strip():
                current_section["content"].append(child)
            continue

        tag_name = getattr(child, "name", None)
        heading_level = get_heading_level(tag_name)

        if heading_level > 0:
            # This is a heading - start a new section
            if current_section["heading"] is not None or current_section["content"]:
                sections.append(current_section)

            current_section = {
                "heading": child.extract(),
                "level": heading_level,
                "content": []
            }
        else:
            # Regular content - add to current section
            current_section["content"].append(child.extract())

    # Don't forget the last section
    if current_section["heading"] is not None or current_section["content"]:
        sections.append(current_section)

    # Clear body and rebuild with section wrappers
    body.clear()

    # Threshold for "short" section (characters) - keep together if below this
    SHORT_SECTION_THRESHOLD = 800

    for i, section in enumerate(sections):
        heading = section["heading"]
        level = section["level"]
        content = section["content"]

        # Create section wrapper
        section_div = soup.new_tag("div")
        section_div["class"] = f"section section-h{level}" if level > 0 else "section section-intro"

        # Add page break hints based on heading level
        if level == 1:
            # H1: Major section - page break before (except first)
            if i > 0:
                section_div["class"] = section_div["class"] + " section-major"
        elif level == 2:
            # H2: Subsection - page break before (except first)
            if i > 0:
                section_div["class"] = section_div["class"] + " section-sub"

        # Check if this is a short section that should stay together
        content_size = estimate_content_size(content)
        if heading:
            content_size += len(heading.get_text())

        if content_size < SHORT_SECTION_THRESHOLD:
            section_div["class"] = section_div["class"] + " section-short"

        # Add heading if present
        if heading:
            # Wrap heading with first content element for keep-together
            if content:
                first_content = content[0]
                first_tag = getattr(first_content, "name", None)

                if first_tag in ["p", "ul", "ol", "blockquote"]:
                    # Create keep-together wrapper for heading + first element
                    keep_wrapper = soup.new_tag("div")
                    keep_wrapper["class"] = "keep-together"
                    keep_wrapper.append(heading)
                    keep_wrapper.append(first_content)
                    section_div.append(keep_wrapper)
                    content = content[1:]  # Remove first from remaining content
                else:
                    section_div.append(heading)
            else:
                section_div.append(heading)

        # Add remaining content
        for elem in content:
            section_div.append(elem)

        body.append(section_div)

    return str(soup)


def strip_all_heading_attributes(html_content: str) -> str:
    """
    Remove ALL attributes from heading tags.

    PyMuPDF has a bug where set_pagebreak_before() hangs when called on
    elements with any attributes (id, class, etc.). This strips them all.
    """
    # Remove all attributes from h1-h6 tags, keeping only the tag
    html_content = re.sub(r'<(h[1-6])[^>]*>', r'<\1>', html_content)
    return html_content


def generate_pdf_pymupdf(
    html_content: str,
    output_path: str,
    orientation: Optional[str] = None,
    css_content: Optional[str] = None,
) -> None:
    """
    Generate PDF using PyMuPDF Story class.

    PyMuPDF Story provides:
    - Automatic prevention of table row splitting
    - Programmatic page break control via DOM API
    - Element position tracking

    Args:
        html_content: The HTML content to render.
        output_path: Path where the PDF should be saved.
        orientation: Page orientation ('portrait', 'landscape').
        css_content: CSS content for styling.
    """
    import fitz  # PyMuPDF

    # Determine page dimensions based on orientation
    if orientation == "landscape":
        page_width = NOMAD_LANDSCAPE_WIDTH
        page_height = NOMAD_LANDSCAPE_HEIGHT
    else:
        page_width = NOMAD_PORTRAIT_WIDTH
        page_height = NOMAD_PORTRAIT_HEIGHT

    # Load PyMuPDF-specific CSS if available, otherwise use default
    if css_content is None:
        if PYMUPDF_CSS.exists():
            css_content = PYMUPDF_CSS.read_text()
        elif DEFAULT_CSS.exists():
            css_content = DEFAULT_CSS.read_text()
        else:
            css_content = ""

    # Remove ALL attributes from headings (PyMuPDF bug workaround)
    # PyMuPDF hangs on set_pagebreak_before() if heading has any attributes
    html_content = strip_all_heading_attributes(html_content)

    # Define page rectangle and content area with margins
    page_rect = fitz.Rect(0, 0, page_width, page_height)
    content_rect = page_rect + (NOMAD_MARGIN, NOMAD_MARGIN, -NOMAD_MARGIN, -NOMAD_MARGIN)
    usable_height = content_rect.height

    # Thresholds for different heading levels:
    # H2: bottom 45% (threshold at 55% from top)
    # H3: bottom 30% (threshold at 70% from top) - more conservative
    threshold_h2 = content_rect.y0 + (usable_height * 0.55)
    threshold_h3 = content_rect.y0 + (usable_height * 0.70)

    # First pass: find heading positions
    story = fitz.Story(html=html_content, user_css=css_content)

    # Track heading positions using element_positions callback
    heading_positions = []  # List of (page_num, y_position, heading_level)

    def track_positions(position):
        # position is a Position2 object with attributes: depth, heading, rect, etc.
        if position.open_close == 1:  # Opening tag
            # Check if this is any heading (H1-H6)
            if position.heading and 1 <= position.heading <= 6:
                rect = position.rect
                if rect:
                    y_pos = rect[1]  # top y coordinate
                    heading_positions.append({
                        "page": position.page,
                        "y": y_pos,
                        "level": position.heading
                    })

    # Render first pass to collect positions (to a temp writer)
    import tempfile
    import os
    temp_fd, temp_path = tempfile.mkstemp(suffix=".pdf")
    os.close(temp_fd)

    try:
        temp_writer = fitz.DocumentWriter(temp_path)
        more_content = True
        page_num = 0

        while more_content:
            device = temp_writer.begin_page(page_rect)
            more_content, _ = story.place(content_rect)
            story.element_positions(track_positions, {"page": page_num})
            story.draw(device)
            temp_writer.end_page()
            page_num += 1

        temp_writer.close()

        # Find headings that need page breaks based on their level
        headings_needing_break = []
        for heading in heading_positions:
            level = heading["level"]
            if level == 2 and heading["y"] > threshold_h2:
                headings_needing_break.append(heading)
            elif level == 3 and heading["y"] > threshold_h3:
                headings_needing_break.append(heading)
            # H4-H6: no threshold-based page breaks (too granular)

    finally:
        # Clean up temp file
        if os.path.exists(temp_path):
            os.remove(temp_path)

    # Second pass: render with page breaks for identified headings
    story = fitz.Story(html=html_content, user_css=css_content)
    body = story.body

    # Set page breaks for H1s (except first)
    first_heading_found = False
    h1 = body.find("h1", None, None)
    while h1 is not None:
        if first_heading_found:
            h1.set_pagebreak_before()
        else:
            first_heading_found = True
        h1 = h1.find_next("h1", None, None)

    # Set page breaks for H2-H3 that were in bottom portion of page
    # Group positions by level (only H2 and H3)
    positions_by_level = {2: [], 3: []}
    for pos in heading_positions:
        if pos["level"] in [2, 3]:
            positions_by_level[pos["level"]].append(pos)

    # Define threshold per level
    threshold_by_level = {
        2: threshold_h2,  # H2: bottom 45%
        3: threshold_h3,  # H3: bottom 30%
    }

    # Process H2 and H3
    for level in [2, 3]:
        level_positions = positions_by_level[level]
        if not level_positions:
            continue

        # Determine which indices need breaks
        threshold = threshold_by_level[level]
        break_indices = set()
        for i, pos in enumerate(level_positions):
            if pos["y"] > threshold:
                break_indices.add(i)

        if not break_indices:
            continue

        # Apply page breaks
        tag_name = f"h{level}"
        heading = body.find(tag_name, None, None)
        heading_index = 0

        while heading is not None and heading_index < len(level_positions):
            if heading_index in break_indices:
                heading.set_pagebreak_before()
            heading_index += 1
            heading = heading.find_next(tag_name, None, None)

    # Final render
    writer = fitz.DocumentWriter(output_path)
    more_content = True

    while more_content:
        device = writer.begin_page(page_rect)
        more_content, _ = story.place(content_rect)
        story.draw(device)
        writer.end_page()

    writer.close()


def convert_md_to_pdf_pymupdf(
    md_content: str,
    output_path: str,
    title: Optional[str] = None,
    include_toc: bool = False,
    custom_css: Optional[str] = None,
    font_size: Optional[str] = None,
    orientation: Optional[str] = None,
) -> None:
    """
    Convert Markdown content to PDF using PyMuPDF.

    Uses PyMuPDF Story class for intelligent page breaks:
    - Tables never split mid-row
    - Headings stay with following content
    - Programmatic control over page layout

    Args:
        md_content: The Markdown content to convert.
        output_path: Path where the PDF should be saved.
        title: Optional title for the document.
        include_toc: Whether to include a table of contents.
        custom_css: Optional custom CSS to include.
        font_size: Font size variant ('normal', 'small', 'compact').
        orientation: Page orientation ('portrait', 'landscape').
    """
    # Generate HTML without embedded CSS (CSS is passed separately to PyMuPDF)
    html_content = convert_md_to_html(
        md_content,
        title=title,
        include_toc=include_toc,
        custom_css=None,
        font_size=font_size,
        orientation=orientation,
        embed_css=False,  # PyMuPDF receives CSS separately
    )

    # Load PyMuPDF CSS
    css_content = PYMUPDF_CSS.read_text() if PYMUPDF_CSS.exists() else ""

    # Add custom CSS if provided
    if custom_css:
        css_content += f"\n\n/* Custom CSS */\n{custom_css}"

    generate_pdf_pymupdf(
        html_content=html_content,
        output_path=output_path,
        orientation=orientation,
        css_content=css_content,
    )


def convert_md_to_pdf(
    md_content: str,
    output_path: str,
    title: Optional[str] = None,
    include_toc: bool = False,
    custom_css: Optional[str] = None,
    font_size: Optional[str] = None,
    orientation: Optional[str] = None,
) -> None:
    """
    Convert Markdown content to PDF.

    Args:
        md_content: The Markdown content to convert.
        output_path: Path where the PDF should be saved.
        title: Optional title for the document.
        include_toc: Whether to include a table of contents.
        custom_css: Optional custom CSS to include.
        font_size: Font size variant ('normal', 'small', 'compact').
        orientation: Page orientation ('portrait', 'landscape').
    """
    html_content = convert_md_to_html(
        md_content,
        title=title,
        include_toc=include_toc,
        custom_css=custom_css,
        font_size=font_size,
        orientation=orientation,
    )

    html = HTML(string=html_content)
    html.write_pdf(output_path)


def convert_html_to_pdf(
    html_content: str,
    output_path: str,
    title: Optional[str] = None,
    custom_css: Optional[str] = None,
    base_url: Optional[str] = None,
) -> None:
    """
    Convert HTML content to PDF optimized for Supernote Nomad.

    Args:
        html_content: The HTML content to convert.
        output_path: Path where the PDF should be saved.
        title: Optional title for the document (replaces existing title).
        custom_css: Optional custom CSS to include.
        base_url: Base URL for resolving relative URLs in the HTML.
    """
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html_content, "html.parser")

    # Load default CSS
    css_content = DEFAULT_CSS.read_text() if DEFAULT_CSS.exists() else ""

    # Add custom CSS if provided
    if custom_css:
        css_content += f"\n\n/* Custom CSS */\n{custom_css}"

    # Inject CSS into the HTML
    style_tag = soup.new_tag("style")
    style_tag.string = css_content

    # Find or create head element
    head = soup.find("head")
    if not head:
        head = soup.new_tag("head")
        if soup.html:
            soup.html.insert(0, head)
        else:
            # Create basic HTML structure
            html_tag = soup.new_tag("html")
            html_tag.append(head)
            body = soup.new_tag("body")
            for child in list(soup.children):
                body.append(child.extract())
            html_tag.append(body)
            soup.append(html_tag)

    head.append(style_tag)

    # Update title if provided
    if title:
        title_tag = soup.find("title")
        if title_tag:
            title_tag.string = title
        else:
            title_tag = soup.new_tag("title")
            title_tag.string = title
            head.insert(0, title_tag)

    html = HTML(string=str(soup), base_url=base_url)
    html.write_pdf(output_path)


def convert_html_file(
    input_path: str,
    output_path: Optional[str] = None,
    title: Optional[str] = None,
    custom_css_path: Optional[str] = None,
) -> str:
    """
    Convert an HTML file to PDF.

    Args:
        input_path: Path to the input HTML file.
        output_path: Optional path for the output file.
        title: Optional title for the document.
        custom_css_path: Optional path to a custom CSS file.

    Returns:
        Path to the generated output file.
    """
    input_file = Path(input_path)

    if not input_file.exists():
        raise FileNotFoundError(f"Input file not found: {input_file}")

    # Determine output path
    if output_path is None:
        output_file = input_file.with_suffix(".pdf")
    else:
        output_file = Path(output_path)

    # Read input file
    html_content = input_file.read_text(encoding="utf-8")

    # Use filename as title if not provided
    doc_title = title
    if doc_title is None:
        doc_title = input_file.stem.replace("-", " ").replace("_", " ").title()

    # Load custom CSS if provided
    custom_css = None
    if custom_css_path:
        css_file = Path(custom_css_path)
        if css_file.exists():
            custom_css = css_file.read_text(encoding="utf-8")

    # Use the input file's directory as base URL for relative paths
    base_url = str(input_file.parent.absolute()) + "/"

    convert_html_to_pdf(
        html_content,
        str(output_file),
        title=doc_title,
        custom_css=custom_css,
        base_url=base_url,
    )

    return str(output_file)


def convert_file(
    input_path: str,
    output_path: Optional[str] = None,
    output_format: str = "pdf",
    title: Optional[str] = None,
    include_toc: bool = False,
    custom_css_path: Optional[str] = None,
    font_size: Optional[str] = None,
    orientation: Optional[str] = None,
    backend: PDFBackend = "weasyprint",
    restructure: bool = False,
) -> str:
    """
    Convert a Markdown file to HTML or PDF.

    Args:
        input_path: Path to the input Markdown file.
        output_path: Optional path for the output file.
        output_format: Output format ('html' or 'pdf').
        title: Optional title for the document.
        include_toc: Whether to include a table of contents.
        custom_css_path: Optional path to a custom CSS file.
        font_size: Font size variant ('normal', 'small', 'compact').
        orientation: Page orientation ('portrait', 'landscape').
        backend: PDF backend ('pymupdf' or 'weasyprint'). Default is 'weasyprint'.
        restructure: Use AI to restructure document for e-ink (requires ANTHROPIC_API_KEY).

    Returns:
        Path to the generated output file.
    """
    input_file = Path(input_path)

    if not input_file.exists():
        raise FileNotFoundError(f"Input file not found: {input_file}")

    # Determine output path
    if output_path is None:
        output_file = input_file.with_suffix(f".{output_format}")
    else:
        output_file = Path(output_path)

    # Read input file
    md_content = input_file.read_text(encoding="utf-8")

    # Use filename as title if not provided
    doc_title = title
    if doc_title is None:
        doc_title = input_file.stem.replace("-", " ").replace("_", " ").title()

    # Load custom CSS if provided
    custom_css = None
    if custom_css_path:
        css_file = Path(custom_css_path)
        if css_file.exists():
            custom_css = css_file.read_text(encoding="utf-8")

    if output_format == "html":
        html_content = convert_md_to_html(
            md_content,
            title=doc_title,
            include_toc=include_toc,
            custom_css=custom_css,
            font_size=font_size,
            orientation=orientation,
        )
        output_file.write_text(html_content, encoding="utf-8")
    elif output_format == "pdf":
        if restructure:
            # Use AI-powered restructuring pipeline
            from .restructure import convert_with_restructure
            convert_with_restructure(
                md_content=md_content,
                output_path=str(output_file),
                title=doc_title,
                include_toc=include_toc,
                custom_css=custom_css,
                font_size=font_size,
                orientation=orientation,
            )
        elif backend == "pymupdf":
            convert_md_to_pdf_pymupdf(
                md_content,
                str(output_file),
                title=doc_title,
                include_toc=include_toc,
                custom_css=custom_css,
                font_size=font_size,
                orientation=orientation,
            )
        else:
            convert_md_to_pdf(
                md_content,
                str(output_file),
                title=doc_title,
                include_toc=include_toc,
                custom_css=custom_css,
                font_size=font_size,
                orientation=orientation,
            )
    else:
        raise ValueError(f"Unsupported output format: {output_format}")

    return str(output_file)

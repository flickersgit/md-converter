"""AI-powered document restructuring for e-ink optimization."""

import os
import re
from typing import Optional, List, Tuple

from bs4 import BeautifulSoup

# E-ink optimization system prompt for Claude
RESTRUCTURE_SYSTEM_PROMPT = """You are an expert document formatter for e-ink devices.

Target device: Supernote Nomad (10.2" e-ink, 1872x1404px, 227 PPI)
Page size: 157mm x 210mm with 12mm margins

RESTRUCTURE this HTML document for optimal e-ink reading:

1. REORGANIZE content flow for natural reading progression
2. FIX heading hierarchy (H1 -> H2 -> H3, no skipped levels)
3. BREAK long sections into digestible chunks (max ~500 words per section)
4. SIMPLIFY tables: max 4 columns, transpose wide tables, split if needed
5. CONVERT dense paragraphs to bulleted lists where appropriate
6. PRESERVE all information - restructure, don't remove

DO NOT insert any page breaks or page-break divs. CSS will handle pagination automatically.

Output clean, semantic HTML without any wrapper divs or CSS classes.
Return ONLY the restructured HTML content (the body contents), no explanations."""


def analyze_html(html_content: str) -> dict:
    """
    Parse HTML and extract structure map for AI context.

    Returns a dictionary with:
    - heading_hierarchy: list of (level, text) tuples
    - section_lengths: list of word counts per section
    - content_types: identified content types (tables, lists, code blocks)
    - table_info: list of table dimensions (rows, cols)
    - total_words: total word count
    """
    soup = BeautifulSoup(html_content, "html.parser")

    analysis = {
        "heading_hierarchy": [],
        "section_lengths": [],
        "content_types": set(),
        "table_info": [],
        "total_words": 0,
    }

    # Extract heading hierarchy
    for heading in soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6"]):
        level = int(heading.name[1])
        text = heading.get_text(strip=True)
        analysis["heading_hierarchy"].append((level, text))

    # Identify content types
    if soup.find_all("table"):
        analysis["content_types"].add("tables")
    if soup.find_all(["ul", "ol"]):
        analysis["content_types"].add("lists")
    if soup.find_all(["pre", "code"]):
        analysis["content_types"].add("code")
    if soup.find_all("blockquote"):
        analysis["content_types"].add("blockquotes")

    # Analyze tables
    for table in soup.find_all("table"):
        rows = len(table.find_all("tr"))
        cols = 0
        first_row = table.find("tr")
        if first_row:
            cols = len(first_row.find_all(["td", "th"]))
        analysis["table_info"].append({"rows": rows, "cols": cols})

    # Calculate section lengths (words between headings)
    body = soup.find("body")
    if body:
        text = body.get_text(separator=" ", strip=True)
        words = text.split()
        analysis["total_words"] = len(words)

        # Rough section length estimation
        current_section_words = 0
        for element in body.descendants:
            if hasattr(element, "name") and element.name in ["h1", "h2", "h3", "h4", "h5", "h6"]:
                if current_section_words > 0:
                    analysis["section_lengths"].append(current_section_words)
                current_section_words = 0
            elif hasattr(element, "string") and element.string:
                current_section_words += len(element.string.split())

        if current_section_words > 0:
            analysis["section_lengths"].append(current_section_words)

    # Convert set to list for JSON serialization
    analysis["content_types"] = list(analysis["content_types"])

    return analysis


def build_restructure_prompt(html_content: str, analysis: dict) -> str:
    """
    Build Claude prompt with HTML content and analysis context.

    Args:
        html_content: The HTML content to restructure
        analysis: Document analysis from analyze_html()

    Returns:
        Formatted prompt for Claude API
    """
    # Extract just the body content for restructuring
    soup = BeautifulSoup(html_content, "html.parser")
    body = soup.find("body")
    body_content = str(body) if body else html_content

    # Build context summary
    context_parts = []

    if analysis["total_words"]:
        context_parts.append(f"Total words: {analysis['total_words']}")

    if analysis["heading_hierarchy"]:
        heading_summary = ", ".join(
            f"H{level}" for level, _ in analysis["heading_hierarchy"][:10]
        )
        if len(analysis["heading_hierarchy"]) > 10:
            heading_summary += f" ... ({len(analysis['heading_hierarchy'])} total)"
        context_parts.append(f"Headings: {heading_summary}")

    if analysis["content_types"]:
        context_parts.append(f"Content types: {', '.join(analysis['content_types'])}")

    if analysis["table_info"]:
        table_summary = ", ".join(
            f"{t['rows']}x{t['cols']}" for t in analysis["table_info"][:5]
        )
        context_parts.append(f"Tables: {table_summary}")

    if analysis["section_lengths"]:
        max_section = max(analysis["section_lengths"])
        avg_section = sum(analysis["section_lengths"]) // len(analysis["section_lengths"])
        context_parts.append(f"Section sizes: max={max_section} words, avg={avg_section} words")

    context = "\n".join(context_parts) if context_parts else "No analysis available"

    prompt = f"""Document Analysis:
{context}

HTML Content to Restructure:
{body_content}

Restructure this HTML for optimal e-ink reading. Return only the restructured body content."""

    return prompt


def restructure_html(html_content: str, model: str = "claude-sonnet-4-20250514") -> str:
    """
    Call Claude API to restructure HTML for e-ink optimization.

    Args:
        html_content: The HTML content to restructure
        model: Claude model to use (default: claude-sonnet-4-20250514)

    Returns:
        Restructured HTML content

    Raises:
        ValueError: If ANTHROPIC_API_KEY is not set
        Exception: If API call fails
    """
    import anthropic

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise ValueError(
            "ANTHROPIC_API_KEY environment variable is not set. "
            "Please set it to use the --restructure feature."
        )

    # Analyze the document
    analysis = analyze_html(html_content)

    # Build the prompt
    user_prompt = build_restructure_prompt(html_content, analysis)

    # Call Claude API
    client = anthropic.Anthropic(api_key=api_key)

    message = client.messages.create(
        model=model,
        max_tokens=16000,
        temperature=0.3,
        system=RESTRUCTURE_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_prompt}]
    )

    # Extract the restructured HTML from the response
    content_block = message.content[0]
    if hasattr(content_block, "text"):
        restructured_body = content_block.text
    else:
        raise ValueError("Unexpected response format from Claude API")

    # Clean up the response (remove any markdown code fences if present)
    restructured_body = restructured_body.strip()
    if restructured_body.startswith("```html"):
        restructured_body = restructured_body[7:]
    elif restructured_body.startswith("```"):
        restructured_body = restructured_body[3:]
    if restructured_body.endswith("```"):
        restructured_body = restructured_body[:-3]
    restructured_body = restructured_body.strip()

    return restructured_body


def keep_headings_with_content(soup: BeautifulSoup) -> BeautifulSoup:
    """
    Post-process HTML to keep headings together with their following content.

    Wraps heading + following table in a keep-together div.
    """
    body = soup.find("body")
    if not body:
        return soup

    # Find all headings followed by tables and wrap them together
    for heading in body.find_all(["h2", "h3"]):
        # Skip if already wrapped
        if heading.parent and heading.parent.get("class") and "keep-with-table" in str(heading.parent.get("class", [])):
            continue

        # Get next non-whitespace sibling
        next_elem = heading.next_sibling
        while next_elem and isinstance(next_elem, str) and not next_elem.strip():
            next_elem = next_elem.next_sibling

        if next_elem and hasattr(next_elem, "name") and next_elem.name == "table":
            # Create wrapper div
            wrapper = soup.new_tag("div")
            wrapper["class"] = "keep-with-table"
            wrapper["style"] = "page-break-inside: avoid;"

            # Insert wrapper before heading
            heading.insert_before(wrapper)

            # Move heading into wrapper
            wrapper.append(heading.extract())

            # Create a mini-table with just the header row to keep with heading
            table = next_elem
            thead = table.find("thead")
            first_row = table.find("tr")

            if thead or first_row:
                # Add style to keep table header with preceding content
                table["style"] = table.get("style", "") + "; page-break-before: avoid;"

    # Add page-break-after: avoid to ALL headings
    for heading in body.find_all(["h1", "h2", "h3", "h4", "h5", "h6"]):
        existing_style = heading.get("style", "")
        if "page-break-after" not in existing_style:
            heading["style"] = f"{existing_style}; page-break-after: avoid;".strip("; ")

    return soup


def rebuild_html_document(
    original_html: str,
    restructured_body: str,
) -> str:
    """
    Rebuild complete HTML document with restructured body content.

    Preserves the original head (title, CSS, meta tags) and replaces
    only the body content.

    Args:
        original_html: Original complete HTML document
        restructured_body: New body content from AI restructuring

    Returns:
        Complete HTML document with restructured body
    """
    soup = BeautifulSoup(original_html, "html.parser")

    # Find the body element
    body = soup.find("body")
    if not body:
        # If no body, return the restructured content wrapped in basic HTML
        return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Document</title>
</head>
<body>
{restructured_body}
</body>
</html>"""

    # Parse the restructured body
    new_body_soup = BeautifulSoup(restructured_body, "html.parser")

    # Clear the original body and add new content
    body.clear()

    # If the restructured content is wrapped in <body>, extract its children
    new_body = new_body_soup.find("body")
    if new_body:
        for child in list(new_body.children):
            body.append(child)
    else:
        # Otherwise, add all top-level elements
        for child in list(new_body_soup.children):
            body.append(child)

    # Post-process: keep headings with their content
    soup = keep_headings_with_content(soup)

    return str(soup)


def validate_pdf_headings(pdf_path: str) -> List[Tuple[int, str]]:
    """
    Validate PDF for orphaned headings (headings without content on same page).

    Args:
        pdf_path: Path to the PDF file

    Returns:
        List of (page_number, heading_text) tuples for orphaned headings
    """
    import fitz  # PyMuPDF

    orphaned = []
    doc = fitz.open(pdf_path)

    # First pass: collect all font sizes to determine heading sizes
    all_sizes = []
    for page in doc:
        blocks = page.get_text("dict")["blocks"]
        for block in blocks:
            if "lines" not in block:
                continue
            for line in block["lines"]:
                for span in line["spans"]:
                    if span["text"].strip():
                        all_sizes.append(span["size"])

    if not all_sizes:
        doc.close()
        return orphaned

    # Calculate thresholds
    body_size = max(set(all_sizes), key=all_sizes.count)  # Most common = body text
    heading_threshold = body_size * 1.1  # Headings are 10%+ larger

    for page_num in range(len(doc)):
        page = doc[page_num]
        blocks = page.get_text("dict")["blocks"]

        # Extract text spans with positions
        text_items = []
        headings_on_page = []

        for block in blocks:
            if "lines" not in block:
                continue
            for line in block["lines"]:
                for span in line["spans"]:
                    text = span["text"].strip()
                    if text and len(text) > 1:
                        item = {
                            "text": text,
                            "size": span["size"],
                            "bold": "bold" in span["font"].lower(),
                            "y": span["bbox"][1],
                            "y_bottom": span["bbox"][3],
                        }
                        text_items.append(item)

                        # Identify headings
                        is_heading_size = item["size"] >= heading_threshold
                        is_short = 3 < len(text) < 100
                        is_not_data = not any(c in text for c in ["Rp", "$", "%", ",000"])
                        looks_like_heading = (
                            (text[0].isupper() and not text.isupper()) or
                            (text[0].isdigit() and "." in text[:5])
                        )

                        if is_heading_size and is_short and is_not_data and looks_like_heading:
                            headings_on_page.append(item)

        if not text_items:
            continue

        # Calculate total content on page (excluding headings and page numbers)
        total_content = 0
        for item in text_items:
            # Skip page numbers (small text, just digits)
            if item["text"].isdigit() and len(item["text"]) < 4:
                continue
            # Skip headings
            if item in headings_on_page:
                continue
            total_content += len(item["text"])

        # If page has headings but very little other content, headings are orphaned
        if headings_on_page and total_content < 100:
            page_height = page.rect.height
            top_threshold = page_height * 0.25  # Top 25% of page

            # Check if ALL headings are at the top
            all_at_top = all(h["y"] <= top_threshold for h in headings_on_page)

            if all_at_top and len(headings_on_page) > 1:
                # Multiple headings at top with no content - flag the LAST one
                # (the one closest to where content should be)
                last_heading = max(headings_on_page, key=lambda h: h["y"])
                orphaned.append((page_num + 1, last_heading["text"]))
            elif all_at_top and len(headings_on_page) == 1:
                # Single heading at top - this is OK (large content on next page)
                pass
            else:
                # Some headings NOT at top - flag those
                for h in headings_on_page:
                    if h["y"] > top_threshold:
                        orphaned.append((page_num + 1, h["text"]))

    doc.close()
    return orphaned


def convert_with_restructure(
    md_content: str,
    output_path: str,
    title: Optional[str] = None,
    include_toc: bool = False,
    custom_css: Optional[str] = None,
    font_size: Optional[str] = None,
    orientation: Optional[str] = None,
    model: str = "claude-sonnet-4-20250514",
) -> str:
    """
    Full pipeline: markdown -> html -> analyze -> restructure -> pdf.

    Args:
        md_content: Markdown content to convert
        output_path: Path for output PDF
        title: Optional document title
        include_toc: Whether to include table of contents
        custom_css: Optional custom CSS
        font_size: Font size variant
        orientation: Page orientation
        model: Claude model for restructuring

    Returns:
        Path to the generated PDF
    """
    from .core import convert_md_to_html
    from weasyprint import HTML

    # Phase 1: Convert markdown to HTML
    html_content = convert_md_to_html(
        md_content,
        title=title,
        include_toc=include_toc,
        custom_css=custom_css,
        font_size=font_size,
        orientation=orientation,
    )

    # Phase 2 & 3: Analyze and restructure with AI
    restructured_body = restructure_html(html_content, model=model)

    # Rebuild the complete HTML document
    final_html = rebuild_html_document(html_content, restructured_body)

    # Phase 4: Generate PDF with WeasyPrint
    html = HTML(string=final_html)
    html.write_pdf(output_path)

    # Phase 5: Validate and fix orphaned headings (iterate up to 3 times)
    import sys
    current_html = final_html
    max_attempts = 3

    for attempt in range(max_attempts):
        orphaned = validate_pdf_headings(output_path)
        if not orphaned:
            if attempt > 0:
                print("   ✓ All orphaned headings fixed", file=sys.stderr)
            break

        print(f"\n⚠️  Orphaned headings detected (attempt {attempt + 1}/{max_attempts}), fixing...", file=sys.stderr)
        for page, heading in orphaned:
            print(f"   Page {page}: \"{heading}\"", file=sys.stderr)

        # Fix: wrap orphaned headings with their content
        current_html = fix_orphaned_headings(current_html, [h for _, h in orphaned])

        # Regenerate PDF
        html = HTML(string=current_html)
        html.write_pdf(output_path)

    # Final check
    final_orphaned = validate_pdf_headings(output_path)
    if final_orphaned:
        print("   ⚠️  Some headings still orphaned (content may be too large for one page):", file=sys.stderr)
        for page, heading in final_orphaned:
            print(f"      Page {page}: \"{heading}\"", file=sys.stderr)
    print("", file=sys.stderr)

    return output_path


def fix_orphaned_headings(html_content: str, orphaned_texts: List[str]) -> str:
    """
    Fix orphaned headings by ensuring heading and table start on same page.

    Args:
        html_content: The HTML content
        orphaned_texts: List of heading texts that are orphaned

    Returns:
        Fixed HTML content
    """
    soup = BeautifulSoup(html_content, "html.parser")

    # Normalize orphaned texts for matching (remove numbers like "2.1 ")
    def normalize(text):
        import re
        # Remove leading numbers like "2.", "2.1 ", etc.
        text = re.sub(r'^[\d.]+\s*', '', text)
        return text.lower().strip()

    orphaned_normalized = [normalize(t) for t in orphaned_texts]

    for heading in soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6"]):
        heading_text = heading.get_text(strip=True)
        heading_normalized = normalize(heading_text)

        # Check if this heading matches any orphaned text
        matched = False
        for orphaned_norm in orphaned_normalized:
            if orphaned_norm in heading_normalized or heading_normalized in orphaned_norm:
                matched = True
                break

        if matched:
            # Find the following table (might be sibling or parent's sibling)
            next_elem = heading.next_sibling
            while next_elem and isinstance(next_elem, str) and not next_elem.strip():
                next_elem = next_elem.next_sibling

            # If no sibling, check parent's sibling (heading might be wrapped in div)
            if not next_elem or not hasattr(next_elem, "name") or next_elem.name != "table":
                parent = heading.parent
                if parent and parent.name == "div":
                    next_elem = parent.next_sibling
                    while next_elem and isinstance(next_elem, str) and not next_elem.strip():
                        next_elem = next_elem.next_sibling

            if next_elem and hasattr(next_elem, "name") and next_elem.name == "table":
                # Count columns in table
                first_row = next_elem.find("tr")
                col_count = len(first_row.find_all(["td", "th"])) if first_row else 1

                # Create a header row with the heading text
                header_row = soup.new_tag("tr")
                header_row["class"] = "table-title-row"
                header_cell = soup.new_tag("th")
                header_cell["colspan"] = str(col_count)
                header_cell["style"] = "text-align: left; font-weight: bold; font-size: 1.1em; padding: 8px; background: #f5f5f5; border-bottom: 2px solid #333;"
                header_cell.string = heading_text
                header_row.append(header_cell)

                # Find or create thead, insert at very beginning
                thead = next_elem.find("thead")
                if thead:
                    thead.insert(0, header_row)
                else:
                    # Insert before first row
                    if first_row:
                        first_row.insert_before(header_row)
                    else:
                        next_elem.insert(0, header_row)

                # Remove the original heading
                heading.decompose()
            else:
                # No table follows - just add page-break-before
                existing_style = heading.get("style", "")
                if "page-break-before: always" not in existing_style:
                    heading["style"] = f"{existing_style}; page-break-before: always;".strip("; ")

    return str(soup)

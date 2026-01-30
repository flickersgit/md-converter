"""Command-line interface for the Markdown converter."""

import sys
from pathlib import Path
from typing import Optional

import click

from .core import convert_file, convert_html_file
from .restructure import convert_with_restructure


@click.group()
@click.version_option(package_name="md-converter")
def cli():
    """
    Markdown to HTML/PDF converter optimized for Supernote Nomad.

    Convert Markdown documents to beautifully formatted HTML or PDF files
    that are optimized for reading on e-ink devices like the Supernote Nomad.
    """
    pass


@cli.command()
@click.argument("input_file", type=click.Path(exists=True, dir_okay=False))
@click.option(
    "-o", "--output",
    type=click.Path(dir_okay=False),
    help="Output file path. Defaults to input filename with .pdf extension.",
)
@click.option(
    "-t", "--title",
    type=str,
    help="Document title. Defaults to filename.",
)
@click.option(
    "--toc/--no-toc",
    default=False,
    help="Include table of contents.",
)
@click.option(
    "-c", "--css",
    type=click.Path(exists=True, dir_okay=False),
    help="Custom CSS file to apply.",
)
@click.option(
    "-s", "--size",
    "font_size",
    type=click.Choice(["normal", "small", "compact"]),
    default="normal",
    help="Font size: normal (12pt), small (10pt), compact (9pt).",
)
@click.option(
    "-l", "--landscape",
    is_flag=True,
    default=False,
    help="Use landscape orientation (wider pages for tables).",
)
@click.option(
    "-b", "--backend",
    type=click.Choice(["pymupdf", "weasyprint"]),
    default="weasyprint",
    help="PDF rendering backend. 'weasyprint' (default) for better CSS support.",
)
@click.option(
    "--restructure",
    is_flag=True,
    default=False,
    help="Use AI to restructure document for optimal e-ink reading. Requires ANTHROPIC_API_KEY.",
)
def pdf(
    input_file: str,
    output: Optional[str],
    title: Optional[str],
    toc: bool,
    css: Optional[str],
    font_size: str,
    landscape: bool,
    backend: str,
    restructure: bool,
):
    """
    Convert Markdown to PDF.

    The output is optimized for reading on Supernote Nomad with
    appropriate page size, fonts, and contrast.

    For mixed orientation, use markers in your markdown:
    <!-- landscape --> for landscape sections
    <!-- portrait --> to return to portrait
    <!-- page-break --> for manual page breaks

    Example:
        converter pdf document.md
        converter pdf document.md -o output.pdf --toc
        converter pdf document.md -s compact  # smaller font for dense docs
        converter pdf document.md -l          # landscape orientation
        converter pdf document.md -b weasyprint  # use WeasyPrint backend
    """
    try:
        if restructure:
            # Use AI-powered restructuring pipeline
            from pathlib import Path

            input_path = Path(input_file)
            if output is None:
                output_file = str(input_path.with_suffix(".pdf"))
            else:
                output_file = output

            # Read markdown content
            md_content = input_path.read_text(encoding="utf-8")

            # Determine title
            doc_title = title
            if doc_title is None:
                doc_title = input_path.stem.replace("-", " ").replace("_", " ").title()

            # Load custom CSS if provided
            custom_css = None
            if css:
                css_path = Path(css)
                if css_path.exists():
                    custom_css = css_path.read_text(encoding="utf-8")

            output_path = convert_with_restructure(
                md_content=md_content,
                output_path=output_file,
                title=doc_title,
                include_toc=toc,
                custom_css=custom_css,
                font_size=font_size if font_size != "normal" else None,
                orientation="landscape" if landscape else None,
            )
        else:
            output_path = convert_file(
                input_path=input_file,
                output_path=output,
                output_format="pdf",
                title=title,
                include_toc=toc,
                custom_css_path=css,
                font_size=font_size if font_size != "normal" else None,
                orientation="landscape" if landscape else None,
                backend=backend,  # type: ignore[arg-type]
            )
        click.echo(f"Created: {output_path}")
    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)


@cli.command()
@click.argument("input_file", type=click.Path(exists=True, dir_okay=False))
@click.option(
    "-o", "--output",
    type=click.Path(dir_okay=False),
    help="Output file path. Defaults to input filename with .html extension.",
)
@click.option(
    "-t", "--title",
    type=str,
    help="Document title. Defaults to filename.",
)
@click.option(
    "--toc/--no-toc",
    default=False,
    help="Include table of contents.",
)
@click.option(
    "-c", "--css",
    type=click.Path(exists=True, dir_okay=False),
    help="Custom CSS file to apply.",
)
@click.option(
    "-s", "--size",
    "font_size",
    type=click.Choice(["normal", "small", "compact"]),
    default="normal",
    help="Font size: normal (12pt), small (10pt), compact (9pt).",
)
@click.option(
    "-l", "--landscape",
    is_flag=True,
    default=False,
    help="Use landscape orientation.",
)
def html(
    input_file: str,
    output: Optional[str],
    title: Optional[str],
    toc: bool,
    css: Optional[str],
    font_size: str,
    landscape: bool,
):
    """
    Convert Markdown to HTML.

    The output includes styling optimized for e-ink displays.

    Example:
        converter html document.md
        converter html document.md -o output.html --toc
    """
    try:
        output_path = convert_file(
            input_path=input_file,
            output_path=output,
            output_format="html",
            title=title,
            include_toc=toc,
            custom_css_path=css,
            font_size=font_size if font_size != "normal" else None,
            orientation="landscape" if landscape else None,
        )
        click.echo(f"Created: {output_path}")
    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)


@cli.command()
@click.argument("input_file", type=click.Path(exists=True, dir_okay=False))
@click.option(
    "-o", "--output",
    type=click.Path(dir_okay=False),
    help="Output file path. Defaults to input filename with .pdf extension.",
)
@click.option(
    "-t", "--title",
    type=str,
    help="Document title. Defaults to filename.",
)
@click.option(
    "-c", "--css",
    type=click.Path(exists=True, dir_okay=False),
    help="Custom CSS file to apply.",
)
def html2pdf(
    input_file: str,
    output: Optional[str],
    title: Optional[str],
    css: Optional[str],
):
    """
    Convert HTML to PDF.

    Converts existing HTML files to PDF optimized for Supernote Nomad.
    The Nomad-optimized styling is applied on top of the existing HTML.

    Example:
        converter html2pdf webpage.html
        converter html2pdf document.html -o output.pdf
    """
    try:
        output_path = convert_html_file(
            input_path=input_file,
            output_path=output,
            title=title,
            custom_css_path=css,
        )
        click.echo(f"Created: {output_path}")
    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)


@cli.command()
@click.argument("input_files", type=click.Path(exists=True, dir_okay=False), nargs=-1)
@click.option(
    "-f", "--format",
    "output_format",
    type=click.Choice(["pdf", "html", "both"]),
    default="pdf",
    help="Output format.",
)
@click.option(
    "-d", "--output-dir",
    type=click.Path(file_okay=False),
    help="Output directory. Defaults to same directory as input.",
)
@click.option(
    "--toc/--no-toc",
    default=False,
    help="Include table of contents.",
)
@click.option(
    "-c", "--css",
    type=click.Path(exists=True, dir_okay=False),
    help="Custom CSS file to apply.",
)
@click.option(
    "-s", "--size",
    "font_size",
    type=click.Choice(["normal", "small", "compact"]),
    default="normal",
    help="Font size: normal (12pt), small (10pt), compact (9pt).",
)
@click.option(
    "-l", "--landscape",
    is_flag=True,
    default=False,
    help="Use landscape orientation.",
)
@click.option(
    "-b", "--backend",
    type=click.Choice(["pymupdf", "weasyprint"]),
    default="weasyprint",
    help="PDF rendering backend. 'weasyprint' (default) for better CSS support.",
)
def batch(
    input_files: tuple,
    output_format: str,
    output_dir: Optional[str],
    toc: bool,
    css: Optional[str],
    font_size: str,
    landscape: bool,
    backend: str,
):
    """
    Convert multiple Markdown files.

    Example:
        converter batch *.md
        converter batch doc1.md doc2.md -f both --toc
        converter batch *.md -d output/ -s compact -l
        converter batch *.md -b weasyprint  # use WeasyPrint backend
    """
    if not input_files:
        click.echo("No input files specified.", err=True)
        sys.exit(1)

    formats = ["pdf", "html"] if output_format == "both" else [output_format]
    output_dir_path = Path(output_dir) if output_dir else None

    if output_dir_path and not output_dir_path.exists():
        output_dir_path.mkdir(parents=True)

    success_count = 0
    error_count = 0

    for input_file in input_files:
        input_path = Path(input_file)

        for fmt in formats:
            if output_dir_path:
                out_path = output_dir_path / f"{input_path.stem}.{fmt}"
            else:
                out_path = None

            try:
                result = convert_file(
                    input_path=input_file,
                    output_path=str(out_path) if out_path else None,
                    output_format=fmt,
                    include_toc=toc,
                    custom_css_path=css,
                    font_size=font_size if font_size != "normal" else None,
                    orientation="landscape" if landscape else None,
                    backend=backend,  # type: ignore[arg-type]
                )
                click.echo(f"Created: {result}")
                success_count += 1
            except Exception as e:
                click.echo(f"Error converting {input_file} to {fmt}: {e}", err=True)
                error_count += 1

    click.echo(f"\nCompleted: {success_count} succeeded, {error_count} failed")


def main():
    """Entry point for the CLI."""
    cli()


if __name__ == "__main__":
    main()

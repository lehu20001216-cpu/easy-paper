"""PyMuPDF page rendering and lossless high-DPI figure/table cropping with Pillow."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from pathlib import Path

from PIL import Image

DEFAULT_PADDING = 0.006


def load_pymupdf():
    """Import pymupdf cleanly (avoiding fitz deprecation warning on PyMuPDF 2.x)."""
    try:
        import pymupdf

        return pymupdf
    except ImportError:
        try:
            import fitz

            return fitz
        except ImportError as error:
            raise SystemExit(
                "PyMuPDF is not installed for this interpreter.\n"
                "  fix: python -m pip install pymupdf"
            ) from error


def clamp_and_pad_bbox(
    bbox: Sequence[float],
    padding: float = DEFAULT_PADDING,
) -> tuple[float, float, float, float]:
    """Expand normalized [x0, y0, x1, y1] by padding and strictly clamp to [0.0, 1.0]."""
    x0, y0, x1, y1 = (float(v) for v in bbox)
    px0 = max(0.0, min(1.0, x0 - padding))
    py0 = max(0.0, min(1.0, y0 - padding))
    px1 = max(0.0, min(1.0, x1 + padding))
    py1 = max(0.0, min(1.0, y1 + padding))
    if px1 <= px0:
        px1 = min(1.0, px0 + 0.01)
    if py1 <= py0:
        py1 = min(1.0, py0 + 0.01)
    return px0, py0, px1, py1


def get_pdf_page_count(pdf_path: str | Path) -> int:
    """Return the 1-based page count of a PDF."""
    pymupdf = load_pymupdf()
    with pymupdf.open(str(pdf_path)) as doc:
        return len(doc)


def render_key_pages(
    pdf_path: str | Path,
    pages: Iterable[int],
    out_dir: str | Path,
    dpi: int = 200,
) -> list[Path]:
    """Render selected 1-based PDF pages to PNG for VLM inspection and bbox estimation."""
    pymupdf = load_pymupdf()
    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    rendered: list[Path] = []
    unique_pages = sorted(set(pages))
    with pymupdf.open(str(pdf_path)) as doc:
        n_pages = len(doc)
        for pno in unique_pages:
            if pno < 1 or pno > n_pages:
                continue
            page = doc[pno - 1]
            pix = page.get_pixmap(dpi=dpi, alpha=False)
            dest = out_path / f"page-{pno:03d}.png"
            img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
            img.save(dest, format="PNG", optimize=True)
            rendered.append(dest)
    return rendered


def crop_figure(
    pdf_path: str | Path,
    page: int,
    bbox: Sequence[float],
    out_path: str | Path,
    padding: float = DEFAULT_PADDING,
    dpi: int = 300,
) -> Path:
    """Crop a normalized [x0, y0, x1, y1] region from a 1-based PDF page at high DPI.

    Renders directly from the PDF vector/raster page via PyMuPDF clip rect and saves
    as lossless PNG via Pillow so cropped academic figures stay crisp.
    """
    pymupdf = load_pymupdf()
    dest = Path(out_path)
    dest.parent.mkdir(parents=True, exist_ok=True)

    px0, py0, px1, py1 = clamp_and_pad_bbox(bbox, padding=padding)

    with pymupdf.open(str(pdf_path)) as doc:
        if page < 1 or page > len(doc):
            raise ValueError(f"Page {page} out of bounds for PDF with {len(doc)} pages.")
        pdf_page = doc[page - 1]
        rect = pdf_page.rect
        clip = pymupdf.Rect(
            rect.x0 + px0 * rect.width,
            rect.y0 + py0 * rect.height,
            rect.x0 + px1 * rect.width,
            rect.y0 + py1 * rect.height,
        )
        pix = pdf_page.get_pixmap(clip=clip, dpi=dpi, alpha=False)
        img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        img.save(dest, format="PNG", optimize=True)
    return dest

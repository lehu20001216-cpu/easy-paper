"""Cross-platform in-process batch preparation for directories of academic PDFs."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from easy_paper.compiler import DEFAULT_THEME, resolve_theme
from easy_paper.prepare import prepare_paper


def discover_pdfs(directory: str | Path, recursive: bool = False) -> list[Path]:
    """Return sorted PDF paths in *directory* (case-insensitive ``.pdf`` suffix)."""
    root = Path(directory)
    if not root.is_dir():
        raise FileNotFoundError(f"Batch directory not found: {root}")
    iterator = root.rglob("*") if recursive else root.iterdir()
    pdfs = [p for p in iterator if p.is_file() and p.suffix.lower() == ".pdf"]
    return sorted(pdfs, key=lambda p: str(p).lower())


def batch_prepare(
    directory: str | Path,
    out_root: str | Path = "output/extracted",
    dpi: int = 200,
    force: bool = False,
    recursive: bool = False,
    all_pages: bool = False,
    json_summary: str | Path | None = None,
    theme: str = DEFAULT_THEME,
) -> dict[str, Any]:
    """Run ``prepare_paper()`` in-process over every PDF in *directory* with error isolation."""
    resolved_theme = resolve_theme(theme)
    pdfs = discover_pdfs(directory, recursive=recursive)
    results: list[dict[str, Any]] = []

    for pdf_path in pdfs:
        entry: dict[str, Any] = {
            "pdf": str(pdf_path),
            "name": pdf_path.name,
            "status": "ok",
            "extracted_dir": None,
            "n_pages": None,
            "pdf_kind": None,
            "figures": None,
            "pages_needing_ocr": [],
            "warnings": [],
            "error": None,
        }
        try:
            extracted_dir = prepare_paper(
                pdf_path=pdf_path,
                out_root=out_root,
                dpi=dpi,
                force=force,
                all_pages=all_pages,
                theme=resolved_theme,
            )
            entry["extracted_dir"] = str(extracted_dir)
            meta_file = extracted_dir / "meta.json"
            if meta_file.is_file():
                meta = json.loads(meta_file.read_text(encoding="utf-8"))
                entry["n_pages"] = meta.get("n_pages")
                entry["pdf_kind"] = meta.get("pdf_kind")
                entry["figures"] = meta.get("figures")
                entry["pages_needing_ocr"] = list(meta.get("pages_needing_ocr", []) or [])
                entry["warnings"] = list(meta.get("warnings", []) or [])
        except Exception as exc:
            entry["status"] = "error"
            entry["error"] = f"{type(exc).__name__}: {exc}"
            print(f"ERROR [{pdf_path.name}]: {entry['error']}", file=sys.stderr)
        results.append(entry)

    succeeded = sum(1 for r in results if r["status"] == "ok")
    failed = len(results) - succeeded
    with_ocr = sum(1 for r in results if r["pages_needing_ocr"])

    summary: dict[str, Any] = {
        "directory": str(Path(directory).resolve()),
        "out_root": str(Path(out_root).resolve()),
        "recursive": recursive,
        "theme": resolved_theme,
        "total": len(results),
        "succeeded": succeeded,
        "failed": failed,
        "with_ocr_pages": with_ocr,
        "results": results,
    }

    if json_summary is not None:
        summary_path = Path(json_summary)
        summary_path.parent.mkdir(parents=True, exist_ok=True)
        summary_path.write_text(
            json.dumps(summary, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    return summary


def format_batch_summary(summary: dict[str, Any]) -> str:
    """Format a compact cross-platform summary table for terminal output."""
    lines = [
        "",
        f"Batch summary: {summary['succeeded']}/{summary['total']} succeeded"
        f" | {summary['failed']} failed"
        f" | {summary['with_ocr_pages']} with OCR pages",
    ]
    if not summary["results"]:
        lines.append("  (no PDF files found)")
        return "\n".join(lines)

    header = f"  {'STATUS':<6}  {'PAGES':>5}  {'FIGS':>4}  {'OCR':>3}  {'FILE'}"
    lines.append(header)
    lines.append("  " + "-" * (len(header) + 24))
    for item in summary["results"]:
        status = "OK" if item["status"] == "ok" else "FAIL"
        pages = str(item["n_pages"]) if item["n_pages"] is not None else "-"
        figs = str(item["figures"]) if item["figures"] is not None else "-"
        ocr_n = str(len(item["pages_needing_ocr"])) if item["status"] == "ok" else "-"
        detail = item["name"]
        if item["error"]:
            detail = f"{detail}  ({item['error']})"
        lines.append(f"  {status:<6}  {pages:>5}  {figs:>4}  {ocr_n:>3}  {detail}")
    return "\n".join(lines)

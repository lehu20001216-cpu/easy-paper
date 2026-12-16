"""CLI entrypoint for easy-paper v6 (`prepare`, `batch`, `compile`, `validate`)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pdf2md
from easy_paper.batch import batch_prepare, format_batch_summary
from easy_paper.compiler import (
    DEFAULT_THEME,
    THEMES,
    CompilationError,
    compile_from_text,
    resolve_theme,
)
from easy_paper.cropper import DEFAULT_PADDING
from easy_paper.fetch import FetchError
from easy_paper.ir_extract import IRExtractionError, extract_ir_json
from easy_paper.ir_schema import SCHEMA_VERSION, IRValidationError, validate_ir
from easy_paper.prepare import prepare_paper


def _parse_pages_arg(spec: str | None) -> list[int] | None:
    if not spec:
        return None
    pages: list[int] = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            start_s, end_s = part.split("-", 1)
            pages.extend(range(int(start_s), int(end_s) + 1))
        else:
            pages.append(int(part))
    return pages


def _resolve_pdf_and_default_out(
    pdf_arg: str | None,
    extracted_arg: str | None,
    out_arg: str | None,
    ir_path: Path | None,
) -> tuple[Path | None, Path]:
    pdf_path = Path(pdf_arg) if pdf_arg else None
    default_slug = "reading-guide"

    if extracted_arg:
        meta_file = Path(extracted_arg) / "meta.json"
        if meta_file.is_file():
            meta = json.loads(meta_file.read_text(encoding="utf-8"))
            if pdf_path is None and meta.get("pdf_path"):
                candidate = Path(meta["pdf_path"])
                if candidate.is_file():
                    pdf_path = candidate
        default_slug = Path(extracted_arg).name

    if pdf_path is not None and default_slug == "reading-guide":
        default_slug = pdf2md.slugify(pdf_path.stem) or "reading-guide"
    elif ir_path is not None and default_slug == "reading-guide":
        default_slug = pdf2md.slugify(ir_path.stem) or "reading-guide"

    out_pdf = Path(out_arg) if out_arg else Path("output/reading-guides") / f"{default_slug}.pdf"
    return pdf_path, out_pdf


def cmd_prepare(args: argparse.Namespace) -> int:
    try:
        explicit_pages = _parse_pages_arg(args.pages)
    except ValueError as err:
        print(f"ERROR: invalid --pages specification {args.pages!r}: {err}", file=sys.stderr)
        return 2

    try:
        theme = resolve_theme(args.theme)
    except ValueError as err:
        print(f"ERROR: invalid --theme: {err}", file=sys.stderr)
        return 2

    try:
        prepare_paper(
            pdf_path=args.pdf,
            out_root=args.out,
            dpi=args.dpi,
            force=args.force,
            all_pages=args.all_pages,
            explicit_pages=explicit_pages,
            theme=theme,
        )
    except (FetchError, FileNotFoundError, OSError, RuntimeError) as err:
        print(f"ERROR: {err}", file=sys.stderr)
        return 1
    return 0


def cmd_batch(args: argparse.Namespace) -> int:
    try:
        theme = resolve_theme(args.theme)
    except ValueError as err:
        print(f"ERROR: invalid --theme: {err}", file=sys.stderr)
        return 2

    try:
        summary = batch_prepare(
            directory=args.directory,
            out_root=args.out,
            dpi=args.dpi,
            force=args.force,
            recursive=args.recursive,
            all_pages=args.all_pages,
            json_summary=args.json_summary,
            theme=theme,
        )
    except (FileNotFoundError, OSError) as err:
        print(f"ERROR: {err}", file=sys.stderr)
        return 1

    print(format_batch_summary(summary))
    if args.json_summary:
        print(f"JSON summary written: {args.json_summary}")
    return 0 if summary["failed"] == 0 else 1


def cmd_compile(args: argparse.Namespace) -> int:
    try:
        theme = resolve_theme(args.theme)
    except ValueError as err:
        print(f"ERROR: invalid --theme: {err}", file=sys.stderr)
        return 2

    try:
        if args.ir == "-":
            raw_text = sys.stdin.read()
            ir_path = None
        else:
            ir_path = Path(args.ir)
            raw_text = ir_path.read_text(encoding="utf-8")

        pdf_path, out_pdf = _resolve_pdf_and_default_out(
            args.pdf, args.extracted, args.out, ir_path
        )
    except (FileNotFoundError, OSError, UnicodeDecodeError, json.JSONDecodeError) as err:
        print(f"ERROR: {err}", file=sys.stderr)
        return 1

    try:
        saved, warnings = compile_from_text(
            raw_text=raw_text,
            output_pdf=out_pdf,
            pdf_path=pdf_path,
            crop_dpi=args.dpi,
            padding=args.padding,
            keep_build_dir=args.keep_build_dir,
            theme=theme,
        )
    except (IRExtractionError, IRValidationError) as err:
        print(f"ERROR: {err}", file=sys.stderr)
        return 2
    except (CompilationError, FileNotFoundError, OSError, RuntimeError) as err:
        print(f"ERROR: {err}", file=sys.stderr)
        return 1

    print(f"compiled PDF ({theme}): {saved}")
    for w in warnings:
        print(f"  !! {w}", file=sys.stderr)
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    try:
        raw_text = sys.stdin.read() if args.ir == "-" else Path(args.ir).read_text(encoding="utf-8")
    except (FileNotFoundError, OSError, UnicodeDecodeError) as err:
        print(f"ERROR: {err}", file=sys.stderr)
        return 1

    try:
        ir_data = extract_ir_json(raw_text)
        validate_ir(ir_data, n_pages=args.n_pages)
    except (IRExtractionError, IRValidationError) as err:
        print(f"INVALID: {err}", file=sys.stderr)
        return 2
    print(f"VALID {SCHEMA_VERSION}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="easy-paper",
        description="easy-paper v6: Dual-Execution Shared JSON IR -> Typst PDF reading-guide CLI",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    theme_help = f"Editorial PDF layout theme: {', '.join(THEMES)} (default: {DEFAULT_THEME})"
    theme_metavar = "{" + ",".join(THEMES) + "}"

    p_prep = sub.add_parser(
        "prepare",
        help="0-token PDF extraction, key-page PNG rendering, and handoff/ bundle generation",
    )
    p_prep.add_argument(
        "pdf",
        help="Local PDF path, arXiv ID (e.g. 2401.12345), arXiv URL, or direct HTTPS PDF URL",
    )
    p_prep.add_argument("--out", default="output/extracted", help="Output root directory")
    p_prep.add_argument("--dpi", type=int, default=200, help="PNG render DPI for VLM inspection")
    p_prep.add_argument("--force", action="store_true", help="Bypass extraction cache")
    p_prep.add_argument("--all-pages", action="store_true", help="Render every PDF page to PNG")
    p_prep.add_argument("--pages", help="Explicit 1-based pages to render (e.g. '1,3-5')")
    p_prep.add_argument("--theme", default=DEFAULT_THEME, metavar=theme_metavar, help=theme_help)
    p_prep.set_defaults(func=cmd_prepare)

    p_batch = sub.add_parser(
        "batch",
        help="In-process batch prepare across a directory of PDFs with error isolation",
    )
    p_batch.add_argument("directory", help="Directory containing PDF files")
    p_batch.add_argument("--out", default="output/extracted", help="Output root directory")
    p_batch.add_argument("--dpi", type=int, default=200, help="PNG render DPI for VLM inspection")
    p_batch.add_argument("--force", action="store_true", help="Bypass extraction cache")
    p_batch.add_argument(
        "-r",
        "--recursive",
        action="store_true",
        help="Scan subdirectories recursively for PDFs",
    )
    p_batch.add_argument("--all-pages", action="store_true", help="Render every PDF page to PNG")
    p_batch.add_argument(
        "--json-summary",
        default=None,
        help="Optional path to write structured JSON batch summary",
    )
    p_batch.add_argument("--theme", default=DEFAULT_THEME, metavar=theme_metavar, help=theme_help)
    p_batch.set_defaults(func=cmd_batch)

    p_comp = sub.add_parser(
        "compile",
        help="Extract & validate guide-ir/v6 JSON, crop figures, and compile Typst PDF",
    )
    p_comp.add_argument(
        "ir", help="Path to guide-ir.json or raw pasted model output ('-' for stdin)"
    )
    p_comp.add_argument("--pdf", help="Path to source PDF for high-DPI figure cropping")
    p_comp.add_argument("--extracted", help="Extracted folder from `prepare` (auto-resolves --pdf)")
    p_comp.add_argument("--out", help="Target PDF path (versioned as -r2.pdf if exists)")
    p_comp.add_argument("--dpi", type=int, default=300, help="Crop DPI for embedded figures")
    p_comp.add_argument(
        "--padding", type=float, default=DEFAULT_PADDING, help="Normalized bbox padding"
    )
    p_comp.add_argument("--theme", default=DEFAULT_THEME, metavar=theme_metavar, help=theme_help)
    p_comp.add_argument(
        "--keep-build-dir", help="Optional directory to preserve Typst build artifacts"
    )
    p_comp.set_defaults(func=cmd_compile)

    p_val = sub.add_parser("validate", help="Extract and validate a guide-ir/v6 JSON payload")
    p_val.add_argument(
        "ir", help="Path to guide-ir.json or raw pasted model output ('-' for stdin)"
    )
    p_val.add_argument("--n-pages", type=int, default=None, help="Authoritative PDF page count")
    p_val.set_defaults(func=cmd_validate)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())

"""Deterministic Typst PDF compiler for guide-ir/v6."""

from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path
from typing import Any

from PIL import Image

from easy_paper.cropper import DEFAULT_PADDING, crop_figure, get_pdf_page_count
from easy_paper.ir_extract import extract_ir_json
from easy_paper.ir_schema import validate_ir
from save_guide import save_guide

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
TEMPLATE_PATH = TEMPLATES_DIR / "guide.typ"

THEMES: tuple[str, ...] = ("monograph", "swiss", "folio")
DEFAULT_THEME = "monograph"


class CompilationError(RuntimeError):
    """Raised when Typst PDF compilation fails."""


def resolve_theme(theme: str | None) -> str:
    """Validate and normalize an editorial PDF theme name."""
    if theme is None:
        return DEFAULT_THEME
    if not isinstance(theme, str):
        raise ValueError(f"Unknown theme {theme!r}. Available themes: {', '.join(THEMES)}.")
    normalized = theme.strip().lower()
    if normalized not in THEMES:
        raise ValueError(f"Unknown theme {theme!r}. Available themes: {', '.join(THEMES)}.")
    return normalized


# Editorial serif chain for body reading prose (CJK serif + Latin serif + symbol fallback)
PREFERRED_SERIF_FONTS = (
    "Noto Serif CJK SC",
    "Source Han Serif SC",
    "Songti SC",
    "STSong",
    "SimSun",
    "NSimSun",
    "Georgia",
    "Libertinus Serif",
    "Liberation Serif",
    "DejaVu Serif",
    "New Computer Modern",
    "DejaVu Sans",
)

# Clean sans-serif chain for headings, masthead metadata, tables, and Tufte sidenotes
PREFERRED_SANS_FONTS = (
    "Noto Sans CJK SC",
    "Source Han Sans SC",
    "PingFang SC",
    "Microsoft YaHei",
    "Hiragino Sans GB",
    "WenQuanYi Zen Hei",
    "DejaVu Sans",
    "Liberation Sans",
    "New Computer Modern",
)

# Monospace / tabular chain for code, DOIs, and statistical annotations
PREFERRED_MONO_FONTS = (
    "Noto Sans Mono CJK SC",
    "DejaVu Sans Mono",
    "Liberation Mono",
    "Consolas",
    "Menlo",
)


def load_typst():
    try:
        import typst

        return typst
    except ImportError as error:
        raise SystemExit(
            "typst is not installed for this interpreter.\n  fix: python -m pip install typst"
        ) from error


def resolve_font_chain(preferred: tuple[str, ...]) -> list[str]:
    """Filter preferred font families against system-installed Typst fonts.

    Eliminates 'unknown font family' warnings while guaranteeing CJK + Latin + symbol
    fallback coverage across Linux, macOS, and Windows.
    """
    typst = load_typst()
    available = typst.Fonts(include_system_fonts=True).families()
    avail_by_lower = {f.lower(): f for f in available}
    resolved = [
        avail_by_lower[name.lower()] for name in preferred if name.lower() in avail_by_lower
    ]
    if not resolved and available:
        resolved = [available[0]]
    return resolved


def compile_ir_to_pdf(
    ir_data: dict[str, Any],
    output_pdf: str | Path,
    pdf_path: str | Path | None = None,
    crop_dpi: int = 300,
    padding: float = DEFAULT_PADDING,
    keep_build_dir: str | Path | None = None,
    theme: str = DEFAULT_THEME,
) -> tuple[Path, list[str]]:
    """Validate guide-ir/v6, crop verified figures, compile Typst to PDF, and version-save.

    Returns:
        (saved_pdf_path, warning_messages)
    """
    resolved_theme = resolve_theme(theme)
    n_pages = get_pdf_page_count(pdf_path) if pdf_path is not None else None
    validated = validate_ir(ir_data, n_pages=n_pages)

    warnings_out: list[str] = []

    tmp_ctx = None
    if keep_build_dir is not None:
        build_dir = Path(keep_build_dir)
        build_dir.mkdir(parents=True, exist_ok=True)
    else:
        tmp_ctx = tempfile.TemporaryDirectory(prefix="easy-paper-build-")
        build_dir = Path(tmp_ctx.name)

    try:
        # 1. Crop verified figures/tables (respecting inspected: true)
        crops_dir = build_dir / "crops"
        for idx, fig in enumerate(validated.get("figures", [])):
            bbox = fig.get("bbox")
            inspected = fig.get("inspected", False)
            if not inspected:
                fig["_crop_path"] = None
                fig["_crop_aspect"] = None
                fig["_fallback_reason"] = "模型尚未视觉核验该图表（inspected: false）"
                continue
            if not bbox:
                fig["_crop_path"] = None
                fig["_crop_aspect"] = None
                fig["_fallback_reason"] = "未提供归一化裁剪坐标 bbox"
                continue
            if pdf_path is None:
                fig["_crop_path"] = None
                fig["_crop_aspect"] = None
                fig["_fallback_reason"] = "未提供原论文 PDF 路径，跳过自动裁图"
                continue

            crop_filename = f"fig-{idx + 1:02d}-p{fig['page']}.png"
            crop_dest = crops_dir / crop_filename
            try:
                crop_figure(
                    pdf_path=pdf_path,
                    page=fig["page"],
                    bbox=bbox,
                    out_path=crop_dest,
                    padding=padding,
                    dpi=crop_dpi,
                )
                with Image.open(crop_dest) as im:
                    aspect = round(im.width / im.height, 3) if im.height > 0 else None
                fig["_crop_path"] = f"crops/{crop_filename}"
                fig["_crop_aspect"] = aspect
                fig["_fallback_reason"] = None
            except Exception as exc:
                fig["_crop_path"] = None
                fig["_crop_aspect"] = None
                fig["_fallback_reason"] = f"裁图失败（{exc}）"
                warnings_out.append(f"Figure {fig.get('id')} crop failed: {exc}")

        # 2. Inject resolved theme & serif / sans / mono font chains for zero-tofu rendering
        serif_chain = resolve_font_chain(PREFERRED_SERIF_FONTS)
        sans_chain = resolve_font_chain(PREFERRED_SANS_FONTS)
        mono_chain = resolve_font_chain(PREFERRED_MONO_FONTS)
        validated["_render"] = {
            "theme": resolved_theme,
            "serif_fonts": serif_chain,
            "sans_fonts": sans_chain,
            "mono_fonts": mono_chain,
        }

        # 3. Copy modular Typst templates and write render-data.json
        for tpl_file in sorted(TEMPLATES_DIR.glob("*.typ")):
            shutil.copyfile(tpl_file, build_dir / tpl_file.name)
        (build_dir / "render-data.json").write_text(
            json.dumps(validated, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        # 4. Compile via Typst
        typst = load_typst()
        try:
            pdf_bytes, typst_warnings = typst.compile_with_warnings(
                str(build_dir / "guide.typ"),
                root=str(build_dir),
            )
        except Exception as exc:
            raise CompilationError(f"Typst compilation failed: {exc}") from exc
        for tw in typst_warnings or []:
            warnings_out.append(f"Typst warning: {tw}")

        draft_pdf = build_dir / "draft.pdf"
        draft_pdf.write_bytes(pdf_bytes)

        # 5. Non-overwriting binary save (-r2.pdf, -r3.pdf, ...)
        saved = save_guide(draft_pdf, output_pdf)
        return saved, warnings_out
    finally:
        if tmp_ctx is not None:
            tmp_ctx.cleanup()


def compile_from_text(
    raw_text: str,
    output_pdf: str | Path,
    pdf_path: str | Path | None = None,
    crop_dpi: int = 300,
    padding: float = DEFAULT_PADDING,
    keep_build_dir: str | Path | None = None,
    theme: str = DEFAULT_THEME,
) -> tuple[Path, list[str]]:
    """Fault-tolerantly extract JSON IR from raw text (e.g. pasted web model output) and compile."""
    ir_data = extract_ir_json(raw_text)
    return compile_ir_to_pdf(
        ir_data=ir_data,
        output_pdf=output_pdf,
        pdf_path=pdf_path,
        crop_dpi=crop_dpi,
        padding=padding,
        keep_build_dir=keep_build_dir,
        theme=theme,
    )

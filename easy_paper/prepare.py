"""Layer 1 `prepare` pipeline: 0-token extraction, key-page PNG rendering, and handoff bundle."""

from __future__ import annotations

import importlib.resources
import json
import shutil
from collections.abc import Iterable
from pathlib import Path

import pdf2md
from easy_paper.compiler import DEFAULT_THEME, THEMES, resolve_theme
from easy_paper.cropper import render_key_pages
from easy_paper.fetch import DEFAULT_TIMEOUT, resolve_pdf_source

PROMPT_TEMPLATE_PATH = Path(__file__).resolve().parent.parent / "prompts" / "layer2_web_prompt.md"


def load_prompt_template() -> str:
    """Load the Layer 2 Web Prompt from packaged resources, with repo-root fallback."""
    try:
        packaged = importlib.resources.files("easy_paper").joinpath(
            "prompts", "layer2_web_prompt.md"
        )
        if packaged.is_file():
            return packaged.read_text(encoding="utf-8")
    except (FileNotFoundError, ModuleNotFoundError, OSError):
        pass
    return PROMPT_TEMPLATE_PATH.read_text(encoding="utf-8")


def select_key_pages(
    figures: list[dict],
    meta: dict,
    all_pages: bool = False,
    explicit_pages: Iterable[int] | None = None,
    max_pages: int = 12,
) -> list[int]:
    """Choose 1-based PDF pages worth rendering for VLM figure/table/OCR inspection."""
    n_pages = int(meta.get("n_pages", 0) or 0)
    if explicit_pages:
        return sorted({p for p in explicit_pages if 1 <= p <= n_pages})
    if all_pages and n_pages > 0:
        return list(range(1, n_pages + 1))

    # Always include all scanned/OCR-needed pages so Layer 2 vision models can read them directly.
    ocr_pages: set[int] = {
        p
        for p in (meta.get("pages_needing_ocr", []) or [])
        if isinstance(p, int) and not isinstance(p, bool) and 1 <= p <= n_pages
    }

    fig_table_pages: set[int] = set()
    for fig in figures:
        p = fig.get("page")
        if isinstance(p, int) and not isinstance(p, bool) and 1 <= p <= n_pages:
            fig_table_pages.add(p)
    for p in meta.get("pages_with_tables", []) or []:
        if isinstance(p, int) and not isinstance(p, bool) and 1 <= p <= n_pages:
            fig_table_pages.add(p)

    selected = set(ocr_pages)
    remaining_budget = max(0, max_pages - len(selected))
    for p in sorted(fig_table_pages - selected)[:remaining_budget]:
        selected.add(p)

    # Always include page 1 if nothing was indexed so the VLM can still verify title/layout
    if not selected and n_pages >= 1:
        selected.add(1)

    return sorted(selected)


def build_prefilled_prompt(meta: dict, figures: list[dict], rendered_pages: list[Path]) -> str:
    """Attach paper-specific context header onto the standalone Layer 2 Web Prompt."""
    base_prompt = load_prompt_template()

    warnings = meta.get("warnings", []) or []
    warn_block = "\n".join(f"- {w}" for w in warnings) if warnings else "- 无"
    fig_block = (
        "\n".join(
            f"- {f.get('id')} (PDF p. {f.get('page')}): {f.get('caption', '')[:160]}"
            for f in figures
        )
        if figures
        else "- 未在文本中索引到图注/表注（请核对 body.md 或已渲染页面）"
    )
    png_names = ", ".join(p.name for p in rendered_pages) if rendered_pages else "无"
    ocr_pages = sorted(
        {
            p
            for p in (meta.get("pages_needing_ocr", []) or [])
            if isinstance(p, int) and not isinstance(p, bool) and p >= 1
        }
    )
    ocr_note = ""
    if ocr_pages:
        ocr_page_list = ", ".join(str(p) for p in ocr_pages)
        ocr_note = (
            f"- **扫描/需视觉直读页面 (`pages_needing_ocr`)**: PDF p. {ocr_page_list} "
            "（已自动渲染为 `page-*.png` 并打包至 `handoff/`；请直接通过视觉模型阅读这些页面图像中的正文、公式与图表，勿仅依赖可能缺失的 `body.md` 文本）\n"
        )

    header = (
        "## 本次论文预处理上下文（由 Layer 1 CLI 自动填充）\n\n"
        f"- **总页数 (`n_pages`)**: `{meta.get('n_pages')}`\n"
        f"- **PDF 类型**: `{meta.get('pdf_kind')}`\n"
        f"- **已上传关键页面 PNG**: {png_names}\n"
        f"{ocr_note}"
        f"- **Stage 1 启发式预警**:\n{warn_block}\n"
        f"- **文本索引到的图表目录 (`figures.json`)**:\n{fig_block}\n\n"
        "---\n\n"
    )
    return header + base_prompt


def prepare_paper(
    pdf_path: str | Path,
    out_root: str | Path = "output/extracted",
    dpi: int = 200,
    force: bool = False,
    all_pages: bool = False,
    explicit_pages: Iterable[int] | None = None,
    timeout: float = DEFAULT_TIMEOUT,
    theme: str = DEFAULT_THEME,
) -> Path:
    """Run Layer 1 prepare: resolve/fetch PDF, extract text/meta/figures, render key PNGs, and package handoff/."""
    resolved_theme = resolve_theme(theme)
    resolved_pdf = resolve_pdf_source(
        pdf_path,
        download_dir=Path(out_root) / "_downloads",
        timeout=timeout,
    )
    extracted_dir = pdf2md.run(resolved_pdf, out_root, force=force)

    meta = json.loads((extracted_dir / "meta.json").read_text(encoding="utf-8"))
    figures = json.loads((extracted_dir / "figures.json").read_text(encoding="utf-8"))

    key_pages = select_key_pages(
        figures=figures,
        meta=meta,
        all_pages=all_pages,
        explicit_pages=explicit_pages,
    )
    pages_dir = extracted_dir / "pages"
    if pages_dir.is_dir():
        for old_png in pages_dir.glob("page-*.png"):
            old_png.unlink()
    rendered_pngs = render_key_pages(resolved_pdf, key_pages, pages_dir, dpi=dpi)

    # Package handoff/ bundle for Split-Brain Web Model workflow
    handoff_dir = extracted_dir / "handoff"
    handoff_dir.mkdir(parents=True, exist_ok=True)
    for old_png in handoff_dir.glob("page-*.png"):
        old_png.unlink()
    for fname in ("body.md", "meta.json", "figures.json"):
        src = extracted_dir / fname
        if src.is_file():
            shutil.copyfile(src, handoff_dir / fname)

    for png in rendered_pngs:
        shutil.copyfile(png, handoff_dir / png.name)

    prompt_text = build_prefilled_prompt(meta, figures, rendered_pngs)
    (handoff_dir / "PROMPT.md").write_text(prompt_text, encoding="utf-8")

    theme_flag = f" --theme {resolved_theme}" if resolved_theme != DEFAULT_THEME else ""
    theme_choices = " | ".join(THEMES)
    readme_handoff = (
        "easy-paper v6 Split-Brain Handoff 操作指引\n"
        "==========================================\n\n"
        "1. 将本文件夹内的 body.md 与所有 page-*.png 上传到 Web Gemini / Neon 等强视觉大模型。\n"
        "2. 复制并发送 PROMPT.md 中的全部内容。\n"
        "3. 将模型返回的全部文本（无需手动删除前后说明或 ```json 围栏）保存为 guide-ir.txt 或 guide-ir.json。\n"
        "4. 在本地运行确定性编译命令生成 PDF（可选排版主题 --theme "
        f"{theme_choices}，默认 {DEFAULT_THEME}）：\n\n"
        f'   python -m easy_paper compile guide-ir.txt --extracted "{extracted_dir}"{theme_flag}\n'
    )
    (handoff_dir / "README_HANDOFF.txt").write_text(readme_handoff, encoding="utf-8")

    print(f"handoff ready: {handoff_dir} ({len(rendered_pngs)} page PNGs at {dpi} DPI)")
    return extracted_dir

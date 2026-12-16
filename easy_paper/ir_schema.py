"""Strict schema validation and normalization for guide-ir/v6."""

from __future__ import annotations

import copy
from typing import Any

SCHEMA_VERSION = "guide-ir/v6"

PAPER_TYPES = (
    "empirical",
    "review",
    "theoretical",
    "meta_analysis",
    "methodological",
)

# Canonical epistemic tags (stored with square brackets for consistent rendering)
EPISTEMIC_TAGS = (
    "[因果]",
    "[相关性]",
    "[作者推断]",
    "[综述作者观点·未核原文]",
    "[原研究结果]",
    "[领域共识]",
    "[提取预警]",
    "[方法局限]",
)
_EPISTEMIC_BY_BARE = {tag.strip("[]"): tag for tag in EPISTEMIC_TAGS}

REVIEW_ATTRIBUTIONS = {
    "a": "(a) 原研究结果",
    "b": "(b) 综述作者观点·未核原文",
    "c": "(c) 领域共识",
}

WRITING_MOVE_TYPES = (
    "Introduction",
    "Methods",
    "Results",
    "Discussion",
    "Synthesis",
)

MIN_BBOX_SPAN = 0.01


class IRValidationError(ValueError):
    """Raised when a guide-ir/v6 payload fails schema validation."""

    def __init__(self, errors: list[str]):
        self.errors = errors
        bullet_list = "\n".join(f"  - {err}" for err in errors)
        super().__init__(f"Invalid {SCHEMA_VERSION} ({len(errors)} error(s)):\n{bullet_list}")


def _is_nonempty_str(val: Any) -> bool:
    return isinstance(val, str) and bool(val.strip())


def _is_int(val: Any) -> bool:
    # bool is a subclass of int in Python; reject booleans explicitly
    return isinstance(val, int) and not isinstance(val, bool)


def _is_number(val: Any) -> bool:
    return isinstance(val, (int, float)) and not isinstance(val, bool)


def _is_table_scalar(val: Any) -> bool:
    return isinstance(val, (str, int, float)) and not isinstance(val, bool)


def _validate_optional_str(obj: dict[str, Any], key: str, path: str, errors: list[str]) -> None:
    if key in obj and obj[key] is not None and not isinstance(obj[key], str):
        errors.append(f"{path}: must be a string or null (got {type(obj[key]).__name__})")


def _validate_str_list(obj: dict[str, Any], key: str, path: str, errors: list[str]) -> list[str]:
    val = obj.get(key)
    if val is None:
        obj[key] = []
        return []
    if not isinstance(val, list) or not all(isinstance(x, str) for x in val):
        errors.append(f"{path}: must be a list of strings")
        return []
    return val


def _validate_table(table: Any, path: str, errors: list[str]) -> dict[str, Any] | None:
    if table is None:
        return None
    if not isinstance(table, dict):
        errors.append(f"{path}: must be an object or null (got {type(table).__name__})")
        return None

    raw_headers = table.get("headers")
    norm_headers: list[Any] = []
    if raw_headers is None:
        norm_headers = []
    elif not isinstance(raw_headers, list):
        errors.append(f"{path}.headers: must be a list of strings/scalars or null")
    else:
        for hidx, h in enumerate(raw_headers):
            if _is_table_scalar(h):
                norm_headers.append(h)
            else:
                errors.append(
                    f"{path}.headers[{hidx}]: must be a string or number (got {type(h).__name__})"
                )

    raw_rows = table.get("rows")
    norm_rows: list[list[Any]] = []
    ncols = len(norm_headers)
    if raw_rows is None:
        norm_rows = []
    elif not isinstance(raw_rows, list):
        errors.append(f"{path}.rows: must be a list of rows or null")
    else:
        for ridx, row in enumerate(raw_rows):
            if not isinstance(row, list):
                errors.append(f"{path}.rows[{ridx}]: must be a list of cells")
                continue
            norm_row: list[Any] = []
            for cidx, cell in enumerate(row):
                if cell is None:
                    norm_row.append("—")
                elif _is_table_scalar(cell):
                    norm_row.append(cell)
                else:
                    errors.append(
                        f"{path}.rows[{ridx}][{cidx}]: must be a string, number, or null "
                        f"(got {type(cell).__name__})"
                    )
            if ncols > 0:
                if len(norm_row) < ncols:
                    norm_row.extend(["—"] * (ncols - len(norm_row)))
                elif len(norm_row) > ncols:
                    errors.append(
                        f"{path}.rows[{ridx}]: has {len(norm_row)} cells, exceeding {ncols} headers"
                    )
            norm_rows.append(norm_row)

    table["headers"] = norm_headers
    table["rows"] = norm_rows
    return table


def _normalize_epistemic_tag(tag: Any, path: str, errors: list[str]) -> str | None:
    if not _is_nonempty_str(tag):
        errors.append(f"{path}: must be a non-empty string")
        return None
    stripped = tag.strip()
    if stripped in EPISTEMIC_TAGS:
        return stripped
    bare = stripped.strip("[]")
    if bare in _EPISTEMIC_BY_BARE:
        return _EPISTEMIC_BY_BARE[bare]
    errors.append(
        f"{path}: invalid epistemic tag {tag!r}; expected one of {', '.join(EPISTEMIC_TAGS)}"
    )
    return None


def _validate_optional_review_attribution(
    obj: dict[str, Any], path: str, errors: list[str]
) -> None:
    if "review_attribution" in obj and obj["review_attribution"] is not None:
        attr = obj["review_attribution"]
        if not isinstance(attr, str) or attr.lower() not in REVIEW_ATTRIBUTIONS:
            errors.append(
                f"{path}.review_attribution: invalid value {attr!r}; expected 'a', 'b', or 'c'"
            )
        else:
            obj["review_attribution"] = attr.lower()


def _validate_page(page: Any, path: str, n_pages: int | None, errors: list[str]) -> None:
    if not _is_int(page):
        errors.append(
            f"{path}: must be an integer 1-based PDF page number (got {type(page).__name__}: {page!r})"
        )
        return
    if page < 1:
        errors.append(f"{path}: page {page} must be >= 1")
    elif n_pages is not None and page > n_pages:
        errors.append(f"{path}: page {page} exceeds document page count n_pages={n_pages}")


def _validate_optional_pages(
    obj: dict[str, Any], key: str, path: str, n_pages: int | None, errors: list[str]
) -> None:
    val = obj.get(key)
    if val is None:
        obj[key] = []
        return
    if not isinstance(val, list):
        errors.append(f"{path}: must be a list of integer page numbers")
        return
    for idx, p in enumerate(val):
        _validate_page(p, f"{path}[{idx}]", n_pages, errors)


def _validate_bbox(bbox: Any, path: str, errors: list[str]) -> list[float] | None:
    if not isinstance(bbox, list) or len(bbox) != 4:
        errors.append(f"{path}: must be a 4-element list [x0, y0, x1, y1]")
        return None
    if not all(_is_number(v) for v in bbox):
        errors.append(f"{path}: all 4 bbox coordinates must be numbers in [0, 1]")
        return None
    x0, y0, x1, y1 = (float(v) for v in bbox)
    ok = True
    if not (0.0 <= x0 <= 1.0 and 0.0 <= x1 <= 1.0):
        errors.append(f"{path}: x0={x0}, x1={x1} must be within [0, 1]")
        ok = False
    if not (0.0 <= y0 <= 1.0 and 0.0 <= y1 <= 1.0):
        errors.append(f"{path}: y0={y0}, y1={y1} must be within [0, 1]")
        ok = False
    if x0 >= x1:
        errors.append(f"{path}: x0 ({x0}) must be strictly less than x1 ({x1})")
        ok = False
    elif (x1 - x0) < MIN_BBOX_SPAN:
        errors.append(f"{path}: bbox width ({x1 - x0:.4f}) is smaller than minimum {MIN_BBOX_SPAN}")
        ok = False
    if y0 >= y1:
        errors.append(f"{path}: y0 ({y0}) must be strictly less than y1 ({y1})")
        ok = False
    elif (y1 - y0) < MIN_BBOX_SPAN:
        errors.append(
            f"{path}: bbox height ({y1 - y0:.4f}) is smaller than minimum {MIN_BBOX_SPAN}"
        )
        ok = False
    return [x0, y0, x1, y1] if ok else None


def validate_ir(ir: dict[str, Any], n_pages: int | None = None) -> dict[str, Any]:
    """Validate and return a normalized copy of a guide-ir/v6 dictionary.

    Args:
        ir: Parsed JSON dictionary.
        n_pages: Optional authoritative PDF page count. When provided (or present in
            ir["paper"]["n_pages"]), every page reference is checked against 1..n_pages.

    Raises:
        IRValidationError: with all detected schema errors.
    """
    if not isinstance(ir, dict):
        raise IRValidationError([f"root: expected JSON object, got {type(ir).__name__}"])

    data = copy.deepcopy(ir)
    errors: list[str] = []

    # 1. Schema version
    if data.get("schema") != SCHEMA_VERSION:
        errors.append(f"schema: expected {SCHEMA_VERSION!r}, got {data.get('schema')!r}")

    # 2. Paper metadata
    paper = data.get("paper")
    if not isinstance(paper, dict):
        errors.append("paper: must be an object")
        paper = {}
    else:
        for req in ("title", "paper_type"):
            if not _is_nonempty_str(paper.get(req)):
                errors.append(f"paper.{req}: required non-empty string")

        ptype = paper.get("paper_type")
        if _is_nonempty_str(ptype) and ptype not in PAPER_TYPES:
            errors.append(
                f"paper.paper_type: invalid value {ptype!r}; expected one of {', '.join(PAPER_TYPES)}"
            )

        authors = paper.get("authors")
        if (
            not isinstance(authors, list)
            or not authors
            or not all(_is_nonempty_str(a) for a in authors)
        ):
            errors.append("paper.authors: must be a non-empty list of strings")

        if "n_pages" in paper and paper["n_pages"] is not None:
            if not _is_int(paper["n_pages"]) or paper["n_pages"] < 1:
                errors.append("paper.n_pages: must be a positive integer")
            elif n_pages is None:
                n_pages = paper["n_pages"]

        if "year" in paper and paper["year"] is not None:
            if not (_is_int(paper["year"]) or _is_nonempty_str(paper["year"])):
                errors.append("paper.year: must be an integer, string, or null")

        _validate_optional_str(paper, "venue", "paper.venue", errors)
        _validate_optional_str(paper, "doi", "paper.doi", errors)

    # 3. Top-level extraction warnings (single source of truth)
    _validate_str_list(data, "extraction_warnings", "extraction_warnings", errors)

    # 4. Executive Brief (Layer 1 of inverted-pyramid progressive disclosure)
    brief = data.get("executive_brief")
    if not isinstance(brief, dict):
        errors.append("executive_brief: must be an object")
    else:
        for req in ("one_line_takeaway", "triage_verdict"):
            if not _is_nonempty_str(brief.get(req)):
                errors.append(f"executive_brief.{req}: required non-empty string")

        tags = brief.get("epistemic_tags")
        if tags is None:
            brief["epistemic_tags"] = []
        elif not isinstance(tags, list):
            errors.append("executive_brief.epistemic_tags: must be a list")
        else:
            normalized_tags = []
            for idx, tag in enumerate(tags):
                norm = _normalize_epistemic_tag(
                    tag, f"executive_brief.epistemic_tags[{idx}]", errors
                )
                if norm:
                    normalized_tags.append(norm)
            brief["epistemic_tags"] = normalized_tags

        _validate_str_list(brief, "key_numbers", "executive_brief.key_numbers", errors)

    # 5. Variable-cardinality background_threads[]
    bg_threads = data.get("background_threads")
    if not isinstance(bg_threads, list) or not bg_threads:
        errors.append("background_threads: must be a non-empty list of background thread objects")
    else:
        for idx, thread in enumerate(bg_threads):
            tp = f"background_threads[{idx}]"
            if not isinstance(thread, dict):
                errors.append(f"{tp}: must be an object")
                continue
            if not _is_nonempty_str(thread.get("label")):
                errors.append(f"{tp}.label: required non-empty string")
            if not _is_nonempty_str(thread.get("summary")):
                errors.append(f"{tp}.summary: required non-empty string")
            if "epistemic_tag" in thread and thread["epistemic_tag"] is not None:
                norm = _normalize_epistemic_tag(
                    thread["epistemic_tag"], f"{tp}.epistemic_tag", errors
                )
                if norm:
                    thread["epistemic_tag"] = norm
            _validate_optional_pages(thread, "pages", f"{tp}.pages", n_pages, errors)

    # 6. Variable-cardinality research_questions[] (RQ1, RQ2, ... with claim -> evidence -> boundary)
    rqs = data.get("research_questions")
    if rqs is None:
        data["research_questions"] = []
        rqs = []
    if not isinstance(rqs, list):
        errors.append("research_questions: must be a list of research question objects")
        rqs = []
    else:
        for idx, rq in enumerate(rqs):
            rp = f"research_questions[{idx}]"
            if not isinstance(rq, dict):
                errors.append(f"{rp}: must be an object")
                continue
            _validate_optional_str(rq, "id", f"{rp}.id", errors)
            if not _is_nonempty_str(rq.get("question")):
                errors.append(f"{rp}.question: required non-empty string")
            claims = rq.get("claims")
            if not isinstance(claims, list) or not claims:
                errors.append(f"{rp}.claims: must be a non-empty list of claim objects")
                continue
            for cidx, clm in enumerate(claims):
                cp = f"{rp}.claims[{cidx}]"
                if not isinstance(clm, dict):
                    errors.append(f"{cp}: must be an object")
                    continue
                for req in ("claim", "evidence", "boundary"):
                    if not _is_nonempty_str(clm.get(req)):
                        errors.append(f"{cp}.{req}: required non-empty string")
                norm_tag = _normalize_epistemic_tag(
                    clm.get("epistemic_tag"), f"{cp}.epistemic_tag", errors
                )
                if norm_tag:
                    clm["epistemic_tag"] = norm_tag
                _validate_optional_review_attribution(clm, cp, errors)
                _validate_optional_pages(clm, "pages", f"{cp}.pages", n_pages, errors)

    # 7. Variable-cardinality review_axes[] (for review / meta-analysis organization)
    axes = data.get("review_axes")
    if axes is None:
        data["review_axes"] = []
        axes = []
    if not isinstance(axes, list):
        errors.append("review_axes: must be a list of review axis objects")
        axes = []
    else:
        for idx, ax in enumerate(axes):
            ap = f"review_axes[{idx}]"
            if not isinstance(ax, dict):
                errors.append(f"{ap}: must be an object")
                continue
            if not _is_nonempty_str(ax.get("axis")):
                errors.append(f"{ap}.axis: required non-empty string")
            if not _is_nonempty_str(ax.get("summary")):
                errors.append(f"{ap}.summary: required non-empty string")
            if "epistemic_tag" in ax and ax["epistemic_tag"] is not None:
                norm = _normalize_epistemic_tag(ax["epistemic_tag"], f"{ap}.epistemic_tag", errors)
                if norm:
                    ax["epistemic_tag"] = norm
            _validate_optional_review_attribution(ax, ap, errors)
            _validate_optional_pages(ax, "pages", f"{ap}.pages", n_pages, errors)
            _validate_str_list(ax, "key_points", f"{ap}.key_points", errors)

    if not rqs and not axes:
        errors.append(
            "research_questions / review_axes: at least one of research_questions or review_axes must be non-empty"
        )

    # 8. Methodology or Review Framework
    method = data.get("methodology_or_framework")
    if not isinstance(method, dict):
        errors.append("methodology_or_framework: must be an object")
    else:
        _validate_optional_str(method, "title", "methodology_or_framework.title", errors)
        if not _is_nonempty_str(method.get("summary")):
            errors.append("methodology_or_framework.summary: required non-empty string")
        _validate_str_list(method, "steps", "methodology_or_framework.steps", errors)
        _validate_optional_pages(method, "pages", "methodology_or_framework.pages", n_pages, errors)
        if "table" in method:
            method["table"] = _validate_table(
                method["table"], "methodology_or_framework.table", errors
            )

    # 9. Deep-dive sections (optional list; conclusion-style Information Scent headlines)
    deep_dive = data.get("deep_dive")
    if deep_dive is None:
        data["deep_dive"] = []
        deep_dive = []
    if not isinstance(deep_dive, list):
        errors.append("deep_dive: must be a list of section objects")
    else:
        for idx, sec in enumerate(deep_dive):
            sp = f"deep_dive[{idx}]"
            if not isinstance(sec, dict):
                errors.append(f"{sp}: must be an object")
                continue
            if not _is_nonempty_str(sec.get("heading")):
                errors.append(f"{sp}.heading: required non-empty string")
            if not _is_nonempty_str(sec.get("summary")):
                errors.append(f"{sp}.summary: required non-empty string")
            _validate_optional_pages(sec, "pages", f"{sp}.pages", n_pages, errors)

            blocks = sec.get("blocks")
            if blocks is None:
                sec["blocks"] = []
                blocks = []
            if not isinstance(blocks, list):
                errors.append(f"{sp}.blocks: must be a list")
            else:
                for bidx, blk in enumerate(blocks):
                    bp = f"{sp}.blocks[{bidx}]"
                    if not isinstance(blk, dict):
                        errors.append(f"{bp}: must be an object")
                        continue
                    _validate_optional_str(blk, "title", f"{bp}.title", errors)
                    if not _is_nonempty_str(blk.get("content")):
                        errors.append(f"{bp}.content: required non-empty string")
                    if "epistemic_tag" in blk and blk["epistemic_tag"] is not None:
                        norm = _normalize_epistemic_tag(
                            blk["epistemic_tag"], f"{bp}.epistemic_tag", errors
                        )
                        if norm:
                            blk["epistemic_tag"] = norm
                    _validate_optional_review_attribution(blk, bp, errors)
                    if "page" in blk and blk["page"] is not None:
                        _validate_page(blk["page"], f"{bp}.page", n_pages, errors)
                    _validate_optional_pages(blk, "pages", f"{bp}.pages", n_pages, errors)
                    _validate_str_list(blk, "bullets", f"{bp}.bullets", errors)
                    if "table" in blk:
                        blk["table"] = _validate_table(blk["table"], f"{bp}.table", errors)

    # 10. Figures / tables with bbox + inspected verification
    figures = data.get("figures")
    if figures is None:
        data["figures"] = []
        figures = []
    if not isinstance(figures, list):
        errors.append("figures: must be a list (may be empty if paper has no key figures)")
    else:
        for idx, fig in enumerate(figures):
            fp = f"figures[{idx}]"
            if not isinstance(fig, dict):
                errors.append(f"{fp}: must be an object")
                continue
            if not _is_nonempty_str(fig.get("id")):
                errors.append(f"{fp}.id: required non-empty string (e.g. 'Fig. 1')")
            _validate_optional_str(fig, "title", f"{fp}.title", errors)
            if not _is_nonempty_str(fig.get("what_to_look_at")):
                errors.append(f"{fp}.what_to_look_at: required non-empty string")
            _validate_page(fig.get("page"), f"{fp}.page", n_pages, errors)

            inspected = fig.get("inspected")
            if not isinstance(inspected, bool):
                errors.append(f"{fp}.inspected: required boolean (true only if visually verified)")

            bbox = fig.get("bbox")
            if bbox is not None:
                norm_bbox = _validate_bbox(bbox, f"{fp}.bbox", errors)
                if norm_bbox is not None:
                    fig["bbox"] = norm_bbox

    # 11. Post-reading English writing micro-exercises (IMRaD)
    exercises = data.get("writing_exercises")
    if not isinstance(exercises, list) or not exercises:
        errors.append("writing_exercises: must be a non-empty list of writing micro-exercises")
    else:
        for idx, ex in enumerate(exercises):
            ep = f"writing_exercises[{idx}]"
            if not isinstance(ex, dict):
                errors.append(f"{ep}: must be an object")
                continue
            mtype = ex.get("move_type")
            if not _is_nonempty_str(mtype) or mtype not in WRITING_MOVE_TYPES:
                errors.append(
                    f"{ep}.move_type: invalid value {mtype!r}; expected one of {', '.join(WRITING_MOVE_TYPES)}"
                )
            for req in ("source_sentence", "problem_solved", "transfer_rule", "practice_prompt"):
                if not _is_nonempty_str(ex.get(req)):
                    errors.append(f"{ep}.{req}: required non-empty string")
            _validate_optional_str(ex, "move_name", f"{ep}.move_name", errors)
            _validate_optional_str(ex, "caution", f"{ep}.caution", errors)
            _validate_page(ex.get("page"), f"{ep}.page", n_pages, errors)

    # 12. Optional socratic_tutor hooks
    socratic = data.get("socratic_hooks")
    if socratic is not None:
        if not isinstance(socratic, dict):
            errors.append("socratic_hooks: must be an object when provided")
        else:
            for key in ("deep_dive_questions", "grading_rubric"):
                _validate_str_list(socratic, key, f"socratic_hooks.{key}", errors)

    if errors:
        raise IRValidationError(errors)

    return data

"""Strict schema validation and normalization for guide-ir/v5."""
from __future__ import annotations

import copy
from typing import Any

SCHEMA_VERSION = "guide-ir/v5"

PAPER_TYPES = (
    "empirical",
    "review",
    "theoretical",
    "meta_analysis",
    "methodological",
)

# Canonical epistemic tags (stored with square brackets for foreground rendering)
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
    """Raised when a guide-ir/v5 payload fails schema validation."""

    def __init__(self, errors: list[str]):
        self.errors = errors
        bullet_list = "\n".join(f"  - {err}" for err in errors)
        super().__init__(f"Invalid guide-ir/v5 ({len(errors)} error(s)):\n{bullet_list}")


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
        errors.append(
            f"{path}: must be a string or null (got {type(obj[key]).__name__})"
        )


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


def _validate_pages_list(pages: Any, path: str, n_pages: int | None, errors: list[str]) -> None:
    if not isinstance(pages, list):
        errors.append(f"{path}: must be a list of integer page numbers")
        return
    for idx, p in enumerate(pages):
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
        errors.append(f"{path}: bbox height ({y1 - y0:.4f}) is smaller than minimum {MIN_BBOX_SPAN}")
        ok = False
    return [x0, y0, x1, y1] if ok else None


def validate_ir(ir: dict[str, Any], n_pages: int | None = None) -> dict[str, Any]:
    """Validate and return a normalized copy of a guide-ir/v5 dictionary.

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
        errors.append(
            f"schema: expected {SCHEMA_VERSION!r}, got {data.get('schema')!r}"
        )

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
        if not isinstance(authors, list) or not authors or not all(_is_nonempty_str(a) for a in authors):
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

    # 3. Page 1 strict 1-minute causal logic-chain card
    p1 = data.get("page1_card")
    if not isinstance(p1, dict):
        errors.append("page1_card: must be an object")
    else:
        for req in (
            "one_line_takeaway",
            "triage_verdict",
            "background",
            "research_question",
            "methods_or_organization",
            "core_results",
            "conclusion_and_boundaries",
        ):
            if not _is_nonempty_str(p1.get(req)):
                errors.append(f"page1_card.{req}: required non-empty string")

        tags = p1.get("epistemic_tags")
        if tags is None:
            p1["epistemic_tags"] = []
        elif not isinstance(tags, list):
            errors.append("page1_card.epistemic_tags: must be a list")
        else:
            normalized_tags = []
            for idx, tag in enumerate(tags):
                norm = _normalize_epistemic_tag(tag, f"page1_card.epistemic_tags[{idx}]", errors)
                if norm:
                    normalized_tags.append(norm)
            p1["epistemic_tags"] = normalized_tags

        key_nums = p1.get("key_numbers")
        if key_nums is None:
            p1["key_numbers"] = []
        elif not isinstance(key_nums, list) or not all(isinstance(k, str) for k in key_nums):
            errors.append("page1_card.key_numbers: must be a list of strings")

    # 4. Deep-dive sections
    deep_dive = data.get("deep_dive")
    if not isinstance(deep_dive, list) or not deep_dive:
        errors.append("deep_dive: must be a non-empty list of section objects")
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
            if "pages" in sec:
                if sec["pages"] is None:
                    sec["pages"] = []
                else:
                    _validate_pages_list(sec["pages"], f"{sp}.pages", n_pages, errors)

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
                    if "review_attribution" in blk and blk["review_attribution"] is not None:
                        attr = blk["review_attribution"]
                        if not isinstance(attr, str) or attr.lower() not in REVIEW_ATTRIBUTIONS:
                            errors.append(
                                f"{bp}.review_attribution: invalid value {attr!r}; expected 'a', 'b', or 'c'"
                            )
                        else:
                            blk["review_attribution"] = attr.lower()
                    if "page" in blk and blk["page"] is not None:
                        _validate_page(blk["page"], f"{bp}.page", n_pages, errors)
                    if "pages" in blk:
                        if blk["pages"] is None:
                            blk["pages"] = []
                        else:
                            _validate_pages_list(blk["pages"], f"{bp}.pages", n_pages, errors)
                    if "bullets" in blk:
                        if blk["bullets"] is None:
                            blk["bullets"] = []
                        elif not isinstance(blk["bullets"], list) or not all(
                            isinstance(x, str) for x in blk["bullets"]
                        ):
                            errors.append(f"{bp}.bullets: must be a list of strings")
                    if "table" in blk:
                        blk["table"] = _validate_table(blk["table"], f"{bp}.table", errors)

    # 5. Figures / tables with bbox + inspected verification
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

    # 6. Post-reading English writing micro-exercises (IMRaD)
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

    # 7. Optional extraction warnings
    ext_warnings = data.get("extraction_warnings")
    if ext_warnings is None:
        data["extraction_warnings"] = []
    elif not isinstance(ext_warnings, list) or not all(isinstance(w, str) for w in ext_warnings):
        errors.append("extraction_warnings: must be a list of strings")

    # 8. Optional socratic_tutor hooks
    socratic = data.get("socratic_hooks")
    if socratic is not None:
        if not isinstance(socratic, dict):
            errors.append("socratic_hooks: must be an object when provided")
        else:
            for key in ("deep_dive_questions", "grading_rubric"):
                val = socratic.get(key)
                if val is None:
                    socratic[key] = []
                elif not isinstance(val, list) or not all(isinstance(x, str) for x in val):
                    errors.append(f"socratic_hooks.{key}: must be a list of strings")

    if errors:
        raise IRValidationError(errors)

    return data

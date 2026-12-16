"""Fault-tolerant JSON extraction from raw LLM output (prose, markdown fences, commentary)."""

from __future__ import annotations

import json
import re
from typing import Any


class IRExtractionError(ValueError):
    """Raised when a valid guide-ir JSON object cannot be extracted from input text."""


# Matches fenced code blocks like ```json ... ``` or ``` ... ```
_FENCE_RE = re.compile(
    r"```(?:json|json5|JSON)?\s*\r?\n(.*?)```",
    re.DOTALL,
)


def _score_candidate(obj: Any) -> int:
    """Rank parsed JSON objects so the real guide-ir payload wins over incidental snippets."""
    if not isinstance(obj, dict):
        return -1
    score = 0
    schema = obj.get("schema")
    if isinstance(schema, str) and schema.startswith("guide-ir"):
        score += 100
    for key in (
        "paper",
        "executive_brief",
        "background_threads",
        "research_questions",
        "review_axes",
        "methodology_or_framework",
        "deep_dive",
        "figures",
        "writing_exercises",
    ):
        if key in obj:
            score += 10
    return score


def _iter_balanced_objects(text: str):
    """Yield balanced top-level `{...}` substrings, respecting JSON strings and escapes."""
    n = len(text)
    i = 0
    while i < n:
        if text[i] != "{":
            i += 1
            continue
        depth = 0
        in_str = False
        escaped = False
        start = i
        j = i
        while j < n:
            ch = text[j]
            if in_str:
                if escaped:
                    escaped = False
                elif ch == "\\":
                    escaped = True
                elif ch == '"':
                    in_str = False
            else:
                if ch == '"':
                    in_str = True
                elif ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        yield text[start : j + 1]
                        i = j
                        break
            j += 1
        i += 1


def extract_ir_json(raw_text: str) -> dict[str, Any]:
    """Extract and parse a JSON object from raw model output or a JSON file.

    Handles:
    - Pure JSON (with optional UTF-8 BOM and whitespace)
    - Markdown fenced blocks (```json ... ``` or ``` ... ```) with surrounding prose
    - Multiple fenced blocks (selects the best guide-ir JSON object)
    - Unfenced JSON embedded in leading/trailing prose commentary

    Raises IRExtractionError with diagnostic context if no valid JSON object is found.
    """
    if not isinstance(raw_text, str) or not raw_text.strip():
        raise IRExtractionError("Input is empty; expected a guide-ir/v6 JSON object.")

    cleaned = raw_text.lstrip("\ufeff").strip()

    # Fast path: entire input is valid JSON
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
        raise IRExtractionError(
            f"Expected a JSON object at top level, got {type(parsed).__name__}."
        )
    except json.JSONDecodeError as direct_err:
        first_error = direct_err

    candidates: list[tuple[int, int, dict[str, Any]]] = []

    # Pass 1: fenced markdown blocks
    for match in _FENCE_RE.finditer(cleaned):
        block = match.group(1).strip()
        if not block:
            continue
        try:
            obj = json.loads(block)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            candidates.append((_score_candidate(obj), len(block), obj))

    if candidates:
        candidates.sort(key=lambda item: (item[0], item[1]), reverse=True)
        return candidates[0][2]

    # Pass 2: balanced brace scanning across unfenced prose
    for snippet in _iter_balanced_objects(cleaned):
        try:
            obj = json.loads(snippet)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            candidates.append((_score_candidate(obj), len(snippet), obj))

    if candidates:
        candidates.sort(key=lambda item: (item[0], item[1]), reverse=True)
        return candidates[0][2]

    preview = cleaned[:160].replace("\n", "\\n")
    raise IRExtractionError(
        "Could not extract a valid JSON object from input. "
        f"Direct JSON parse failed at line {first_error.lineno}, col {first_error.colno}: "
        f"{first_error.msg}. Input preview: {preview!r}"
    )

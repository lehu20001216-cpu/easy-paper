---
name: easy-paper
description: Dual-Execution Shared JSON IR academic paper reading-guide system (v6). Extracts text and key figure pages deterministically, produces a source-grounded guide-ir/v6 JSON with inverted-pyramid progressive disclosure and Claims-Evidence Mapping (via local agent or Web Gemini/Neon handoff), and compiles an editorial Tufte-grid Chinese+English academic reading-guide PDF via Typst with cropped figures, booktabs tables, IMRaD English writing micro-exercises, and socratic-tutor hooks.
---

# easy-paper v6 — Dual-Execution Editorial Academic Reading-Guide System

Turn any academic paper PDF (empirical/experimental, review/survey, theoretical, meta-analysis, or methodological) into a **self-contained, publication-grade PDF reading guide** in accessible Chinese (preserving key English technical terms inline). The reader should only need to open the original PDF if the paper is exceptionally worth studying in full.

**PDF-only editorial output**: v6 upgrades the Shared JSON IR (`guide-ir/v6`) to variable-cardinality **Inverted-Pyramid Progressive Disclosure** + **Claims-Evidence Mapping**, compiled via **Typst** into **3 selectable editorial themes** (`--theme monograph|swiss|folio`, default `monograph`: Warm Archival Monograph Tufte grid, Modern Nature-Quanta Swiss Grid, or Oxford-Economist Clinical Briefing Folio) with booktabs three-line tables, anti-orphan headings, non-breaking metric tokens, and natural page-flow pagination.

---

## Architecture: Two-Layer Dual-Execution over `guide-ir/v6`

`easy-paper` v6 supports two execution modes over the exact same `guide-ir/v6` contract:

1. **Single-Agent End-to-End** (capable local agent with vision):
   - Run Layer 1 `prepare` -> inspect `body.md`, `meta.json`, `figures.json`, and rendered `pages/page-*.png` -> write `guide-ir.json` -> run Layer 1 `compile` -> visually verify the output PDF.
2. **Split-Brain Handoff** (local CLI + strong Web model without local file access such as Web Gemini / Gemini Gem / Neon):
   - Local CLI runs `prepare` -> produces `<extracted>/handoff/` (`body.md`, `meta.json`, `figures.json`, key `page-*.png`, pre-filled `PROMPT.md`, and `README_HANDOFF.txt`).
   - User uploads `handoff/` files to the Web model (using `web-skill/SKILL.md` or `PROMPT.md`).
   - User saves the Web model's raw response (prose + code fences are handled automatically) and runs local CLI `compile` to crop figures and compile the final PDF.

---

## Locked Runtime Dependencies

Only four lightweight, cross-platform dependencies (no WeasyPrint / GTK):

```bash
python -m pip install pdf-inspector pymupdf pillow typst
```

If an import fails, check which Python interpreter is active before installing (avoid PATH-shadowed system/LibreOffice interpreters). Do not silently install packages without permission.

---

## Layer 1 — Deterministic Local CLI (`prepare` & `compile`)

### Step 1: `prepare` (0-token extraction + key-page PNGs + handoff bundle)

```bash
python -m easy_paper prepare /path/to/paper.pdf --out output/extracted --dpi 200
# Remote sources are also supported out of the box (stdlib urllib, no extra deps):
#   python -m easy_paper prepare 2401.12345 --out output/extracted
#   python -m easy_paper prepare https://arxiv.org/abs/2401.12345 --out output/extracted
#   python -m easy_paper prepare https://example.org/paper.pdf --out output/extracted
# For a folder of PDFs (cross-platform in-process batch with error isolation):
#   python -m easy_paper batch ./papers --out output/extracted --recursive
```

Produces `output/extracted/<slug>-<sha256[:6]>/`:

| Artifact | Purpose |
|---|---|
| `raw.md` | Untrimmed extracted text with `<!-- Page N -->` markers (recovery safety net) |
| `body.md` | Reading copy with running headers/footers and references heuristically stripped |
| `refs.md` | Separated bibliography (inspect boundary if tables/appendices follow References) |
| `figures.json` | Caption index across all PDF pages |
| `meta.json` | Source SHA-256, `n_pages`, OCR flags, warnings, headings, table pages |
| `pages/page-XXX.png` | High-DPI PNGs of key figure/table pages and all `pages_needing_ocr` scanned pages for VLM visual reading & bbox estimation |
| `handoff/` | Ready-to-upload Split-Brain bundle (`body.md`, `meta.json`, `figures.json`, `page-*.png`, pre-filled `PROMPT.md`, `README_HANDOFF.txt`) |

**Always read `meta.json` warnings on every run (including cache hits).** When `pages_needing_ocr` is non-empty, `prepare` automatically renders those pages into `handoff/page-*.png` and flags them in `handoff/PROMPT.md` so the Layer 2 vision model can read them directly. Also check unsplit references, shredded small-caps headings, and post-reference appendices in `raw.md`.

### Step 2: `compile` (Fault-tolerant JSON extraction -> schema validation -> lossless crop -> Typst PDF)

```bash
python -m easy_paper compile /path/to/guide-ir.json \
  --extracted output/extracted/<slug-hash> \
  --theme monograph \
  --out output/reading-guides/<author-year>.pdf
```

Selectable `--theme` options (100% backwards-compatible with every `guide-ir/v6` JSON):
- `monograph` (default): Warm Archival Monograph (`#FAF8F5` paper, `#9B3B2B` terracotta accent, 70%/28% Tufte grid, 2×2 key-metrics grid, tabular Claim/Evidence/Boundary rows).
- `swiss`: Modern Nature-Quanta Swiss Grid (`#FFFFFF` paper, `2.5pt` `#1E3A5F` deep indigo top bar + top-right metadata strip, 62%/38% brief + 2×2 metrics, 18% left index rail + 82% reading column).
- `folio`: Oxford-Economist Clinical Briefing Folio (`#FCFCFA` ivory paper, `#2C5E4F` forest-teal accent, running folio header, 65%/35% Core Verdict + Key Metrics Ledger, 3-column Claim/Evidence/Boundary mini-grid, 55%/45% side-by-side figure + walkthrough pairing).

What `compile` guarantees deterministically:
- **Fault-tolerant JSON extraction**: cleanly strips surrounding prose, ```` ```json ```` fences, and commentary from raw Web model output before parsing.
- **Strict `guide-ir/v6` validation**: enforces `schema == "guide-ir/v6"`, required fields, valid enums, integer page bounds (`1 <= page <= n_pages`), normalized bbox bounds (`0 <= x0 < x1 <= 1`, `0 <= y0 < y1 <= 1`), and safe null-list / null-cell normalization.
- **Lossless high-DPI figure cropping**: crops verified figures (`inspected: true` + `bbox`) directly from the source PDF via `pymupdf` + `pillow` with tightened default padding (`0.006`, overridable via `--padding`) and clamping; gracefully falls back to a clean page-pointer note when `inspected: false` or `bbox` is omitted.
- **Editorial Tufte Typst typesetting**: loads `render-data.json` natively via `#let data = json("render-data.json")` (immune to `#`, `$`, `@`, `*`, `_`, `<`, `>`, `\`), resolves dual serif-body + sans-heading/sidenote + mono font fallback chains via `typst.Fonts`, deduplicates overlapping review attribution/epistemic tags, and flows naturally across pages with booktabs three-line tables.
- **Non-overwriting binary versioning**: saves via `save_guide.py` (`open("xb")`), automatically incrementing to `-r2.pdf`, `-r3.pdf`, ... without overwriting existing PDFs.

To validate an IR payload without compiling:

```bash
python -m easy_paper validate /path/to/guide-ir.json --n-pages 12
```

---

## Layer 2 — Producing `guide-ir/v6` (Single-Agent or Web Model)

Use the full schema and prompt specification in `prompts/layer2_web_prompt.md`. Core authoring rules:

### 1. Inverted-Pyramid Progressive Disclosure & Variable Cardinality
- **Layer 1 (`executive_brief`)**: Core verdict (`one_line_takeaway`), triage verdict (`triage_verdict`), epistemic summary tags, and `key_numbers[]`, plus top-level `extraction_warnings[]` (single source of truth).
- **Layer 2 (Variable-Cardinality Skeleton)**:
  - `background_threads[]` (1..N distinct background threads with conclusion-style `label` + `summary` + `pages[]`).
  - `research_questions[]` (RQ1, RQ2, ... with `claims[]`: `claim` -> `evidence` -> `boundary`, `epistemic_tag`, optional `review_attribution`, `pages[]`).
  - `review_axes[]` (for reviews/meta-analyses: 1..N organizing axes/debates with `(a)/(b)/(c)` attribution).
  - `methodology_or_framework` (summary, `steps[]`, `pages[]`, optional booktabs `table`).
- **Layer 3 (Deep Dive & Practice)**: `deep_dive[]` (conclusion-style Information Scent headlines), `figures[]`, `writing_exercises[]`, and `socratic_hooks`.
- **Information Scent**: Never write vague template headings ("研究背景", "核心结果"); write concise conclusion-style phrases.

### 2. Universal Paper-Type Adaptation
- Classify `paper.paper_type` from content (`empirical | review | theoretical | meta_analysis | methodological`).
- For **review papers** without a Methods section, populate `review_axes[]` and describe the review's organizing framework honestly in `methodology_or_framework` — never force an empirical template.

### 3. Epistemic Rigor, Anti-Causalization & 3-Tier Review Attribution
- Attach canonical epistemic tags (`[因果]`, `[相关性]`, `[作者推断]`, `[综述作者观点·未核原文]`, `[原研究结果]`, `[领域共识]`, `[提取预警]`, `[方法局限]`) onto claims and blocks; rendered cleanly in the Tufte sidenote column.
- **Anti-causalization**: never upgrade correlational, cross-sectional, or covariate-adjusted findings into causal verbs ("causes", "drives", "proves").
- **3-Tier Review Attribution (`review_attribution`)** for review papers:
  - `"a"` -> `(a) 原研究结果`
  - `"b"` -> `(b) 综述作者观点·未核原文` (NEVER present `(b)` as `(c)`)
  - `"c"` -> `(c) 领域共识`
- **Lock paper identity**: copy title, authors, year, venue, and DOI strictly from the source; leave missing fields `null`. Never substitute printed journal page numbers for 1-based PDF page numbers.

### 4. Visual Inspection & Bbox Grounding (`figures[]`)
- Inspect the rendered `pages/page-XXX.png` images before describing axes, waveforms, subgroups, or error bars.
- Set `"inspected": true` and provide normalized `"bbox": [x0, y0, x1, y1]` ONLY when you visually inspected that page image. Keep bboxes tight around axes, legends, and captions so adjacent body text is excluded.
- If a figure was not visually inspected, set `"inspected": false` and `"bbox": null`, attribute the description to text/caption, and let `compile` render the fallback pointer.

### 5. Post-Reading IMRaD English Writing Micro-Exercises (`writing_exercises[]`)
- Default to **1–2 paper-matched micro-exercises** (expandable up to all 4 IMRaD moves when requested).
- Adapt for reviews without Methods/Results by focusing on `Introduction`, `Synthesis`, and `Discussion` moves.
- Every `source_sentence` must be a **verified verbatim English sentence** from `body.md` with its exact 1-based PDF `page`.
- Never teach an overclaiming sentence as a model without flagging it in `caution` and providing a bounded alternative.

### 6. Seamless Integration with `socratic-tutor`
Populate `socratic_hooks` (`deep_dive_questions[]` and `grading_rubric[]`) in `guide-ir.json`:
- **Post-reading Q&A deep-dives**: After reading the compiled PDF, the user can invoke `socratic-tutor` (or continue in the Web Gemini chat) to drill into causal assumptions, alternative explanations, and methodological boundaries.
- **Agent grading of English writing micro-exercises**: When the user submits their drafted English sentences for `writing_exercises[]`, `socratic-tutor` grades them against `grading_rubric[]` and the paper's verified, non-overclaiming `source_sentence`.

---

## Verification Checklist (Single-Agent Mode)

Before presenting the final PDF to the user:
1. Confirm `compile` succeeded with zero schema errors and zero unknown-font warnings.
2. Render the compiled PDF pages via `pymupdf` and inspect visually to confirm:
   - Clean Tufte sidenote alignment, de-boxed editorial hierarchy, booktabs three-line tables, and natural page-flow pagination.
   - Zero missing glyphs / tofu for CJK and math/statistical symbols (`η²`, `μV`, `p < .05`, `10⁻³`, `±`, `×`, `≤`, `≥`).
   - Cropped figures are crisp, legible, and free of adjacent-text bleed.
3. Report the saved PDF path and any material extraction or verification limits honestly.

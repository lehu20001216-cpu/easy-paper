---
name: easy-paper
description: Dual-Execution Shared JSON IR academic paper reading-guide system (v5). Extracts text and key figure pages deterministically, produces a source-grounded guide-ir/v5 JSON (via local agent or Web Gemini/Neon handoff), and compiles an illustrated Chinese+English academic reading-guide PDF via Typst with a strict 1-page causal logic-chain triage card, cropped figures, IMRaD English writing micro-exercises, and socratic-tutor hooks.
---

# easy-paper v5 — Dual-Execution Academic Reading-Guide System

Turn any academic paper PDF (empirical/experimental, review/survey, theoretical, meta-analysis, or methodological) into a **self-contained, publication-grade PDF reading guide** in accessible Chinese (preserving key English technical terms inline). The reader should only need to open the original PDF if the paper is exceptionally worth studying in full.

**PDF-only output**: v5 replaces the legacy Markdown / Obsidian workflow with a deterministic **Typst -> PDF** pipeline driven by a shared JSON Intermediate Representation (`guide-ir/v5`).

---

## Architecture: Two-Layer Dual-Execution over `guide-ir.json`

`easy-paper` v5 supports two execution modes over the exact same `guide-ir/v5` contract:

1. **Single-Agent End-to-End** (capable local agent with vision):
   - Run Layer 1 `prepare` -> inspect `body.md`, `meta.json`, `figures.json`, and rendered `pages/page-*.png` -> write `guide-ir.json` -> run Layer 1 `compile` -> visually verify the output PDF.
2. **Split-Brain Handoff** (weak local agent such as Hydrogen + strong Web model without local file access such as Web Gemini / Neon):
   - Local CLI runs `prepare` -> produces `<extracted>/handoff/` (`body.md`, `meta.json`, `figures.json`, key `page-*.png`, pre-filled `PROMPT.md`, and `README_HANDOFF.txt`).
   - User uploads `handoff/` files to the Web model and pastes `PROMPT.md`.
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
```

Produces `output/extracted/<slug>-<sha256[:6]>/`:

| Artifact | Purpose |
|---|---|
| `raw.md` | Untrimmed extracted text with `<!-- Page N -->` markers (recovery safety net) |
| `body.md` | Reading copy with running headers/footers and references heuristically stripped |
| `refs.md` | Separated bibliography (inspect boundary if tables/appendices follow References) |
| `figures.json` | Caption index across all PDF pages |
| `meta.json` | Source SHA-256, `n_pages`, OCR flags, warnings, headings, table pages |
| `pages/page-XXX.png` | High-DPI PNGs of key figure/table pages for VLM visual inspection & bbox estimation |
| `handoff/` | Ready-to-upload Split-Brain bundle (`body.md`, `meta.json`, `figures.json`, `page-*.png`, pre-filled `PROMPT.md`, `README_HANDOFF.txt`) |

**Always read `meta.json` warnings on every run (including cache hits).** Check `pages_needing_ocr`, unsplit references, shredded small-caps headings, and post-reference appendices in `raw.md`.

### Step 2: `compile` (Fault-tolerant JSON extraction -> schema validation -> lossless crop -> Typst PDF)

```bash
python -m easy_paper compile /path/to/guide-ir.json \
  --extracted output/extracted/<slug-hash> \
  --out output/reading-guides/<author-year>.pdf
```

What `compile` guarantees deterministically:
- **Fault-tolerant JSON extraction**: cleanly strips surrounding prose, ```` ```json ```` fences, and commentary from raw Web model output before parsing.
- **Strict schema validation**: enforces `schema == "guide-ir/v5"`, required fields, valid enums, integer page bounds (`1 <= page <= n_pages`), and normalized bbox bounds (`0 <= x0 < x1 <= 1`, `0 <= y0 < y1 <= 1`).
- **Lossless high-DPI figure cropping**: crops verified figures (`inspected: true` + `bbox`) directly from the source PDF via `pymupdf` + `pillow` with safe padding and clamping; gracefully falls back to a clean page-pointer card when `inspected: false` or `bbox` is omitted.
- **Safe Typst injection**: writes `render-data.json` and loads it natively via `#let data = json("render-data.json")` — NEVER raw string concatenation — so `#`, `$`, `@`, `*`, `_`, `<`, `>`, `\`, `[`, `]` never break compilation.
- **Non-overwriting binary versioning**: saves via `save_guide.py` (`open("xb")`), automatically incrementing to `-r2.pdf`, `-r3.pdf`, ... without overwriting existing PDFs.

To validate an IR payload without compiling:

```bash
python -m easy_paper validate /path/to/guide-ir.json --n-pages 12
```

---

## Layer 2 — Producing `guide-ir/v5` (Single-Agent or Web Model)

Use the full schema and prompt specification in `prompts/layer2_web_prompt.md`. Core authoring rules:

### 1. Progressive Disclosure & Strict Page 1 Budget
- **Page 1** is a strict **1-page (1-minute) causal logic-chain triage card**:
  `Background & Gap` -> `Research Question` -> `Methods / Review Organization` -> `Core Results` -> `Conclusion & Boundaries` + `Key Numbers` + `Triage Verdict`.
- Respect the Page 1 character budgets in `prompts/layer2_web_prompt.md` so Page 1 fits cleanly on 1 page without spilling onto Page 2.
- **Page 2+** delivers the illustrated deep dive, cropped figure walkthroughs, IMRaD English writing micro-exercises, and `socratic-tutor` handoff hooks.

### 2. Universal Paper-Type Adaptation
- Classify `paper.paper_type` from content (never blindly from `meta.json`'s legacy `has_primary_data` hint): `empirical | review | theoretical | meta_analysis | methodological`.
- For **review papers** without a Methods section, honestly describe how the review organizes perspectives, schools of thought, or taxonomies — never force an empirical template.

### 3. Epistemic Rigor, Anti-Causalization & 3-Tier Review Attribution
- Attach foreground `epistemic_tag` pills (`[因果]`, `[相关性]`, `[作者推断]`, `[综述作者观点·未核原文]`, `[原研究结果]`, `[领域共识]`, `[提取预警]`, `[方法局限]`) directly onto claims.
- **Anti-causalization**: never upgrade correlational, cross-sectional, or covariate-adjusted findings into causal verbs ("causes", "drives", "proves").
- **3-Tier Review Attribution (`review_attribution`)** for review papers:
  - `"a"` -> `(a) 原研究结果`
  - `"b"` -> `(b) 综述作者观点·未核原文` (NEVER present `(b)` as `(c)`)
  - `"c"` -> `(c) 领域共识`
- **Lock paper identity**: copy title, authors, year, venue, and DOI strictly from the source; leave missing fields `null`. Never substitute printed journal page numbers for 1-based PDF page numbers.

### 4. Visual Inspection & Bbox Grounding (`figures[]`)
- Inspect the rendered `pages/page-XXX.png` images before describing axes, waveforms, subgroups, or error bars.
- Set `"inspected": true` and provide normalized `"bbox": [x0, y0, x1, y1]` ONLY when you visually inspected that page image.
- If a figure was not visually inspected, set `"inspected": false` and `"bbox": null`, attribute the description to text/caption, and let `compile` render the fallback pointer card.

### 5. Post-Reading IMRaD English Writing Micro-Exercises (`writing_exercises[]`)
- Default to **1–2 paper-matched micro-exercises** (expandable up to all 4 IMRaD moves when requested).
- Adapt for reviews without Methods/Results by focusing on `Introduction`, `Synthesis`, and `Discussion` moves.
- Every `source_sentence` must be a **verified verbatim English sentence** from `body.md` with its exact 1-based PDF `page`.
- Never teach an overclaiming sentence as a model without flagging it in `caution` and providing a bounded alternative.

### 6. Seamless Integration with `socratic-tutor`
Populate `socratic_hooks` (`deep_dive_questions[]` and `grading_rubric[]`) in `guide-ir.json`:
- **Post-reading Q&A deep-dives**: After reading the compiled PDF, the user can invoke `socratic-tutor` with the PDF or `guide-ir.json` to drill into causal assumptions, alternative explanations, and methodological boundaries.
- **Agent grading of English writing micro-exercises**: When the user submits their drafted English sentences for `writing_exercises[]`, `socratic-tutor` grades them against `grading_rubric[]` and the paper's verified, non-overclaiming `source_sentence` — checking epistemic strength (no causal overclaim on correlational data), preserved condition/sample boundaries, and academic clarity.

---

## Verification Checklist (Single-Agent Mode)

Before presenting the final PDF to the user:
1. Confirm `compile` succeeded with zero schema errors and zero unknown-font warnings.
2. Render the compiled PDF pages (at least Page 1 and figure pages) via `pymupdf` or inspect visually to confirm:
   - Page 1 fits cleanly on 1 single page without overflow.
   - Zero missing glyphs / tofu for CJK and math/statistical symbols (`η²`, `μV`, `p < .05`, `10⁻³`, `±`, `×`, `≤`, `≥`).
   - Cropped figures are legible and unclipped.
3. Report the saved PDF path and any material extraction or verification limits honestly.

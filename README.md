# easy-paper (v5)

A **Dual-Execution Shared JSON IR** academic paper reading-guide system that turns any academic PDF (empirical, review/survey, theoretical, meta-analysis, or methodological) into a self-contained, illustrated **Chinese + English PDF reading guide** compiled deterministically via **Typst**.

## Key Features (v5)

- **Dual-Execution Architecture over `guide-ir/v5`**:
  1. **Split-Brain Handoff**: Run local 0-token CLI `prepare` -> upload the generated `handoff/` bundle (`body.md`, key page PNGs, pre-filled `PROMPT.md`) to a strong Web vision model (e.g., Web Gemini / Neon) -> paste the raw response back into local CLI `compile`.
  2. **Single-Agent End-to-End**: A capable local coding/vision agent runs both Layer 1 (`prepare` / `compile`) and Layer 2 (`guide-ir.json` generation) directly.
- **PDF-Only, Progressive-Disclosure Layout**:
  - **Page 1**: Strict **1-page (1-minute) causal logic-chain triage card** (`Background -> Research Question -> Methods / Review Organization -> Core Results -> Conclusion & Boundaries`).
  - **Page 2+**: Illustrated deep-dive sections, lossless high-DPI cropped figure/table walkthroughs, post-reading IMRaD English writing micro-exercises, and `socratic-tutor` Q&A / grading hooks.
- **Epistemic Guardrails Built Into the Schema**:
  - Foreground epistemic tags (`[相关性]`, `[因果]`, `[作者推断]`, `[综述作者观点·未核原文]`, `[提取预警]`, etc.) and anti-causalization rules.
  - 3-tier review attribution `(a) 原研究结果` / `(b) 综述作者观点·未核原文` / `(c) 领域共识` without forcing empirical templates onto review papers.
  - `inspected: true` verification gate for figure cropping with graceful fallback to page-pointer cards.
- **Safe, Fast, Cross-Platform Compilation**:
  - Native Typst JSON loading (`json("render-data.json")`) — immune to special character injection (`#`, `$`, `@`, `*`, `_`, `<`, `>`, `\`).
  - Automatic cross-platform CJK + Latin + math/stats symbol font fallback (`η²`, `μV`, `p < .05`, `10⁻³`, `±`, `×`, `≤`, `≥`).
  - Non-overwriting binary versioning via `save_guide.py` (`-r2.pdf`, `-r3.pdf`, ...).

## Installation

Locked runtime dependencies (4 packages, no WeasyPrint / GTK):

```bash
python -m pip install -r requirements.txt
# or editable install to register the `easy-paper` CLI command:
python -m pip install -e .
```

Runtime dependencies: `pdf-inspector`, `pymupdf`, `pillow`, `typst`.

## Usage

### 1. Layer 1 — Prepare (0-token extraction + key page PNGs + handoff bundle)

```bash
python -m easy_paper prepare /path/to/paper.pdf --out output/extracted --dpi 200
```

Outputs `output/extracted/<slug>-<sha256[:6]>/`:
- `raw.md`, `body.md`, `refs.md`, `figures.json`, `meta.json` (preserving all `pdf2md.py` extraction protections)
- `pages/page-XXX.png` (key figure/table pages rendered via PyMuPDF)
- `handoff/` (copy-paste-ready bundle with `body.md`, `meta.json`, `figures.json`, key `page-*.png`, pre-filled `PROMPT.md`, and `README_HANDOFF.txt`)

### 2. Layer 2 — Generate `guide-ir.json`

- **Split-Brain Handoff**: Upload the files in `handoff/` to Web Gemini / Neon, paste `handoff/PROMPT.md`, and save the raw response to `guide-ir.txt` (no need to strip prose or ```` ```json ```` fences).
- **Single-Agent End-to-End**: Follow `SKILL.md` to read `body.md`, inspect `pages/page-*.png`, and emit `guide-ir.json`.

### 3. Layer 1 — Compile to PDF

```bash
python -m easy_paper compile guide-ir.txt \
  --extracted output/extracted/<slug-hash> \
  --out output/reading-guides/author-year.pdf
```

If `author-year.pdf` already exists, `save_guide.py` writes `author-year-r2.pdf`, `author-year-r3.pdf`, etc., using exclusive binary creation (`xb`).

You can also validate a JSON IR payload without compiling:

```bash
python -m easy_paper validate guide-ir.txt --n-pages 12
```

## Post-Reading Integration with `socratic-tutor`

Every compiled PDF includes a **Socratic Tutor** section with paper-specific deep-dive questions and writing-exercise grading criteria. Pass your drafted English micro-exercise responses (or questions about the paper) to `socratic-tutor` for interactive Q&A and evidence-grounded grading.

## Running Tests

```bash
python test_pdf2md.py
python -m unittest test_regressions.py
python -m unittest test_v5.py
```

## Credits and License

- Text extraction: [pdf-inspector](https://github.com/firecrawl/pdf-inspector)
- Page rendering & lossless figure cropping: [PyMuPDF](https://pymupdf.readthedocs.io/) + [Pillow](https://python-pillow.org/)
- Deterministic PDF typesetting: [Typst](https://typst.app/)
- License: MIT (see `LICENSE`)

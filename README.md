# easy-paper (v6)

A **Dual-Execution Shared JSON IR (`guide-ir/v6`)** academic paper reading-guide system that turns any academic PDF (empirical, review/survey, theoretical, meta-analysis, or methodological) into a self-contained, publication-grade **Tufte-grid Chinese + English PDF reading guide** compiled deterministically via **Typst**.

## Key Features (v6)

- **Inverted-Pyramid Progressive Disclosure (`guide-ir/v6`)**:
  - Replaces rigid single-sentence overview slots with variable-cardinality structures: `executive_brief` (`one_line_takeaway`, `triage_verdict`, `key_numbers[]`) -> `background_threads[]` -> `research_questions[]` (`claim -> evidence -> boundary`) & `review_axes[]` -> `methodology_or_framework` -> `deep_dive[]` (Information Scent conclusion-style headlines), `figures[]`, `writing_exercises[]`, and `socratic_hooks`.
- **Three Selectable Editorial Themes (`--theme monograph|swiss|folio`)**:
  - **`monograph` (Warm Archival Monograph, default)**: Warm `#FAF8F5` paper, `#1A1D21` ink, `#9B3B2B` terracotta accent, 70%/28% Tufte asymmetric reading & sidenote grid, 2×2 key-metrics grid, and tabular Claim / Evidence / Boundary rows.
  - **`swiss` (Modern Nature-Quanta Swiss Grid)**: Crisp `#FFFFFF` paper, `2.5pt` `#1E3A5F` deep indigo top bar + top-right metadata strip, 62%/38% executive brief with 2×2 metrics block, and 18% left index/section rail + 82% main reading column.
  - **`folio` (Oxford-Economist Clinical Briefing Folio)**: Ivory `#FCFCFA` paper, `#1C242B` forest-slate ink, `#2C5E4F` forest-teal accent, refined running folio header, 65%/35% Core Verdict + Key Metrics Ledger, 3-column Claim / Evidence / Boundary mini-grid, and 55%/45% side-by-side figure + walkthrough pairing (with automatic stacked fallback for wide/tall figures).
  - **Shared print-grade polish across all themes**: Anti-orphan sticky headings, non-breaking statistical/numeric tokens in `key_numbers`, restrained palette-harmonized alerts/tags, booktabs three-line tables, natural page-flow pagination, and dual CJK + Latin serif/sans/mono font fallback chains with zero missing glyphs (`η²`, `μV`, `p < .05`, `10⁻³`, `±`, `×`, `≤`, `≥`).
- **Dual-Execution Architecture over `guide-ir/v6`**:
  1. **Split-Brain Handoff (CLI + Web Gemini / Gem)**: Run local 0-token CLI `prepare` -> upload the generated `handoff/` bundle (`body.md`, key page PNGs, `meta.json`, `figures.json`) to a Web vision model configured with the zero-script pure-prompt **`web-skill/SKILL.md`** (or paste `handoff/PROMPT.md`) -> paste the returned JSON back into local CLI `compile`.
  2. **Single-Agent End-to-End**: A capable local coding/vision agent runs both Layer 1 (`prepare` / `compile`) and Layer 2 (`guide-ir.json` generation) directly via root `SKILL.md`.
- **Zero-Script Pure-Prompt Web Skill (`web-skill/SKILL.md`)**:
  - 100% self-contained single-file Agent Skill for Web Gemini / Gemini Gems / web-only vision agents — no `scripts/`, no shell commands, and no local-file dependencies.
  - Supports both `handoff/` bundles and direct raw PDF uploads, with an embedded **`socratic-tutor`** workflow for post-reading Socratic Q&A and IMRaD English writing micro-exercise grading.
- **Safe, Fast, Cross-Platform Compilation**:
  - Native Typst JSON loading (`json("render-data.json")`) — immune to special character injection (`#`, `$`, `@`, `*`, `_`, `<`, `>`, `\`).
  - Tightened lossless high-DPI figure cropping (`padding=0.006` default, configurable via `--padding`) with `inspected: true` gating and graceful fallback pointers.
  - Non-overwriting binary versioning via `save_guide.py` (`-r2.pdf`, `-r3.pdf`, ...).

## Theme Showcase

Every `guide-ir/v6` JSON file compiles cleanly with all three editorial PDF themes — switch layouts at compile time with `--theme monograph` (default), `--theme swiss`, or `--theme folio`.

### Empirical Paper (Page 1 Comparison)

| `--theme monograph` (Default) | `--theme swiss` | `--theme folio` |
| :---: | :---: | :---: |
| ![Empirical paper reading guide rendered with --theme monograph](https://github.com/lehu20001216-cpu/easy-paper/blob/stitch/pr-assets/pr-assets/1523affa-41be-4c4e-a996-3d2e34e1bc1c/emp-monograph-p1.png?raw=true) | ![Empirical paper reading guide rendered with --theme swiss](https://github.com/lehu20001216-cpu/easy-paper/blob/stitch/pr-assets/pr-assets/1523affa-41be-4c4e-a996-3d2e34e1bc1c/emp-swiss-p1.png?raw=true) | ![Empirical paper reading guide rendered with --theme folio](https://github.com/lehu20001216-cpu/easy-paper/blob/stitch/pr-assets/pr-assets/1523affa-41be-4c4e-a996-3d2e34e1bc1c/emp-folio-p1.png?raw=true) |
| Warm `#FAF8F5` archival paper, 70%/28% Tufte sidenote grid, 2×2 key-metrics block | Crisp `#FFFFFF` Swiss grid, indigo top bar, 62%/38% executive brief, 18% left index rail | Ivory `#FCFCFA` briefing folio, forest-teal accents, 65%/35% verdict + key-metrics ledger |

### Review Paper & Deep-Dive Figure Walkthrough

| Review Paper · `--theme monograph` | Review Paper · `--theme swiss` | Deep Dive & Figure Walkthrough · `--theme folio` |
| :---: | :---: | :---: |
| ![Review paper reading guide rendered with --theme monograph](https://github.com/lehu20001216-cpu/easy-paper/blob/stitch/pr-assets/pr-assets/1523affa-41be-4c4e-a996-3d2e34e1bc1c/rev-monograph-p1.png?raw=true) | ![Review paper reading guide rendered with --theme swiss](https://github.com/lehu20001216-cpu/easy-paper/blob/stitch/pr-assets/pr-assets/1523affa-41be-4c4e-a996-3d2e34e1bc1c/rev-swiss-p1.png?raw=true) | ![Deep-dive and figure walkthrough page rendered with --theme folio](https://github.com/lehu20001216-cpu/easy-paper/blob/stitch/pr-assets/pr-assets/1523affa-41be-4c4e-a996-3d2e34e1bc1c/emp-folio-p3.png?raw=true) |
| Review axes & `(a)/(b)/(c)` attribution cues in archival Tufte layout | Review synthesis with left section rail & structured metadata strip | Side-by-side figure crop + guided walkthrough with automatic stacked fallback |

## Installation

Locked runtime dependencies (4 packages, no WeasyPrint / GTK / MinerU / Tesseract):

```bash
# Option 1: Install from a pinned release tag or wheel (recommended for reproducible setups)
python -m pip install "git+https://github.com/lehu20001216-cpu/easy-paper.git@v6.0.0"
# Or download the verified wheel + SHA256SUMS.txt from GitHub Releases:
#   sha256sum -c SHA256SUMS.txt
#   python -m pip install easy_paper-6.0.0-py3-none-any.whl

# Option 2: Install from a local checkout
python -m pip install -r requirements.txt
# or install the package & `easy-paper` CLI command:
python -m pip install .          # standard wheel install
python -m pip install -e .       # editable development install
```

Runtime dependencies: `pdf-inspector`, `pymupdf`, `pillow`, `typst`.

## Usage

### 1. Layer 1 — Prepare (0-token extraction + key page PNGs + handoff bundle)

`<source>` can be a **local PDF path**, an **arXiv ID** (`2401.12345`, `arXiv:2401.12345v2`), an **arXiv URL** (`https://arxiv.org/abs/...` or `https://arxiv.org/pdf/...`), or a **direct `https://.../paper.pdf` URL** (downloaded via stdlib `urllib.request` with PDF magic-bytes verification, zero extra dependencies):

```bash
python -m easy_paper prepare /path/to/paper.pdf --out output/extracted --dpi 200
# or directly from arXiv / HTTPS URL:
python -m easy_paper prepare 2401.12345 --out output/extracted
python -m easy_paper prepare https://arxiv.org/abs/2401.12345 --out output/extracted
```

Outputs `output/extracted/<slug>-<sha256[:6]>/`:
- `raw.md`, `body.md`, `refs.md`, `figures.json`, `meta.json` (preserving all `pdf2md.py` extraction protections)
- `pages/page-XXX.png` (key figure/table pages **plus all `pages_needing_ocr` scanned pages**, automatically rendered via PyMuPDF for direct Layer 2 vision-model reading)
- `handoff/` (copy-paste-ready bundle with `body.md`, `meta.json`, `figures.json`, key/OCR `page-*.png`, pre-filled `PROMPT.md`, and `README_HANDOFF.txt`)

### 1b. Cross-Platform In-Process Batch Prepare

Process an entire folder of PDFs in a single Python process with per-file error isolation and a summary table (replaces the removed Windows-only `batch_scan.ps1`):

```bash
python -m easy_paper batch ./papers --out output/extracted --recursive --theme monograph --json-summary output/batch-summary.json
```

### 2. Layer 2 — Generate `guide-ir.json`

Choose one of three ways to run Layer 2 (all emit the exact same `guide-ir/v6` JSON):

- **Option A — Web Gemini / Gemini Gem (`web-skill/SKILL.md`, recommended for web-only workflows)**:
  1. **Install once**: Copy the entire contents of `web-skill/SKILL.md` into a **Gemini Gem** (Instructions field) or install `web-skill/` as a pure-prompt Agent Skill in any web-only vision agent. It has **zero scripts, zero CLI calls, and zero local-file dependencies**.
  2. **Upload materials**: Upload the `handoff/` files (`body.md`, `meta.json`, `figures.json`, and key `page-*.png`) generated by Step 1 — or upload a raw PDF directly.
  3. **Copy the JSON**: Save the returned ```` ```json ```` block (or full raw response) as `guide-ir.txt` and run Step 3 (`compile`) locally.
  4. **Stay in the same chat for `socratic-tutor`**: Ask follow-up questions to start guided Socratic Q&A, or paste your drafted English sentences from `writing_exercises` for rubric-based grading.
- **Option B — One-Off Split-Brain Paste (`handoff/PROMPT.md`)**: Upload `handoff/` files to Web Gemini / Neon, paste the pre-filled `handoff/PROMPT.md`, and save the raw response to `guide-ir.txt` (no need to strip prose or ```` ```json ```` fences).
- **Option C — Single-Agent End-to-End (`SKILL.md`)**: A local coding/vision agent follows the root `SKILL.md` to run `prepare`, inspect `body.md` and `pages/page-*.png`, write `guide-ir.json`, and run `compile`.

### 3. Layer 1 — Compile to PDF

```bash
python -m easy_paper compile guide-ir.txt \
  --extracted output/extracted/<slug-hash> \
  --theme monograph \
  --out output/reading-guides/author-year.pdf
```

Select any of the three editorial layouts via `--theme monograph` (default), `--theme swiss`, or `--theme folio`. Existing `guide-ir/v6` JSON files require no schema changes and work with all three themes.

If `author-year.pdf` already exists, `save_guide.py` writes `author-year-r2.pdf`, `author-year-r3.pdf`, etc., using exclusive binary creation (`xb`).

You can also validate a JSON IR payload without compiling:

```bash
python -m easy_paper validate guide-ir.txt --n-pages 12
```

## Post-Reading Integration with `socratic-tutor`

Every compiled PDF includes a **Socratic Tutor** section with paper-specific deep-dive questions and writing-exercise grading criteria.
- If you generated the guide with **`web-skill/SKILL.md`** in Web Gemini / a Gemini Gem, simply continue in the same chat — ask to start Socratic Q&A or paste your drafted English micro-exercise sentences for evidence-grounded grading.
- If you used a local agent, pass your compiled PDF or `guide-ir.json` along with your drafted English responses to `socratic-tutor`.

## Running Tests & Lint

```bash
ruff check .
ruff format --check .
python test_pdf2md.py
python -m unittest discover -s . -p "test_*.py"
```

## Credits and License

- Text extraction: [pdf-inspector](https://github.com/firecrawl/pdf-inspector)
- Page rendering & lossless figure cropping: [PyMuPDF](https://pymupdf.readthedocs.io/) + [Pillow](https://python-pillow.org/)
- Deterministic PDF typesetting: [Typst](https://typst.app/)
- License: MIT (see `LICENSE`)

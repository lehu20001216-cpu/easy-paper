// easy-paper v6 — Editorial Tufte Academic Reading Guide Template
// Data is loaded strictly via Typst native json() — NEVER string-interpolated.

#let get_list(d, k) = {
  let v = d.at(k, default: none)
  if v == none { () } else { v }
}

#let get_dict(d, k) = {
  let v = d.at(k, default: none)
  if v == none { (:) } else { v }
}

#let data = json("render-data.json")
#let render_cfg = get_dict(data, "_render")

#let _serif = get_list(render_cfg, "serif_fonts")
#let serif_fonts = if _serif.len() > 0 { _serif } else { ("Noto Serif CJK SC", "DejaVu Serif", "DejaVu Sans") }

#let _sans = get_list(render_cfg, "sans_fonts")
#let sans_fonts = if _sans.len() > 0 { _sans } else { ("Noto Sans CJK SC", "DejaVu Sans") }

#let _mono = get_list(render_cfg, "mono_fonts")
#let mono_fonts = if _mono.len() > 0 { _mono } else { ("DejaVu Sans Mono", "Noto Sans Mono CJK SC") }

// Restrained editorial print palette (high data-ink ratio, zero pastel pills)
#let c_ink = rgb("#171717")        // Primary reading ink
#let c_ink_soft = rgb("#334155")   // Secondary text / subheadings
#let c_muted = rgb("#64748B")      // Sidenotes, running heads, captions
#let c_rule = rgb("#CBD5E1")       // 0.4pt hairline rules
#let c_rule_dark = rgb("#1E293B")  // Booktabs top/bottom & masthead rules
#let c_caution = rgb("#9B2C2C")    // Muted terracotta for genuine epistemic/extraction alerts
#let c_amber = rgb("#92400E")      // Muted ochre for inference / boundary notes

#let paper = data.paper
#let brief = data.executive_brief
#let is_review = paper.paper_type == "review" or paper.paper_type == "meta_analysis"

#let paper_type_label(pt) = {
  if pt == "empirical" { "实证研究 · EMPIRICAL" }
  else if pt == "review" { "文献综述 · REVIEW" }
  else if pt == "theoretical" { "理论研究 · THEORETICAL" }
  else if pt == "meta_analysis" { "元分析 · META-ANALYSIS" }
  else if pt == "methodological" { "方法学 · METHODOLOGICAL" }
  else { pt }
}

#let review_attr_label(code) = {
  if code == "a" { "(a) 原研究结果" }
  else if code == "b" { "(b) 综述作者观点·未核原文" }
  else if code == "c" { "(c) 领域共识" }
  else { code }
}

// Check whether an epistemic_tag duplicates a review_attribution code
#let is_overlapping_review_tag(tag, rev) = {
  if tag == none or rev == none { false }
  else if rev == "a" and tag == "[原研究结果]" { true }
  else if rev == "b" and tag == "[综述作者观点·未核原文]" { true }
  else if rev == "c" and tag == "[领域共识]" { true }
  else { false }
}

#let tag_ink(tag) = {
  if tag == "[相关性]" or tag == "[综述作者观点·未核原文]" or tag == "[提取预警]" {
    c_caution
  } else if tag == "[作者推断]" or tag == "[方法局限]" {
    c_amber
  } else {
    c_ink_soft
  }
}

#let rev_ink(code) = {
  if code == "b" { c_caution }
  else { c_ink_soft }
}

// Restrained sidenote typography helpers
#let fmt_pages(pages, single_page: none) = {
  if single_page != none {
    "PDF p." + str(single_page)
  } else if pages != none and pages.len() > 0 {
    "PDF p." + pages.map(p => str(p)).join(", ")
  } else {
    none
  }
}

#let sidenote_meta(pages: (), single_page: none, tag: none, rev: none, extra: none) = {
  let p_str = fmt_pages(pages, single_page: single_page)
  let show_tag = tag != none and not is_overlapping_review_tag(tag, rev)
  let items = ()
  if p_str != none {
    items.push(text(font: mono_fonts, size: 7.2pt, fill: c_muted, p_str))
  }
  if rev != none {
    items.push(text(font: sans_fonts, size: 7.4pt, weight: "semibold", fill: rev_ink(rev), review_attr_label(rev)))
  }
  if show_tag {
    items.push(text(font: sans_fonts, size: 7.4pt, weight: "semibold", fill: tag_ink(tag), tag))
  }
  if extra != none {
    items.push(extra)
  }
  if items.len() > 0 {
    set par(leading: 0.45em)
    stack(dir: ttb, spacing: 2.5pt, ..items)
  }
}

// Tufte Asymmetric Grid: 70% main reading column (34-38 CJK chars/line) + 27% right sidenote
#let tufte_row(main, side: none) = {
  grid(
    columns: (70%, 27%),
    column-gutter: 3%,
    align: (left + top, left + top),
    main,
    if side != none {
      block(
        width: 100%,
        inset: (top: 1pt),
        side,
      )
    } else {
      none
    },
  )
}

// Editorial Section Heading (0.4pt hairline rule + sans-serif title, sticky to prevent orphans)
#let section_heading(title, pages: ()) = {
  block(
    width: 100%,
    above: 14pt,
    below: 8pt,
    breakable: false,
    sticky: true,
  )[
    #line(length: 100%, stroke: 0.55pt + c_rule_dark)
    #v(4pt)
    #tufte_row(
      text(font: sans_fonts, size: 10.5pt, weight: "bold", fill: c_ink, title),
      side: if pages.len() > 0 {
        text(font: mono_fonts, size: 7.2pt, fill: c_muted, fmt_pages(pages))
      } else { none },
    )
  ]
}

// Booktabs-style three-line academic table (no vertical rules, no gray zebra boxes)
#let render_booktabs_table(tbl) = {
  let headers = get_list(tbl, "headers")
  let rows = get_list(tbl, "rows")
  if headers.len() > 0 {
    let ncols = headers.len()
    let norm_rows = rows.map(row => {
      let r = if row == none { () } else { row }
      let trimmed = if r.len() > ncols { r.slice(0, ncols) } else { r }
      trimmed + range(ncols - trimmed.len()).map(_ => "—")
    })
    let col_spec = range(ncols).map(i => if i == ncols - 1 { 1fr } else { auto })
    v(5pt)
    table(
      columns: col_spec,
      inset: (x: 6pt, y: 4.5pt),
      align: left + top,
      stroke: (x, y) => (
        top: if y == 0 { 0.9pt + c_rule_dark } else if y == 1 { 0.45pt + c_ink_soft } else { none },
        bottom: if y == norm_rows.len() { 0.9pt + c_rule_dark } else { none },
        left: none,
        right: none,
      ),
      ..headers.map(h => text(
        font: sans_fonts,
        size: 7.9pt,
        weight: "bold",
        fill: c_ink,
        if h == none { "—" } else { str(h) },
      )),
      ..norm_rows.flatten().map(cell => text(
        font: serif_fonts,
        size: 8.1pt,
        fill: c_ink,
        if cell == none { "—" } else { str(cell) },
      )),
    )
    v(4pt)
  }
}

// Global editorial typography & A4 page-flow setup
#set text(
  font: serif_fonts,
  size: 9.4pt,
  fill: c_ink,
  lang: "zh",
)
#set par(leading: 0.72em, justify: false)

#set page(
  paper: "a4",
  margin: (top: 17mm, bottom: 17mm, left: 16mm, right: 14mm),
  header: context {
    if counter(page).get().first() > 1 {
      set text(font: sans_fonts, size: 7.2pt, fill: c_muted)
      grid(
        columns: (1fr, auto),
        column-gutter: 12pt,
        align: (left, right),
        [#paper.title],
        [easy-paper v6 · 学术精读本],
      )
      v(-6pt)
      line(length: 100%, stroke: 0.4pt + c_rule)
    }
  },
  footer: context {
    set text(font: sans_fonts, size: 7.2pt, fill: c_muted)
    line(length: 100%, stroke: 0.4pt + c_rule)
    v(-5pt)
    grid(
      columns: (1fr, auto),
      align: (left, right),
      [页码均指原论文 PDF 物理页码 · 非因果结论与综述归因已显式标注],
      text(font: mono_fonts, size: 7.2pt)[#counter(page).display("1 / 1", both: true)],
    )
  },
)

// ============================================================================
// 1. ACADEMIC MASTHEAD (De-boxed, clean print typography)
// ============================================================================
#grid(
  columns: (1fr, auto),
  align: (left + bottom, right + bottom),
  text(font: sans_fonts, size: 7.4pt, weight: "bold", tracking: 0.08em, fill: c_muted)[EASY-PAPER v6 · ACADEMIC READING GUIDE],
  text(font: sans_fonts, size: 7.4pt, weight: "bold", tracking: 0.04em, fill: c_ink_soft)[#paper_type_label(paper.paper_type)],
)
#v(3pt)
#line(length: 100%, stroke: 1pt + c_rule_dark)
#v(6pt)

#text(font: sans_fonts, size: 14.5pt, weight: "bold", fill: c_ink)[
  #set par(leading: 0.45em)
  #paper.title
]
#v(4pt)

#let meta_parts = (paper.authors.join(", "),)
#if paper.at("year", default: none) != none {
  meta_parts.push(str(paper.year))
}
#if paper.at("venue", default: none) != none {
  meta_parts.push(str(paper.venue))
}
#if paper.at("doi", default: none) != none {
  meta_parts.push("DOI: " + str(paper.doi))
}
#if paper.at("n_pages", default: none) != none {
  meta_parts.push("PDF " + str(paper.n_pages) + " 页")
}
#text(font: sans_fonts, size: 8pt, fill: c_muted)[#meta_parts.join("  ·  ")]

#v(6pt)
#line(length: 100%, stroke: 0.4pt + c_rule)
#v(7pt)

// ============================================================================
// 2. LAYER 1: EXECUTIVE BRIEF (Inverted Pyramid Top — no forced pagebreak)
// ============================================================================
#let brief_tags = get_list(brief, "epistemic_tags")
#let key_nums = get_list(brief, "key_numbers")
#let ext_warnings = get_list(data, "extraction_warnings")

#tufte_row(
  [
    #block(
      width: 100%,
      stroke: (left: 1.5pt + c_rule_dark),
      inset: (left: 9pt, y: 1pt),
    )[
      #text(font: sans_fonts, size: 7.6pt, weight: "bold", fill: c_muted)[核心判断 · CORE VERDICT]
      #v(2pt)
      #text(font: serif_fonts, size: 9.8pt, weight: "bold", fill: c_ink)[#brief.one_line_takeaway]
    ]
    #v(6pt)
    #text(font: sans_fonts, size: 8pt, weight: "bold", fill: c_ink_soft)[精读分流：]
    #text(font: serif_fonts, size: 9pt, fill: c_ink)[#brief.triage_verdict]
    #if ext_warnings.len() > 0 {
      v(6pt)
      block(
        width: 100%,
        stroke: (left: 1.5pt + c_caution),
        inset: (left: 8pt, y: 1pt),
      )[
        #text(font: sans_fonts, size: 7.8pt, weight: "bold", fill: c_caution)[提取与核验预警：]
        #text(font: serif_fonts, size: 8.5pt, fill: c_caution)[#ext_warnings.join("；")]
      ]
    }
  ],
  side: [
    #if brief_tags.len() > 0 {
      text(font: sans_fonts, size: 7.2pt, weight: "bold", fill: c_muted)[证据性质]
      v(2pt)
      for t in brief_tags {
        text(font: sans_fonts, size: 7.5pt, weight: "semibold", fill: tag_ink(t), t)
        linebreak()
      }
    }
    #if key_nums.len() > 0 {
      if brief_tags.len() > 0 { v(5pt) }
      text(font: sans_fonts, size: 7.2pt, weight: "bold", fill: c_muted)[关键指标]
      v(2pt)
      set par(leading: 0.5em)
      for kn in key_nums {
        text(font: sans_fonts, size: 7.6pt, fill: c_ink_soft)[· #kn]
        linebreak()
      }
    }
  ],
)

// ============================================================================
// 3. LAYER 2A: VARIABLE-CARDINALITY BACKGROUND THREADS
// ============================================================================
#let bg_threads = get_list(data, "background_threads")
#if bg_threads.len() > 0 {
  section_heading("一、研究背景与脉络（Background Threads）")
  for (idx, th) in bg_threads.enumerate() {
    let th_pages = get_list(th, "pages")
    let th_tag = th.at("epistemic_tag", default: none)
    block(width: 100%, breakable: false, below: 6pt)[
      #tufte_row(
        [
          #text(font: sans_fonts, size: 9.1pt, weight: "bold", fill: c_ink)[#th.label]
          #v(2pt)
          #text(font: serif_fonts, size: 9.3pt, fill: c_ink)[#th.summary]
        ],
        side: sidenote_meta(pages: th_pages, tag: th_tag),
      )
    ]
  }
}

// ============================================================================
// 4. LAYER 2B: RESEARCH QUESTIONS & CLAIMS-EVIDENCE MAPPING
// ============================================================================
#let rqs = get_list(data, "research_questions")
#if rqs.len() > 0 {
  section_heading("二、核心研究问题与论断—证据映射（Claims-Evidence Mapping）")
  for (ridx, rq) in rqs.enumerate() {
    let rq_id = rq.at("id", default: none)
    let rq_label = if rq_id != none { rq_id } else { "RQ" + str(ridx + 1) }

    block(width: 100%, above: if ridx == 0 { 2pt } else { 8pt }, below: 4pt, breakable: false, sticky: true)[
      #tufte_row(
        [
          #text(font: sans_fonts, size: 8.2pt, weight: "bold", fill: c_muted)[#rq_label]
          #h(5pt)
          #text(font: sans_fonts, size: 9.4pt, weight: "bold", fill: c_ink)[#rq.question]
        ],
      )
    ]

    for (cidx, clm) in get_list(rq, "claims").enumerate() {
      let c_pages = get_list(clm, "pages")
      let c_tag = clm.at("epistemic_tag", default: none)
      let c_rev = clm.at("review_attribution", default: none)
      block(
        width: 100%,
        below: 6pt,
        breakable: false,
      )[
        #tufte_row(
          [
            #block(
              width: 100%,
              stroke: (left: 0.75pt + c_rule),
              inset: (left: 8pt, y: 1pt),
            )[
              #text(font: sans_fonts, size: 8.2pt, weight: "bold", fill: c_ink)[论断：]
              #text(font: serif_fonts, size: 9.2pt, weight: "medium", fill: c_ink)[#clm.claim]
              #v(2.5pt)
              #text(font: sans_fonts, size: 8pt, weight: "bold", fill: c_ink_soft)[证据：]
              #text(font: serif_fonts, size: 9pt, fill: c_ink)[#clm.evidence]
              #v(2.5pt)
              #text(font: sans_fonts, size: 8pt, weight: "bold", fill: c_amber)[边界：]
              #text(font: serif_fonts, size: 8.8pt, fill: c_ink_soft)[#clm.boundary]
            ]
          ],
          side: sidenote_meta(pages: c_pages, tag: c_tag, rev: c_rev),
        )
      ]
    }
  }
}

// ============================================================================
// 5. LAYER 2C: REVIEW AXES (For review / meta-analysis organization)
// ============================================================================
#let axes = get_list(data, "review_axes")
#if axes.len() > 0 {
  let axes_heading = if rqs.len() > 0 {
    "综述主线与学派分歧（Review Axes & Synthesis）"
  } else {
    "二、综述主线与学派分歧（Review Axes & Synthesis）"
  }
  section_heading(axes_heading)
  for (aidx, ax) in axes.enumerate() {
    let a_pages = get_list(ax, "pages")
    let a_tag = ax.at("epistemic_tag", default: none)
    let a_rev = ax.at("review_attribution", default: none)
    let a_pts = get_list(ax, "key_points")
    block(width: 100%, below: 7pt, breakable: true)[
      #tufte_row(
        [
          #text(font: sans_fonts, size: 9.3pt, weight: "bold", fill: c_ink)[#ax.axis]
          #v(2.5pt)
          #text(font: serif_fonts, size: 9.2pt, fill: c_ink)[#ax.summary]
          #if a_pts.len() > 0 {
            v(3pt)
            for pt in a_pts {
              text(font: serif_fonts, size: 8.9pt, fill: c_ink_soft)[· #pt]
              v(1.5pt)
            }
          }
        ],
        side: sidenote_meta(pages: a_pages, tag: a_tag, rev: a_rev),
      )
    ]
  }
}

// ============================================================================
// 6. LAYER 2D: METHODOLOGY OR REVIEW FRAMEWORK
// ============================================================================
#let method = get_dict(data, "methodology_or_framework")
#let m_title_raw = method.at("title", default: none)
#let m_title = if m_title_raw != none {
  m_title_raw
} else if is_review {
  "三、综述组织框架与筛选边界（Review Framework）"
} else {
  "三、研究设计与方法流程（Methodology & Design）"
}
#let m_pages = get_list(method, "pages")
#let m_steps = get_list(method, "steps")
#let m_table = method.at("table", default: none)

#section_heading(m_title, pages: m_pages)
#tufte_row(
  [
    #text(font: serif_fonts, size: 9.3pt, fill: c_ink)[#method.summary]
    #if m_steps.len() > 0 {
      v(4pt)
      for (sidx, st) in m_steps.enumerate() {
        text(font: mono_fonts, size: 8pt, fill: c_muted)[#(sidx + 1). ]
        text(font: serif_fonts, size: 9pt, fill: c_ink)[#st]
        v(2pt)
      }
    }
  ],
)
#if m_table != none {
  let m_headers = get_list(m_table, "headers")
  if m_headers.len() >= 4 {
    render_booktabs_table(m_table)
  } else {
    tufte_row(render_booktabs_table(m_table))
  }
}

// ============================================================================
// 7. LAYER 3A: ILLUSTRATED DEEP-DIVE SECTIONS (Information Scent Headlines)
// ============================================================================
#let deep_dive = get_list(data, "deep_dive")
#for sec in deep_dive {
  let s_pages = get_list(sec, "pages")
  section_heading(sec.heading, pages: s_pages)
  tufte_row(
    text(font: serif_fonts, size: 9.1pt, style: "italic", fill: c_ink_soft)[#sec.summary],
  )
  v(5pt)

  for blk in get_list(sec, "blocks") {
    let blk_title = blk.at("title", default: none)
    let blk_tag = blk.at("epistemic_tag", default: none)
    let blk_rev = blk.at("review_attribution", default: none)
    let blk_page = blk.at("page", default: none)
    let blk_pages = get_list(blk, "pages")
    let blk_bullets = get_list(blk, "bullets")
    let blk_table = blk.at("table", default: none)

    block(width: 100%, below: 6pt, breakable: true)[
      #tufte_row(
        [
          #if blk_title != none {
            text(font: sans_fonts, size: 9pt, weight: "bold", fill: c_ink)[#blk_title]
            v(2pt)
          }
          #text(font: serif_fonts, size: 9.2pt, fill: c_ink)[#blk.content]
          #if blk_bullets.len() > 0 {
            v(3pt)
            for b in blk_bullets {
              text(font: serif_fonts, size: 8.9pt, fill: c_ink_soft)[· #b]
              v(1.5pt)
            }
          }
        ],
        side: sidenote_meta(
          pages: blk_pages,
          single_page: blk_page,
          tag: blk_tag,
          rev: blk_rev,
        ),
      )
      #if blk_table != none {
        let t_headers = get_list(blk_table, "headers")
        if t_headers.len() >= 4 {
          render_booktabs_table(blk_table)
        } else {
          tufte_row(render_booktabs_table(blk_table))
        }
      }
    ]
  }
}

// ============================================================================
// 8. LAYER 3B: CORE FIGURES & TABLES WALKTHROUGH (Full-width crisp figures)
// ============================================================================
#let all_figures = get_list(data, "figures")
#if all_figures.len() > 0 {
  section_heading("核心图表精读（Figure & Table Walkthroughs）")
  for (fidx, fig) in all_figures.enumerate() {
    let crop_path = fig.at("_crop_path", default: none)
    let fallback_reason = fig.at("_fallback_reason", default: none)
    let fig_title = fig.at("title", default: none)

    block(width: 100%, below: 10pt, breakable: false)[
      #tufte_row(
        [
          #text(font: sans_fonts, size: 9.2pt, weight: "bold", fill: c_ink)[#fig.id]
          #if fig_title != none {
            h(5pt)
            text(font: sans_fonts, size: 8.8pt, fill: c_ink_soft)[#fig_title]
          }
        ],
        side: sidenote_meta(
          single_page: fig.page,
          extra: text(
            font: sans_fonts,
            size: 7.2pt,
            fill: if fig.inspected { c_ink_soft } else { c_amber },
            if fig.inspected { "已视觉核验" } else { "未视觉核验" },
          ),
        ),
      )
      #v(4pt)
      #if crop_path != none {
        // Full-width figure presentation for maximum legibility
        align(center)[
          #box(
            stroke: 0.4pt + c_rule,
            inset: 3pt,
            image(crop_path, width: 96%, fit: "contain"),
          )
        ]
        v(4pt)
      } else {
        tufte_row(
          block(
            width: 100%,
            stroke: (left: 1pt + c_amber, top: 0.4pt + c_rule, bottom: 0.4pt + c_rule, right: 0.4pt + c_rule),
            inset: (x: 8pt, y: 5pt),
          )[
            #text(font: sans_fonts, size: 8pt, fill: c_amber)[
              原图未嵌入（#if fallback_reason != none { fallback_reason } else { "未视觉核验或无裁剪框" }）— 请查阅原文 PDF 第 #fig.page 页核对细节。
            ]
          ],
        )
        v(4pt)
      }
      #tufte_row(
        [
          #text(font: sans_fonts, size: 8.1pt, weight: "bold", fill: c_ink_soft)[看什么：]
          #text(font: serif_fonts, size: 8.9pt, fill: c_ink)[#fig.what_to_look_at]
        ],
      )
      #if fidx < all_figures.len() - 1 {
        v(5pt)
        line(length: 100%, stroke: 0.35pt + c_rule)
      }
    ]
  }
}

// ============================================================================
// 9. LAYER 3C: POST-READING ENGLISH WRITING MICRO-EXERCISES (IMRaD)
// ============================================================================
#section_heading("读后学术英文写作微练习（IMRaD Writing Micro-Exercises）")

#let all_exercises = get_list(data, "writing_exercises")
#for (idx, ex) in all_exercises.enumerate() {
  let move_name = ex.at("move_name", default: none)
  let caution = ex.at("caution", default: none)

  block(width: 100%, below: 9pt, breakable: false)[
    #tufte_row(
      [
        #block(
          width: 100%,
          stroke: (left: 1.2pt + c_rule_dark),
          inset: (left: 8pt, y: 1.5pt),
        )[
          #text(font: serif_fonts, size: 8.8pt, style: "italic", fill: c_ink)["#ex.source_sentence"]
        ]
        #v(4pt)
        #text(font: sans_fonts, size: 8.1pt, weight: "bold", fill: c_ink_soft)[解决的读者问题：]
        #text(font: serif_fonts, size: 8.9pt, fill: c_ink)[#ex.problem_solved]
        #v(2pt)
        #text(font: sans_fonts, size: 8.1pt, weight: "bold", fill: c_ink_soft)[可迁移规则与前提：]
        #text(font: serif_fonts, size: 8.9pt, fill: c_ink)[#ex.transfer_rule]
        #if caution != none {
          v(2pt)
          text(font: sans_fonts, size: 8.1pt, weight: "bold", fill: c_caution)[防过度推断提示：]
          text(font: serif_fonts, size: 8.8pt, fill: c_caution)[#caution]
        }
        #v(3pt)
        #text(font: sans_fonts, size: 8.1pt, weight: "bold", fill: c_ink)[微练习任务：]
        #text(font: serif_fonts, size: 8.9pt, fill: c_ink)[#ex.practice_prompt]
      ],
      side: [
        #text(font: sans_fonts, size: 7.6pt, weight: "bold", fill: c_ink)[练习 #(idx + 1) · #ex.move_type]
        #if move_name != none {
          linebreak()
          text(font: sans_fonts, size: 7.4pt, fill: c_ink_soft)[#move_name]
        }
        #linebreak()
        #text(font: mono_fonts, size: 7.2pt, fill: c_muted)[PDF p.#ex.page]
      ],
    )
    #if idx < all_exercises.len() - 1 {
      v(5pt)
      line(length: 100%, stroke: 0.35pt + c_rule)
    }
  ]
}

// ============================================================================
// 10. SOCRATIC-TUTOR POST-READING DEEP-DIVE & GRADING HANDOFF
// ============================================================================
#let socratic = data.at("socratic_hooks", default: none)
#if socratic != none {
  let qs = get_list(socratic, "deep_dive_questions")
  let rubric = get_list(socratic, "grading_rubric")
  if qs.len() > 0 or rubric.len() > 0 {
    section_heading("Socratic Tutor 深度追问与写作批改衔接")
    tufte_row(
      [
        #text(font: serif_fonts, size: 8.8pt, fill: c_ink_soft)[
          读完本精读本后，可调用 `socratic-tutor` 技能（或在 Web 端同一对话中直接回复），附上疑问或英文微练习作答，基于原文已核验证据开展苏格拉底式追问与逐句批改。
        ]
        #if qs.len() > 0 {
          v(5pt)
          text(font: sans_fonts, size: 8.2pt, weight: "bold", fill: c_ink)[推荐追问切入点]
          v(2pt)
          for (qidx, q) in qs.enumerate() {
            text(font: mono_fonts, size: 7.8pt, fill: c_muted)[Q#(qidx + 1). ]
            text(font: serif_fonts, size: 8.8pt, fill: c_ink)[#q]
            v(2pt)
          }
        }
        #if rubric.len() > 0 {
          v(4pt)
          text(font: sans_fonts, size: 8.2pt, weight: "bold", fill: c_ink)[写作批改核对要点（基于原文证据边界）]
          v(2pt)
          for r in rubric {
            text(font: serif_fonts, size: 8.8pt, fill: c_ink_soft)[· #r]
            v(1.5pt)
          }
        }
      ],
      side: text(font: sans_fonts, size: 7.3pt, fill: c_muted)[
        读后交互入口\
        支持追问与英文改写批改
      ],
    )
  }
}

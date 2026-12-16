// easy-paper v6 — Theme: `swiss` (Modern Nature-Quanta Swiss Grid)
// Palette: crisp #FFFFFF paper, #1E3A5F deep indigo accent, high-contrast typography.
// Chrome: 2.5pt #1E3A5F top accent bar + top-right metadata strip.
// Executive brief: 62% / 38% split (brief + 2x2 metrics block).
// Body layout: 18% left index/section rail + 82% main reading column.

#import "common.typ": *

#let render_swiss(data) = {
  let fonts = resolve_fonts(data)
  let pal = (
    bg: rgb("#FFFFFF"),
    surface: rgb("#F4F7FA"),
    alert_bg: rgb("#FBF6F0"),
    ink: rgb("#111827"),
    ink_soft: rgb("#334155"),
    muted: rgb("#64748B"),
    rule: rgb("#D8E0EA"),
    rule_dark: rgb("#1E3A5F"),
    accent: rgb("#1E3A5F"),
    alert: rgb("#854D27"),
    boundary: rgb("#334E68"),
  )

  let paper = data.paper
  let brief = data.executive_brief
  let is_review = paper.paper_type == "review" or paper.paper_type == "meta_analysis"

  // 18% left index/section rail + 82% main reading column (with 2.5% gutter -> 18% + 79.5%)
  let swiss_row(rail, main) = {
    grid(
      columns: (18%, 79.5%),
      column-gutter: 2.5%,
      align: (left + top, left + top),
      if rail != none {
        block(width: 100%, inset: (top: 1pt), rail)
      } else {
        none
      },
      main,
    )
  }

  // Swiss section heading with index number in left 18% rail (sticky to prevent orphans)
  let section_heading(idx_code, short_label, title, pages: ()) = {
    block(
      width: 100%,
      above: 13pt,
      below: 7pt,
      breakable: false,
      sticky: true,
    )[
      #line(length: 100%, stroke: 0.7pt + pal.accent)
      #v(4pt)
      #swiss_row(
        [
          #text(font: fonts.mono, size: 7.4pt, weight: "bold", fill: pal.accent)[#idx_code]
          #h(4pt)
          #text(font: fonts.sans, size: 7.1pt, weight: "bold", tracking: 0.05em, fill: pal.muted)[#short_label]
          #if pages.len() > 0 {
            linebreak()
            text(font: fonts.mono, size: 6.9pt, fill: pal.muted)[#fmt_pages(pages)]
          }
        ],
        text(font: fonts.sans, size: 10.4pt, weight: "bold", fill: pal.ink, title),
      )
    ]
  }

  set text(font: fonts.serif, size: 9.2pt, fill: pal.ink, lang: "zh")
  set par(leading: 0.68em, justify: false)

  set page(
    paper: "a4",
    fill: pal.bg,
    margin: (top: 15mm, bottom: 15mm, left: 14mm, right: 14mm),
    header: context {
      if counter(page).get().first() > 1 {
        set text(font: fonts.sans, size: 7.0pt, fill: pal.muted)
        grid(
          columns: (auto, 1fr, auto),
          column-gutter: 8pt,
          align: (left, left, right),
          text(font: fonts.mono, weight: "bold", fill: pal.accent)[SWISS GRID],
          [#paper.title],
          text(fill: pal.accent, weight: "semibold")[#paper_type_short(paper.paper_type)],
        )
        v(-6pt)
        line(length: 100%, stroke: 0.5pt + pal.rule)
      }
    },
    footer: context {
      set text(font: fonts.sans, size: 7.0pt, fill: pal.muted)
      line(length: 100%, stroke: 0.45pt + pal.rule)
      v(-5pt)
      grid(
        columns: (1fr, auto),
        align: (left, right),
        [页码均指原论文 PDF 物理页码 · 非因果结论与综述归因已显式标注],
        text(font: fonts.mono, size: 7.1pt, weight: "bold", fill: pal.accent)[#counter(page).display("1 / 1", both: true)],
      )
    },
  )

  // ============================================================================
  // 1. SWISS MASTHEAD: 2.5pt #1E3A5F TOP ACCENT BAR + TOP-RIGHT METADATA STRIP
  // ============================================================================
  line(length: 100%, stroke: 2.5pt + pal.accent)
  v(5pt)

  let meta_strip_items = ()
  meta_strip_items.push(text(font: fonts.sans, size: 7.2pt, weight: "bold", tracking: 0.06em, fill: pal.accent)[#paper_type_label(paper.paper_type)])
  if paper.at("year", default: none) != none {
    meta_strip_items.push(text(font: fonts.mono, size: 7.1pt, fill: pal.ink_soft)[#str(paper.year)])
  }
  if paper.at("n_pages", default: none) != none {
    meta_strip_items.push(text(font: fonts.mono, size: 7.1pt, fill: pal.muted)[PDF #str(paper.n_pages) 页])
  }

  grid(
    columns: (1fr, auto),
    column-gutter: 12pt,
    align: (left + top, right + top),
    text(font: fonts.sans, size: 7.2pt, weight: "bold", tracking: 0.1em, fill: pal.muted)[EASY-PAPER v6 · SWISS EDITORIAL BRIEFING],
    meta_strip_items.join(text(fill: pal.rule)[  |  ]),
  )
  v(5pt)

  grid(
    columns: (68%, 30%),
    column-gutter: 2%,
    align: (left + top, right + top),
    [
      #text(font: fonts.sans, size: 14.2pt, weight: "bold", fill: pal.ink)[
        #set par(leading: 0.40em)
        #paper.title
      ]
      #v(3.5pt)
      #text(font: fonts.sans, size: 7.9pt, fill: pal.ink_soft)[#paper.authors.join(", ")]
    ],
    [
      #set par(leading: 0.45em)
      #align(right)[
        #if paper.at("venue", default: none) != none {
          text(font: fonts.sans, size: 7.3pt, weight: "semibold", fill: pal.ink_soft)[#str(paper.venue)]
          linebreak()
        }
        #if paper.at("doi", default: none) != none {
          text(font: fonts.mono, size: 6.8pt, fill: pal.muted)[DOI: #str(paper.doi)]
        }
      ]
    ],
  )
  v(5.5pt)
  line(length: 100%, stroke: 0.5pt + pal.rule)
  v(6.5pt)

  // ============================================================================
  // 2. LAYER 1: EXECUTIVE BRIEF (62% / 38% SPLIT: BRIEF + 2x2 METRICS BLOCK)
  // ============================================================================
  let brief_tags = get_list(brief, "epistemic_tags")
  let key_nums = get_list(brief, "key_numbers")
  let ext_warnings = get_list(data, "extraction_warnings")

  grid(
    columns: (60.5%, 37%),
    column-gutter: 2.5%,
    align: (left + top, left + top),
    [
      #block(
        width: 100%,
        stroke: (left: 2pt + pal.accent),
        inset: (left: 8.5pt, y: 1pt),
      )[
        #text(font: fonts.sans, size: 7.2pt, weight: "bold", tracking: 0.07em, fill: pal.accent)[核心判断 · CORE VERDICT]
        #v(2pt)
        #text(font: fonts.serif, size: 9.5pt, weight: "bold", fill: pal.ink)[#brief.one_line_takeaway]
      ]
      #v(5pt)
      #text(font: fonts.sans, size: 7.8pt, weight: "bold", fill: pal.ink_soft)[精读分流：]
      #text(font: fonts.serif, size: 8.8pt, fill: pal.ink)[#brief.triage_verdict]
      #if brief_tags.len() > 0 {
        v(4.5pt)
        text(font: fonts.sans, size: 7.0pt, weight: "bold", fill: pal.muted)[证据性质：]
        h(3pt)
        brief_tags.map(t => text(font: fonts.sans, size: 7.3pt, weight: "semibold", fill: tag_ink(t, pal), t)).join(h(6pt))
      }
      #if ext_warnings.len() > 0 {
        v(5pt)
        render_extraction_warning(ext_warnings, fonts, pal)
      }
    ],
    [
      #if key_nums.len() > 0 {
        text(font: fonts.sans, size: 7.0pt, weight: "bold", tracking: 0.07em, fill: pal.accent)[关键指标 · KEY METRICS]
        v(3pt)
        // 2x2 metrics block; if metrics are long, compact font + box token protection prevents mid-token splits
        grid(
          columns: (1fr, 1fr),
          column-gutter: 4.5pt,
          row-gutter: 4.5pt,
          ..key_nums.map(kn => {
            let kv = split_metric_kv(kn)
            block(
              width: 100%,
              fill: pal.surface,
              stroke: (top: 1pt + pal.accent, bottom: 0.35pt + pal.rule),
              inset: (x: 5pt, y: 4pt),
              breakable: false,
            )[
              #set par(leading: 0.42em)
              #if kv.label != none {
                text(font: fonts.sans, size: 6.7pt, weight: "bold", fill: pal.muted)[#kv.label]
                v(1pt)
                text(font: fonts.sans, size: 7.3pt, weight: "semibold", fill: pal.ink)[#fmt_metric(kv.value)]
              } else {
                text(font: fonts.sans, size: 7.3pt, weight: "medium", fill: pal.ink)[#fmt_metric(kv.value)]
              }
            ]
          })
        )
      }
    ],
  )

  // ============================================================================
  // 3. LAYER 2A: BACKGROUND THREADS (18% rail + 82% main)
  // ============================================================================
  let bg_threads = get_list(data, "background_threads")
  if bg_threads.len() > 0 {
    section_heading("01", "BACKGROUND", "研究背景与脉络（Background Threads）")
    for th in bg_threads {
      let th_pages = get_list(th, "pages")
      let th_tag = th.at("epistemic_tag", default: none)
      block(width: 100%, breakable: false, below: 6pt)[
        #swiss_row(
          sidenote_meta(fonts, pal, pages: th_pages, tag: th_tag),
          [
            #text(font: fonts.sans, size: 9.0pt, weight: "bold", fill: pal.ink)[#th.label]
            #v(2pt)
            #text(font: fonts.serif, size: 9.1pt, fill: pal.ink)[#th.summary]
          ],
        )
      ]
    }
  }

  // ============================================================================
  // 4. LAYER 2B: RESEARCH QUESTIONS & CLAIMS-EVIDENCE MAPPING
  // ============================================================================
  let rqs = get_list(data, "research_questions")
  if rqs.len() > 0 {
    section_heading("02", "CLAIMS", "核心研究问题与论断—证据映射（Claims-Evidence Mapping）")
    for (ridx, rq) in rqs.enumerate() {
      let rq_id = rq.at("id", default: none)
      let rq_label = if rq_id != none { rq_id } else { "RQ" + str(ridx + 1) }

      block(
        width: 100%,
        above: if ridx == 0 { 2pt } else { 8pt },
        below: 4pt,
        breakable: false,
        sticky: true,
      )[
        #swiss_row(
          text(font: fonts.mono, size: 8.2pt, weight: "bold", fill: pal.accent)[#rq_label],
          text(font: fonts.sans, size: 9.3pt, weight: "bold", fill: pal.ink)[#rq.question],
        )
      ]

      for clm in get_list(rq, "claims") {
        let c_pages = get_list(clm, "pages")
        let c_tag = clm.at("epistemic_tag", default: none)
        let c_rev = clm.at("review_attribution", default: none)
        block(width: 100%, below: 6pt, breakable: false)[
          #swiss_row(
            sidenote_meta(fonts, pal, pages: c_pages, tag: c_tag, rev: c_rev),
            block(
              width: 100%,
              stroke: (left: 1.2pt + pal.accent),
              inset: (left: 8pt, y: 1.5pt),
            )[
              #text(font: fonts.sans, size: 7.9pt, weight: "bold", fill: pal.accent)[论断：]
              #text(font: fonts.serif, size: 9.0pt, weight: "medium", fill: pal.ink)[#clm.claim]
              #v(2.5pt)
              #text(font: fonts.sans, size: 7.8pt, weight: "bold", fill: pal.ink_soft)[证据：]
              #text(font: fonts.serif, size: 8.9pt, fill: pal.ink)[#clm.evidence]
              #v(2.5pt)
              #text(font: fonts.sans, size: 7.8pt, weight: "bold", fill: pal.boundary)[边界：]
              #text(font: fonts.serif, size: 8.7pt, fill: pal.ink_soft)[#clm.boundary]
            ],
          )
        ]
      }
    }
  }

  // ============================================================================
  // 5. LAYER 2C: REVIEW AXES (Atomic heading+summary prevents orphan headings)
  // ============================================================================
  let axes = get_list(data, "review_axes")
  if axes.len() > 0 {
    let axes_code = if rqs.len() > 0 { "02B" } else { "02" }
    section_heading(axes_code, "SYNTHESIS", "综述主线与学派分歧（Review Axes & Synthesis）")
    for ax in axes {
      let a_pages = get_list(ax, "pages")
      let a_tag = ax.at("epistemic_tag", default: none)
      let a_rev = ax.at("review_attribution", default: none)
      let a_pts = get_list(ax, "key_points")

      block(
        width: 100%,
        below: if a_pts.len() > 0 { 3pt } else { 7pt },
        breakable: false,
        sticky: a_pts.len() > 0,
      )[
        #swiss_row(
          sidenote_meta(fonts, pal, pages: a_pages, tag: a_tag, rev: a_rev),
          [
            #text(font: fonts.sans, size: 9.2pt, weight: "bold", fill: pal.ink)[#ax.axis]
            #v(2pt)
            #text(font: fonts.serif, size: 9.0pt, fill: pal.ink)[#ax.summary]
          ],
        )
      ]
      if a_pts.len() > 0 {
        for (pidx, pt) in a_pts.enumerate() {
          block(
            width: 100%,
            above: 2.5pt,
            below: if pidx == a_pts.len() - 1 { 7pt } else { 3pt },
            breakable: false,
          )[
            #swiss_row(
              none,
              text(font: fonts.serif, size: 8.7pt, fill: pal.ink_soft)[· #pt],
            )
          ]
        }
      }
    }
  }

  // ============================================================================
  // 6. LAYER 2D: METHODOLOGY OR REVIEW FRAMEWORK
  // ============================================================================
  let method = get_dict(data, "methodology_or_framework")
  let m_title_raw = method.at("title", default: none)
  let m_title = if m_title_raw != none {
    m_title_raw
  } else if is_review {
    "综述组织框架与筛选边界（Review Framework）"
  } else {
    "研究设计与方法流程（Methodology & Design）"
  }
  let m_pages = get_list(method, "pages")
  let m_steps = get_list(method, "steps")
  let m_table = method.at("table", default: none)

  section_heading("03", if is_review { "FRAMEWORK" } else { "METHODS" }, m_title, pages: m_pages)
  block(width: 100%, breakable: false, below: 4pt, sticky: m_steps.len() > 0)[
    #swiss_row(
      none,
      text(font: fonts.serif, size: 9.1pt, fill: pal.ink)[#method.summary],
    )
  ]
  if m_steps.len() > 0 {
    for (sidx, st) in m_steps.enumerate() {
      block(width: 100%, breakable: false, above: 3pt, below: 3.5pt)[
        #swiss_row(
          text(font: fonts.mono, size: 7.4pt, weight: "bold", fill: pal.accent)[STEP 0#(sidx + 1)],
          text(font: fonts.serif, size: 8.9pt, fill: pal.ink)[#st],
        )
      ]
    }
  }
  if m_table != none {
    let m_headers = get_list(m_table, "headers")
    if m_headers.len() >= 4 {
      render_booktabs_table(m_table, fonts, pal)
    } else {
      swiss_row(none, render_booktabs_table(m_table, fonts, pal))
    }
  }

  // ============================================================================
  // 7. LAYER 3A: ILLUSTRATED DEEP-DIVE SECTIONS
  // ============================================================================
  let deep_dive = get_list(data, "deep_dive")
  for (didx, sec) in deep_dive.enumerate() {
    let s_pages = get_list(sec, "pages")
    let s_blocks = get_list(sec, "blocks")
    section_heading("04." + str(didx + 1), "DEEP DIVE", sec.heading, pages: s_pages)
    block(width: 100%, breakable: false, below: 5pt, sticky: s_blocks.len() > 0)[
      #swiss_row(
        none,
        text(font: fonts.serif, size: 8.9pt, style: "italic", fill: pal.ink_soft)[#sec.summary],
      )
    ]

    for blk in s_blocks {
      let blk_title = blk.at("title", default: none)
      let blk_tag = blk.at("epistemic_tag", default: none)
      let blk_rev = blk.at("review_attribution", default: none)
      let blk_page = blk.at("page", default: none)
      let blk_pages = get_list(blk, "pages")
      let blk_bullets = get_list(blk, "bullets")
      let blk_table = blk.at("table", default: none)

      block(
        width: 100%,
        below: if blk_bullets.len() > 0 or blk_table != none { 3pt } else { 6pt },
        breakable: false,
        sticky: blk_bullets.len() > 0 or blk_table != none,
      )[
        #swiss_row(
          sidenote_meta(fonts, pal, pages: blk_pages, single_page: blk_page, tag: blk_tag, rev: blk_rev),
          [
            #if blk_title != none {
              text(font: fonts.sans, size: 8.9pt, weight: "bold", fill: pal.ink)[#blk_title]
              v(2pt)
            }
            #text(font: fonts.serif, size: 9.0pt, fill: pal.ink)[#blk.content]
          ],
        )
      ]
      if blk_bullets.len() > 0 {
        for (bidx, b) in blk_bullets.enumerate() {
          block(
            width: 100%,
            below: if bidx == blk_bullets.len() - 1 and blk_table == none { 6pt } else { 2pt },
            breakable: false,
          )[
            #swiss_row(none, text(font: fonts.serif, size: 8.7pt, fill: pal.ink_soft)[· #b])
          ]
        }
      }
      if blk_table != none {
        let t_headers = get_list(blk_table, "headers")
        if t_headers.len() >= 4 {
          render_booktabs_table(blk_table, fonts, pal)
        } else {
          swiss_row(none, render_booktabs_table(blk_table, fonts, pal))
        }
      }
    }
  }

  // ============================================================================
  // 8. LAYER 3B: CORE FIGURES & TABLES WALKTHROUGH
  // ============================================================================
  let all_figures = get_list(data, "figures")
  if all_figures.len() > 0 {
    section_heading("05", "FIGURES", "核心图表精读（Figure & Table Walkthroughs）")
    for (fidx, fig) in all_figures.enumerate() {
      let crop_path = fig.at("_crop_path", default: none)
      let crop_aspect = fig.at("_crop_aspect", default: none)
      let fallback_reason = fig.at("_fallback_reason", default: none)
      let fig_title = fig.at("title", default: none)

      block(width: 100%, below: 9pt, breakable: false)[
        #swiss_row(
          sidenote_meta(
            fonts, pal,
            single_page: fig.page,
            extra: text(
              font: fonts.sans,
              size: 7.0pt,
              fill: if fig.inspected { pal.accent } else { pal.alert },
              if fig.inspected { "已视觉核验" } else { "未视觉核验" },
            ),
          ),
          [
            #text(font: fonts.mono, size: 8.8pt, weight: "bold", fill: pal.accent)[#fig.id]
            #if fig_title != none {
              h(6pt)
              text(font: fonts.sans, size: 8.7pt, weight: "semibold", fill: pal.ink)[#fig_title]
            }
            #v(4pt)
            #if crop_path != none {
              align(center)[
                #render_figure_box(crop_path, crop_aspect, pal, max_width: 98%, max_height: 86mm)
              ]
              v(4pt)
            } else {
              render_figure_fallback(fig, fallback_reason, fonts, pal)
              v(4pt)
            }
            #text(font: fonts.sans, size: 7.9pt, weight: "bold", fill: pal.accent)[看什么：]
            #text(font: fonts.serif, size: 8.7pt, fill: pal.ink)[#fig.what_to_look_at]
          ],
        )
        #if fidx < all_figures.len() - 1 {
          v(5pt)
          line(length: 100%, stroke: 0.35pt + pal.rule)
        }
      ]
    }
  }

  // ============================================================================
  // 9. LAYER 3C: POST-READING ENGLISH WRITING MICRO-EXERCISES (IMRaD)
  // ============================================================================
  section_heading("06", "WRITING", "读后学术英文写作微练习（IMRaD Writing Micro-Exercises）")

  let all_exercises = get_list(data, "writing_exercises")
  for (idx, ex) in all_exercises.enumerate() {
    let move_name = ex.at("move_name", default: none)
    let caution = ex.at("caution", default: none)

    block(width: 100%, below: 8.5pt, breakable: false)[
      #swiss_row(
        [
          #text(font: fonts.mono, size: 7.4pt, weight: "bold", fill: pal.accent)[EX #(idx + 1) · #ex.move_type]
          #if move_name != none {
            linebreak()
            text(font: fonts.sans, size: 7.2pt, fill: pal.ink_soft)[#move_name]
          }
          #linebreak()
          #text(font: fonts.mono, size: 7.0pt, fill: pal.muted)[PDF p.#ex.page]
        ],
        [
          #block(
            width: 100%,
            fill: pal.surface,
            stroke: (left: 1.8pt + pal.accent),
            inset: (left: 8pt, right: 7pt, y: 4pt),
          )[
            #text(font: fonts.serif, size: 8.6pt, style: "italic", fill: pal.ink)["#ex.source_sentence"]
          ]
          #v(4pt)
          #text(font: fonts.sans, size: 7.9pt, weight: "bold", fill: pal.ink_soft)[解决的读者问题：]
          #text(font: fonts.serif, size: 8.7pt, fill: pal.ink)[#ex.problem_solved]
          #v(2pt)
          #text(font: fonts.sans, size: 7.9pt, weight: "bold", fill: pal.ink_soft)[可迁移规则与前提：]
          #text(font: fonts.serif, size: 8.7pt, fill: pal.ink)[#ex.transfer_rule]
          #if caution != none {
            v(2pt)
            text(font: fonts.sans, size: 7.9pt, weight: "bold", fill: pal.alert)[防过度推断提示：]
            text(font: fonts.serif, size: 8.6pt, fill: pal.alert)[#caution]
          }
          #v(2.5pt)
          #text(font: fonts.sans, size: 7.9pt, weight: "bold", fill: pal.ink)[微练习任务：]
          #text(font: fonts.serif, size: 8.7pt, fill: pal.ink)[#ex.practice_prompt]
        ],
      )
      #if idx < all_exercises.len() - 1 {
        v(5pt)
        line(length: 100%, stroke: 0.35pt + pal.rule)
      }
    ]
  }

  // ============================================================================
  // 10. SOCRATIC-TUTOR POST-READING HANDOFF
  // ============================================================================
  let socratic = data.at("socratic_hooks", default: none)
  if socratic != none {
    let qs = get_list(socratic, "deep_dive_questions")
    let rubric = get_list(socratic, "grading_rubric")
    if qs.len() > 0 or rubric.len() > 0 {
      section_heading("07", "SOCRATIC", "Socratic Tutor 深度追问与写作批改衔接")
      block(width: 100%, breakable: false, below: 4pt, sticky: true)[
        #swiss_row(
          text(font: fonts.sans, size: 7.1pt, fill: pal.muted)[
            读后交互入口\
            追问与英文批改
          ],
          text(font: fonts.serif, size: 8.6pt, fill: pal.ink_soft)[
            读完本精读本后，可调用 `socratic-tutor` 技能（或在 Web 端同一对话中直接回复），附上疑问或英文微练习作答，基于原文已核验证据开展苏格拉底式追问与逐句批改。
          ],
        )
      ]
      if qs.len() > 0 {
        block(width: 100%, breakable: false, above: 5pt, below: 3pt, sticky: true)[
          #swiss_row(none, text(font: fonts.sans, size: 8.0pt, weight: "bold", fill: pal.ink)[推荐追问切入点])
        ]
        for (qidx, q) in qs.enumerate() {
          block(width: 100%, breakable: false, above: 2pt, below: 3pt)[
            #swiss_row(
              text(font: fonts.mono, size: 7.4pt, weight: "bold", fill: pal.accent)[Q#(qidx + 1)],
              text(font: fonts.serif, size: 8.6pt, fill: pal.ink)[#q],
            )
          ]
        }
      }
      if rubric.len() > 0 {
        block(width: 100%, breakable: false, above: 5pt, below: 3pt, sticky: true)[
          #swiss_row(none, text(font: fonts.sans, size: 8.0pt, weight: "bold", fill: pal.ink)[写作批改核对要点（基于原文证据边界）])
        ]
        for r in rubric {
          block(width: 100%, breakable: false, above: 2pt, below: 2.5pt)[
            #swiss_row(none, text(font: fonts.serif, size: 8.6pt, fill: pal.ink_soft)[· #r])
          ]
        }
      }
    }
  }
}

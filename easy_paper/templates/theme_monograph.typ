// easy-paper v6 — Theme: `monograph` (Warm Archival Monograph — Default)
// Palette: warm #FAF8F5 paper, #1A1D21 ink, #9B3B2B terracotta accent, muted neutral hairlines.
// Layout: 70% / 28% Tufte asymmetric reading & sidenote grid, 2x2 key-metrics grid,
//         tabular Claim / Evidence / Boundary rows, anti-orphan headings.

#import "common.typ": *

#let render_monograph(data) = {
  let fonts = resolve_fonts(data)
  let pal = (
    bg: rgb("#FAF8F5"),
    surface: rgb("#F3EFE8"),
    alert_bg: rgb("#F6ECE8"),
    ink: rgb("#1A1D21"),
    ink_soft: rgb("#3D444D"),
    muted: rgb("#6B7280"),
    rule: rgb("#DDD7CE"),
    rule_dark: rgb("#2C3036"),
    accent: rgb("#9B3B2B"),
    alert: rgb("#8C3A2B"),
    boundary: rgb("#7C5329"),
  )

  let paper = data.paper
  let brief = data.executive_brief
  let is_review = paper.paper_type == "review" or paper.paper_type == "meta_analysis"

  // 70% / 28% Tufte asymmetric reading & sidenote grid
  let tufte_row(main, side: none) = {
    grid(
      columns: (70%, 28%),
      column-gutter: 2%,
      align: (left + top, left + top),
      main,
      if side != none {
        block(width: 100%, inset: (top: 1pt), side)
      } else {
        none
      },
    )
  }

  // Editorial section heading (sticky to prevent orphans)
  let section_heading(title, pages: ()) = {
    block(
      width: 100%,
      above: 13pt,
      below: 7pt,
      breakable: false,
      sticky: true,
    )[
      #line(length: 100%, stroke: 0.55pt + pal.rule_dark)
      #v(3.5pt)
      #tufte_row(
        text(font: fonts.sans, size: 10.3pt, weight: "bold", fill: pal.ink, title),
        side: if pages.len() > 0 {
          text(font: fonts.mono, size: 7.1pt, fill: pal.muted, fmt_pages(pages))
        } else { none },
      )
    ]
  }

  set text(font: fonts.serif, size: 9.3pt, fill: pal.ink, lang: "zh")
  set par(leading: 0.70em, justify: false)

  set page(
    paper: "a4",
    fill: pal.bg,
    margin: (top: 16mm, bottom: 16mm, left: 15mm, right: 14mm),
    header: context {
      if counter(page).get().first() > 1 {
        set text(font: fonts.sans, size: 7.1pt, fill: pal.muted)
        grid(
          columns: (1fr, auto),
          column-gutter: 12pt,
          align: (left, right),
          [#paper.title],
          text(fill: pal.accent, weight: "semibold")[easy-paper v6 · Monograph],
        )
        v(-6pt)
        line(length: 100%, stroke: 0.4pt + pal.rule)
      }
    },
    footer: context {
      set text(font: fonts.sans, size: 7.1pt, fill: pal.muted)
      line(length: 100%, stroke: 0.4pt + pal.rule)
      v(-5pt)
      grid(
        columns: (1fr, auto),
        align: (left, right),
        [页码均指原论文 PDF 物理页码 · 非因果结论与综述归因已显式标注],
        text(font: fonts.mono, size: 7.1pt, fill: pal.ink_soft)[#counter(page).display("1 / 1", both: true)],
      )
    },
  )

  // ============================================================================
  // 1. ARCHIVAL MONOGRAPH MASTHEAD
  // ============================================================================
  grid(
    columns: (1fr, auto),
    align: (left + bottom, right + bottom),
    text(font: fonts.sans, size: 7.3pt, weight: "bold", tracking: 0.09em, fill: pal.accent)[EASY-PAPER v6 · ARCHIVAL MONOGRAPH],
    text(font: fonts.sans, size: 7.3pt, weight: "bold", tracking: 0.04em, fill: pal.ink_soft)[#paper_type_label(paper.paper_type)],
  )
  v(2.5pt)
  line(length: 100%, stroke: 1.1pt + pal.accent)
  v(5.5pt)

  text(font: fonts.sans, size: 14.2pt, weight: "bold", fill: pal.ink)[
    #set par(leading: 0.42em)
    #paper.title
  ]
  v(3.5pt)

  text(font: fonts.sans, size: 7.9pt, fill: pal.muted)[#build_meta_parts(paper).join("  ·  ")]
  v(5.5pt)
  line(length: 100%, stroke: 0.45pt + pal.rule)
  v(6.5pt)

  // ============================================================================
  // 2. LAYER 1: EXECUTIVE BRIEF + 2x2 KEY-METRICS GRID
  // ============================================================================
  let brief_tags = get_list(brief, "epistemic_tags")
  let key_nums = get_list(brief, "key_numbers")
  let ext_warnings = get_list(data, "extraction_warnings")

  tufte_row(
    [
      #block(
        width: 100%,
        stroke: (left: 1.8pt + pal.accent),
        inset: (left: 9pt, y: 1pt),
      )[
        #text(font: fonts.sans, size: 7.4pt, weight: "bold", tracking: 0.05em, fill: pal.accent)[核心判断 · CORE VERDICT]
        #v(2pt)
        #text(font: fonts.serif, size: 9.7pt, weight: "bold", fill: pal.ink)[#brief.one_line_takeaway]
      ]
      #v(5.5pt)
      #text(font: fonts.sans, size: 7.9pt, weight: "bold", fill: pal.ink_soft)[精读分流：]
      #text(font: fonts.serif, size: 8.9pt, fill: pal.ink)[#brief.triage_verdict]
      #if ext_warnings.len() > 0 {
        v(5.5pt)
        render_extraction_warning(ext_warnings, fonts, pal)
      }
    ],
    side: [
      #if brief_tags.len() > 0 {
        text(font: fonts.sans, size: 7.1pt, weight: "bold", tracking: 0.05em, fill: pal.muted)[证据性质 · EPISTEMIC]
        v(2.5pt)
        for t in brief_tags {
          text(font: fonts.sans, size: 7.4pt, weight: "semibold", fill: tag_ink(t, pal), t)
          linebreak()
        }
      }
    ],
  )

  // 2x2 Key-Metrics Grid (generous cell width + non-breaking metric tokens)
  if key_nums.len() > 0 {
    v(7pt)
    block(width: 100%, breakable: false)[
      #text(font: fonts.sans, size: 7.1pt, weight: "bold", tracking: 0.06em, fill: pal.muted)[关键指标 · KEY METRICS]
      #v(3pt)
      #grid(
        columns: (1fr, 1fr),
        column-gutter: 8pt,
        row-gutter: 5pt,
        ..key_nums.map(kn => {
          let kv = split_metric_kv(kn)
          grid.cell(
            fill: pal.surface,
            stroke: (top: 0.8pt + pal.accent, bottom: 0.35pt + pal.rule, left: none, right: none),
            inset: (x: 7pt, y: 4.5pt),
            align: left + top,
          )[
            #set par(leading: 0.45em)
            #if kv.label != none {
              text(font: fonts.sans, size: 7.2pt, weight: "bold", fill: pal.muted)[#kv.label]
              v(1.5pt)
              text(font: fonts.sans, size: 8.1pt, weight: "semibold", fill: pal.ink)[#fmt_metric(kv.value)]
            } else {
              text(font: fonts.sans, size: 8.0pt, weight: "medium", fill: pal.ink)[#fmt_metric(kv.value)]
            }
          ]
        })
      )
    ]
  }

  // ============================================================================
  // 3. LAYER 2A: BACKGROUND THREADS
  // ============================================================================
  let bg_threads = get_list(data, "background_threads")
  if bg_threads.len() > 0 {
    section_heading("一、研究背景与脉络（Background Threads）")
    for th in bg_threads {
      let th_pages = get_list(th, "pages")
      let th_tag = th.at("epistemic_tag", default: none)
      block(width: 100%, breakable: false, below: 6pt)[
        #tufte_row(
          [
            #text(font: fonts.sans, size: 9.0pt, weight: "bold", fill: pal.ink)[#th.label]
            #v(2pt)
            #text(font: fonts.serif, size: 9.2pt, fill: pal.ink)[#th.summary]
          ],
          side: sidenote_meta(fonts, pal, pages: th_pages, tag: th_tag),
        )
      ]
    }
  }

  // ============================================================================
  // 4. LAYER 2B: RESEARCH QUESTIONS — TABULAR CLAIM / EVIDENCE / BOUNDARY ROWS
  // ============================================================================
  let rqs = get_list(data, "research_questions")
  if rqs.len() > 0 {
    section_heading("二、核心研究问题与论断—证据映射（Claims-Evidence Mapping）")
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
        #tufte_row(
          [
            #text(font: fonts.sans, size: 8.1pt, weight: "bold", fill: pal.accent)[#rq_label]
            #h(5pt)
            #text(font: fonts.sans, size: 9.3pt, weight: "bold", fill: pal.ink)[#rq.question]
          ],
        )
      ]

      for clm in get_list(rq, "claims") {
        let c_pages = get_list(clm, "pages")
        let c_tag = clm.at("epistemic_tag", default: none)
        let c_rev = clm.at("review_attribution", default: none)
        block(width: 100%, below: 6.5pt, breakable: false)[
          #tufte_row(
            table(
              columns: (3.2em, 1fr),
              inset: (x: 5pt, y: 3.5pt),
              align: (left + top, left + top),
              stroke: (x, y) => (
                top: if y == 0 { 0.7pt + pal.rule_dark } else { 0.35pt + pal.rule },
                bottom: if y == 2 { 0.7pt + pal.rule_dark } else { none },
                left: none,
                right: none,
              ),
              text(font: fonts.sans, size: 7.7pt, weight: "bold", fill: pal.accent)[论断],
              text(font: fonts.serif, size: 9.0pt, weight: "medium", fill: pal.ink)[#clm.claim],
              text(font: fonts.sans, size: 7.7pt, weight: "bold", fill: pal.ink_soft)[证据],
              text(font: fonts.serif, size: 8.9pt, fill: pal.ink)[#clm.evidence],
              text(font: fonts.sans, size: 7.7pt, weight: "bold", fill: pal.boundary)[边界],
              text(font: fonts.serif, size: 8.7pt, fill: pal.ink_soft)[#clm.boundary],
            ),
            side: sidenote_meta(fonts, pal, pages: c_pages, tag: c_tag, rev: c_rev),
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
    let axes_heading = if rqs.len() > 0 {
      "综述主线与学派分歧（Review Axes & Synthesis）"
    } else {
      "二、综述主线与学派分歧（Review Axes & Synthesis）"
    }
    section_heading(axes_heading)
    for ax in axes {
      let a_pages = get_list(ax, "pages")
      let a_tag = ax.at("epistemic_tag", default: none)
      let a_rev = ax.at("review_attribution", default: none)
      let a_pts = get_list(ax, "key_points")

      // Keep axis heading + summary together as an unbreakable sticky lead-in
      block(
        width: 100%,
        below: if a_pts.len() > 0 { 3pt } else { 7pt },
        breakable: false,
        sticky: a_pts.len() > 0,
      )[
        #tufte_row(
          [
            #text(font: fonts.sans, size: 9.2pt, weight: "bold", fill: pal.ink)[#ax.axis]
            #v(2pt)
            #text(font: fonts.serif, size: 9.1pt, fill: pal.ink)[#ax.summary]
          ],
          side: sidenote_meta(fonts, pal, pages: a_pages, tag: a_tag, rev: a_rev),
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
            #tufte_row(
              [
                #text(font: fonts.serif, size: 8.8pt, fill: pal.ink_soft)[· #pt]
              ],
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
    "三、综述组织框架与筛选边界（Review Framework）"
  } else {
    "三、研究设计与方法流程（Methodology & Design）"
  }
  let m_pages = get_list(method, "pages")
  let m_steps = get_list(method, "steps")
  let m_table = method.at("table", default: none)

  section_heading(m_title, pages: m_pages)
  block(width: 100%, breakable: false, below: 4pt, sticky: m_steps.len() > 0)[
    #tufte_row(
      text(font: fonts.serif, size: 9.2pt, fill: pal.ink)[#method.summary],
    )
  ]
  if m_steps.len() > 0 {
    for (sidx, st) in m_steps.enumerate() {
      block(width: 100%, breakable: false, above: 3pt, below: 3.5pt)[
        #tufte_row(
          [
            #text(font: fonts.mono, size: 7.9pt, fill: pal.accent)[#(sidx + 1). ]
            #text(font: fonts.serif, size: 8.9pt, fill: pal.ink)[#st]
          ],
        )
      ]
    }
  }
  if m_table != none {
    let m_headers = get_list(m_table, "headers")
    if m_headers.len() >= 4 {
      render_booktabs_table(m_table, fonts, pal)
    } else {
      tufte_row(render_booktabs_table(m_table, fonts, pal))
    }
  }

  // ============================================================================
  // 7. LAYER 3A: ILLUSTRATED DEEP-DIVE SECTIONS
  // ============================================================================
  let deep_dive = get_list(data, "deep_dive")
  for sec in deep_dive {
    let s_pages = get_list(sec, "pages")
    let s_blocks = get_list(sec, "blocks")
    section_heading(sec.heading, pages: s_pages)
    block(width: 100%, breakable: false, below: 5pt, sticky: s_blocks.len() > 0)[
      #tufte_row(
        text(font: fonts.serif, size: 9.0pt, style: "italic", fill: pal.ink_soft)[#sec.summary],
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
        #tufte_row(
          [
            #if blk_title != none {
              text(font: fonts.sans, size: 8.9pt, weight: "bold", fill: pal.ink)[#blk_title]
              v(2pt)
            }
            #text(font: fonts.serif, size: 9.1pt, fill: pal.ink)[#blk.content]
          ],
          side: sidenote_meta(
            fonts, pal,
            pages: blk_pages,
            single_page: blk_page,
            tag: blk_tag,
            rev: blk_rev,
          ),
        )
      ]
      if blk_bullets.len() > 0 {
        for (bidx, b) in blk_bullets.enumerate() {
          block(
            width: 100%,
            below: if bidx == blk_bullets.len() - 1 and blk_table == none { 6pt } else { 2pt },
            breakable: false,
          )[
            #tufte_row(text(font: fonts.serif, size: 8.8pt, fill: pal.ink_soft)[· #b])
          ]
        }
      }
      if blk_table != none {
        let t_headers = get_list(blk_table, "headers")
        if t_headers.len() >= 4 {
          render_booktabs_table(blk_table, fonts, pal)
        } else {
          tufte_row(render_booktabs_table(blk_table, fonts, pal))
        }
      }
    }
  }

  // ============================================================================
  // 8. LAYER 3B: CORE FIGURES & TABLES WALKTHROUGH
  // ============================================================================
  let all_figures = get_list(data, "figures")
  if all_figures.len() > 0 {
    section_heading("核心图表精读（Figure & Table Walkthroughs）")
    for (fidx, fig) in all_figures.enumerate() {
      let crop_path = fig.at("_crop_path", default: none)
      let crop_aspect = fig.at("_crop_aspect", default: none)
      let fallback_reason = fig.at("_fallback_reason", default: none)
      let fig_title = fig.at("title", default: none)

      block(width: 100%, below: 9pt, breakable: false)[
        #tufte_row(
          [
            #text(font: fonts.sans, size: 9.1pt, weight: "bold", fill: pal.accent)[#fig.id]
            #if fig_title != none {
              h(5pt)
              text(font: fonts.sans, size: 8.7pt, fill: pal.ink_soft)[#fig_title]
            }
          ],
          side: sidenote_meta(
            fonts, pal,
            single_page: fig.page,
            extra: text(
              font: fonts.sans,
              size: 7.1pt,
              fill: if fig.inspected { pal.ink_soft } else { pal.boundary },
              if fig.inspected { "已视觉核验" } else { "未视觉核验" },
            ),
          ),
        )
        #v(4pt)
        #if crop_path != none {
          align(center)[
            #render_figure_box(crop_path, crop_aspect, pal, max_width: 96%, max_height: 88mm)
          ]
          v(4pt)
        } else {
          tufte_row(render_figure_fallback(fig, fallback_reason, fonts, pal))
          v(4pt)
        }
        #tufte_row(
          [
            #text(font: fonts.sans, size: 8.0pt, weight: "bold", fill: pal.accent)[看什么：]
            #text(font: fonts.serif, size: 8.8pt, fill: pal.ink)[#fig.what_to_look_at]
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
  section_heading("读后学术英文写作微练习（IMRaD Writing Micro-Exercises）")

  let all_exercises = get_list(data, "writing_exercises")
  for (idx, ex) in all_exercises.enumerate() {
    let move_name = ex.at("move_name", default: none)
    let caution = ex.at("caution", default: none)

    block(width: 100%, below: 8.5pt, breakable: false)[
      #tufte_row(
        [
          #block(
            width: 100%,
            fill: pal.surface,
            stroke: (left: 1.5pt + pal.accent),
            inset: (left: 8pt, right: 7pt, y: 4pt),
          )[
            #text(font: fonts.serif, size: 8.7pt, style: "italic", fill: pal.ink)["#ex.source_sentence"]
          ]
          #v(4pt)
          #text(font: fonts.sans, size: 8.0pt, weight: "bold", fill: pal.ink_soft)[解决的读者问题：]
          #text(font: fonts.serif, size: 8.8pt, fill: pal.ink)[#ex.problem_solved]
          #v(2pt)
          #text(font: fonts.sans, size: 8.0pt, weight: "bold", fill: pal.ink_soft)[可迁移规则与前提：]
          #text(font: fonts.serif, size: 8.8pt, fill: pal.ink)[#ex.transfer_rule]
          #if caution != none {
            v(2pt)
            text(font: fonts.sans, size: 8.0pt, weight: "bold", fill: pal.alert)[防过度推断提示：]
            text(font: fonts.serif, size: 8.7pt, fill: pal.alert)[#caution]
          }
          #v(2.5pt)
          #text(font: fonts.sans, size: 8.0pt, weight: "bold", fill: pal.ink)[微练习任务：]
          #text(font: fonts.serif, size: 8.8pt, fill: pal.ink)[#ex.practice_prompt]
        ],
        side: [
          #text(font: fonts.sans, size: 7.5pt, weight: "bold", fill: pal.accent)[练习 #(idx + 1) · #ex.move_type]
          #if move_name != none {
            linebreak()
            text(font: fonts.sans, size: 7.3pt, fill: pal.ink_soft)[#move_name]
          }
          #linebreak()
          #text(font: fonts.mono, size: 7.1pt, fill: pal.muted)[PDF p.#ex.page]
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
      section_heading("Socratic Tutor 深度追问与写作批改衔接")
      block(width: 100%, breakable: false, below: 4pt, sticky: true)[
        #tufte_row(
          text(font: fonts.serif, size: 8.7pt, fill: pal.ink_soft)[
            读完本精读本后，可调用 `socratic-tutor` 技能（或在 Web 端同一对话中直接回复），附上疑问或英文微练习作答，基于原文已核验证据开展苏格拉底式追问与逐句批改。
          ],
          side: text(font: fonts.sans, size: 7.2pt, fill: pal.muted)[
            读后交互入口\
            支持追问与英文改写批改
          ],
        )
      ]
      if qs.len() > 0 {
        block(width: 100%, breakable: false, above: 5pt, below: 3pt, sticky: true)[
          #tufte_row(text(font: fonts.sans, size: 8.1pt, weight: "bold", fill: pal.ink)[推荐追问切入点])
        ]
        for (qidx, q) in qs.enumerate() {
          block(width: 100%, breakable: false, above: 2pt, below: 3pt)[
            #tufte_row([
              #text(font: fonts.mono, size: 7.7pt, fill: pal.accent)[Q#(qidx + 1). ]
              #text(font: fonts.serif, size: 8.7pt, fill: pal.ink)[#q]
            ])
          ]
        }
      }
      if rubric.len() > 0 {
        block(width: 100%, breakable: false, above: 5pt, below: 3pt, sticky: true)[
          #tufte_row(text(font: fonts.sans, size: 8.1pt, weight: "bold", fill: pal.ink)[写作批改核对要点（基于原文证据边界）])
        ]
        for r in rubric {
          block(width: 100%, breakable: false, above: 2pt, below: 2.5pt)[
            #tufte_row(text(font: fonts.serif, size: 8.7pt, fill: pal.ink_soft)[· #r])
          ]
        }
      }
    }
  }
}

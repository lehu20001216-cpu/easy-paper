// easy-paper v5 Academic Reading Guide Template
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
#let _body_fonts = get_list(render_cfg, "fonts")
#let body_fonts = if _body_fonts.len() > 0 { _body_fonts } else { ("Noto Sans CJK SC", "DejaVu Sans") }
#let _mono_fonts = get_list(render_cfg, "mono_fonts")
#let mono_fonts = if _mono_fonts.len() > 0 { _mono_fonts } else { ("DejaVu Sans Mono", "Noto Sans Mono CJK SC") }

// Color palette — refined academic navy + slate + semantic epistemic accents
#let c_navy = rgb("#1B365D")
#let c_navy_soft = rgb("#EEF3F9")
#let c_slate = rgb("#334155")
#let c_muted = rgb("#64748B")
#let c_border = rgb("#CBD5E1")
#let c_bg_card = rgb("#F8FAFC")
#let c_amber_bg = rgb("#FEF3C7")
#let c_amber_fg = rgb("#92400E")
#let c_red_bg = rgb("#FEE2E2")
#let c_red_fg = rgb("#991B1B")
#let c_teal_bg = rgb("#CCFBF1")
#let c_teal_fg = rgb("#115E59")
#let c_indigo_bg = rgb("#E0E7FF")
#let c_indigo_fg = rgb("#3730A3")

#let paper = data.paper
#let p1 = data.page1_card
#let is_review = paper.paper_type == "review"

#let paper_type_label(pt) = {
  if pt == "empirical" { "实证研究 Empirical" }
  else if pt == "review" { "文献综述 Review" }
  else if pt == "theoretical" { "理论研究 Theoretical" }
  else if pt == "meta_analysis" { "元分析 Meta-Analysis" }
  else if pt == "methodological" { "方法学 Methodological" }
  else { pt }
}

#let review_attr_label(code) = {
  if code == "a" { "(a) 原研究结果" }
  else if code == "b" { "(b) 综述作者观点·未核原文" }
  else if code == "c" { "(c) 领域共识" }
  else { code }
}

#let tag_colors(tag) = {
  if tag == "[因果]" or tag == "[原研究结果]" {
    (c_teal_bg, c_teal_fg)
  } else if tag == "[相关性]" or tag == "[作者推断]" or tag == "[方法局限]" {
    (c_amber_bg, c_amber_fg)
  } else if tag == "[综述作者观点·未核原文]" or tag == "[提取预警]" {
    (c_red_bg, c_red_fg)
  } else {
    (c_indigo_bg, c_indigo_fg)
  }
}

#let pill(label, bg: c_navy_soft, fg: c_navy) = {
  box(
    fill: bg,
    inset: (x: 5pt, y: 2pt),
    radius: 3pt,
    baseline: 15%,
    text(size: 7.5pt, weight: "bold", fill: fg, label),
  )
}

#let epistemic_pill(tag) = {
  let (bg, fg) = tag_colors(tag)
  pill(tag, bg: bg, fg: fg)
}

#let page_badge(p) = {
  pill("PDF p." + str(p), bg: rgb("#E2E8F0"), fg: c_slate)
}

#let pages_badge(pages) = {
  if pages == none or pages.len() == 0 {
    none
  } else {
    let joined = pages.map(p => str(p)).join(", ")
    pill("PDF p." + joined, bg: rgb("#E2E8F0"), fg: c_slate)
  }
}

// Global document typography & page setup
#set text(
  font: body_fonts,
  size: 9.2pt,
  fill: rgb("#0F172A"),
  lang: "zh",
)
#set par(leading: 0.68em, justify: false)

#set page(
  paper: "a4",
  margin: (top: 16mm, bottom: 16mm, left: 16mm, right: 16mm),
  header: context {
    if counter(page).get().first() > 1 {
      set text(size: 7.5pt, fill: c_muted)
      grid(
        columns: (1fr, auto),
        align: (left, right),
        [#paper.title],
        [easy-paper v5 深度精读指南],
      )
      v(-6pt)
      line(length: 100%, stroke: 0.4pt + c_border)
    }
  },
  footer: context {
    set text(size: 7.5pt, fill: c_muted)
    line(length: 100%, stroke: 0.4pt + c_border)
    v(-5pt)
    grid(
      columns: (1fr, auto),
      align: (left, right),
      [页码均指原论文 PDF 物理页码 · 仅依据原文核验证据，非因果结论已显式标注],
      [第 #counter(page).display("1 / 1", both: true) 页],
    )
  },
)

// ============================================================================
// PAGE 1: STRICT 1-PAGE (1-MINUTE) CAUSAL LOGIC-CHAIN TRIAGE CARD
// ============================================================================
#block(
  width: 100%,
  fill: c_navy,
  inset: (x: 12pt, y: 10pt),
  radius: 5pt,
)[
  #grid(
    columns: (1fr, auto),
    gutter: 8pt,
    align: (left + horizon, right + top),
    [
      #text(size: 7.5pt, fill: rgb("#BFDBFE"), weight: "bold")[EASY-PAPER v5 · 1 分钟因果逻辑链速览卡]
      #v(2pt)
      #text(size: 13pt, fill: white, weight: "bold")[#paper.title]
    ],
    [
      #box(
        fill: rgb("#2B4C7E"),
        inset: (x: 6pt, y: 3pt),
        radius: 3pt,
        text(size: 7.5pt, fill: white, weight: "bold", paper_type_label(paper.paper_type)),
      )
    ],
  )
  #v(4pt)
  #let meta_parts = (
    paper.authors.join(", "),
  )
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
    meta_parts.push("原文 " + str(paper.n_pages) + " 页")
  }
  #text(size: 8pt, fill: rgb("#E2E8F0"))[#meta_parts.join("  ·  ")]
]

#v(6pt)

// One-line core takeaway + foreground epistemic tags
#block(
  width: 100%,
  fill: c_navy_soft,
  stroke: (left: 3pt + c_navy),
  inset: (x: 10pt, y: 7pt),
  radius: (right: 4pt),
)[
  #text(size: 8pt, weight: "bold", fill: c_navy)[核心结论（1 句话）]
  #let p1_tags = get_list(p1, "epistemic_tags")
  #if p1_tags.len() > 0 {
    h(6pt)
    for t in p1_tags {
      epistemic_pill(t)
      h(3pt)
    }
  }
  #v(3pt)
  #text(size: 9.5pt, weight: "bold", fill: rgb("#0F172A"))[#p1.one_line_takeaway]
]

#v(6pt)

// 5-Step Causal Logic Chain
#let chain_step(num, label, body_text, accent: c_navy) = {
  block(
    width: 100%,
    fill: c_bg_card,
    stroke: 0.5pt + c_border,
    inset: (x: 9pt, y: 6pt),
    radius: 4pt,
    breakable: false,
  )[
    #grid(
      columns: (auto, 1fr),
      gutter: 8pt,
      align: (left + top, left + top),
      box(
        fill: accent,
        inset: (x: 5pt, y: 2pt),
        radius: 3pt,
        text(size: 7.5pt, weight: "bold", fill: white, num),
      ),
      [
        #text(size: 8.2pt, weight: "bold", fill: accent)[#label]
        #v(2pt)
        #text(size: 8.6pt, fill: rgb("#1E293B"))[#body_text]
      ],
    )
  ]
}

#let step3_label = if is_review {
  "综述组织框架与学派脉络（Review Organization）"
} else {
  "研究方法与核心设计（Methods & Design）"
}

#stack(
  dir: ttb,
  spacing: 4.5pt,
  chain_step("01", "研究背景与知识缺口（Background & Gap）", p1.background),
  chain_step("02", "核心研究问题（Research Question）", p1.research_question),
  chain_step("03", step3_label, p1.methods_or_organization),
  chain_step("04", "核心发现与证据（Core Results）", p1.core_results, accent: rgb("#0F766E")),
  chain_step("05", "结论与边界条件（Conclusion & Boundaries）", p1.conclusion_and_boundaries, accent: rgb("#92400E")),
)

// Key numbers strip (optional)
#let key_nums = get_list(p1, "key_numbers")
#if key_nums.len() > 0 {
  v(5pt)
  block(
    width: 100%,
    fill: rgb("#F1F5F9"),
    stroke: 0.5pt + c_border,
    inset: (x: 9pt, y: 5pt),
    radius: 4pt,
    breakable: false,
  )[
    #text(size: 7.8pt, weight: "bold", fill: c_navy)[关键指标速览：]
    #h(4pt)
    #text(size: 8.2pt, fill: c_slate)[#key_nums.join("  |  ")]
  ]
}

// Extraction warnings strip (optional, only if warnings exist)
#let ext_warnings = get_list(data, "extraction_warnings")
#if ext_warnings.len() > 0 {
  v(5pt)
  block(
    width: 100%,
    fill: c_red_bg,
    stroke: (left: 2.5pt + c_red_fg),
    inset: (x: 8pt, y: 5pt),
    radius: (right: 3pt),
    breakable: false,
  )[
    #text(size: 7.8pt, weight: "bold", fill: c_red_fg)[提取与核验预警：]
    #h(3pt)
    #text(size: 8pt, fill: c_red_fg)[#ext_warnings.join("；")]
  ]
}

#v(5pt)

// Triage verdict box
#block(
  width: 100%,
  fill: rgb("#FFFBEB"),
  stroke: 0.75pt + rgb("#F59E0B"),
  inset: (x: 9pt, y: 6pt),
  radius: 4pt,
  breakable: false,
)[
  #text(size: 8pt, weight: "bold", fill: c_amber_fg)[精读决策建议（Triage Verdict）：]
  #h(4pt)
  #text(size: 8.5pt, fill: rgb("#451A03"))[#p1.triage_verdict]
]

#pagebreak()

// ============================================================================
// PAGE 2+: ILLUSTRATED DEEP-DIVE SECTIONS
// ============================================================================
#let section_heading(title, pages: none) = {
  block(
    width: 100%,
    above: 10pt,
    below: 5pt,
    stroke: (bottom: 1.2pt + c_navy),
    inset: (bottom: 3pt),
    breakable: false,
    sticky: true,
  )[
    #grid(
      columns: (1fr, auto),
      align: (left + bottom, right + bottom),
      text(size: 11.5pt, weight: "bold", fill: c_navy, title),
      pages_badge(pages),
    )
  ]
}

#for sec in get_list(data, "deep_dive") {
  section_heading(sec.heading, pages: get_list(sec, "pages"))
  block(
    width: 100%,
    fill: c_navy_soft,
    inset: (x: 9pt, y: 6pt),
    radius: 3pt,
    breakable: false,
  )[
    #text(size: 9pt, weight: "bold", fill: c_navy)[本节主线：]
    #text(size: 9pt, fill: rgb("#1E293B"))[#sec.summary]
  ]
  v(4pt)

  for blk in get_list(sec, "blocks") {
    let blk_title = blk.at("title", default: none)
    let blk_tag = blk.at("epistemic_tag", default: none)
    let blk_rev = blk.at("review_attribution", default: none)
    let blk_page = blk.at("page", default: none)
    let blk_pages = get_list(blk, "pages")
    let blk_table = blk.at("table", default: none)

    block(
      width: 100%,
      inset: (x: 8pt, y: 6pt),
      stroke: (left: 2pt + c_border),
      fill: rgb("#FFFFFF"),
      breakable: true,
    )[
      #if blk_title != none or blk_tag != none or blk_rev != none or blk_page != none or blk_pages.len() > 0 {
        if blk_title != none {
          text(size: 9.2pt, weight: "bold", fill: rgb("#0F172A"), blk_title)
          h(5pt)
        }
        if blk_tag != none {
          epistemic_pill(blk_tag)
          h(4pt)
        }
        if blk_rev != none {
          let r_bg = if blk_rev == "b" { c_red_bg } else if blk_rev == "a" { c_teal_bg } else { c_indigo_bg }
          let r_fg = if blk_rev == "b" { c_red_fg } else if blk_rev == "a" { c_teal_fg } else { c_indigo_fg }
          pill(review_attr_label(blk_rev), bg: r_bg, fg: r_fg)
          h(4pt)
        }
        if blk_page != none {
          page_badge(blk_page)
        } else if blk_pages.len() > 0 {
          pages_badge(blk_pages)
        }
        v(3pt)
      }
      #text(size: 9pt, fill: rgb("#1E293B"))[#blk.content]

      #if blk_table != none {
        let headers = get_list(blk_table, "headers")
        let rows = get_list(blk_table, "rows")
        if headers.len() > 0 {
          v(5pt)
          table(
            columns: headers.len(),
            inset: 5pt,
            stroke: 0.5pt + c_border,
            fill: (col, row) => if row == 0 { c_navy_soft } else if calc.odd(row) { white } else { c_bg_card },
            ..headers.map(h => text(size: 8.2pt, weight: "bold", fill: c_navy, if h == none { "—" } else { str(h) })),
            ..rows.flatten().map(cell => text(size: 8.2pt, fill: rgb("#1E293B"), if cell == none { "—" } else { str(cell) })),
          )
        }
      }
    ]
    v(3pt)
  }
}

// ============================================================================
// CORE FIGURES & TABLES WALKTHROUGH
// ============================================================================
#let all_figures = get_list(data, "figures")
#if all_figures.len() > 0 {
  section_heading("核心图表精读（Figure & Table Walkthroughs）")
  for fig in all_figures {
    let crop_path = fig.at("_crop_path", default: none)
    let fallback_reason = fig.at("_fallback_reason", default: none)
    block(
      width: 100%,
      fill: c_bg_card,
      stroke: 0.7pt + c_border,
      inset: 9pt,
      radius: 4pt,
      breakable: false,
    )[
      #grid(
        columns: (1fr, auto),
        align: (left + horizon, right + horizon),
        [
          #text(size: 9.5pt, weight: "bold", fill: c_navy)[#fig.id]
          #if fig.at("title", default: none) != none {
            h(5pt)
            text(size: 9pt, fill: c_slate)[#fig.title]
          }
        ],
        [
          #page_badge(fig.page)
          #h(3pt)
          #if fig.inspected {
            pill("已视觉核验", bg: c_teal_bg, fg: c_teal_fg)
          } else {
            pill("未视觉核验", bg: c_amber_bg, fg: c_amber_fg)
          }
        ],
      )
      #v(5pt)
      #if crop_path != none {
        align(center)[
          #box(
            stroke: 0.5pt + c_border,
            fill: white,
            inset: 3pt,
            radius: 2pt,
            image(crop_path, width: 92%, fit: "contain"),
          )
        ]
        v(5pt)
      } else {
        block(
          width: 100%,
          fill: rgb("#FFFBEB"),
          stroke: (dash: "dashed", paint: rgb("#D97706"), thickness: 0.7pt),
          inset: (x: 8pt, y: 6pt),
          radius: 3pt,
        )[
          #text(size: 8.3pt, fill: c_amber_fg)[
            原图未嵌入（#if fallback_reason != none { fallback_reason } else { "未视觉核验或无裁剪框" }）— 如需核对坐标轴或细节，请查阅原文 PDF 第 #fig.page 页。
          ]
        ]
        v(4pt)
      }
      #block(
        width: 100%,
        fill: white,
        stroke: (left: 2.5pt + rgb("#0F766E")),
        inset: (x: 8pt, y: 5pt),
        radius: (right: 3pt),
      )[
        #text(size: 8.3pt, weight: "bold", fill: rgb("#0F766E"))[看什么（What to look at）：]
        #h(3pt)
        #text(size: 8.6pt, fill: rgb("#1E293B"))[#fig.what_to_look_at]
      ]
    ]
    v(6pt)
  }
}

// ============================================================================
// POST-READING ENGLISH WRITING MICRO-EXERCISES (IMRaD)
// ============================================================================
#section_heading("读后学术英文写作微练习（IMRaD Writing Micro-Exercises）")

#for (idx, ex) in get_list(data, "writing_exercises").enumerate() {
  block(
    width: 100%,
    fill: c_bg_card,
    stroke: 0.7pt + c_border,
    inset: 9pt,
    radius: 4pt,
    breakable: false,
  )[
    #grid(
      columns: (1fr, auto),
      align: (left + horizon, right + horizon),
      [
        #pill("练习 " + str(idx + 1) + " · " + ex.move_type, bg: c_indigo_bg, fg: c_indigo_fg)
        #if ex.at("move_name", default: none) != none {
          h(5pt)
          text(size: 9pt, weight: "bold", fill: c_navy)[#ex.move_name]
        }
      ],
      page_badge(ex.page),
    )
    #v(5pt)
    // Verbatim source sentence
    #block(
      width: 100%,
      fill: white,
      stroke: (left: 2.5pt + c_navy),
      inset: (x: 8pt, y: 6pt),
      radius: (right: 3pt),
    )[
      #text(size: 8.5pt, style: "italic", fill: rgb("#0F172A"))["#ex.source_sentence"]
    ]
    #v(4pt)
    #text(size: 8.5pt)[#text(weight: "bold", fill: c_navy)[解决的读者问题：]#ex.problem_solved]
    #v(2pt)
    #text(size: 8.5pt)[#text(weight: "bold", fill: c_navy)[可迁移规则与证据前提：]#ex.transfer_rule]
    #if ex.at("caution", default: none) != none {
      v(2pt)
      text(size: 8.4pt, fill: c_red_fg)[#text(weight: "bold")[防过度推断提示：]#ex.caution]
    }
    #v(4pt)
    #block(
      width: 100%,
      fill: c_navy_soft,
      inset: (x: 8pt, y: 5pt),
      radius: 3pt,
    )[
      #text(size: 8.4pt, weight: "bold", fill: c_navy)[微练习任务：]
      #h(3pt)
      #text(size: 8.5pt, fill: rgb("#1E293B"))[#ex.practice_prompt]
    ]
  ]
  v(5pt)
}

// ============================================================================
// SOCRATIC-TUTOR POST-READING DEEP-DIVE & GRADING HANDOFF
// ============================================================================
#let socratic = data.at("socratic_hooks", default: none)
#if socratic != none {
  let qs = get_list(socratic, "deep_dive_questions")
  let rubric = get_list(socratic, "grading_rubric")
  if qs.len() > 0 or rubric.len() > 0 {
    section_heading("Socratic Tutor 深度追问与写作批改衔接")
    block(
      width: 100%,
      fill: rgb("#F0FDF4"),
      stroke: 0.7pt + rgb("#86EFAC"),
      inset: 9pt,
      radius: 4pt,
      breakable: false,
    )[
      #text(size: 8.5pt, fill: rgb("#14532D"))[
        完成本精读指南后，可调用 `socratic-tutor` 技能并附上你的英文微练习草稿或疑问，让 Agent 基于原文已核验证据进行苏格拉底式追问与逐句批改。
      ]
      #if qs.len() > 0 {
        v(4pt)
        text(size: 8.4pt, weight: "bold", fill: rgb("#166534"))[推荐追问切入点：]
        for q in qs {
          v(1.5pt)
          text(size: 8.4pt, fill: rgb("#14532D"))[• #q]
        }
      }
      #if rubric.len() > 0 {
        v(4pt)
        text(size: 8.4pt, weight: "bold", fill: rgb("#166534"))[写作批改核对要点（基于原文证据边界）：]
        for r in rubric {
          v(1.5pt)
          text(size: 8.4pt, fill: rgb("#14532D"))[• #r]
        }
      }
    ]
  }
}

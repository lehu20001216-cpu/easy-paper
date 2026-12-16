// easy-paper v6 — Shared Typst helpers, token protection, and modular components
// All data is loaded natively from JSON — never string-interpolated.

#let get_list(d, k) = {
  let v = d.at(k, default: none)
  if v == none { () } else { v }
}

#let get_dict(d, k) = {
  let v = d.at(k, default: none)
  if v == none { (:) } else { v }
}

#let resolve_fonts(data) = {
  let render_cfg = get_dict(data, "_render")
  let _serif = get_list(render_cfg, "serif_fonts")
  let _sans = get_list(render_cfg, "sans_fonts")
  let _mono = get_list(render_cfg, "mono_fonts")
  (
    serif: if _serif.len() > 0 { _serif } else { ("Noto Serif CJK SC", "DejaVu Serif", "DejaVu Sans") },
    sans: if _sans.len() > 0 { _sans } else { ("Noto Sans CJK SC", "DejaVu Sans") },
    mono: if _mono.len() > 0 { _mono } else { ("DejaVu Sans Mono", "Noto Sans Mono CJK SC") },
  )
}

#let paper_type_label(pt) = {
  if pt == "empirical" { "实证研究 · EMPIRICAL" }
  else if pt == "review" { "文献综述 · REVIEW" }
  else if pt == "theoretical" { "理论研究 · THEORETICAL" }
  else if pt == "meta_analysis" { "元分析 · META-ANALYSIS" }
  else if pt == "methodological" { "方法学 · METHODOLOGICAL" }
  else { pt }
}

#let paper_type_short(pt) = {
  if pt == "empirical" { "EMPIRICAL" }
  else if pt == "review" { "REVIEW" }
  else if pt == "theoretical" { "THEORETICAL" }
  else if pt == "meta_analysis" { "META-ANALYSIS" }
  else if pt == "methodological" { "METHODOLOGICAL" }
  else { upper(pt) }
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

// Restrained palette-harmonized epistemic tag ink
#let tag_ink(tag, pal) = {
  if tag == "[提取预警]" or tag == "[综述作者观点·未核原文]" {
    pal.alert
  } else if tag == "[相关性]" or tag == "[作者推断]" or tag == "[方法局限]" {
    pal.boundary
  } else if tag == "[因果]" or tag == "[领域共识]" {
    pal.accent
  } else {
    pal.ink_soft
  }
}

#let rev_ink(code, pal) = {
  if code == "b" { pal.alert }
  else if code == "c" { pal.accent }
  else { pal.ink_soft }
}

#let fmt_pages(pages, single_page: none) = {
  if single_page != none {
    "PDF p." + str(single_page)
  } else if pages != none and pages.len() > 0 {
    "PDF p." + pages.map(p => str(p)).join(", ")
  } else {
    none
  }
}

#let build_meta_parts(paper) = {
  let parts = (paper.authors.join(", "),)
  if paper.at("year", default: none) != none {
    parts.push(str(paper.year))
  }
  if paper.at("venue", default: none) != none {
    parts.push(str(paper.venue))
  }
  if paper.at("doi", default: none) != none {
    parts.push("DOI: " + str(paper.doi))
  }
  if paper.at("n_pages", default: none) != none {
    parts.push("PDF " + str(paper.n_pages) + " 页")
  }
  parts
}

// Protect statistical expressions, comparison operators, numbers+units, and
// parenthesized p-values from awkward mid-token line breaks using unbreakable
// inline boxes while keeping plain ASCII spaces intact in the PDF text layer.
#let _metric_token_re = regex(
  "\([^()]{1,22}\)|（[^（）]{1,22}）|[A-Za-zηαβγρμσχ²³]+(?:\s*[=<>≤≥±×]\s*[\d.,%⁻³+–\-]+(?:\s*[A-Za-zμΩ%]+)?)|[<>≤≥±]\s*[\d.,%⁻³]+(?:\s*/\s*[\d.,%⁻³]+)?(?:\s*[A-Za-zμΩ%]+)?|[\d.,]+(?:[–\-][\d.,]+)?\s*[×/]\s*[\d.,]+|[\d.,]+(?:[–\-][\d.,]+)?\s*(?:ms|Hz|kHz|μV|mV|kΩ|mg|次|导|篇|类|人|岁|年|大|组)|(?:GEV|HC|AVH|NH|AD|MCI|LBD|SCD|MS|RQ)\s*[\d.,]+%?|(?:测试集|学习集)\s*[\d.,]+%?|vs\.?\s+[A-Za-z]+\s*[\d.,]+"
)

// Wrap each matched metric token in a Typst `box(...)` so statistical
// expressions stay unbroken on a single line while preserving plain ASCII
// spaces in the extracted PDF text layer.
#let fmt_metric(raw_str) = {
  let s = str(raw_str)
  let ms = s.matches(_metric_token_re)
  if ms.len() == 0 {
    s
  } else {
    let parts = ()
    let cursor = 0
    for m in ms {
      if m.start > cursor {
        parts.push(s.slice(cursor, m.start))
      }
      parts.push(box(m.text))
      cursor = m.end
    }
    if cursor < s.len() {
      parts.push(s.slice(cursor))
    }
    parts.join()
  }
}

// Split a metric string on full-width or half-width colon when it has a short label prefix
#let split_metric_kv(raw_str) = {
  let s = str(raw_str)
  let idx_zh = s.position("：")
  if idx_zh != none and idx_zh > 0 and idx_zh <= 24 {
    (label: s.slice(0, idx_zh), value: s.slice(idx_zh + "：".len()).trim())
  } else {
    (label: none, value: s)
  }
}

// Restrained sidenote metadata stack
#let sidenote_meta(fonts, pal, pages: (), single_page: none, tag: none, rev: none, extra: none) = {
  let p_str = fmt_pages(pages, single_page: single_page)
  let show_tag = tag != none and not is_overlapping_review_tag(tag, rev)
  let items = ()
  if p_str != none {
    items.push(text(font: fonts.mono, size: 7.1pt, fill: pal.muted, p_str))
  }
  if rev != none {
    items.push(text(font: fonts.sans, size: 7.3pt, weight: "semibold", fill: rev_ink(rev, pal), review_attr_label(rev)))
  }
  if show_tag {
    items.push(text(font: fonts.sans, size: 7.3pt, weight: "semibold", fill: tag_ink(tag, pal), tag))
  }
  if extra != none {
    items.push(extra)
  }
  if items.len() > 0 {
    set par(leading: 0.44em)
    stack(dir: ttb, spacing: 2.4pt, ..items)
  }
}

// Inline compact metadata strip (for folio claims & narrow headers)
#let inline_meta_strip(fonts, pal, pages: (), single_page: none, tag: none, rev: none) = {
  let p_str = fmt_pages(pages, single_page: single_page)
  let show_tag = tag != none and not is_overlapping_review_tag(tag, rev)
  let items = ()
  if p_str != none {
    items.push(text(font: fonts.mono, size: 7.1pt, fill: pal.muted, p_str))
  }
  if rev != none {
    items.push(text(font: fonts.sans, size: 7.2pt, weight: "semibold", fill: rev_ink(rev, pal), review_attr_label(rev)))
  }
  if show_tag {
    items.push(text(font: fonts.sans, size: 7.2pt, weight: "semibold", fill: tag_ink(tag, pal), tag))
  }
  if items.len() > 0 {
    items.join(h(7pt))
  }
}

// Booktabs-style three-line academic table (no vertical rules, zero zebra clutter)
#let render_booktabs_table(tbl, fonts, pal) = {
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
        top: if y == 0 { 0.9pt + pal.rule_dark } else if y == 1 { 0.45pt + pal.ink_soft } else { none },
        bottom: if y == norm_rows.len() { 0.9pt + pal.rule_dark } else { none },
        left: none,
        right: none,
      ),
      ..headers.map(h => text(
        font: fonts.sans,
        size: 7.8pt,
        weight: "bold",
        fill: pal.ink,
        if h == none { "—" } else { str(h) },
      )),
      ..norm_rows.flatten().map(cell => text(
        font: fonts.serif,
        size: 8.1pt,
        fill: pal.ink,
        if cell == none { "—" } else { str(cell) },
      )),
    )
    v(4pt)
  }
}

// Aspect-aware figure image sizing to keep figures crisp without creating half-empty pages
#let render_figure_box(crop_path, aspect, pal, max_width: 96%, max_height: 92mm) = {
  let img = if aspect != none and aspect < 1.35 {
    image(crop_path, height: max_height, width: max_width, fit: "contain")
  } else {
    image(crop_path, width: max_width, fit: "contain")
  }
  box(
    fill: white,
    stroke: 0.45pt + pal.rule,
    inset: 3.5pt,
    img,
  )
}

// Restrained fallback callout when a figure was not visually inspected / cropped
#let render_figure_fallback(fig, fallback_reason, fonts, pal) = {
  block(
    width: 100%,
    fill: pal.alert_bg,
    stroke: (left: 1.2pt + pal.boundary, top: 0.4pt + pal.rule, bottom: 0.4pt + pal.rule, right: 0.4pt + pal.rule),
    inset: (x: 8pt, y: 5pt),
  )[
    #text(font: fonts.sans, size: 7.9pt, fill: pal.boundary)[
      原图未嵌入（#if fallback_reason != none { fallback_reason } else { "未视觉核验或无裁剪框" }）— 请查阅原文 PDF 第 #fig.page 页核对细节。
    ]
  ]
}

// Restrained extraction warning block harmonized with theme palette
#let render_extraction_warning(ext_warnings, fonts, pal) = {
  if ext_warnings.len() > 0 {
    block(
      width: 100%,
      fill: pal.alert_bg,
      stroke: (left: 1.4pt + pal.alert),
      inset: (left: 8pt, right: 7pt, y: 4.5pt),
    )[
      #text(font: fonts.sans, size: 7.6pt, weight: "bold", fill: pal.alert)[提取与核验预警：]
      #text(font: fonts.serif, size: 8.4pt, fill: pal.ink_soft)[#ext_warnings.join("；")]
    ]
  }
}

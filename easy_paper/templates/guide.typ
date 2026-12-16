// easy-paper v6 — Editorial Academic Reading Guide Entrypoint
// Loads guide-ir/v6 strictly via Typst native json() and dispatches to the selected theme:
//   - monograph (default): Warm Archival Monograph
//   - swiss: Modern Nature-Quanta Swiss Grid
//   - folio: Oxford-Economist Clinical Briefing Folio

#import "common.typ": get_dict
#import "theme_monograph.typ": render_monograph
#import "theme_swiss.typ": render_swiss
#import "theme_folio.typ": render_folio

#let data = json("render-data.json")
#let render_cfg = get_dict(data, "_render")
#let theme = render_cfg.at("theme", default: "monograph")

#if theme == "swiss" {
  render_swiss(data)
} else if theme == "folio" {
  render_folio(data)
} else {
  render_monograph(data)
}

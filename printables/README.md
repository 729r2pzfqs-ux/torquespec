# torquespec.org printables

Workshop charts rendered from HTML/CSS to PDF with WeasyPrint.

```bash
python3 printables/build_printables.py           # all PDFs → printables/output/
python3 printables/build_printables.py --bleed   # print-shop versions: 0.125in bleed + crop marks
python3 printables/build_printables.py --only poster|cards|conversion
```

The first run creates `printables/.venv` and installs `requirements.txt` into it.
WeasyPrint needs Pango (`brew install pango` on macOS).

## Outputs

| File | Size | What |
|---|---|---|
| `torquespec-poster-18x24.pdf` | 18 × 24 in | 30 automotive fasteners, colour-coded by system, plus lug nuts by vehicle class, a by-manufacturer grid, star sequences and QR codes |
| `torquespec-make-cards-4x6-all.pdf` | 6 × 4 in, 2 pages per make | Every make card in one file for duplex printing (front, back, front, back …) |
| `make-cards/<make>-torque-card-4x6.pdf` | 6 × 4 in, 2 pages | One card per make: lug-nut torque by model on the front, service fasteners and QR code on the back |
| `torquespec-conversion-socket-card-4x6.pdf` | 6 × 4 in, 2 pages | N·m ↔ ft·lb ↔ in·lb tables, then hex and lug-nut socket sizes |
| `printables-data.json` | | The exact values each PDF was built from |

## Where the numbers come from

The site has no separate data files, so `extract.py` parses the tables on the site's
own pages at build time. A rebuild after the site changes picks up the new values.

- Poster rows: `guides/automotive-torque-specs/` and the component pages under `torque/`
  (axle nut, caliper bolt, flywheel, rocker arm, valve cover, spark plug, oil drain plug).
- Vehicle-class panel: `lug-nuts/` (the only class-level data the site has).
- Make cards: `lug-nuts/<make>/` and the per-manufacturer tables on the drain plug,
  caliper and axle nut pages.
- N·m values are the site's own where it publishes them. Values are converted from ft·lb
  only where the site lists ft·lb alone.

The site does not list hex wrench sizes. The hex-head block on the conversion card uses
ISO 4014/4032 (DIN in brackets) and ASME B18.2.1, and the card cites both.

## Print specs

- Vector throughout: text, charts and QR codes (segno SVG). Raster images are capped at 300 DPI.
- sRGB2014 ICC profile embedded as the PDF output intent. All colours are sRGB hex.
- Fonts embedded: Inter (body) and JetBrains Mono (data), both SIL OFL. The licences are in `fonts/`.
- Brand colours from the site: emerald `#047857` (primary), `#059669` (logo), gray-900 bands.

## Layout

```
printables/
  build_printables.py   entry point
  extract.py            parses torquespec.org pages into data
  templates/            Jinja2 HTML (poster, make card, conversion card, shared macros)
  styles/               base.css (tokens, fonts) · poster.css · card.css
  fonts/                Inter + JetBrains Mono TTFs and licences
  output/               generated PDFs
```

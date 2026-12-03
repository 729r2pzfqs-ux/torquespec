#!/usr/bin/env python3
"""Build torquespec.org's printable workshop charts as PDFs.

    python3 printables/build_printables.py            # everything
    python3 printables/build_printables.py --bleed    # print-shop files: 0.125in bleed + crop marks
    python3 printables/build_printables.py --only cards

First run creates printables/.venv and installs requirements.txt into it,
then re-runs itself there. Output goes to printables/output/.

All torque values are read from the site's own pages at build time (see
extract.py), so a rebuild after the site changes picks up the new numbers.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
VENV = HERE / ".venv"
VPY = VENV / "bin" / "python"
READY = VENV / ".requirements-installed"


def _bootstrap() -> None:
    """Re-exec inside printables/.venv, creating it on first run."""
    if Path(sys.prefix).resolve() == VENV.resolve():
        return
    if not READY.exists():  # also retries an install that failed part-way
        print("Setting up printables/.venv …", flush=True)
        if not VPY.exists():
            subprocess.check_call([sys.executable, "-m", "venv", str(VENV)])
        subprocess.check_call([str(VPY), "-m", "pip", "install", "-q", "-r", str(HERE / "requirements.txt")])
        READY.touch()
    os.execv(str(VPY), [str(VPY), __file__, *sys.argv[1:]])


_bootstrap()

import segno  # noqa: E402
from jinja2 import Environment, FileSystemLoader  # noqa: E402
from weasyprint import HTML  # noqa: E402

sys.path.insert(0, str(HERE))
import extract  # noqa: E402

OUT = HERE / "output"
SITE_URL = "https://torquespec.org"
CAT_COLOURS = {"wheels": "#047857", "brakes": "#dc2626", "suspension": "#d97706",
               "engine": "#2563eb", "ignition": "#7c3aed", "oil": "#0891b2"}

# Star sequences as published on the lug-nut make pages.
SEQUENCES = {5: [1, 3, 5, 2, 4], 6: [1, 4, 2, 5, 3, 6], 8: [1, 5, 3, 7, 2, 6, 4, 8]}

# Hex wrench sizes are not in the site's data, so they come from the standards
# and are cited on the card: ISO 4014/4032 (DIN 931/934 in brackets where it
# differs) and ASME B18.2.1 hex cap screws.
HEX_METRIC = [("M6", "10", ""), ("M8", "13", ""), ("M10", "16", "17"), ("M12", "18", "19"), ("M14", "21", "22"),
              ("M16", "24", ""), ("M18", "27", ""), ("M20", "30", ""), ("M22", "34", "32"), ("M24", "36", "")]
HEX_SAE = [('1/4"', "7/16"), ('5/16"', "1/2"), ('3/8"', "9/16"), ('7/16"', "5/8"), ('1/2"', "3/4"),
           ('9/16"', "13/16"), ('5/8"', "15/16"), ('3/4"', "1-1/8"), ('7/8"', "1-5/16"), ('1"', "1-1/2")]


# ------------------------------------------------------------------ helpers --
def qr(url: str) -> str:
    """Vector QR code as an SVG data URI — resolution independent."""
    return segno.make(url, error="m").svg_data_uri(scale=4, border=0, dark="#111827", light="#ffffff")


def short(url: str) -> str:
    return url.replace("https://", "").rstrip("/")


LOG_LO, LOG_HI = math.log(4), math.log(250)
BAR_W, BAR_H = 134, 20


def _x(v: float) -> float:
    v = min(max(v, 4), 250)
    return (math.log(v) - LOG_LO) / (LOG_HI - LOG_LO) * BAR_W


TICKS = [5, 10, 25, 50, 100, 250]


def bar_svg(lo: float, hi: float, colour: str) -> str:
    x0, x1 = _x(lo), _x(hi)
    if x1 - x0 < 5:
        mid = (x0 + x1) / 2
        x0, x1 = mid - 2.5, mid + 2.5
    grid = "".join(f'<line x1="{_x(t):.1f}" y1="2" x2="{_x(t):.1f}" y2="{BAR_H-2}" stroke="#e5e7eb" stroke-width="0.75"/>' for t in TICKS)
    return (f'<svg width="{BAR_W}pt" height="{BAR_H}pt" viewBox="0 0 {BAR_W} {BAR_H}" xmlns="http://www.w3.org/2000/svg">'
            f'<rect x="0" y="{BAR_H/2-1.5}" width="{BAR_W}" height="3" rx="1.5" fill="#f3f4f6"/>{grid}'
            f'<rect x="{x0:.1f}" y="{BAR_H/2-5}" width="{x1-x0:.1f}" height="10" rx="5" fill="{colour}"/></svg>')


def scale_svg() -> str:
    labels = "".join(f'<text x="{_x(t):.1f}" y="10" font-family="JetBrains Mono" font-size="8.5" fill="#6b7280" '
                     f'text-anchor="{"start" if t == TICKS[0] else "end" if t == TICKS[-1] else "middle"}">{t}</text>' for t in TICKS)
    return f'<svg width="{BAR_W}pt" height="13pt" viewBox="0 0 {BAR_W} 13" xmlns="http://www.w3.org/2000/svg">{labels}</svg>'


def groupby_ordered(items, key):
    out, seen = [], {}
    for it in items:
        k = it[key]
        if k not in seen:
            seen[k] = []
            out.append((k, seen[k]))
        seen[k].append(it)
    return out


def env() -> Environment:
    e = Environment(loader=FileSystemLoader(HERE / "templates"), autoescape=True,
                    trim_blocks=True, lstrip_blocks=True)
    e.filters["cos"] = math.cos
    e.filters["sin"] = math.sin
    e.filters["groupby_ordered"] = groupby_ordered
    return e


def bleed_css(enabled: bool, kind: str) -> str:
    if not enabled:
        return ""
    b = "0.125in"
    css = f"@page {{ bleed: {b}; marks: crop; }}\n"
    # Push edge-to-edge colour bands into the bleed so a slightly-off trim shows no white.
    if kind == "poster":
        css += (f".hdr {{ margin: -{b} -{b} 0; padding-top: calc(0.5in + {b}); padding-left: calc(0.6in + {b}); padding-right: calc(0.6in + {b}); height: calc(2.55in + {b}); }}\n"
                f".hdr .qr {{ right: calc(0.6in + {b}); top: calc(0.42in + {b}); }}\n"
                f".legend {{ margin: 0 -{b}; padding: 0 calc(0.6in + {b}); }}\n"
                f".ftr {{ left: -{b}; right: -{b}; bottom: -{b}; height: calc(0.95in + {b}); padding-left: calc(0.6in + {b}); padding-right: calc(0.6in + {b}); }}\n")
    else:
        css += (f".band {{ margin: -{b} -{b} 0; padding-top: {b}; padding-left: calc(0.22in + {b}); padding-right: calc(0.22in + {b}); height: calc(0.62in + {b}); }}\n"
                f".band.back {{ height: calc(0.46in + {b}); }}\n"
                f".face {{ overflow: visible; }}\n")
    return css


def write_pdf(html: str, target: Path) -> Path:
    target.parent.mkdir(parents=True, exist_ok=True)
    doc = HTML(string=html, base_url=str(HERE / "templates") + "/")
    # dpi caps embedded raster images at 300 DPI (everything else is vector);
    # output_intent="srgb" embeds the sRGB2014 ICC profile as the output intent.
    doc.write_pdf(target, dpi=300, output_intent="srgb")
    return target


# ------------------------------------------------------------------ builds --
def build_poster(e: Environment, bleed: bool, data: dict) -> Path:
    rows = extract.poster_rows()
    for r in rows:
        r["bar"] = bar_svg(*r["ftlb"], CAT_COLOURS[r["category"]])
    side_qrs = [
        {"label": "Lug nuts by model", "url": f"{SITE_URL}/lug-nuts/"},
        {"label": "Component specs", "url": f"{SITE_URL}/torque/"},
        {"label": "Torque calculator", "url": f"{SITE_URL}/calculator/"},
    ]
    for q in side_qrs:
        q["img"], q["short"] = qr(q["url"]), short(q["url"])
    ctx = dict(rows=rows, categories=extract.CATEGORIES, lug_classes=extract.lug_classes(),
               mfr=extract.mfr_matrix(), sequences=list(SEQUENCES.items()), side_qrs=side_qrs,
               qr={"home": qr(f"{SITE_URL}/")},
               scale_svg=scale_svg(), built=data["built"], bleed_css=bleed_css(bleed, "poster"))
    data["poster"] = [{k: v for k, v in r.items() if k != "bar"} for r in rows]
    return write_pdf(e.get_template("poster.html").render(**ctx),
                     OUT / f"torquespec-poster-18x24{'-bleed' if bleed else ''}.pdf")


def card_tips(service: list[dict]) -> list[tuple[str, str]]:
    """Only tips that apply to the fasteners actually on this card."""
    tips = []
    washers = [s.get("washer", "").lower() for s in service if s["name"].startswith("Oil drain")]
    if washers and all("crush" in w for w in washers):
        tips.append(("New crush washer", "on every drain plug — a reused one seeps at any torque."))
    elif any("integrated seal" in w for w in washers):
        tips.append(("Drain plug seal is single use.", "Fit a new plug or seal at every oil change."))
    for s in service:
        d = s["detail"].lower()
        if s["name"].startswith("Axle") and "single use" in d:
            if "bolt" in d:
                tips.append(("Axle bolts here are single use.", "Stretch type: fit a new bolt every time it comes out."))
            else:
                tips.append(("Axle nuts here are single use.", "Fit a new nut; never re-stake or reuse the old one."))
    tips.append(("Two passes on wheels:", "snug every nut to about half spec, then full torque in star order."))
    if not service:
        tips.append(("Clean, dry threads.", "Lubricant at the same wrench setting gives far more clamp load."))
    return tips


MAX_CARD_ROWS = 14  # 14 rows at 14pt still fit the front with the dense type size


def make_card_data(make: str) -> dict:
    name = extract.make_name(make)
    lugs = extract.make_lugs(make)
    url = f"{SITE_URL}/lug-nuts/{make}/"
    if len(lugs) > MAX_CARD_ROWS:
        raise SystemExit(f"{make}: {len(lugs)} models won't fit a 4×6 card front (max {MAX_CARD_ROWS})")
    counts = sorted({int(extract.nums(r["pattern"])[0]) for r in lugs if extract.nums(r["pattern"])})
    return {"slug": make, "name": name, "lugs": lugs,
            "row_h": min(24, round(196 / max(len(lugs), 1), 1)),
            "dense": len(lugs) > 10,
            "service": (svc := extract.make_service(make, name)),
            "svc_h": 28 if len(svc) <= 4 else 24,
            "tips": card_tips(svc),
            "qr": qr(url), "url_short": short(url),
            "sequences": [(n, SEQUENCES[n]) for n in counts if n in SEQUENCES]}


def build_cards(e: Environment, bleed: bool, data: dict) -> list[Path]:
    tpl = e.get_template("make_card.html")
    sfx = "-bleed" if bleed else ""
    cards = [make_card_data(m) for m in extract.make_slugs()]
    out = []
    for c in cards:
        out.append(write_pdf(tpl.render(cards=[c], title=f"{c['name']} Torque Card", bleed_css=bleed_css(bleed, "card")),
                             OUT / "make-cards" / f"{c['slug']}-torque-card-4x6{sfx}.pdf"))
    out.append(write_pdf(tpl.render(cards=cards, title="Make Torque Cards", bleed_css=bleed_css(bleed, "card")),
                         OUT / f"torquespec-make-cards-4x6-all{sfx}.pdf"))
    data["make_cards"] = [{k: v for k, v in c.items() if k != "qr"} for c in cards]
    return out


def _c(v: float) -> str:
    return f"{v:.2f}" if v < 10 else f"{v:.1f}" if v < 100 else f"{v:.0f}"


def build_conversion(e: Environment, bleed: bool, data: dict) -> Path:
    f = extract.FTLB_TO_NM
    nm_vals = [1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 18, 20, 25, 30, 35, 40, 50, 60, 80, 100, 150, 200]
    ft_vals = [5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 60, 70, 80, 90, 100, 110, 120, 130, 140, 150, 175, 200]
    nm_rows = [(v, _c(v / f), f"{v / f * 12:.0f}" if v / f * 12 >= 100 else f"{v / f * 12:.1f}") for v in nm_vals]
    ft_rows = [(v, _c(v * f)) for v in ft_vals]
    inlb = [(v, _c(v / 12 * f), _c(v / 12)) for v in [10, 20, 25, 30, 40, 50, 60, 70, 80, 90, 100, 120, 150, 180]]
    socks = extract.lug_sockets()
    n_models = sum(len(extract.make_lugs(m)) for m in extract.make_slugs())
    ctx = dict(nm_blocks=[nm_rows[:11], nm_rows[11:]], ft_blocks=[ft_rows[:11], ft_rows[11:]], inlb=inlb,
               hex_rows=list(zip(HEX_METRIC, HEX_SAE)), lug_sockets=socks, lug_models=n_models,
               qr=qr(f"{SITE_URL}/convert/"), bleed_css=bleed_css(bleed, "card"))
    data["conversion"] = {"lug_sockets": socks, "hex_metric": HEX_METRIC, "hex_sae": HEX_SAE}
    return write_pdf(e.get_template("conversion_card.html").render(**ctx),
                     OUT / f"torquespec-conversion-socket-card-4x6{'-bleed' if bleed else ''}.pdf")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bleed", action="store_true", help="print-shop files with 0.125in bleed and crop marks")
    ap.add_argument("--only", choices=["poster", "cards", "conversion"], help="build one printable")
    a = ap.parse_args()

    e = env()
    data_file = OUT / "printables-data.json"
    data = json.loads(data_file.read_text()) if a.only and data_file.exists() else {}
    data["built"] = dt.date.today().strftime("%B %Y")
    made: list[Path] = []
    if a.only in (None, "poster"):
        made.append(build_poster(e, a.bleed, data))
    if a.only in (None, "cards"):
        made += build_cards(e, a.bleed, data)
    if a.only in (None, "conversion"):
        made.append(build_conversion(e, a.bleed, data))

    # The exact data each PDF was built from, for checking against the site.
    data_file.write_text(json.dumps(data, ensure_ascii=False, indent=1))
    for p in made:
        print(f"  {p.relative_to(HERE)}  ({p.stat().st_size / 1024:.0f} KB)")
    print(f"Built {len(made)} PDFs → {OUT.relative_to(HERE.parent)}/")


if __name__ == "__main__":
    main()

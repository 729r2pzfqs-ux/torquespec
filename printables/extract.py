"""Pull printable data out of torquespec.org's own generated pages.

The site has no separate data files: every value lives in the HTML tables of
the published pages. This module parses those tables so the printables carry
exactly the numbers the website shows. Nothing here invents a torque value;
the only arithmetic is unit conversion (ft·lb ↔ N·m ↔ in·lb) and taking the
min–max across a table's rows.
"""
from __future__ import annotations

import html
import re
from pathlib import Path

FTLB_TO_NM = 1.3558179483314004
NM_TO_FTLB = 1 / FTLB_TO_NM

SITE = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------- parsing --
def _text(fragment: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", "", fragment)).split())


def page(rel: str) -> str:
    return (SITE / rel / "index.html").read_text(encoding="utf-8")


def tables(rel: str) -> dict[str, list[list[str]]]:
    """Every <table> on a page, keyed by the nearest preceding h2/h3.
    Each value is a list of rows; row 0 is the header row."""
    src = page(rel)
    out: dict[str, list[list[str]]] = {}
    heading = ""
    for m in re.finditer(r"<h[23][^>]*>(.*?)</h[23]>|<table.*?</table>", src, re.S):
        if m.group(0).startswith("<h"):
            heading = _text(m.group(1))
            continue
        rows = []
        for tr in re.findall(r"<tr.*?</tr>", m.group(0), re.S):
            cells = [_text(c) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]
            if cells:
                rows.append(cells)
        key = heading or f"table{len(out)}"
        while key in out:
            key += "'"
        out[key] = rows
    return out


def table(rel: str, heading: str) -> list[dict[str, str]]:
    """One table as a list of dicts keyed by its header cells."""
    for key, rows in tables(rel).items():
        if key.lower().startswith(heading.lower()):
            head = rows[0]
            return [dict(zip(head, r)) for r in rows[1:]]
    raise KeyError(f"{rel}: no table under heading {heading!r}")


# ----------------------------------------------------------------- values --
NUM = r"\d+(?:\.\d+)?"


def nums(s: str) -> list[float]:
    return [float(x) for x in re.findall(NUM, s.replace(",", ""))]


def rng(s: str) -> tuple[float, float] | None:
    """'65–80 ft·lbs' -> (65, 80); '76' -> (76, 76); ignores angle terms."""
    s = re.sub(r"\+\s*\d+\s*°", "", s)
    s = re.sub(r"\d+\s*°", "", s)
    m = re.search(rf"({NUM})\s*[–-]\s*({NUM})", s)
    if m:
        return float(m.group(1)), float(m.group(2))
    n = nums(s)
    return (n[0], n[0]) if n else None


def fmt(v: float) -> str:
    """Round half up: one decimal below 10, whole numbers above."""
    from decimal import Decimal, ROUND_HALF_UP
    q = Decimal("0.1") if v < 10 else Decimal("1")
    s = str(Decimal(repr(v)).quantize(q, rounding=ROUND_HALF_UP))
    return s.rstrip("0").rstrip(".") if "." in s else s


def fmt_src(v: float) -> str:
    """A value exactly as the site printed it (no re-rounding)."""
    return f"{v:g}"


def fmt_rng(r: tuple[float, float] | None, exact: bool = False) -> str:
    """exact=True for values read off the site, False for converted ones."""
    if not r:
        return "—"
    f = fmt_src if exact else fmt
    return f(r[0]) if r[0] == r[1] else f"{f(r[0])}–{f(r[1])}"


def to_nm(r):
    return (r[0] * FTLB_TO_NM, r[1] * FTLB_TO_NM) if r else None


def to_ftlb(r):
    return (r[0] * NM_TO_FTLB, r[1] * NM_TO_FTLB) if r else None


def span(values) -> tuple[float, float]:
    rs = [r for r in values if r]
    return min(r[0] for r in rs), max(r[1] for r in rs)


def has_angle(s: str) -> bool:
    return "°" in s or "angle" in s.lower()


# --------------------------------------------------------------- datasets --
CATEGORIES = {
    "wheels": "Wheels & Hubs",
    "brakes": "Brakes",
    "suspension": "Suspension & Steering",
    "engine": "Engine",
    "ignition": "Ignition",
    "oil": "Oil & Lubrication",
}


def _row(cat, name, size, ftlb, note="", source="", angle=False, critical=False, ftlb_text=None, nm=None):
    return {
        "category": cat,
        "name": name,
        "size": size or "—",
        "ftlb": ftlb,
        "ftlb_text": ftlb_text or fmt_rng(ftlb, exact=True),
        # Prefer the N·m the site publishes; convert only where it gives ft·lb alone.
        "nm_text": fmt_rng(nm, exact=True) if nm else fmt_rng(to_nm(ftlb)),
        "note": note,
        "source": source,
        "angle": angle,
        "critical": critical,
    }


def poster_rows() -> list[dict]:
    """The 30 fasteners on the poster, each traced to a torquespec.org page."""
    rows = []
    g = {r["Application"]: r for r in table("guides/automotive-torque-specs", "Common Automotive Torque Values")}
    G = "/guides/automotive-torque-specs/"

    def from_guide(cat, app, name=None, critical=False, note=None):
        r = g[app]
        rows.append(_row(cat, name or app, r["Typical Size"], rng(r["Typical Range"]),
                         note if note is not None else r["Notes"], G,
                         angle=has_angle(r["Typical Range"]), critical=critical))

    # Wheels & hubs -------------------------------------------------------
    cls = table("lug-nuts", "Typical Torque by Vehicle Class")
    lug = span(rng(r["ft·lbs"]) for r in cls)
    rows.append(_row("wheels", "Wheel lug nuts / bolts", g["Wheel lug nuts"]["Typical Size"], lug,
                     "Varies by vehicle class — see panel", "/lug-nuts/", critical=True,
                     nm=span(rng(r["N·m"]) for r in cls)))
    axle = table("torque/axle-nut", "Axle Nut Torque by Manufacturer")
    rows.append(_row("wheels", "Axle / hub nut", "", span(rng(r["ft·lbs"]) for r in axle),
                     "Staked or collar nut — usually single use", "/torque/axle-nut/",
                     nm=span(rng(r["N·m"]) for r in axle),
                     angle=any(has_angle(r["ft·lbs"]) for r in axle), critical=True))

    # Brakes ----------------------------------------------------------------
    from_guide("brakes", "Brake caliper bracket", critical=True)
    from_guide("brakes", "Brake caliper slide pins", "Brake caliper guide pins")
    for r in table("torque/caliper-bolt", "Other Brake Fasteners"):
        rows.append(_row("brakes", r["Fastener"], "", rng(r["ft·lbs"]), r["Note"], "/torque/caliper-bolt/",
                         nm=rng(r["N·m"])))

    # Suspension ------------------------------------------------------------
    from_guide("suspension", "Suspension strut mount")
    from_guide("suspension", "Ball joint nut", critical=True)

    # Engine ----------------------------------------------------------------
    from_guide("engine", "Cylinder head bolts", "Head bolts", critical=True, note="Often torque-to-yield — replace bolts")
    from_guide("engine", "Connecting rod bolts", "Con-rod bolts", critical=True)
    from_guide("engine", "Main bearing cap bolts")
    fly = table("torque/flywheel", "Flywheel Bolt Torque by Engine Family")
    rows.append(_row("engine", "Flywheel bolts", "", span(rng(r["ft·lbs"]) for r in fly),
                     "Incl. flexplate · thread locker · LS, Ford modular, BMW single use", "/torque/flywheel/",
                     nm=span(rng(r["N·m"]) for r in fly),
                     angle=any(has_angle(r["ft·lbs"]) for r in fly), critical=True))
    rock = table("torque/rocker-arm", "Rocker Arm Torque by Engine Family")
    rows.append(_row("engine", "Rocker arm bolts", "", span(rng(r["ft·lbs"]) for r in rock if rng(r["ft·lbs"])),
                     "Stud-mounted adjustable rockers set by lash", "/torque/rocker-arm/",
                     nm=span(rng(r["N·m"]) for r in rock if rng(r["N·m"]))))
    from_guide("engine", "Intake manifold")
    from_guide("engine", "Exhaust manifold")
    vc = table("torque/valve-cover", "Valve Cover Torque by Engine Family")
    vc_in = span(rng(r["in·lbs"]) for r in vc)
    vc_ft = span(rng(r["ft·lbs"]) for r in vc)
    rows.append(_row("engine", "Valve cover bolts", "M6–M8", vc_ft,
                     f"Inch-pound spec: {fmt_rng(vc_in, exact=True)} in·lb", "/torque/valve-cover/",
                     nm=span(rng(r["N·m"]) for r in vc)))

    # Ignition --------------------------------------------------------------
    sp = table("torque/spark-plug", "Gasket-Seat Spark Plug Torque")
    for r in sp:
        rows.append(_row("ignition", f"Spark plug {r['Thread size']} · gasket", r["Thread size"],
                         rng(r["Aluminium head"]), f"Aluminium head · cast iron {r['Cast iron head'].replace(' ft·lbs', '')}",
                         "/torque/spark-plug/", nm=rng(r["N·m (aluminium)"])))
    tp = table("torque/spark-plug", "Taper-Seat Spark Plug Torque")
    for r in tp:
        rows.append(_row("ignition", f"Spark plug {r['Thread size']} · taper", r["Thread size"],
                         rng(r["Aluminium head"]), f"Aluminium head · cast iron {r['Cast iron head'].replace(' ft·lbs', '')}",
                         "/torque/spark-plug/", nm=rng(r["N·m (aluminium)"])))

    # Oil -------------------------------------------------------------------
    dp = {r["Thread size"]: r for r in table("torque/oil-drain-plug", "Oil Drain Plug Torque by Thread Size")}
    for t in ["M12×1.25", "M12×1.75", "M14×1.5", "M16×1.5", "M22×1.5"]:
        r = dp[t]
        rows.append(_row("oil", f"Oil drain plug {t}", t, rng(r["ft·lbs"]),
                         f"Common on {r['Common on']}", "/torque/oil-drain-plug/",
                         nm=rng(r["N·m"])))
    return rows


def lug_classes() -> list[dict]:
    out = []
    for r in table("lug-nuts", "Typical Torque by Vehicle Class"):
        out.append({"cls": r["Vehicle class"], "examples": r["Examples"],
                    "ftlb": fmt_rng(rng(r["ft·lbs"]), exact=True), "nm": fmt_rng(rng(r["N·m"]), exact=True)})
    return out


# Manufacturer-level tables: (page, heading, make column, value columns)
MFR_TABLES = {
    "drain": ("torque/oil-drain-plug", "Oil Drain Plug Torque by Manufacturer", "Manufacturer"),
    "caliper": ("torque/caliper-bolt", "Caliper Bolt Torque by Manufacturer", "Manufacturer"),
    "axle": ("torque/axle-nut", "Axle Nut Torque by Manufacturer", "Manufacturer"),
}


def _matches(cell: str, names: list[str]) -> bool:
    return any(re.search(rf"\b{re.escape(n)}\b", cell, re.I) for n in names)


MAKE_ALIASES = {
    "chevrolet": ["Chevrolet", "GM"], "gmc": ["GMC", "GM"], "mercedes": ["Mercedes", "Mercedes-Benz"],
    "volkswagen": ["Volkswagen"], "audi": ["Audi"], "lexus": ["Lexus"], "dodge": ["Dodge"],
}


def make_service(make: str, name: str) -> list[dict]:
    """Service torque rows for one make, pulled from the per-manufacturer tables."""
    names = MAKE_ALIASES.get(make, [name])
    rows = []
    for r in table(*MFR_TABLES["drain"][:2]):
        if _matches(r["Manufacturer"], names):
            label = "Oil drain plug"
            m = re.search(r"\((M\d+) plug\)", r["Manufacturer"])
            if m:
                label += f" ({m.group(1)})"
            rows.append({"name": label, "ftlb": r["ft·lbs"], "nm": r["N·m"],
                         "detail": f"{r['Typical plug']} · {r['Washer']}", "washer": r["Washer"]})
    for r in table(*MFR_TABLES["caliper"][:2]):
        if _matches(r["Manufacturer"], names):
            pin = rng(r["Guide pin bolt"])
            rows.append({"name": "Caliper guide pin", "ftlb": fmt_rng(pin, exact=True), "nm": fmt_rng(to_nm(pin)), "detail": ""})
            br = rng(r["Bracket bolt"])
            rows.append({"name": "Caliper bracket", "ftlb": fmt_rng(br, exact=True), "nm": r["N·m (bracket)"], "detail": "Safety critical"})
    for r in table(*MFR_TABLES["axle"][:2]):
        if _matches(r["Manufacturer"], names):
            rows.append({"name": "Axle / hub nut", "ftlb": r["ft·lbs"].replace(" ", ""), "nm": r["N·m"].replace(" ", ""),
                         "detail": r["Nut type"]})
    return rows


def mfr_matrix() -> list[dict]:
    """Manufacturer × service fastener grid for the poster."""
    drain = table(*MFR_TABLES["drain"][:2])
    cal = table(*MFR_TABLES["caliper"][:2])
    axle = table(*MFR_TABLES["axle"][:2])
    groups = [("Toyota / Lexus", ["Toyota"]), ("Honda / Acura", ["Honda"]), ("Ford", ["Ford"]),
              ("GM", ["GM"]), ("Stellantis", ["Stellantis"]), ("Nissan / Infiniti", ["Nissan"]),
              ("Subaru", ["Subaru"]), ("Hyundai / Kia", ["Hyundai"]), ("Mazda", ["Mazda"]),
              ("VW / Audi", ["Volkswagen"]), ("BMW", ["BMW"])]

    def cell(text):
        v = fmt_rng(rng(text), exact=True)
        angle = re.search(r"\+\s*(\d+\s*°)", text)
        return f"{v}+{angle.group(1).replace(' ', '')}" if angle else v

    def pick(rows, names, col):
        hits = [r for r in rows if _matches(r["Manufacturer"], names)]
        if not hits:
            return "—"
        return " / ".join(dict.fromkeys(cell(r[col]) for r in hits))

    out = []
    for label, names in groups:
        out.append({"make": label,
                    "drain": pick(drain, names, "ft·lbs"),
                    "pin": pick(cal, names, "Guide pin bolt"),
                    "bracket": pick(cal, names, "Bracket bolt"),
                    "axle": pick(axle, names, "ft·lbs")})
    return out


def make_lugs(make: str) -> list[dict]:
    rows = table(f"lug-nuts/{make}", "")
    return [{"model": r["Model"], "ftlb": r["ft·lbs"], "nm": r["N·m"], "pattern": r["Pattern"],
             "thread": r["Thread"], "socket": r["Socket"]} for r in rows]


def make_name(make: str) -> str:
    h1 = re.search(r"<h1[^>]*>(.*?)</h1>", page(f"lug-nuts/{make}"), re.S)
    title = _text(h1.group(1)) if h1 else make.title()
    return re.sub(r"\s*Lug Nut Torque.*$", "", title).strip()


def make_slugs() -> list[str]:
    return sorted(p.parent.name for p in (SITE / "lug-nuts").glob("*/index.html")
                  if (p.parent / "index.html").exists() and p.parent.parent.name == "lug-nuts")


def lug_sockets() -> list[dict]:
    """Lug thread → socket sizes seen across every make page."""
    seen: dict[str, set[str]] = {}
    for mk in make_slugs():
        for r in make_lugs(mk):
            for t in re.split(r"\s*/\s*", r["thread"]):
                seen.setdefault(t, set()).add(r["socket"])
    def key(t):
        n = nums(t)
        return (0 if t.startswith("M") else 1, n[0] if n else 0, t)
    return [{"thread": t, "sockets": " / ".join(fmt_src(n) for n in sorted({nums(x)[0] for x in s if nums(x)}))}
            for t, s in sorted(seen.items(), key=lambda kv: key(kv[0]))]

#!/usr/bin/env python3
"""Subset the variable source fonts to the characters this archive actually
uses and write them as woff2.

The site's Content-Security-Policy is default-src 'self', so a font served from
a third-party CDN would be blocked outright — the families named in the
stylesheet before this script existed were never going to load anywhere.
Everything therefore ships from assets/fonts/.

Drop the variable .ttf files into assets/fonts/src/ and run this. Static
weights are deliberately not used: the stylesheet asks for eleven distinct
weights, among them 640, 720, 740 and 750, which only a variable axis can
answer honestly.
"""
from __future__ import annotations
import sys
from pathlib import Path
from fontTools.ttLib import TTFont
from fontTools.subset import Subsetter, Options, parse_unicodes
from fontTools.varLib import instancer

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "assets" / "fonts" / "src"
OUT = ROOT / "assets" / "fonts"

# Latin and Latin Extended-A/B carry the Polish, French, German and Czech forms
# in the data — Bronisław, Śmidowicz, Włast, Schünzel, Székely, Ophüls — plus
# the punctuation the citations rely on: en and em dashes, curly quotes, the
# arrow on external links.
# Latin and Latin Extended-A carry every accented form the data actually uses —
# Bronisław, Śmidowicz, Włast, Schünzel, Székely, Ophüls, Garassu — together
# with the punctuation the citations rely on: en and em dashes, curly quotes,
# the ellipsis, and the arrow that marks an external link. Latin Extended-B is
# excluded deliberately; nothing in the archive reaches it, and it is a third
# of the file. The zero-width joiner at U+200D is excluded too: subsetting a
# variable font that still carries it trips a fontTools bug in gvar.
UNICODES = (
    "U+0020-007E,U+00A0-017F,U+2010-2015,U+2018-201E,U+2020-2022,U+2026,"
    "U+2030,U+2039-203A,U+20AC,U+2122,U+2197,U+2212,U+FEFF,U+FFFD"
)

# Both families carry a weight axis and nothing else, so there is nothing to
# pin. An axis the archive has no use for would be fixed here, by family, before
# subsetting: a pinned axis is removed from the file.
PINNED: dict[str, dict[str, float]] = {}

# Jost draws its hyphen very short and its en dash nearly as long as an em dash,
# so "1902–1983" read as if it had a dash in it. Both are left out of the file,
# and the stylesheet's next family, Libre Franklin, supplies them.
LEFT_OUT: dict[str, set[int]] = {
    "Jost": {0x002D, 0x2010, 0x2011, 0x2013},
}

TARGETS = {
    ("Jost", False): "kaper-display",
    ("Jost", True): "kaper-display-italic",
    ("LibreFranklin", False): "kaper-sans",
    ("LibreFranklin", True): "kaper-sans-italic",
}


def pick(prefix: str, italic: bool) -> Path | None:
    candidates = sorted(
        p for p in SRC.glob("*.ttf")
        if p.stem.replace("-", "").replace("_", "").lower().startswith(prefix.lower())
        and ("italic" in p.stem.lower()) == italic
    )
    return candidates[0] if candidates else None


def build(source: Path, stem: str, pins: dict, left_out: set[int]) -> dict:
    font = TTFont(source)
    if pins and "fvar" in font:
        present = {axis.axisTag for axis in font["fvar"].axes}
        applicable = {tag: value for tag, value in pins.items() if tag in present}
        if applicable:
            font = instancer.instantiateVariableFont(font, applicable, updateFontNames=False)
    # A glyph that never moves along any axis may have no entry in gvar at all.
    # The subsetter looks every retained glyph up in that table and raises on the
    # first one missing, so the table is filled out with empty deltas first.
    if "gvar" in font:
        gvar = font["gvar"]
        gvar.variations = {
            name: gvar.variations[name] if name in gvar.variations else []
            for name in font.getGlyphOrder()
        }
    options = Options()
    options.flavor = "woff2"
    # The default feature set is kept on purpose: it includes ccmp, mark and
    # mkmk, which position the Polish and Czech diacritics. Forcing a hand-
    # picked list drops them and the ogonki drift off their letters.
    options.notdef_outline = True
    options.recalc_bounds = True
    subsetter = Subsetter(options=options)
    subsetter.populate(unicodes=set(parse_unicodes(UNICODES)) - left_out)
    subsetter.subset(font)
    target = OUT / f"{stem}.woff2"
    font.flavor = "woff2"
    font.save(target)
    axes = {a.axisTag: (a.minValue, a.maxValue) for a in font["fvar"].axes} if "fvar" in font else {}
    return {
        "source": source.name,
        "output": target.name,
        "bytes": target.stat().st_size,
        "sourceBytes": source.stat().st_size,
        "axes": axes,
    }


def main() -> int:
    if not SRC.is_dir():
        print(f"missing {SRC}", file=sys.stderr)
        return 1
    results = []
    for (prefix, italic), stem in TARGETS.items():
        source = pick(prefix, italic)
        if not source:
            style = "italic" if italic else "roman"
            print(f"no variable {style} .ttf found for {prefix} in {SRC}", file=sys.stderr)
            return 1
        results.append(build(source, stem, PINNED.get(prefix, {}), LEFT_OUT.get(prefix, set())))
    for item in results:
        print(
            f"{item['source']} -> {item['output']}  "
            f"{item['sourceBytes'] / 1024:.0f} KB -> {item['bytes'] / 1024:.0f} KB  "
            f"axes {item['axes']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

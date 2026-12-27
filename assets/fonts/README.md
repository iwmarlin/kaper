# Fonts

Two variable typefaces, both served from this origin. They have to be: the
site's Content-Security-Policy is `default-src 'self'`, so a font requested
from a third-party CDN is refused before it is fetched.

| File | Family | Axes | Size |
|---|---|---|---|
| `kaper-display.woff2` | Jost | `wght` 100–900 | 33 KB |
| `kaper-display-italic.woff2` | Jost Italic | `wght` 100–900 | 38 KB |
| `kaper-sans.woff2` | Libre Franklin | `wght` 100–900 | 30 KB |
| `kaper-sans-italic.woff2` | Libre Franklin Italic | `wght` 100–900 | 34 KB |

Jost sets the headings, the lead paragraphs and the display numerals. It
follows the German geometric sans-serifs of the 1920s. The covers of Kaper’s
Berlin songs “Heut bin ich gut aufgelegt!” from “Ein toller Einfall” (1932)
and “Kind, ich freu’ mich auf Dein Kommen” (1933) are drawn in letters of the
same kind.

Libre Franklin sets everything that is read closely: every citation, every
credit line, every field label. It is an open version of Franklin Gothic, and
its high x-height keeps the small labels legible. It also supplies the hyphen
and the en dash for Jost, whose own are too short and too long for years and
double names.

Both are subsets of the variable sources in `src/`, cut to Latin and Latin
Extended-A plus the punctuation the citations use. Latin Extended-B is left
out on purpose: nothing in the archive reaches it. Regenerate with
`python3 scripts/build_fonts.py`.

The italics are built although the archive barely uses them: the generated
pages contain no `<em>` at all, because citations distinguish titles with
quotation marks rather than with slope. They are here so that a later move to
italic journal titles does not fall back on a browser’s synthetic slant.

Variable rather than static because the stylesheet asks for eleven distinct
weights: 400, 500, 600, 640, 650, 680, 700, 720, 740, 750, 760. Against
static faces those collapse to the nearest of 400 and 700.

## Licence

Both families are released under the SIL Open Font License 1.1, which permits
redistribution, embedding and modification, including subsetting, provided the
licence travels with the files.

- Jost: Copyright 2020 The Jost Project Authors.
  https://github.com/indestructible-type/Jost
- Libre Franklin: Copyright 2020 The Libre Franklin Project Authors.
  https://github.com/googlefonts/Libre-Franklin

The full licence text as distributed with each family is in `OFL-jost.txt`
and `OFL-libre-franklin.txt`.

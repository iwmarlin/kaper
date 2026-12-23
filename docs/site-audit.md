# Site layer audit

21 November 2026. A pass over the generated site as a reader meets it: the
static HTML, the pages as a browser renders them at desktop and phone widths,
and an automated accessibility check.

## What was checked

- **Internal links.** Every `href` and `src` in all 2,212 HTML files was
  resolved against the page's `<base href>` and checked on disk, as was every
  candidate in every `srcset` (2,572 image URLs) and every same-page or
  cross-page `#fragment`. No broken target, no missing image file, no dead
  anchor.
- **Sitemap.** All 2,196 `<loc>` URLs exist. The 14 record pages left out of it
  are the redirects that `LEGACY_WITHDRAWN_REDIRECTS` writes for withdrawn or
  merged records (TE0045, ORG007, P157, P158, M197 and the rest), each with
  `noindex` and a refresh to the record that replaced it. Correct as is.
- **Records against pages.** Every record in `data/public/v1` has a page, and
  every page is either a live record or a redirect. No orphan pages.
- **Page furniture.** Every page has a `lang`, a non-empty and unique
  `<title>`, exactly one `<h1>` and no duplicate `id`s. Every `<img>` carries an
  `alt`. Only `404.html` has no meta description and no canonical link, and
  `record.html` (the client-side fallback) has no canonical link. Both are
  right for those pages.
- **In the browser.** Headless Chromium opened every live record page (2,188)
  at 390 px wide, and the ten top-level pages plus every fifteenth record of
  each kind at 1366 px: 2,357 loads in all. Each was checked for console
  errors, uncaught exceptions, failed or 4xx requests, images that did not
  decode, horizontal overflow and visible empty sections or headings. None of
  these turned up. The only failed requests reported were the five audio files
  of M010–M014 (`net::ERR_ABORTED`). That is Chromium cancelling a buffering
  request, not a fault: the players reach `readyState` 4 with the full
  durations (224, 73 and 257 seconds for the three Sonatina movements).
- **Accessibility.** axe-core 4.10 on the ten top-level pages and one record
  of each kind, at both widths. The site's Content Security Policy
  (`script-src 'self'`) blocks the injected checker, as it should, so CSP was
  bypassed in the test browser only.

## What was changed

- **Nested complementary landmark.** The side column of every record page was
  an `<aside>` inside `<main>`, which axe reports as
  `landmark-complementary-is-top-level` (moderate). It is now a
  `<div class="record-layout__aside">`. The one style rule that hid it on
  single-column records follows the new class. The layout is unchanged:
  beside the record at desktop width, under it on a phone. After the rebuild
  axe reports no violations on any page checked.

## Second audit, 23 December 2026

A full audit of the published site and of the data behind it: 2,229 HTML
files, 312 works, 937 sources. Everything was measured, not sampled by eye,
and each finding was checked again before it was accepted.

### Result by area

| Area | What was measured | Result |
| --- | --- | --- |
| Links and files | every `href`, `src` and `srcset` in every page; sitemap | no broken internal link or image; 2,213 sitemap addresses all exist |
| Pages in a browser | 2,449 loads: every record at 390 px, the main pages and every tenth record at 1366 px | no script error, failed request, broken image, sideways scroll or empty section |
| Accessibility | axe-core 4.10, WCAG 2.2 A and AA with best practice, 65 pages at two widths; keyboard; mobile menu | one violation, corrected below; Lighthouse 100 |
| Search engines | titles, descriptions, canonical, Open Graph, structured data | Lighthouse 100; titles all unique |
| Speed | Lighthouse, simulated phone, uncompressed local copy | 71 to 89; the live site compresses, so *Kaper* is 35 KB and not 331 KB |
| Security | live headers, page policy, exposed files | HTTPS enforced, strict content policy, no third-party requests on load, no internal file on GitHub Pages |
| Published copy | ten files compared with the repository; export checksums | identical; 15 of 15 checksums match |
| Content | 31 cross-checks between tables, dates, credits, notes and prose | three contradictions, corrected below |
| External links | 769 of 1,053 addresses; hosts with bot protection left alone | one dead link, corrected below |

### Corrected

1. **Search did not know that *ł* is an *l*.** Diacritics were removed by
   decomposing letters, and *ł*, *đ*, *ø*, *œ* and *æ* do not decompose. *Wlast*
   found no work and *Włast* nine; *Bronislaw* found 12 media records and
   *Bronisław* 71, and 96 sources against 104. Both spellings now give the same
   answer: 9 works, 77 media records, 189 sources. The media, timeline and map
   searches, and the filters inside a record, now also accept *ae*, *oe*, *ue*
   and *ss* for German letters, as the other listings did.
2. **Two records showed a remark in place of their note.** A record page
   prints the song's note and leaves out the work's. On `W-S214` *Ninon, ach
   uśmiechnij się!* and `W-S227` *Signorina* the song held only the remark on
   Sieghardt, so what the record is, and where its year comes from, was never
   shown.
3. **`TE0042` still carried 1938 in its label** after its date was corrected
   to 1939. The label is not printed on the page, but it is in the
   downloadable data.
4. **Authority links were too small to touch.** The links to GND, VIAF and the
   like were 18.6 px high; WCAG 2.2 asks for 24.
5. **Labels that screen readers ignore.** Counts, badges and groups carried
   `aria-label` on elements that may not have one, and a single record was
   announced as “1 records”. The words are now in the page, and a place in the
   map list is named by its own visible text.
6. **A dead link.** The *Discographie der österreichischen Populärmusik* cited
   by `SRC0712` is gone with the old site of the Vienna museum. The link opens
   the Wayback Machine's copy of 2 September 2026.
7. **Smaller things.** Seven main pages now declare their own address for
   shared links, and two photographs on the home page are asked for at the
   size they are shown.

8. **The not-found page broke below the first level** (found after the audit,
   which had tried only a one-part address). At `records/person/P999/` it
   looked for its styles and script beside itself, so it had no design and no
   menu, and *Return home* led to another missing page.
9. **The Netlify copy published the working files** `docs/`, `scripts/` and
   `tests/`. It now leaves out what GitHub Pages leaves out.
10. **On the Netlify copy, *Home* above the title of every record led back to
    the record.** Netlify's “pretty URLs” step had rewritten the link, and put
    record addresses in lower case. The step is turned off.

`tests/test_site_audit_2026_12.py` and `tests/test_browse_search.py` hold these
corrections in place.

### For a decision

- **Licence.** The data and the editorial text have no published licence, as
  *Cite and reuse* says. Others may quote but may not reuse.
- **Images without cleared rights.** 123 images with a restricted or
  undetermined status are stored on the site, each with its reason
  (`docs/media-rights-audit.md`). That is the archive's policy, and the
  remaining legal risk.
- **`SRC0491`.** The DOI of *Between Migration and Exile* was still not
  registered on 23 December 2026.

### Looked wrong and is not

Links that open a new tab carry `noreferrer`, which also shuts off the opener.
Images without width and height are the empty frames of the enlargement
window. Fourteen songs that name a film without being linked to it are
versions not sung in it, or songs of a stage revue. *Sources* is left out of
the main menu on purpose (`docs/site-architecture.md`) and is in the footer of
every page. The audio on eight pages keeps the connection open while it plays;
nothing fails.

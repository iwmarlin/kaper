#!/usr/bin/env python3
"""Generate crawlable HTML record pages and a complete sitemap."""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import shutil
import subprocess
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Optional
from urllib.parse import quote, urlsplit

from authority_identifiers import authority_urls
from site_calendar import publication_today


ORIGIN = "https://iwmarlin.github.io/kaper/"
# Retired public source IDs remain navigable without appearing as independent
# catalogue records or sitemap entries.
LEGACY_SOURCE_REDIRECTS = {"SRC0526": "SRC0074"}
# Works merged into another remain navigable the same way: "Signorina! komm zu
# mir" is the printed title of "Oh Madonna!".
LEGACY_WORK_REDIRECTS = {"W-S068": "W-S078"}
# Records withdrawn with the film they belonged to lead to that film: the
# Ub Iwerks cartoon recorded as "Little Boy Blue" until November 2026 was not
# the film Kaper and Jurmann scored.
LEGACY_WITHDRAWN_REDIRECTS = {
    (kind, old): ("work", "W-F052")
    for kind, old in (
        ("person", "P157"), ("person", "P158"), ("organization", "ORG116"),
        ("media", "M197"), ("media", "M304"), ("source", "SRC0384"), ("source", "SRC0656"),
    )
}
# "Wir sind international" (W-S032) was withdrawn in November 2026: no document
# of the time, nor Sieghardt or Görner, names the song, which came from the
# site's first version. Its address leads to the film it was given.
LEGACY_WITHDRAWN_REDIRECTS[("work", "W-S032")] = ("work", "W-F007")
# Emanuel Schlechter (P175) was withdrawn in December 2026: the Polish words of
# "San Francisco" are Zenon Friedwald's on both the Odeon and the Syrena disc.
# He was here only for that song, whose page replaces his and his portraits'.
LEGACY_WITHDRAWN_REDIRECTS |= {
    (kind, old): ("work", "W-S218")
    for kind, old in (
        ("person", "P175"), ("media", "M442"), ("media", "M467"),
        ("source", "SRC0839"), ("source", "SRC1002"),
    )
}
# The police certificate of April 1920 (TE0045) was folded into the baptism
# event in November 2026: it is evidence for that change, not an event.
LEGACY_WITHDRAWN_REDIRECTS[("event", "TE0045")] = ("event", "TE0005")
# "Films still shown in Germany and France" (TE0034) rested on two notices and was
# withdrawn in December 2026. The Stuttgart one is cited in TE0059, the Vichy one
# on the page of Tout pour l’amour.
LEGACY_WITHDRAWN_REDIRECTS[("event", "TE0034")] = ("work", "W-F025")
# Maxim-Film GmbH (ORG007) was withdrawn in November 2026: no source names it
# among the producers of Ihre Majestät die Liebe, whose page replaces it.
LEGACY_WITHDRAWN_REDIRECTS[("organization", "ORG007")] = ("work", "W-F004")
# Per Silja (P217) and Arne Olovson (P212) proved in December 2026 to be two
# pseudonyms of the publisher Einar Rosenborg, who keeps the address P212.
LEGACY_WITHDRAWN_REDIRECTS[("person", "P217")] = ("person", "P212")
# "Mio Celito" (W-S242) is the tango "Mi cielito" by the Paris composer Henri
# Chwast, not a work by Kaper. It was withdrawn in December 2026 with the sources
# on Henri Chwast. The addresses lead to Kaper, whose page explains the name Chwast.
LEGACY_WITHDRAWN_REDIRECTS |= {
    (kind, old): ("person", "P009")
    for kind, old in (
        ("work", "W-S242"), ("source", "SRC1036"), ("source", "SRC1133"),
        ("source", "SRC1134"),
    )
}
# "Coup de feu à l'aube" (W-F056) and its director Serge de Poligny (P124) were
# withdrawn in December 2026: no source connects the French version with Kaper.
# The addresses lead to the German film.
LEGACY_WITHDRAWN_REDIRECTS |= {
    (kind, old): ("work", "W-F015")
    for kind, old in (
        ("work", "W-F056"), ("person", "P124"), ("organization", "ORG109"),
        ("organization", "ORG199"), ("media", "M436"), ("source", "SRC0532"),
        ("source", "SRC0624"), ("source", "SRC0833"),
    )
}
# The six galleries (M030-M035) repeated items that have pages of their own. They
# were withdrawn in December 2026, when the Media page was arranged by kind of
# material. Each address leads to the item that stood on the gallery's cover.
LEGACY_WITHDRAWN_REDIRECTS |= {
    ("media", "M030"): ("media", "M227"),
    ("media", "M031"): ("media", "M468"),
    ("media", "M032"): ("media", "M195"),
    ("media", "M033"): ("media", "M124"),
    ("media", "M034"): ("media", "M115"),
    ("media", "M035"): ("media", "M199"),
}
# The whole column "Kolonja polska w Berlinie" (M215) and its paragraph on Kaper
# (M056) were one article on two records until December 2026.
LEGACY_WITHDRAWN_REDIRECTS[("media", "M215")] = ("media", "M056")
# The three founders of the European Film Fund (P125, P161, P162) had pages only
# because Kaper gave to the Fund. No source connects them with him directly, so
# the pages were withdrawn in December 2026 with SRC0858, which only dated Kohner.
LEGACY_WITHDRAWN_REDIRECTS |= {
    (kind, old): ("event", "TE0041")
    for kind, old in (
        ("person", "P125"), ("person", "P161"), ("person", "P162"), ("source", "SRC0858"),
    )
}
# The second picture of Ernst Lubitsch (M220) had unclear rights and belonged to no
# record. It was withdrawn in December 2026. Its addresses lead to the free one.
LEGACY_WITHDRAWN_REDIRECTS |= {
    ("media", "M220"): ("media", "M470"),
    ("source", "SRC0537"): ("source", "SRC1004"),
}
# Seven Wikipedia articles were replaced by better sources. They were
# withdrawn in December 2026. Each address leads to one of those sources.
LEGACY_WITHDRAWN_REDIRECTS |= {
    ("source", "SRC0174"): ("source", "SRC0949"),
    ("source", "SRC0405"): ("source", "SRC0151"),
    ("source", "SRC0415"): ("source", "SRC0130"),
    ("source", "SRC0523"): ("source", "SRC1230"),
    ("source", "SRC0591"): ("source", "SRC0615"),
    ("source", "SRC0592"): ("source", "SRC0960"),
    ("source", "SRC0889"): ("source", "SRC1227"),
}
# Each old (kind, id) maps to the (kind, id) whose page replaces it.
LEGACY_REDIRECTS = (
    {("source", old): ("source", new) for old, new in LEGACY_SOURCE_REDIRECTS.items()}
    | {("work", old): ("work", new) for old, new in LEGACY_WORK_REDIRECTS.items()}
    | LEGACY_WITHDRAWN_REDIRECTS
)


def legacy_redirect_url(kind: str, target_kind: str, target_id: str) -> str:
    """The relative address of a redirect's target, from records/<kind>/<old>/."""
    if target_kind == kind:
        return f"../{quote(target_id, safe='')}/"
    return f"../../{target_kind}/{quote(target_id, safe='')}/"
PUBLIC_PAGES = [
    "",
    "works.html",
    "people.html",
    "life.html",
    "map.html",
    "media.html",
    "sources.html",
    "cite.html",
]
SITEMAP_STATE_PATH = Path("data/site/sitemap-state.json")
ISO_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
META_DESCRIPTION_LIMIT = 160
# The longest work page title the archive generates is 89 characters before the
# site suffix. A source qualifier that pushed past that would buy nothing: only
# a title too short to identify its document needs one.
SOURCE_PAGE_TITLE_BUDGET = 90
OG_DESCRIPTION_LIMIT = 180
PAGE_TITLE_SUFFIX = "Kaper Archive"
RECORD_TABLES = {
    "work": "works",
    "event": "timelineEvents",
    "place": "places",
    "media": "media",
    "person": "people",
    "organization": "organizations",
    "source": "sources",
}
TYPE_LABELS = {
    "work": "Work",
    "event": "Timeline event",
    "place": "Place",
    "media": "Media record",
    "person": "Person",
    "organization": "Organization",
    "source": "Source",
}
# Leaflet and its clustering plugin are served from assets/vendor, so no
# third-party origin remains in the policy: the map is now as self-contained
# as the fonts, and an outage at a package host cannot take it out.
CSP = (
    "default-src 'self'; script-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: https://*.tile.openstreetmap.org; media-src 'self'; "
    "connect-src 'self'; frame-src 'none'; object-src 'none'; "
    "base-uri 'self'; form-action 'self'"
)


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def render_static_record_bodies(root: Path) -> dict[str, str]:
    """Render every record with the browser's canonical view templates.

    This keeps crawlable HTML and the JavaScript-enhanced view structurally
    identical instead of maintaining a second, abbreviated Python template.
    """
    node = shutil.which("node")
    if not node:
        bundled = (
            Path.home()
            / ".cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node"
        )
        if bundled.is_file():
            node = str(bundled)
    if not node:
        raise RuntimeError(
            "Node.js is required to prerender complete record pages with the shared renderer"
        )
    runner = root / "scripts/render_static_record_bodies.mjs"
    try:
        result = subprocess.run(
            [node, str(runner), str(root)],
            cwd=root,
            check=True,
            capture_output=True,
            text=True,
        )
        rendered = json.loads(result.stdout)
    except (OSError, subprocess.CalledProcessError, json.JSONDecodeError) as error:
        detail = getattr(error, "stderr", "") or str(error)
        raise RuntimeError(f"Complete record prerendering failed: {detail.strip()}") from error
    if not isinstance(rendered, dict) or not all(
        isinstance(key, str) and isinstance(value, str)
        for key, value in rendered.items()
    ):
        raise RuntimeError("Complete record prerendering returned an invalid payload")
    return rendered


def content_hash(text: str) -> str:
    """Return a stable digest for the exact public representation of a route."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def read_sitemap_state(root: Path) -> dict:
    path = root / SITEMAP_STATE_PATH
    if not path.is_file():
        return {}
    payload = read_json(path)
    if payload.get("schemaVersion") != "1.0.0":
        return {}
    entries = payload.get("entries")
    return entries if isinstance(entries, dict) else {}


def sitemap_route_documents(root: Path, outputs: dict[Path, str], routes: list[str]) -> dict[str, str]:
    """Map each canonical sitemap URL to the HTML whose changes it represents."""
    documents: dict[str, str] = {}
    for public_path in PUBLIC_PAGES:
        disk_path = root / (public_path or "index.html")
        documents[f"{ORIGIN}{public_path}"] = disk_path.read_text(encoding="utf-8")
    for route in routes:
        disk_path = root / route / "index.html"
        expected = outputs.get(disk_path)
        if expected is None:
            raise RuntimeError(f"No generated document found for sitemap route {route}")
        documents[f"{ORIGIN}{route}"] = expected
    return documents


def sitemap_disk_path(root: Path, url: str) -> Path:
    relative = url.removeprefix(ORIGIN)
    if not relative:
        return root / "index.html"
    path = root / relative
    return path / "index.html" if relative.endswith("/") else path


def git_lastmod_dates(root: Path, documents: dict[str, str]) -> dict[str, str]:
    """Seed first-run dates from the latest commit that changed each public page."""
    paths_by_url: dict[str, Path] = {}
    for url, expected in documents.items():
        path = sitemap_disk_path(root, url)
        # A modified or newly generated page belongs to the upcoming publication,
        # not to its previous Git commit.
        if path.is_file() and path.read_text(encoding="utf-8") == expected:
            paths_by_url[url] = path.relative_to(root)
    if not paths_by_url:
        return {}
    try:
        result = subprocess.run(
            [
                "git",
                "log",
                "--format=@@%cs",
                "--name-only",
                "--",
                *(path.as_posix() for path in paths_by_url.values()),
            ],
            cwd=root,
            check=True,
            capture_output=True,
            text=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return {}
    latest_by_path: dict[str, str] = {}
    current_date = ""
    for line in result.stdout.splitlines():
        if line.startswith("@@"):
            current_date = line[2:]
        elif line and current_date and line not in latest_by_path:
            latest_by_path[line] = current_date
    return {
        url: latest_by_path.get(path.as_posix(), "")
        for url, path in paths_by_url.items()
        if ISO_DATE_PATTERN.fullmatch(latest_by_path.get(path.as_posix(), ""))
    }


def updated_sitemap_state(
    documents: dict[str, str],
    previous: dict,
    publication_date: Optional[str],
    initial_dates: Optional[dict[str, str]] = None,
) -> tuple[dict, list[str], int]:
    """Preserve lastmod for unchanged content and date only new or changed routes."""
    entries: dict[str, dict[str, str]] = {}
    stale_routes: list[str] = []
    updated_count = 0
    for url, document in documents.items():
        digest = content_hash(document)
        old = previous.get(url) if isinstance(previous.get(url), dict) else {}
        old_date = str(old.get("lastmod") or "")
        if old.get("contentHash") == digest and ISO_DATE_PATTERN.fullmatch(old_date):
            lastmod = old_date
        elif initial_dates and ISO_DATE_PATTERN.fullmatch(initial_dates.get(url, "")):
            lastmod = initial_dates[url]
        elif publication_date:
            lastmod = publication_date
            updated_count += 1
        else:
            # Check mode must never invent a publication date. Retaining the old
            # value here lets the caller report the precise stale routes while
            # keeping the expected sitemap structurally comparable.
            lastmod = old_date
            stale_routes.append(url)
        entries[url] = {"contentHash": digest, "lastmod": lastmod}
    return entries, stale_routes, updated_count


def esc(value) -> str:
    return html.escape(display_value(value), quote=True)


def display_value(value) -> str:
    if isinstance(value, list):
        return ", ".join(display_value(item) for item in value if item not in (None, ""))
    return str(value or "")


def compact_text(value, limit: int = 300) -> str:
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    if len(text) <= limit:
        return text
    if limit <= 1:
        return "…"[:limit]
    # Reserve one character for the ellipsis so the returned value never
    # exceeds the advertised limit, including for a single long token.
    shortened = text[: limit - 1].rsplit(" ", 1)[0]
    return f"{shortened}…"


def duplicate_metrics(values: list[str]) -> dict[str, int]:
    """Summarize exact duplicate groups for generated SEO regression checks."""
    duplicates = [count for count in Counter(values).values() if count > 1]
    return {
        "duplicateGroupCount": len(duplicates),
        "duplicateRecordCount": sum(duplicates),
        "largestDuplicateGroup": max(duplicates, default=0),
    }


def title_for(record_type: str, record: dict) -> str:
    if record_type == "place":
        return record.get("displayName") or record["id"]
    if record_type in {"person", "organization"}:
        return record.get("displayName") or record["id"]
    if record_type == "source":
        return record.get("title") or record.get("shortCitation") or record["id"]
    return record.get("title") or record["id"]


# A source title is the document's title proper, so on 188 of 768 sources it is
# the bare name of the thing described — "Alraune" for a filmportal.de entry, a
# song title for a Hofmeister notice. In the page that is unambiguous: the
# eyebrow reads "Source", a badge names the source type and the full citation
# sits directly beneath the heading. The browser title carries none of that
# context, and 54 of those titles are identical to a work title, so the search
# result, tab and bookmark for a source were indistinguishable from the work it
# documents. The publication or repository is recorded on 99% of sources and
# supplies exactly the missing context, on the same principle as the year/type
# qualifier already used for works.
def source_title_qualifier(record: dict) -> str:
    qualifier = display_value(record.get("publication")) or display_value(record.get("repository"))
    if not qualifier:
        return ""
    # Titles that already open with their publication — the Hofmeister and
    # Copyright Entries notices — would otherwise stutter it twice.
    title = display_value(record.get("title"))
    return "" if qualifier.casefold() in title.casefold() else qualifier


def _names(ids, index) -> list[str]:
    return [index[i]["displayName"] for i in (ids or []) if i in index and index[i].get("displayName")]


def _people_index(tables: dict) -> dict:
    return {item["id"]: item for item in tables.get("people", [])}


def _org_index(tables: dict) -> dict:
    return {item["id"]: item for item in tables.get("organizations", [])}


def credited(tables: dict, work_id: str, role: str) -> list[str]:
    """Names credited in a given role on this work, people first then organizations."""
    people, orgs = _people_index(tables), _org_index(tables)
    out: list[str] = []
    for item in sorted(tables.get("contributions", []), key=lambda c: c.get("sortOrder") or 999):
        if item.get("role") != role or work_id not in (item.get("workIds") or []):
            continue
        out.extend(_names(item.get("personIds"), people))
        out.extend(_names(item.get("organizationIds"), orgs))
    return list(dict.fromkeys(out))


def join_names(names: list[str], limit: int = 3) -> str:
    if not names:
        return ""
    shown = names[:limit]
    text = " and ".join([", ".join(shown[:-1]), shown[-1]]) if len(shown) > 1 else shown[0]
    return f"{text} and others" if len(names) > limit else text


def related_film_titles(record: dict, tables: dict) -> list[str]:
    works = {item["id"]: item for item in tables.get("works", [])}
    titles = []
    for relation in tables.get("workRelations", []):
        if relation.get("relationType") != "associated_with_film":
            continue
        if record["id"] not in (relation.get("sourceWorkIds") or []):
            continue
        for target in relation.get("targetWorkIds") or []:
            title = works.get(target, {}).get("title")
            if title:
                titles.append(title)
    return list(dict.fromkeys(titles))


_VERSION_OF_THE_WORDS = re.compile(
    r"^(?:Lyrics for the |Author of the (?:original )?)?"
    r"(concert version|film version|German|English|French|Dutch)(?: original)?(?: text| words|\b)"
)


def named_with_versions(items: list[dict], people: dict) -> list[str]:
    """Names of the lyricists, each set of words marked where a song has two."""
    found: list[tuple[str, str]] = []
    for item in items:
        match = _VERSION_OF_THE_WORDS.match(item.get("scopeNote") or "")
        for name in _names(item.get("personIds"), people):
            found.append((name, match.group(1) if match else ""))
    return [
        f"{name} ({version})" if version and (index + 1 == len(found) or found[index + 1][1] != version) else name
        for index, (name, version) in enumerate(found)
    ]


def credit_phrase(tables: dict, work_id: str, role: str, opening: str = "by") -> str:
    """“by A and B”, “probably by A”, “by A and probably B”, or nothing."""
    names: dict[str, list[str]] = {"confirmed": [], "probable": []}
    items: dict[str, list[dict]] = {"confirmed": [], "probable": []}
    people, orgs = _people_index(tables), _org_index(tables)
    for item in sorted(tables.get("contributions", []), key=lambda c: c.get("sortOrder") or 999):
        if item.get("role") != role or work_id not in (item.get("workIds") or []):
            continue
        level = "confirmed" if item.get("certainty", "confirmed") == "confirmed" else "probable"
        items[level].append(item)
        names[level].extend(_names(item.get("organizationIds"), orgs))
    for level, credits in items.items():
        names[level] = named_with_versions(credits, people) + names[level]
    confirmed = list(dict.fromkeys(names["confirmed"]))
    probable = [name for name in dict.fromkeys(names["probable"]) if name not in confirmed]
    if confirmed and probable:
        return f"{opening} {join_names(confirmed)} and probably {join_names(probable)}"
    if confirmed:
        return f"{opening} {join_names(confirmed)}"
    return f"probably {opening} {join_names(probable)}" if probable else ""


def fitted(sentences: list[str], limit: int) -> str:
    """The sentences that fit the limit whole, so that no excerpt breaks off."""
    out = ""
    for sentence in filter(None, sentences):
        candidate = f"{out} {sentence}".strip()
        if out and len(candidate) > limit:
            continue
        out = candidate
    return out


def sentence(text: str) -> str:
    return text if text.endswith((".", "...")) else f"{text}."


def work_summary(record: dict, tables: dict, subtype: dict) -> str:
    """What the work is, who wrote it, and the film and publisher it belongs to."""
    title = record.get("title") or record["id"]
    work_type = str(record.get("workType") or "Work")
    work_kind = "work" if work_type.lower() == "other" else work_type.lower()
    year = record.get("year")
    composers = credit_phrase(tables, record["id"], "composer")
    lyricists = credit_phrase(tables, record["id"], "lyricist")
    directors = join_names(credited(tables, record["id"], "film_director"))
    companies = join_names(credited(tables, record["id"], "production_company"), limit=2)
    publisher = subtype.get("publisherAsPrinted") or join_names(
        credited(tables, record["id"], "publisher"), limit=1
    )
    descriptor = f"a {year} {work_kind}" if year else f"a documented {work_kind}"
    opening = f"{title} — {descriptor}"
    parts: list[str] = []
    if work_type.lower() == "film":
        if directors:
            opening += f" directed by {directors}"
        # Most of the films hold a song or a few cues, not a score by Kaper.
        music = "Music" if subtype.get("creditType") in {"composer", "music_score"} else "Includes music"
        parts.append(sentence(opening))
        if composers:
            parts.append(sentence(f"{music} {composers}"))
        if companies:
            parts.append(sentence(f"Produced by {companies}"))
    else:
        arrangers = credit_phrase(tables, record["id"], "arranger") if work_type.lower() == "other" else ""
        if arrangers and composers:
            # The year is that of the transcription, not of the music in it.
            opening = f"{title} — a {year} transcription {arrangers}, music {composers}"
        elif arrangers:
            opening = f"{title} — a {year} series of transcriptions {arrangers}"
        elif composers:
            opening += f" {composers}"
        with_words = f"{opening}, with words {lyricists}" if lyricists else opening
        if len(sentence(with_words)) <= META_DESCRIPTION_LIMIT:
            parts.append(sentence(with_words))
        else:
            # Too long for one sentence: a list of names is never cut short.
            parts.extend([sentence(opening), sentence(f"Words {lyricists}")])
        films = related_film_titles(record, tables)
        if films:
            parts.append(sentence(f"Associated with the film {join_names(films, limit=2)}"))
        if publisher:
            parts.append(sentence(f"Published by {publisher}"))
    note = subtype.get("publicNote") or record.get("publicNote") or ""
    parts.extend(re.split(r"(?<=\w{3}[.!?])\s+(?=[A-Z“])", note)[:1] if len(parts) < 3 else [])
    return fitted(parts, META_DESCRIPTION_LIMIT)


def title_prefixed_work_summary(record: dict, summary: str) -> str:
    """Keep every Work search excerpt identifiable without inventing new prose."""
    title = compact_text(record.get("title") or record["id"])
    summary = compact_text(summary)
    if not summary:
        return title
    if summary.casefold().startswith(title.casefold()):
        return summary
    return f"{title} — {summary}"


def person_summary(record: dict, roles: list[str]) -> str:
    """“Fritz Rotter (1900–1984), lyricist and composer. 81 works in …”"""
    opening = str(record.get("displayName"))
    if record.get("birthYear") and record.get("deathYear") and record.get("lifeDatesCertainty") == "confirmed":
        opening += f" ({record['birthYear']}–{record['deathYear']})"
    if roles:
        opening += f", {join_names([role.lower() for role in roles], limit=9)}"
    count = len(record.get("workIds") or [])
    works = f"{count} {'work' if count == 1 else 'works'}" if count else "Documented"
    return f"{opening}. {works} in the Bronisław Kaper research archive."


def summary_for(
    record_type: str,
    record: dict,
    tables: dict,
    source_description_counts: Optional[dict[str, int]] = None,
) -> str:
    if record_type == "work":
        subtype = next(
            (
                item
                for table in ("films", "songs", "otherWorks")
                for item in tables[table]
                if record["id"] in item.get("workIds", [])
            ),
            {},
        )
        return compact_text(
            title_prefixed_work_summary(
                record,
                work_summary(record, tables, subtype),
            )
        )
    if record_type == "event":
        return compact_text(record.get("longDescription") or record.get("shortDescription") or record.get("title"))
    if record_type == "place":
        return compact_text(
            record.get("publicNote")
            or ", ".join(filter(None, [record.get("city"), record.get("country")]))
            or record.get("displayName")
        )
    if record_type == "media":
        return compact_text(record.get("publicCaption") or record.get("description") or record.get("title"))
    if record_type == "person":
        if record.get("publicNote"):
            return compact_text(record["publicNote"])
        roles = [record.get("primaryRole"), *record.get("roles", [])]
        roles = list(dict.fromkeys(filter(None, roles)))
        return compact_text(person_summary(record, roles))
    if record_type == "organization":
        context = ", ".join(
            filter(None, [display_value(record.get("city")), display_value(record.get("country"))])
        )
        # The card renders the controlled vocabulary through its own humanizer;
        # a meta description that repeated the raw slug read "record_label".
        types = ", ".join(
            str(item).replace("_", " ")
            for item in (record.get("types") or [])
            if item not in (None, "")
        )
        return compact_text(
            f"{record.get('displayName')}: {'; '.join(filter(None, [types, context]))}."
            if types or context
            else f"{record.get('displayName')} in the Bronisław Kaper research archive."
        )
    # Never concatenate the short and full forms of the same citation. Prefer the
    # fuller description when its *actual meta-description excerpt* is unique;
    # catalogue families whose full citations truncate identically use their
    # concise, record-specific citation instead.  This comparison must use the
    # same limit as the emitted tag: checking a longer excerpt allowed two UCLA
    # finding-aid citations to look unique here but collide after rendering.
    short = compact_text(record.get("shortCitation") or record.get("title"))
    full = compact_text(record.get("fullCitation"))
    full_excerpt = compact_text(full, META_DESCRIPTION_LIMIT)
    if full and (source_description_counts or {}).get(full_excerpt, 1) == 1:
        return full
    return short or full


SCHEMA_TYPE = {
    "person": "Person",
    "organization": "Organization",
    "place": "Place",
    "work": "CreativeWork",
    "event": "Event",
    "source": "CreativeWork",
}

MEDIA_SCHEMA_TYPE = {
    "audio": "AudioObject",
    "video": "VideoObject",
    "image": "ImageObject",
    "sheet music": "ImageObject",
    "document_gallery": "CollectionPage",
}

NEUTRAL_OG_IMAGE_PATH = "assets/site/share-card.png"

# Rights statuses under which a locally held image may be featured: shown on
# the home page, in the chronology, or as a link-preview image. Restricted,
# undetermined and mixed-rights media stay on the records that document them.
FEATURABLE_RIGHTS_STATUSES = frozenset({
    "public_domain",
    "open_licence",
    "provider_terms",
    "permission_granted",
    "own_work",
})


def featurable_media(item: dict) -> bool:
    """Whether a media record's own image may be featured beyond its records."""
    return item.get("rightsStatus") in FEATURABLE_RIGHTS_STATUSES
IMAGE_ASSET_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
IMAGE_DERIVATIVES_PATTERN = re.compile(r"Object\.freeze\((\{.*\})\);\s*$", re.DOTALL)
SOCIAL_IMAGE_WIDTH = 960
SOCIAL_PORTRAIT_WIDTH = 640
SOCIAL_IMAGE_MAX_BYTES = 600_000


def responsive_image_mapping(root: Path) -> dict:
    """Read the generated screen-derivative map used by the browser.

    Static pages are built after build_site_assets.py, so social cards can use
    the same metadata-free derivatives rather than exposing archival originals.
    """
    path = root / "assets/site/image-derivatives.js"
    if not path.is_file():
        raise RuntimeError("Responsive-image mapping is missing")
    match = IMAGE_DERIVATIVES_PATTERN.search(path.read_text(encoding="utf-8"))
    if not match:
        raise RuntimeError("Responsive-image mapping is invalid")
    return json.loads(match.group(1))


def social_image_variant(asset_path: str, mapping: dict, *, portrait: bool) -> dict | None:
    profile = mapping.get(asset_path)
    variants = profile.get("variants", []) if isinstance(profile, dict) else []
    if not variants:
        return None
    target_width = SOCIAL_PORTRAIT_WIDTH if portrait else SOCIAL_IMAGE_WIDTH
    candidates = sorted(
        (item for item in variants if isinstance(item.get("width"), int)),
        key=lambda item: item["width"],
    )
    preferred = next(
        (item for item in candidates if item["width"] >= target_width),
        candidates[-1],
    )
    if int(preferred.get("bytes") or 0) <= SOCIAL_IMAGE_MAX_BYTES:
        return preferred

    # A very tall scan can cross the byte budget even at 960px wide. Keep the
    # validation strict and step down to the largest existing derivative that
    # stays within the budget rather than weakening the budget or exposing the
    # archival original.
    within_budget = [
        item
        for item in candidates
        if int(item.get("bytes") or 0) <= SOCIAL_IMAGE_MAX_BYTES
    ]
    return within_budget[-1] if within_budget else candidates[0]


def image_asset_path(media: dict) -> str:
    """Return the first browser-shareable local image carried by a media record."""
    candidates = [media.get("assetPath"), *(media.get("assetPaths") or [])]
    for candidate in candidates:
        path = str(candidate or "").strip()
        if Path(urlsplit(path).path).suffix.lower() in IMAGE_ASSET_SUFFIXES:
            return path
    return ""


def media_schema_type(record: dict) -> str:
    """Map the catalogue's controlled media type to a schema.org class."""
    media_type = str(record.get("mediaType") or "").strip().casefold()
    return MEDIA_SCHEMA_TYPE.get(media_type, "MediaObject")


def public_http_url(value) -> str:
    """Return a safe public HTTP(S) URL, or an empty string."""
    url = str(value or "").strip()
    parsed = urlsplit(url)
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.netloc
        or re.search(r"\s", url)
    ):
        return ""
    return url


def media_structured_data(record: dict, data: dict) -> None:
    """Add type-appropriate properties to a Media record's JSON-LD."""
    schema_type = media_schema_type(record)
    data["@type"] = schema_type

    paths = [
        str(path).strip()
        for path in [record.get("assetPath"), *(record.get("assetPaths") or [])]
        if str(path or "").strip()
    ]
    paths = list(dict.fromkeys(paths))

    if schema_type == "CollectionPage":
        if paths:
            data["hasPart"] = [
                {
                    "@type": "ImageObject",
                    "contentUrl": f"{ORIGIN}{quote(path, safe='/')}",
                    "position": position,
                }
                for position, path in enumerate(paths, start=1)
            ]
    elif paths:
        data["contentUrl"] = f"{ORIGIN}{quote(paths[0], safe='/')}"

    external_url = public_http_url(record.get("externalUrl"))
    if external_url:
        data["sameAs"] = external_url
    if record.get("publicCreditLine"):
        data["creditText"] = record["publicCreditLine"]


def og_image_for(record_type: str, record: dict, tables: dict, image_mapping: dict) -> dict:
    """Choose a record-specific social image without borrowing another identity.

    Person payloads contain only portraits already verified as belonging to that
    person by build_record_payloads.py. Works, events and places retain the order
    of their explicit media links; event hero media take priority. Only media
    whose rights allow featuring are used. A neutral archive mark is used when
    no suitable local image exists.
    """
    media_by_id = {item["id"]: item for item in tables.get("media", [])}
    candidates: list[dict] = []
    if record_type == "media":
        candidates = [record]
    elif record_type == "person":
        candidates = [
            item for item in tables.get("media", [])
            if item.get("category") == "portrait"
        ]
    elif record_type in {"work", "place", "event"}:
        hero_ids = (record.get("heroMediaIds") or []) if record_type == "event" else []
        linked_ids = [
            *hero_ids,
            *(record.get("mediaIds") or []),
        ]
        candidates = [
            media_by_id[media_id]
            for media_id in dict.fromkeys(linked_ids)
            if media_id in media_by_id
        ]

    for media in candidates:
        if not featurable_media(media):
            continue
        path = image_asset_path(media)
        if not path:
            continue
        portrait = media.get("category") == "portrait"
        derivative = social_image_variant(path, image_mapping, portrait=portrait)
        if derivative:
            social_path = derivative["path"]
            return {
                "url": f"{ORIGIN}{quote(social_path, safe='/')}",
                "alt": media.get("altText") or media.get("title") or title_for(record_type, record),
                "neutral": False,
                "portrait": portrait,
                "width": derivative.get("width"),
                "height": derivative.get("height"),
                "bytes": derivative.get("bytes"),
                "mime": "image/webp",
            }
        return {
            "url": f"{ORIGIN}{quote(path, safe='/')}",
            "alt": media.get("altText") or media.get("title") or title_for(record_type, record),
            "neutral": False,
            "portrait": portrait,
        }
    return {
        "url": f"{ORIGIN}{NEUTRAL_OG_IMAGE_PATH}",
        "alt": "Bronisław Kaper research archive",
        "neutral": True,
        "portrait": False,
        "width": 1200,
        "height": 630,
        "mime": "image/png",
    }


WORK_SCHEMA_TYPE = {"song": "MusicComposition", "film": "Movie"}


def agent_entities(tables: dict, work_id: str, role: str) -> list[dict]:
    """Linked-data entities for a credited role, carrying record URLs and authority IDs.

    The vocabulary has no way to say "probably", so only confirmed credits go in.
    """
    people, orgs = _people_index(tables), _org_index(tables)
    out: list[dict] = []
    seen: set[str] = set()
    for item in sorted(tables.get("contributions", []), key=lambda c: c.get("sortOrder") or 999):
        if item.get("role") != role or work_id not in (item.get("workIds") or []):
            continue
        if item.get("certainty", "confirmed") != "confirmed":
            continue
        for pid in item.get("personIds") or []:
            person = people.get(pid)
            if not person or pid in seen:
                continue
            seen.add(pid)
            entity = {
                "@type": "Person",
                "name": person.get("displayName"),
                "@id": f"{ORIGIN}records/person/{quote(pid, safe='')}/",
            }
            authorities = authority_urls(person)
            if authorities:
                entity["sameAs"] = authorities[0] if len(authorities) == 1 else authorities
            out.append(entity)
        for oid in item.get("organizationIds") or []:
            org = orgs.get(oid)
            if not org or oid in seen:
                continue
            seen.add(oid)
            out.append({
                "@type": "Organization",
                "name": org.get("displayName"),
                "@id": f"{ORIGIN}records/organization/{quote(oid, safe='')}/",
            })
    return out


def work_structured_data(record: dict, tables: dict, data: dict) -> None:
    work_type = str(record.get("workType") or "").lower()
    data["@type"] = WORK_SCHEMA_TYPE.get(work_type, "CreativeWork")
    subtype = next(
        (item for table in ("films", "songs", "otherWorks") for item in tables.get(table, [])
         if record["id"] in (item.get("workIds") or [])),
        {},
    )
    if record.get("year"):
        unpublished = subtype.get("materialStatus") in {"manuscript", "press_documented"}
        data["dateCreated" if unpublished else "datePublished"] = str(record["year"])
    mapping = (
        [("director", "film_director"), ("musicBy", "composer"), ("productionCompany", "production_company")]
        if work_type == "film"
        else [("composer", "composer"), ("lyricist", "lyricist"), ("publisher", "publisher")]
    )
    for key, role in mapping:
        entities = agent_entities(tables, record["id"], role)
        if role == "composer" and work_type == "film" and subtype.get("creditType") not in {"composer", "music_score"}:
            # "musicBy" names the author of the score. Here Kaper and Jurmann
            # wrote songs or cues for a film whose score is by someone else.
            entities = [item for item in entities if not item["@id"].endswith(("/P009/", "/P077/"))]
        if entities:
            data[key] = entities[0] if len(entities) == 1 else entities
    arrangers = agent_entities(tables, record["id"], "arranger") if work_type == "other" else []
    if arrangers:
        data["contributor"] = arrangers[0] if len(arrangers) == 1 else arrangers
    works = {item["id"]: item for item in tables.get("works", [])}
    parents = []
    for relation in tables.get("workRelations", []):
        if relation.get("relationType") != "associated_with_film":
            continue
        if record["id"] not in (relation.get("sourceWorkIds") or []):
            continue
        for target in relation.get("targetWorkIds") or []:
            film = works.get(target)
            if film:
                parents.append({
                    "@type": "Movie",
                    "name": film.get("title"),
                    "@id": f"{ORIGIN}records/work/{quote(target, safe='')}/",
                })
    if parents:
        data["isPartOf"] = parents[0] if len(parents) == 1 else parents


_PERSON_NAME = re.compile(r"[^\W\d_][\w.’-]*(?: [\w.’-]+)+")
_CORPORATE_NAME = re.compile(r"\b(?:Society|and|of works|S\.A\.)")


def structured_data(
    record_type: str, record: dict, canonical: str, title: str, summary: str, tables: dict | None = None
) -> str:
    data = {
        "@context": "https://schema.org",
        "@type": SCHEMA_TYPE.get(record_type, "CreativeWork"),
        "name": title,
        "url": canonical,
    }
    if summary:
        data["description"] = compact_text(summary, 300)
    if record_type == "work":
        work_structured_data(record, tables or {}, data)
    if record_type == "media":
        media_structured_data(record, data)
    if record_type == "source":
        link = record.get("primaryUrl") or record.get("accessUrl")
        if link:
            data["sameAs"] = link
        # The controlled Source date model distinguishes publication from the
        # date of a photographed object, recording, catalogue record or
        # digitization.  Publishing every one as datePublished would silently
        # change that meaning for search engines.
        iso = re.fullmatch(
            r"\d{4}(?:-\d{2}(?:-\d{2})?)?",
            str(record.get("date") or ""),
        )
        if iso and record.get("dateQualifier") == "confirmed":
            value = iso.group(0)
            role = record.get("dateRole")
            if record.get("dateEnd"):
                data["temporalCoverage"] = f"{value}/{record['dateEnd']}"
            elif role in {
                "catalogue_volume",
                "digital_publication",
                "issue",
                "publication",
            }:
                data["datePublished"] = value
            elif role == "record_update":
                data["dateModified"] = value
            elif role in {
                "creation",
                "digitization",
                "record_creation",
                "recording",
            }:
                data["dateCreated"] = value
        if record.get("creator"):
            names = str(record["creator"]).split("; ")
            if (
                record.get("sourceType") in {"book", "periodical_article", "secondary_literature"}
                and all(_PERSON_NAME.fullmatch(name) and not _CORPORATE_NAME.search(name) for name in names)
            ):
                authors = [{"@type": "Person", "name": name} for name in names]
                data["author"] = authors[0] if len(authors) == 1 else authors
            else:
                # Orchestras, offices and joint credits "as printed" are not
                # the name of a person.
                data["creditText"] = record["creator"]
        if record.get("repository"):
            data["holdingArchive"] = {"@type": "Organization", "name": record["repository"]}
    if record_type == "person":
        same_as = authority_urls(record)
        if same_as:
            data["sameAs"] = same_as[0] if len(same_as) == 1 else same_as
        if record.get("lifeDatesCertainty") == "confirmed":
            for key, field in (("birthDate", "birthYear"), ("deathDate", "deathYear")):
                if record.get(field):
                    data[key] = str(record[field])
    if record_type == "place":
        lat, lon = record.get("latitude"), record.get("longitude")
        if isinstance(lat, (int, float)) and isinstance(lon, (int, float)):
            data["geo"] = {"@type": "GeoCoordinates", "latitude": lat, "longitude": lon}
        locality = ", ".join(v for v in (record.get("city"), record.get("country")) if v)
        if locality:
            data["address"] = locality
    if record_type == "event" and record.get("dateStart"):
        # "1933" is stored as 1 January 1933 for sorting: only what the record
        # prints is said here.
        exact = re.search(r"[A-Z][a-z]{2}", str(record.get("displayDate") or record["dateStart"]))
        length = 10 if exact or not record.get("displayDate") else 4
        data["startDate"] = record["dateStart"][:length]
        if record.get("dateEnd"):
            data["endDate"] = record["dateEnd"][:length]
    payload = json.dumps(data, ensure_ascii=False)
    return f'<script type="application/ld+json">{payload}</script>'


WORK_TITLE_DISTINCTIONS: dict[str, str] = {}


def work_title_distinctions(root: Path) -> dict[str, str]:
    """Works whose title, year and kind coincide, mapped to "words by …"."""
    works = read_json(root / "data/public/v1/works.json").get("records", [])
    songs = {s["id"]: s for s in read_json(root / "data/public/v1/songs.json").get("records", [])}
    groups: dict[tuple, list[dict]] = {}
    for work in works:
        key = (work.get("title"), work.get("year"), work.get("workType"))
        groups.setdefault(key, []).append(work)
    out = {}
    for members in groups.values():
        if len(members) < 2:
            continue
        for work in members:
            lyricist = next((songs[s].get("lyricistAsPrinted") for s in work.get("songIds", []) if s in songs), None)
            out[work["id"]] = f"words by {lyricist}" if lyricist else work["id"]
    return out


def static_page(
    record_type: str,
    record: dict,
    tables: dict,
    source_description_counts: dict[str, int],
    body_markup: str,
    image_mapping: dict,
    chrome: dict[str, str],
) -> str:
    title = title_for(record_type, record)
    summary = summary_for(record_type, record, tables, source_description_counts)
    meta_summary = summary or f"{title}, a documented record in the Bronisław Kaper research archive."
    label = TYPE_LABELS[record_type]
    # Work titles can name both a film and a song, and the same song title can
    # recur in different years. A concise year/type qualifier is meaningful to
    # readers and keeps search-result titles distinct without exposing IDs.
    if record_type == "work":
        work_kind = str(record.get("workType") or "work").lower()
        if work_kind == "other":
            work_kind = "work"
        qualifier = " ".join(filter(None, [display_value(record.get("year")), work_kind]))
        # Two versions of one song can share title, year and kind (the English
        # and the Swedish "Ninon" of 1933); the author of the words tells them
        # apart.
        if record.get("id") in WORK_TITLE_DISTINCTIONS:
            qualifier = f"{qualifier}, {WORK_TITLE_DISTINCTIONS[record['id']]}"
        page_title = f"{title} — {qualifier}" if qualifier else title
    elif record_type in {"person", "place", "event"}:
        page_title = title
    elif record_type == "source":
        qualifier = source_title_qualifier(record)
        stem = f"{title} — {qualifier}" if qualifier else title
        page_title = f"{stem} ({label.lower()})"
        if len(page_title) > SOURCE_PAGE_TITLE_BUDGET:
            page_title = f"{title} ({label.lower()})"
    else:
        page_title = f"{title} ({label.lower()})"
    browser_title = f"{page_title} | {PAGE_TITLE_SUFFIX}"
    record_id = record["id"]
    style_version = "8270f7aee4"
    record_script_version = "8270f7aee4"
    route = f"records/{record_type}/{quote(record_id, safe='')}/"
    canonical = f"{ORIGIN}{route}"
    og_image = og_image_for(record_type, record, tables, image_mapping)
    og_image_meta = ""
    if og_image.get("mime"):
        og_image_meta += f'\n  <meta property="og:image:type" content="{esc(og_image["mime"])}">'
    if og_image.get("width") and og_image.get("height"):
        og_image_meta += (
            f'\n  <meta property="og:image:width" content="{int(og_image["width"])}">'
            f'\n  <meta property="og:image:height" content="{int(og_image["height"])}">'
        )
    twitter_card = "summary" if og_image["portrait"] else "summary_large_image"
    ld_json = structured_data(record_type, record, canonical, title, meta_summary, tables)
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta http-equiv="Content-Security-Policy" content="{esc(CSP)}">
  <meta name="referrer" content="strict-origin-when-cross-origin">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <base href="../../../">
  <meta name="description" content="{esc(compact_text(meta_summary, META_DESCRIPTION_LIMIT))}">
  <meta name="theme-color" content="#152c33">
  <meta name="robots" content="index,follow">
  <meta property="og:title" content="{esc(browser_title)}">
  <meta property="og:description" content="{esc(compact_text(meta_summary, OG_DESCRIPTION_LIMIT))}">
  <meta property="og:type" content="article">
  <meta property="og:url" content="{esc(canonical)}">
  <meta property="og:image" content="{esc(og_image['url'])}">
  <meta property="og:image:alt" content="{esc(og_image['alt'])}">{og_image_meta}
  <meta name="twitter:card" content="{twitter_card}">
  <meta name="twitter:image" content="{esc(og_image['url'])}">
  <meta name="twitter:image:alt" content="{esc(og_image['alt'])}">
  <link rel="canonical" href="{esc(canonical)}">
  <link rel="icon" href="favicon.svg" type="image/svg+xml">
  <link rel="icon" href="favicon.ico" sizes="any">
  <link rel="apple-touch-icon" href="apple-touch-icon.png">
  <link rel="preload" href="assets/fonts/kaper-sans.woff2?v=8270f7aee4" as="font" type="font/woff2" crossorigin>
  <link rel="preload" href="assets/fonts/kaper-display.woff2?v=8270f7aee4" as="font" type="font/woff2" crossorigin>
  <link rel="stylesheet" href="assets/site/styles.css?v={style_version}">
  <title>{esc(browser_title)}</title>
  {ld_json}
</head>
<body>
  <a class="skip-link" href="{esc(route)}#main-content">Skip to main content</a>
  <header class="site-header" data-site-header>{chrome["header"]}
  </header>
  <main id="main-content">
    <div id="record-root" data-record-type="{esc(record_type)}" data-record-id="{esc(record_id)}" data-prerendered="true">{body_markup}</div>
  </main>
  <footer class="site-footer" data-site-footer>{chrome["footer"].replace("{address}", esc(canonical))}
  </footer>
  <script type="module" src="assets/site/record-detail-20260714.js?v={record_script_version}"></script>
</body>
</html>
"""


def expected_outputs(
    root: Path,
    previous_sitemap_state: dict,
    publication_date: Optional[str],
    initial_dates: Optional[dict[str, str]] = None,
) -> tuple[dict[Path, str], str, dict, dict, list[str]]:
    record_root = root / "data/site/records"
    WORK_TITLE_DISTINCTIONS.clear()
    WORK_TITLE_DISTINCTIONS.update(work_title_distinctions(root))
    public_sources = read_json(root / "data/public/v1/sources.json").get("records", [])
    source_description_counts = Counter(
        compact_text(compact_text(item.get("fullCitation")), META_DESCRIPTION_LIMIT)
        for item in public_sources
        if item.get("fullCitation")
    )
    rendered_bodies = render_static_record_bodies(root)
    chrome = {part: rendered_bodies.pop(f"site/{part}") for part in ("header", "footer")}
    image_mapping = responsive_image_mapping(root)
    outputs: dict[Path, str] = {}
    routes = []
    counts = {}
    work_meta_descriptions: list[str] = []
    work_page_titles: list[str] = []
    source_meta_descriptions: list[str] = []
    source_page_titles: list[str] = []
    for record_type, table in RECORD_TABLES.items():
        payload_paths = sorted((record_root / record_type).glob("*.json"))
        counts[record_type] = len(payload_paths)
        for payload_path in payload_paths:
            payload = read_json(payload_path)
            tables = payload["tables"]
            record = next(item for item in tables[table] if item["id"] == payload["id"])
            output = root / "records" / record_type / payload["id"] / "index.html"
            body_key = f"{record_type}/{payload['id']}"
            if body_key not in rendered_bodies:
                raise RuntimeError(f"Missing prerendered record body: {body_key}")
            document = static_page(
                record_type,
                record,
                tables,
                source_description_counts,
                rendered_bodies[body_key],
                image_mapping,
                chrome,
            )
            outputs[output] = document
            if record_type == "work":
                description_match = re.search(
                    r'<meta name="description" content="([^"]*)">', document
                )
                title_match = re.search(r"<title>([^<]*)</title>", document)
                if not description_match or not title_match:
                    raise RuntimeError(f"Missing Work SEO metadata: {record['id']}")
                work_meta_descriptions.append(html.unescape(description_match.group(1)))
                work_page_titles.append(html.unescape(title_match.group(1)))
            if record_type == "source":
                description_match = re.search(
                    r'<meta name="description" content="([^"]*)">', document
                )
                title_match = re.search(r"<title>([^<]*)</title>", document)
                if not description_match or not title_match:
                    raise RuntimeError(f"Missing Source SEO metadata: {record['id']}")
                source_meta_descriptions.append(html.unescape(description_match.group(1)))
                source_page_titles.append(html.unescape(title_match.group(1)))
            routes.append(f"records/{record_type}/{quote(payload['id'], safe='')}/")
    documents = sitemap_route_documents(root, outputs, routes)
    sitemap_state, stale_routes, updated_count = updated_sitemap_state(
        documents,
        previous_sitemap_state,
        publication_date,
        initial_dates,
    )
    sitemap = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    sitemap += "".join(
        f"  <url><loc>{esc(url)}</loc><lastmod>{sitemap_state[url]['lastmod']}</lastmod></url>\n"
        for url in documents
    )
    sitemap += "</urlset>\n"
    lastmod_dates = sorted({entry["lastmod"] for entry in sitemap_state.values() if entry["lastmod"]})
    report = {
        "schemaVersion": "1.0.0",
        "recordPageCount": len(outputs),
        "completePrerenderedPageCount": len(outputs),
        "progressiveEnhancement": True,
        "countsByType": counts,
        "sitemapUrlCount": len(documents),
        "sitemapBytes": len(sitemap.encode("utf-8")),
        "sitemapLastmod": {
            "dateCount": len(lastmod_dates),
            "earliest": lastmod_dates[0] if lastmod_dates else "",
            "latest": lastmod_dates[-1] if lastmod_dates else "",
        },
        "workSeo": {
            "recordCount": len(work_meta_descriptions),
            "metaDescriptionLimit": META_DESCRIPTION_LIMIT,
            "longestMetaDescription": max(map(len, work_meta_descriptions), default=0),
            "descriptions": duplicate_metrics(work_meta_descriptions),
            "pageTitles": duplicate_metrics(work_page_titles),
        },
        "sourceSeo": {
            "recordCount": len(source_page_titles),
            "metaDescriptionLimit": META_DESCRIPTION_LIMIT,
            "longestMetaDescription": max(map(len, source_meta_descriptions), default=0),
            "descriptions": duplicate_metrics(source_meta_descriptions),
            "pageTitles": duplicate_metrics(source_page_titles),
        },
    }
    state_payload = {
        "schemaVersion": "1.0.0",
        "entries": sitemap_state,
    }
    def record_ids(table: str) -> set[str]:
        return {item["id"] for item in read_json(root / f"data/public/v1/{table}.json").get("records", [])}

    catalogue_ids = {
        "source": {item["id"] for item in public_sources},
        "work": record_ids("works"),
        "person": record_ids("people"),
        "organization": record_ids("organizations"),
        "media": record_ids("media"),
        "event": record_ids("timeline-events"),
        "place": record_ids("places"),
    }
    for (kind, old_id), (target_kind, target_id) in LEGACY_REDIRECTS.items():
        noun = kind.capitalize()
        if target_id not in catalogue_ids[target_kind]:
            raise RuntimeError(f"Missing legacy {target_kind} target: {target_id}")
        if old_id in catalogue_ids[kind]:
            raise RuntimeError(f"Legacy {kind} still exists in the catalogue: {old_id}")
        relative_target = legacy_redirect_url(kind, target_kind, target_id)
        canonical = f"{ORIGIN}records/{target_kind}/{quote(target_id, safe='')}/"
        moved = "has moved to" if target_kind == kind else "was withdrawn; it belonged to"
        outputs[root / "records" / kind / old_id / "index.html"] = (
            '<!doctype html>\n<html lang="en"><head><meta charset="utf-8">\n'
            f'<meta http-equiv="refresh" content="0; url={esc(relative_target)}">\n'
            '<meta name="robots" content="noindex">\n'
            f'<link rel="canonical" href="{esc(canonical)}">\n'
            f'<title>{noun} moved — {esc(target_id)}</title></head><body>\n'
            f'<p>This {kind} {moved} <a href="{esc(relative_target)}">{esc(target_id)}</a>.</p>\n'
            '</body></html>\n'
        )
    return outputs, sitemap, report, state_payload, stale_routes


def build(root: Path, publication_date: str) -> dict:
    previous_state = read_sitemap_state(root)
    initial_dates = None
    if not previous_state:
        # Render once to identify the exact current route documents, then use Git
        # only to seed dates for pages whose committed HTML already matches them.
        seed_outputs, _, _, _, _ = expected_outputs(root, {}, publication_date)
        seed_routes = [
            path.relative_to(root).parent.as_posix() + "/"
            for path in seed_outputs
            if not (
                (path.parent.parent.name, path.parent.name) in LEGACY_REDIRECTS
            )
        ]
        initial_dates = git_lastmod_dates(
            root,
            sitemap_route_documents(root, seed_outputs, seed_routes),
        )
    outputs, sitemap, report, state, _ = expected_outputs(
        root,
        previous_state,
        publication_date,
        initial_dates,
    )
    static_root = root / "records"
    if static_root.exists():
        shutil.rmtree(static_root)
    for path, text in outputs.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    (root / "sitemap.xml").write_text(sitemap, encoding="utf-8")
    (root / "data/site/static-record-report.json").write_text(
        json.dumps(report, ensure_ascii=False, separators=(",", ":")) + "\n",
        encoding="utf-8",
    )
    (root / SITEMAP_STATE_PATH).write_text(
        json.dumps(state, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


def check(root: Path) -> list[str]:
    state_path = root / SITEMAP_STATE_PATH
    previous_state = read_sitemap_state(root)
    outputs, sitemap, report, state, stale_routes = expected_outputs(
        root,
        previous_state,
        None,
    )
    errors = []
    if not state_path.is_file():
        errors.append(f"Missing sitemap state: {SITEMAP_STATE_PATH}")
    for url in stale_routes:
        errors.append(f"Stale sitemap state for route: {url}")
    for path, expected in outputs.items():
        if not path.is_file():
            errors.append(f"Missing static record page: {path.relative_to(root)}")
        elif path.read_text(encoding="utf-8") != expected:
            errors.append(f"Stale static record page: {path.relative_to(root)}")
    actual = set((root / "records").glob("*/*/index.html")) if (root / "records").is_dir() else set()
    unexpected = actual - set(outputs)
    for path in sorted(unexpected):
        errors.append(f"Unexpected static record page: {path.relative_to(root)}")
    if not (root / "sitemap.xml").is_file() or (root / "sitemap.xml").read_text(encoding="utf-8") != sitemap:
        errors.append("Sitemap is stale")
    report_path = root / "data/site/static-record-report.json"
    if not report_path.is_file() or read_json(report_path) != report:
        errors.append("Static record report is stale")
    if state_path.is_file() and read_json(state_path) != state:
        errors.append("Sitemap state is stale")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--check", action="store_true")
    parser.add_argument(
        "--publication-date",
        help="ISO date assigned only to routes whose public HTML changed (default: today in Europe/Warsaw)",
    )
    args = parser.parse_args()
    root = args.root.resolve()
    if args.check:
        if args.publication_date:
            parser.error("--publication-date cannot be used with --check")
        errors = check(root)
        print(json.dumps({"ok": not errors, "errors": errors}, ensure_ascii=False, indent=2))
        return 0 if not errors else 1
    publication_date = args.publication_date or publication_today().isoformat()
    if not ISO_DATE_PATTERN.fullmatch(publication_date):
        parser.error("--publication-date must use YYYY-MM-DD")
    try:
        date.fromisoformat(publication_date)
    except ValueError:
        parser.error("--publication-date must be a valid calendar date")
    report = build(root, publication_date)
    print(json.dumps({"ok": True, **report}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

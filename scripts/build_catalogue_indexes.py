#!/usr/bin/env python3
"""Build compact browse payloads and print derived content into the top-level pages.

Each catalogue page receives its first results, the home page every section it
shows, and every top-level page the shared social image.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from build_record_payloads import group_portrait_names
from media_groups import group_of, order_key, work_year
from build_static_records import esc, featurable_media, og_image_for, responsive_image_mapping


INDEX_FILES = {
    "works": "works.json",
    "people": "people.json",
    "media": "media.json",
    "sources": "sources.json",
    "timeline": "timeline.json",
}
PAGE_CONFIG = {
    "works": ("works.html", "work-results", "work-results-count"),
    "people": ("people.html", "person-results", "person-results-count"),
    "media": ("media.html", "media-results", "media-count"),
    "sources": ("sources.html", "source-results", "source-results-count"),
}
START_MARKER = "<!-- catalogue-prerender:start -->"
END_MARKER = "<!-- catalogue-prerender:end -->"
PERIOD_ORDER = ("warsaw", "european", "hollywood")
FUNCTION_ORDER = ("creators", "performers", "film", "documented")
FUNCTION_ROLES = {
    "creators": {"composer", "lyricist", "arranger", "music_contributor_role_unresolved"},
    "performers": {"performer", "conductor", "actor"},
    "film": {"film_director", "music_director", "producer", "associate_producer", "dialogue_director"},
}
FUNCTION_DESCRIPTIONS = {
    "creators": {"composer", "lyricist", "arranger", "poet", "satirist", "screenwriter", "writer"},
    "performers": {"performer", "singer", "pianist", "violinist", "conductor", "bandleader", "actor", "comedian"},
    "film": {"film director", "producer", "studio executive", "studio founder", "animator", "talent agent"},
}
FUNCTION_LABELS = {
    "creators": "Creators",
    "performers": "Performers",
    "film": "Film production",
    "documented": "Family",
}
MEDIA_FIELDS = (
    "id", "title", "mediaType", "category", "publicCaption", "description",
    "publicCreditLine", "period", "periods", "rightsStatus", "rightsNote",
    "galleryStatus", "sortOrder", "assetPath", "assetPaths", "storageType",
    "externalUrl", "altText",
)
WORK_CREDIT_ROLES = {
    "Film": ("film_director", "composer"),
    "Song": ("composer", "lyricist", "arranger"),
    "Other": ("composer", "lyricist", "arranger"),
}


# The houses named under "Contributors and credits": a reader looks for a work by
# its publisher, label or studio. An archive that holds a manuscript is credited
# too, but it had no part in the work.
SEARCHABLE_HOUSE_ROLES = {
    "publisher", "record_label", "production_company", "performer", "copyright_claimant",
}


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def compact_json(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")


def records(data_root: Path, filename: str) -> list[dict]:
    return read_json(data_root / filename).get("records", [])


def periods(record: dict) -> list[str]:
    values = record.get("periods") or ([record.get("period")] if record.get("period") else [])
    found = {str(value).lower().replace(" ", "_") for value in values if value}
    return [value for value in PERIOD_ORDER if value in found]


def joined(values: list[object]) -> str:
    return " ".join(str(value) for value in values if value)


def principal_work_credits(
    work: dict,
    people: dict[str, dict],
    contributions: dict[str, dict],
) -> list[dict]:
    """Return concise, role-qualified authorship for an index row.

    Performers, publishers and record labels remain valid graph contributors,
    but they are not presented as authors in the Works index. Role order follows
    the kind of work and a qualified contribution keeps its certainty status.
    """
    allowed_roles = WORK_CREDIT_ROLES.get(work.get("workType"), WORK_CREDIT_ROLES["Other"])
    by_role: dict[str, list[dict]] = {role: [] for role in allowed_roles}
    seen: set[tuple[str, str]] = set()
    for contribution_id in work.get("contributionIds") or []:
        contribution = contributions.get(contribution_id, {})
        role = contribution.get("role")
        if role not in by_role:
            continue
        for person_id in contribution.get("personIds") or []:
            person = people.get(person_id, {})
            name = person.get("displayName")
            key = (role, person_id)
            if not name or key in seen:
                continue
            seen.add(key)
            credit = {"name": name}
            certainty = contribution.get("certainty")
            if certainty and certainty != "confirmed":
                credit["certainty"] = certainty
            by_role[role].append(credit)
    return [
        {"role": role, "people": by_role[role]}
        for role in allowed_roles
        if by_role[role]
    ]


def works_index(data_root: Path, schema_version: str) -> dict:
    works = records(data_root, "works.json")
    people = {item["id"]: item for item in records(data_root, "people.json")}
    contributions = {item["id"]: item for item in records(data_root, "contributions.json")}
    variants = {item["id"]: item for item in records(data_root, "title-variants.json")}
    organizations = {item["id"]: item for item in records(data_root, "organizations.json")}
    subtype_by_work: dict[str, dict] = {}
    for filename in ("films.json", "songs.json", "other-works.json"):
        for subtype in records(data_root, filename):
            for work_id in subtype.get("workIds") or []:
                subtype_by_work[work_id] = subtype

    output = []
    for work in works:
        subtype = subtype_by_work.get(work["id"], {})
        variant_ids = [*(work.get("titleVariantIds") or []), *(subtype.get("titleVariantIds") or [])]
        variant_parts: list[object] = []
        search_parts: list[object] = []
        for variant_id in dict.fromkeys(variant_ids):
            variant = variants.get(variant_id, {})
            variant_parts.extend((variant.get("variantTitle"), variant.get("titleAsSource")))
        for contribution_id in work.get("contributionIds") or []:
            contribution = contributions.get(contribution_id, {})
            houses = (
                contribution.get("organizationIds") or []
                if contribution.get("role") in SEARCHABLE_HOUSE_ROLES
                else []
            )
            if not contribution.get("personIds") and not houses:
                continue
            search_parts.append(contribution.get("nameAsPrinted"))
            for organization_id in houses:
                search_parts.append(organizations.get(organization_id, {}).get("displayName"))
            for person_id in contribution.get("personIds") or []:
                person = people.get(person_id, {})
                search_parts.extend((person.get("displayName"), person.get("authorizedName")))
        for person_id in work.get("personIds") or []:
            search_parts.append(people.get(person_id, {}).get("displayName"))
        search_parts.extend((subtype.get("genre"), subtype.get("lyricistAsPrinted")))
        item = {
            "id": work["id"],
            "title": work.get("title"),
            "year": work.get("year"),
            "workType": work.get("workType"),
            "periods": periods(work),
            "searchVariants": joined(variant_parts),
            "searchSupplement": joined(search_parts),
            "principalCredits": principal_work_credits(work, people, contributions),
        }
        for key in ("sortTitle", "certainty", "publicScope"):
            if work.get(key):
                item[key] = work[key]
        output.append(item)
    return {"schemaVersion": schema_version, "count": len(output), "records": output}


def person_functions(person: dict, contributions: dict[str, dict]) -> list[str]:
    credited = set()
    for contribution_id in person.get("contributionIds") or []:
        role = contributions.get(contribution_id, {}).get("role")
        for family, roles in FUNCTION_ROLES.items():
            if role in roles:
                credited.add(family)
    if credited:
        return [family for family in FUNCTION_ORDER if family in credited]
    described = set()
    roles = person.get("roles") or ([person.get("primaryRole")] if person.get("primaryRole") else [])
    for role in roles:
        for family, values in FUNCTION_DESCRIPTIONS.items():
            if role in values:
                described.add(family)
    if not described:
        described.add("documented")
    return [family for family in FUNCTION_ORDER if family in described]


# The index crops each portrait around the middle of its upper part. In these
# photographs that spot shows somebody else, or cuts the sitter's face.
PORTRAIT_POSITIONS = {
    "M253": "center 0%",  # Georg Jacoby, full length
    "M315": "50% 0%",  # Lucien Jean Boyer, full length, head at the top edge
    "M444": "0% 22%",  # Sidney Clare, on the left
    "M447": "100% 22%",  # Pete Wendling, on the right
    "M448": "0% 22%",  # Harry Richman, on the left
}


def portrait_for(person: dict, sources: dict[str, dict], media: dict[str, dict], root: Path) -> dict | None:
    """Return the portrait the people index shows for one person.

    ``galleryStatus`` is not consulted, and that is the editorial decision
    rather than an oversight. Fifty-three of the 133 portraits belong to media
    records marked ``detail_only``, none of those people has a second portrait
    to use instead, and a four-rem avatar on the page that identifies the
    sitter is the most reduced use the archive makes of any image. The row
    links the portrait to its media record, so the credit, the licence and the
    rights note are one step away; that, not withholding the face, is how this
    surface answers for what it shows.
    """

    reachable = []
    for source_id in person.get("sourceIds") or []:
        source = sources.get(source_id, {})
        for media_id in source.get("mediaIds") or []:
            item = media.get(media_id, {})
            asset = item.get("assetPath")
            if item.get("category") == "portrait" and asset and (root / asset).is_file():
                reachable.append((item, source))
    own = next((item for item, _ in reachable if str(item.get("slug") or "").startswith(f"{person.get('slug')}-")), None)
    selected = own or next((item for item, source in reachable if source.get("personIds") == [person["id"]]), None)
    if not selected:
        # A group portrait serves a sitter it names who has no other portrait.
        selected = next((item for item, _ in reachable if group_portrait_names(item, person)), None)
    if not selected:
        return None
    # The index shows the portrait small and unattributed; carrying the medium's
    # id lets the row link to the record that holds its credit and licence.
    portrait = {
        "mediaId": selected["id"],
        "assetPath": selected["assetPath"],
        "altText": selected.get("altText") or person.get("displayName"),
    }
    if selected["id"] in PORTRAIT_POSITIONS:
        portrait["position"] = PORTRAIT_POSITIONS[selected["id"]]
    return portrait


def people_index(root: Path, data_root: Path, schema_version: str) -> dict:
    people = records(data_root, "people.json")
    works = {item["id"]: item for item in records(data_root, "works.json")}
    events = {item["id"]: item for item in records(data_root, "timeline-events.json")}
    sources = {item["id"]: item for item in records(data_root, "sources.json")}
    media = {item["id"]: item for item in records(data_root, "media.json")}
    contributions = {item["id"]: item for item in records(data_root, "contributions.json")}
    variants_by_person: dict[str, list[str]] = {}
    for variant in records(data_root, "person-name-variants.json"):
        for person_id in variant.get("personIds") or []:
            variants_by_person.setdefault(person_id, []).extend(
                value for value in (variant.get("variantName"), variant.get("attestedWording")) if value
            )

    output = []
    for person in people:
        period_set = set()
        for work_id in person.get("workIds") or []:
            period_set.update(periods(works.get(work_id, {})))
        for event_id in person.get("timelineEventIds") or []:
            period_set.update(periods(events.get(event_id, {})))
        person_periods = [period for period in PERIOD_ORDER if period in period_set]
        roles = person.get("roles") or ([person.get("primaryRole")] if person.get("primaryRole") else [])
        functions = person_functions(person, contributions)
        item = {
            "id": person["id"],
            "displayName": person.get("displayName"),
            "roles": roles,
            "functions": functions,
            "periods": person_periods,
            "workCount": len([work_id for work_id in person.get("workIds") or [] if work_id in works]),
            "timelineEventCount": len([
                event_id
                for event_id in person.get("timelineEventIds") or []
                if event_id in events
            ]),
            "searchSupplement": joined([
                person.get("sortName"),
                person.get("authorizedName"),
                *(variants_by_person.get(person["id"], [])),
                *roles,
                *(FUNCTION_LABELS[family] for family in functions),
            ]),
        }
        if person.get("sortName"):
            item["sortName"] = person["sortName"]
        portrait = portrait_for(person, sources, media, root)
        if portrait:
            item["portrait"] = portrait
        output.append(item)
    return {"schemaVersion": schema_version, "count": len(output), "records": output}


def sources_index(data_root: Path, schema_version: str) -> dict:
    output = []
    for source in records(data_root, "sources.json"):
        item = {
            "id": source["id"],
            "title": source.get("title") or source.get("shortCitation") or source.get("fullCitation") or source["id"],
            "fullCitation": source.get("fullCitation") or source.get("shortCitation") or "",
            "sourceType": source.get("sourceType"),
            "date": source.get("date"),
            "dateRole": source.get("dateRole"),
            "repository": source.get("repository"),
            "externalUrl": source.get("primaryUrl") or source.get("accessUrl"),
            # shortCitation is deliberately retained as search-only material.
            # It often contains the form a researcher actually types (archive
            # acronyms, catalogue abbreviations, shelfmarks) even when the
            # longer display citation expands or omits that wording.
            "searchSupplement": joined([
                source.get("shortCitation"),
                source.get("creator"),
                source.get("publication"),
                *[value for identifier in source.get("identifiers") or [] for value in (identifier.get("scheme"), identifier.get("value"))],
            ]),
        }
        for key in ("dateEnd", "dateDisplay", "dateQualifier"):
            if source.get(key):
                item[key] = source[key]
        output.append(item)
    return {"schemaVersion": schema_version, "count": len(output), "records": output}


def media_index(data_root: Path, schema_version: str) -> dict:
    sources = {item["id"]: item for item in records(data_root, "sources.json")}
    works = {item["id"]: item for item in records(data_root, "works.json")}
    names = [
        (person["displayName"], person.get("sortName") or person["displayName"])
        for person in records(data_root, "people.json")
    ]
    output = []
    for media in sorted(records(data_root, "media.json"), key=lambda item: order_key(item, works, names)):
        item = {key: media[key] for key in MEDIA_FIELDS if key in media and media[key] not in (None, "", [])}
        item["group"] = group_of(media)
        if item["group"] in {"recordings", "video"} and work_year(media, works):
            item["year"] = work_year(media, works)
        item["searchSupplement"] = ""
        source_refs = []
        for source_id in media.get("sourceIds") or []:
            source = sources.get(source_id)
            if not source:
                continue
            ref = {"id": source_id}
            for key in ("primaryUrl", "accessUrl"):
                if source.get(key):
                    ref[key] = source[key]
            source_refs.append(ref)
        if source_refs:
            item["sourceRefs"] = source_refs
        output.append(item)
    return {"schemaVersion": schema_version, "count": len(output), "records": output}


TIMELINE_EVENT_FIELDS = (
    "id", "title", "displayDate", "dateStart", "dateEnd", "sortDate", "sortOrder",
    "placeDisplay", "shortDescription", "longDescription", "category", "eventType",
    "periods", "period", "displayMode",
)
TIMELINE_HERO_FIELDS = ("id", "title", "assetPath", "altText", "externalUrl")


def timeline_index(data_root: Path, schema_version: str) -> dict:
    # The chronology used to load the complete event, media, people and source
    # tables, about 314 KB compressed, to show 52 events. Each entry now carries
    # only what the page displays and searches: the names of its people, and the
    # image and source fields the media disclosure actually reads.
    people = {item["id"]: item for item in records(data_root, "people.json")}
    media = {item["id"]: item for item in records(data_root, "media.json")}
    sources = {item["id"]: item for item in records(data_root, "sources.json")}
    output = []
    for event in records(data_root, "timeline-events.json"):
        item = {key: event[key] for key in TIMELINE_EVENT_FIELDS if event.get(key) not in (None, "", [])}
        names = joined([people.get(person_id, {}).get("displayName") for person_id in event.get("personIds") or []])
        if names:
            item["searchPeople"] = names
        hero = next(
            (
                media[media_id]
                for media_id in event.get("heroMediaIds") or []
                if media_id in media
                and media[media_id].get("assetPath")
                and media[media_id].get("mediaType") != "audio"
                and featurable_media(media[media_id])
            ),
            None,
        )
        if hero:
            item["hero"] = {
                key: value
                for key, value in hero.items()
                if key in TIMELINE_HERO_FIELDS or key.startswith("rights")
            }
            source = next((sources[source_id] for source_id in hero.get("sourceIds") or [] if source_id in sources), None)
            if source:
                item["heroSource"] = {key: source[key] for key in ("id", "primaryUrl", "accessUrl") if source.get(key)}
        output.append(item)
    return {"schemaVersion": schema_version, "count": len(output), "records": output}


def build_payloads(root: Path) -> dict[str, dict]:
    data_root = root / "data/public/v1"
    schema_version = read_json(data_root / "manifest.json").get("schemaVersion") or "1.0.0"
    return {
        "works": works_index(data_root, schema_version),
        "people": people_index(root, data_root, schema_version),
        "media": media_index(data_root, schema_version),
        "sources": sources_index(data_root, schema_version),
        "timeline": timeline_index(data_root, schema_version),
    }


def node_binary() -> str:
    found = shutil.which("node")
    if found:
        return found
    bundled = Path.home() / ".cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node"
    if bundled.is_file():
        return str(bundled)
    raise RuntimeError("Node.js is required to render catalogue index rows")


def render_pages(root: Path, payloads: dict[str, dict]) -> dict:
    home = read_json(root / "data/site/home.json")
    result = subprocess.run(
        [node_binary(), str(root / "scripts/render_catalogue_indexes.mjs"), str(root)],
        input=json.dumps({**payloads, "home": home}, ensure_ascii=False, separators=(",", ":")),
        text=True,
        capture_output=True,
        check=True,
    )
    return json.loads(result.stdout)


def replace_element_text(text: str, element_id: str, value: str) -> str:
    # Match the closing tag that belongs to the element carrying this id. A
    # generic ``</...>`` stopped at the first nested <strong> or <span>, so a
    # second build appended the generated count to itself instead of replacing
    # it. Named backreferences keep rich, accessible count markup idempotent.
    pattern = re.compile(
        rf'(<(?P<tag>[A-Za-z][A-Za-z0-9:-]*)\b[^>]*id="{re.escape(element_id)}"[^>]*>)'
        rf'.*?(?P<closing></(?P=tag)>)',
        re.DOTALL,
    )
    if not pattern.search(text):
        raise ValueError(f"Missing text element #{element_id}")
    return pattern.sub(
        lambda match: f"{match.group(1)}{value}{match.group('closing')}",
        text,
        count=1,
    )


def inject_prerender(
    text: str,
    target_id: str,
    count_id: str,
    rendered: dict,
) -> str:
    block = f"{START_MARKER}\n{rendered['markup']}\n{END_MARKER}"
    pattern = re.compile(rf"{re.escape(START_MARKER)}.*?{re.escape(END_MARKER)}", re.DOTALL)
    if not pattern.search(text):
        raise ValueError(f"Missing prerender markers for #{target_id}")
    text = pattern.sub(lambda _: block, text, count=1)
    text = replace_element_text(text, count_id, rendered["countText"])
    return text


def replace_between(text: str, start: str, end: str, content: str) -> str:
    pattern = re.compile(rf"{re.escape(start)}.*?{re.escape(end)}", re.DOTALL)
    if not pattern.search(text):
        raise ValueError(f"Missing markers {start} … {end}")
    return pattern.sub(lambda _: f"{start}\n{content}\n{end}", text, count=1)


HOME_SECTIONS = ("portrait", "pathways", "events", "figures")
SOCIAL_START_MARKER = "<!-- social-image:start -->"
SOCIAL_END_MARKER = "<!-- social-image:end -->"
# Every top-level page shares the site portrait. Its archival original is
# 2208 x 2441 px, so these pages take the same metadata-free derivative a record
# page would and fall under the same social-image contract.
SITE_ADDRESS = "https://iwmarlin.github.io/kaper/"
SITE_SOCIAL_IMAGE = "assets/images/portraits/kaper-mature.jpg"


def social_image_meta(root: Path) -> str:
    media = next(
        (
            item
            for item in records(root / "data/public/v1", "media.json")
            if item.get("assetPath") == SITE_SOCIAL_IMAGE
        ),
        None,
    )
    if media is None:
        raise RuntimeError(f"No public media record holds the site social image {SITE_SOCIAL_IMAGE}")
    image = og_image_for("media", media, {}, responsive_image_mapping(root))
    # A portrait is shown whole in a summary card rather than cropped to a wide one.
    card = "summary" if image["portrait"] else "summary_large_image"
    return "\n".join(
        f"  {line}"
        for line in (
            f'<meta property="og:image" content="{esc(image["url"])}">',
            f'<meta property="og:image:alt" content="{esc(image["alt"])}">',
            f'<meta property="og:image:type" content="{esc(image["mime"])}">',
            f'<meta property="og:image:width" content="{int(image["width"])}">',
            f'<meta property="og:image:height" content="{int(image["height"])}">',
            f'<meta name="twitter:card" content="{card}">',
            f'<meta name="twitter:image" content="{esc(image["url"])}">',
            f'<meta name="twitter:image:alt" content="{esc(image["alt"])}">',
        )
    )


def inject_chrome(text: str, filename: str, chrome: dict) -> str:
    """Print the menu and the footer the browser would otherwise add."""
    canonical = re.search(r'<link rel="canonical" href="([^"]+)"', text)
    address = canonical.group(1) if canonical else SITE_ADDRESS
    for tag, markup in (
        ("header", chrome["headers"].get(filename, chrome["header"])),
        ("footer", chrome["footer"].replace("{address}", address)),
    ):
        pattern = re.compile(rf"(<{tag}\b[^>]*\bdata-site-{tag}>).*?(</{tag}>)", re.DOTALL)
        if not pattern.search(text):
            raise ValueError(f"{filename}: no site {tag}")
        text = pattern.sub(lambda match: f"{match.group(1)}{markup}\n  {match.group(2)}", text, count=1)
    return text


def expected_files(root: Path) -> tuple[dict[Path, bytes], dict[str, dict], dict[str, dict]]:
    payloads = build_payloads(root)
    rendered = render_pages(root, payloads)
    social = social_image_meta(root)
    files = {
        root / "data/site/indexes" / INDEX_FILES[name]: compact_json(payload)
        for name, payload in payloads.items()
    }
    catalogue_pages = {
        filename: (name, target_id, count_id)
        for name, (filename, target_id, count_id) in PAGE_CONFIG.items()
    }
    for path in sorted(root.glob("*.html")):
        text = path.read_text(encoding="utf-8")
        if path.name in catalogue_pages:
            name, target_id, count_id = catalogue_pages[path.name]
            text = inject_prerender(text, target_id, count_id, rendered[name])
        if path.name == "index.html":
            for section in HOME_SECTIONS:
                text = replace_between(
                    text,
                    f"<!-- home-prerender:{section}:start -->",
                    f"<!-- home-prerender:{section}:end -->",
                    rendered["home"][section],
                )
        if path.name == "life.html":
            timeline = rendered["timeline"]
            text = replace_between(text, START_MARKER, END_MARKER, timeline["markup"])
            text = replace_between(
                text, "<!-- timeline-count:start -->", "<!-- timeline-count:end -->", timeline["countHtml"]
            )
            text = replace_element_text(text, "timeline-total-label", timeline["totalLabel"])
        if path.name == "map.html":
            text = replace_between(
                text, "<!-- place-list:start -->", "<!-- place-list:end -->", rendered["places"]["markup"]
            )
            # The explorer rewrites both counts once it loads; written here as
            # well, they are right before it does and never change on arrival.
            for element_id in ("map-total", "place-count"):
                text = replace_element_text(text, element_id, str(rendered["places"]["shown"]))
        text = replace_between(text, SOCIAL_START_MARKER, SOCIAL_END_MARKER, social)
        text = inject_chrome(text, path.name, rendered["chrome"])
        files[path] = text.encode("utf-8")
    return files, rendered, payloads


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    root = args.root.resolve()
    expected, rendered, payloads = expected_files(root)
    stale = [path for path, content in expected.items() if not path.is_file() or path.read_bytes() != content]
    if args.check:
        print(json.dumps({"ok": not stale, "stale": [str(path.relative_to(root)) for path in stale]}, indent=2))
        return 1 if stale else 0
    for path, content in expected.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    report = {
        "ok": True,
        "indexes": {
            name: {
                "records": payloads[name]["count"],
                "prerendered": rendered[name]["shown"],
                "bytes": (root / "data/site/indexes" / INDEX_FILES[name]).stat().st_size,
            }
            for name in INDEX_FILES
        },
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

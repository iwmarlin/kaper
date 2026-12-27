#!/usr/bin/env python3
"""Build compact, relation-aware JSON payloads for public record pages."""

from __future__ import annotations

import argparse
import json
import shutil
import statistics
from pathlib import Path


TABLE_FILES = {
    "people": "people.json",
    "organizations": "organizations.json",
    "sources": "sources.json",
    "media": "media.json",
    "works": "works.json",
    "films": "films.json",
    "songs": "songs.json",
    "otherWorks": "other-works.json",
    "titleVariants": "title-variants.json",
    "workRelations": "work-relations.json",
    "timelineEvents": "timeline-events.json",
    "places": "places.json",
    "contributions": "contributions.json",
    "personNameVariants": "person-name-variants.json",
}

RECORD_TYPES = {
    "work": "works",
    "event": "timelineEvents",
    "place": "places",
    "media": "media",
    "person": "people",
    "organization": "organizations",
    "source": "sources",
}


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def record_ids(record: dict, key: str) -> list[str]:
    value = record.get(key, [])
    return value if isinstance(value, list) else []


def selected_fields(record: dict, fields: tuple[str, ...]) -> dict:
    """Return the presentation fields used by a compact related record."""
    return {field: record[field] for field in fields if field in record}


def portrait_belongs_to(media: dict, person: dict, source: dict) -> bool:
    """Whether a portrait reached through a source actually depicts this person.

    A person reaches media indirectly, through the sources attached to them, and
    a source can document several people at once: the photograph of the Kiepura
    reception in Paris carries Kaper, his wife, Kiepura and Halicz. Taking the
    first portrait found in any of a person's sources therefore put one sitter's
    face on another person's record. A portrait is claimed here only when its
    slug is the person's own, which is the convention these records follow, or
    when the source it comes from names this person and no one else.
    """
    if media.get("category") != "portrait":
        return False
    slug = str(person.get("slug") or "")
    if slug and str(media.get("slug") or "").startswith(f"{slug}-"):
        return True
    person_ids = record_ids(source, "personIds")
    return len(person_ids) == 1 and person_ids[0] == person.get("id")


def group_portrait_names(media: dict, person: dict) -> bool:
    """Whether a group portrait's slug names this person among its sitters.

    Used only for a person who has no portrait of their own.
    """
    slug = str(person.get("slug") or "")
    return (
        media.get("category") == "portrait"
        and bool(slug)
        and f"-{slug}-" in f"-{media.get('slug') or ''}"
    )


class RecordPayloadBuilder:
    def __init__(self, public_root: Path) -> None:
        self.public_root = public_root
        self.tables = {
            name: read_json(public_root / filename).get("records", [])
            for name, filename in TABLE_FILES.items()
        }
        self.indexes = {
            name: {record["id"]: record for record in records}
            for name, records in self.tables.items()
        }

    @staticmethod
    def empty_bundle() -> dict[str, dict[str, dict]]:
        return {name: {} for name in TABLE_FILES}

    def add(self, bundle: dict, table: str, ids: list[str]) -> list[dict]:
        records = []
        for record_id in ids:
            record = self.indexes[table].get(record_id)
            if record is not None:
                bundle[table][record_id] = record
                records.append(record)
                # Source citations may contain title strings whose language is
                # explicitly recorded on titleVariants. Carry that evidence
                # with every Source wherever it appears, rather than guessing a
                # language from spelling in the renderer.
                if table == "sources":
                    self.add(
                        bundle,
                        "titleVariants",
                        record_ids(record, "titleVariantIds"),
                    )
        return records

    def add_media_with_sources(self, bundle: dict, media_ids: list[str]) -> list[dict]:
        media = self.add(bundle, "media", media_ids)
        for item in media:
            self.add(bundle, "sources", record_ids(item, "sourceIds"))
        return media

    def add_work_detail(self, bundle: dict, work: dict) -> None:
        self.add(bundle, "works", [work["id"]])
        self.add(bundle, "films", record_ids(work, "filmIds"))
        self.add(bundle, "songs", record_ids(work, "songIds"))
        self.add(bundle, "otherWorks", record_ids(work, "otherWorkIds"))
        contributions = self.add(bundle, "contributions", record_ids(work, "contributionIds"))
        for contribution in contributions:
            self.add(bundle, "people", record_ids(contribution, "personIds"))
            self.add(bundle, "organizations", record_ids(contribution, "organizationIds"))
        self.add(bundle, "titleVariants", record_ids(work, "titleVariantIds"))
        relations = self.add(bundle, "workRelations", record_ids(work, "relationIds"))
        for relation in relations:
            related_ids = [
                *record_ids(relation, "sourceWorkIds"),
                *record_ids(relation, "targetWorkIds"),
            ]
            self.add(bundle, "works", related_ids)
        self.add(bundle, "sources", record_ids(work, "sourceIds"))
        self.add_media_with_sources(bundle, record_ids(work, "mediaIds"))
        self.add(bundle, "timelineEvents", record_ids(work, "timelineEventIds"))

    def add_gallery_members(self, bundle: dict, media: dict) -> None:
        paths = set(record_ids(media, "assetPaths"))
        if media.get("assetPath"):
            paths.add(media["assetPath"])
        member_ids = set(record_ids(media, "galleryMemberIds"))
        if paths:
            for candidate in self.tables["media"]:
                candidate_paths = set(record_ids(candidate, "assetPaths"))
                if candidate.get("assetPath"):
                    candidate_paths.add(candidate["assetPath"])
                if candidate["id"] != media["id"] and paths.intersection(candidate_paths):
                    member_ids.add(candidate["id"])
        members = self.add(bundle, "media", sorted(member_ids))
        if media.get("mediaType") == "document_gallery":
            for member in members:
                self.add(bundle, "sources", record_ids(member, "sourceIds"))

    def compact_person_relations(self, bundle: dict, person: dict) -> None:
        """Keep a Person payload complete for its renderer without whole records.

        The central Kaper and Jurmann pages touch hundreds of Works, Sources and
        Contributions.  Copying every field of every related public record made
        those compatibility payloads nearly as large as the full tables, even
        though the Person renderer uses only a handful of fields for its work
        and evidence ledger.  Direct person Sources and portrait provenance stay
        complete; credit-only Sources retain the concise citation used beside a
        Work.  No canonical data is changed by this presentation projection.
        """
        contribution_fields = (
            "id",
            "role",
            "certainty",
            "workIds",
            "sourceIds",
        )
        work_fields = ("id", "title", "sortTitle", "year", "workType")
        event_fields = (
            "id",
            "title",
            "dateStart",
            "sortDate",
            "sortOrder",
            "displayDate",
            "period",
            "periods",
        )
        identity_fields = ("id", "variantName", "variantType", "publicNote")
        evidence_source_fields = (
            "id",
            "date",
            "shortCitation",
            "title",
            "reliability",
        )

        contributions = bundle["contributions"]
        evidence_source_ids = {
            source_id
            for contribution in contributions.values()
            if record_ids(contribution, "workIds")
            for source_id in record_ids(contribution, "sourceIds")
        }
        direct_source_ids = set(record_ids(person, "sourceIds")) - evidence_source_ids
        portrait_source_ids = {
            source_id
            for media in bundle["media"].values()
            for source_id in record_ids(media, "sourceIds")
        }
        full_source_ids = direct_source_ids | portrait_source_ids

        bundle["works"] = {
            record_id: selected_fields(record, work_fields)
            for record_id, record in bundle["works"].items()
        }
        bundle["timelineEvents"] = {
            record_id: selected_fields(record, event_fields)
            for record_id, record in bundle["timelineEvents"].items()
        }
        bundle["contributions"] = {
            record_id: selected_fields(
                record,
                contribution_fields
                + (("scopeNote",) if record.get("role") == "film_director" else ()),
            )
            for record_id, record in contributions.items()
        }
        bundle["personNameVariants"] = {
            record_id: selected_fields(record, identity_fields)
            for record_id, record in bundle["personNameVariants"].items()
        }

        compact_sources: dict[str, dict] = {}
        for record_id, source in bundle["sources"].items():
            if record_id in full_source_ids:
                compact_sources[record_id] = source
                continue
            compact = selected_fields(source, evidence_source_fields)
            if compact.get("shortCitation"):
                # The credit lists print the short citation; the title is only a fallback.
                compact.pop("title", None)
            elif not compact.get("title"):
                compact["fullCitation"] = source.get("fullCitation", "")
            compact_sources[record_id] = compact
        bundle["sources"] = compact_sources

        required_title_variant_ids = {
            variant_id
            for source_id in full_source_ids
            for variant_id in record_ids(bundle["sources"].get(source_id, {}), "titleVariantIds")
        }
        bundle["titleVariants"] = {
            record_id: record
            for record_id, record in bundle["titleVariants"].items()
            if record_id in required_title_variant_ids
        }

    def build(self, record_type: str, record_id: str) -> dict:
        table = RECORD_TYPES[record_type]
        root = self.indexes[table].get(record_id)
        if root is None:
            raise KeyError(f"Unknown {record_type} record: {record_id}")
        bundle = self.empty_bundle()
        self.add(bundle, table, [record_id])

        if record_type == "work":
            self.add_work_detail(bundle, root)
        elif record_type == "event":
            self.add(bundle, "people", record_ids(root, "personIds"))
            self.add(bundle, "works", record_ids(root, "workIds"))
            self.add(bundle, "places", record_ids(root, "placeIds"))
            self.add(bundle, "organizations", record_ids(root, "organizationIds"))
            self.add(bundle, "sources", record_ids(root, "sourceIds"))
            self.add_media_with_sources(bundle, record_ids(root, "mediaIds"))
        elif record_type == "place":
            self.add(bundle, "timelineEvents", record_ids(root, "timelineEventIds"))
            self.add(bundle, "people", record_ids(root, "personIds"))
            self.add(bundle, "sources", record_ids(root, "sourceIds"))
            self.add_media_with_sources(bundle, record_ids(root, "mediaIds"))
        elif record_type == "media":
            sources = self.add(bundle, "sources", record_ids(root, "sourceIds"))
            for source in sources:
                self.add(bundle, "people", record_ids(source, "personIds"))
            self.add(bundle, "works", record_ids(root, "workIds"))
            subtype_records = [
                *self.add(bundle, "songs", record_ids(root, "songIds")),
                *self.add(bundle, "otherWorks", record_ids(root, "otherWorkIds")),
            ]
            for subtype in subtype_records:
                self.add(bundle, "works", record_ids(subtype, "workIds"))
            self.add(bundle, "timelineEvents", record_ids(root, "timelineEventIds"))
            self.add(bundle, "places", record_ids(root, "placeIds"))
            self.add(bundle, "organizations", record_ids(root, "organizationIds"))
            self.add_gallery_members(bundle, root)
        elif record_type == "person":
            self.add(bundle, "works", record_ids(root, "workIds"))
            self.add(bundle, "timelineEvents", record_ids(root, "timelineEventIds"))
            # A person's own sourceIds are deliberately reserved for sources
            # linked directly to that person (authority, biography, portrait,
            # and comparable person-level documentation).  Evidence for an
            # individual credit belongs to the contribution instead.  Include
            # those contribution records and their sources in the compact page
            # payload so the public card can present the two kinds of evidence
            # separately without manufacturing person-to-source relations.
            contributions = self.add(
                bundle,
                "contributions",
                record_ids(root, "contributionIds"),
            )
            for contribution in contributions:
                self.add(bundle, "sources", record_ids(contribution, "sourceIds"))
            sources = self.add(bundle, "sources", record_ids(root, "sourceIds"))
            portrait_ids = [
                media_id
                for source in sources
                for media_id in record_ids(source, "mediaIds")
                if portrait_belongs_to(self.indexes["media"].get(media_id, {}), root, source)
            ]
            if not portrait_ids:
                portrait_ids = [
                    media_id
                    for source in sources
                    for media_id in record_ids(source, "mediaIds")
                    if group_portrait_names(self.indexes["media"].get(media_id, {}), root)
                ]
            self.add_media_with_sources(bundle, portrait_ids)
            self.add(bundle, "personNameVariants", record_ids(root, "nameVariantIds"))
            self.compact_person_relations(bundle, root)
        elif record_type == "organization":
            self.add(bundle, "works", record_ids(root, "workIds"))
            self.add(bundle, "timelineEvents", record_ids(root, "timelineEventIds"))
            self.add(bundle, "sources", record_ids(root, "sourceIds"))
            # A label and the company behind it are both organizations, so the
            # relation has to carry its own table.
            self.add(
                bundle,
                "organizations",
                [*record_ids(root, "parentOrganizationIds"), *record_ids(root, "imprintIds")],
            )
            # The evidence for an organization's part in a work sits on the
            # contribution, not on the organization, so the card cannot show it
            # unless those records and their sources travel with the payload.
            contributions = self.add(
                bundle, "contributions", record_ids(root, "contributionIds")
            )
            for contribution in contributions:
                self.add(bundle, "works", record_ids(contribution, "workIds"))
                self.add(bundle, "sources", record_ids(contribution, "sourceIds"))
        elif record_type == "source":
            self.add(bundle, "works", record_ids(root, "workIds"))
            self.add(bundle, "media", record_ids(root, "mediaIds"))
            self.add(bundle, "timelineEvents", record_ids(root, "timelineEventIds"))
            self.add(bundle, "places", record_ids(root, "placeIds"))
            self.add(bundle, "people", record_ids(root, "personIds"))
            self.add(bundle, "organizations", record_ids(root, "organizationIds"))
            # The credit statements a source underwrites are held on the
            # contributions, not on the source's own personIds.  Carry those
            # records, and the people and works they name, so the card can
            # present the attributions the source documents instead of only
            # the people linked to it directly.
            contributions = self.add(
                bundle,
                "contributions",
                record_ids(root, "contributionIds"),
            )
            for contribution in contributions:
                self.add(bundle, "people", record_ids(contribution, "personIds"))
                self.add(bundle, "works", record_ids(contribution, "workIds"))

        return {
            "schemaVersion": "1.0.0",
            "type": record_type,
            "id": record_id,
            "tables": {
                name: [records[key] for key in sorted(records)]
                for name, records in bundle.items()
            },
        }


def write_compact_json(path: Path, payload: dict) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n"
    path.write_text(text, encoding="utf-8")
    return len(text.encode("utf-8"))


def build_all(root: Path) -> dict:
    public_root = root / "data/public/v1"
    output_root = root / "data/site/records"
    report_path = root / "data/site/record-report.json"
    builder = RecordPayloadBuilder(public_root)
    if output_root.exists():
        shutil.rmtree(output_root)
    sizes = []
    counts = {}
    largest = {"type": "", "id": "", "bytes": 0}
    examples = {}

    for record_type, table in RECORD_TYPES.items():
        records = builder.tables[table]
        counts[record_type] = len(records)
        for record in records:
            payload = builder.build(record_type, record["id"])
            size = write_compact_json(output_root / record_type / f"{record['id']}.json", payload)
            sizes.append(size)
            if size > largest["bytes"]:
                largest = {"type": record_type, "id": record["id"], "bytes": size}
            if record["id"] in {"P009", "W-F004", "M081", "TE0004"}:
                examples[record["id"]] = size

    baseline = sum((public_root / filename).stat().st_size for filename in TABLE_FILES.values())
    ordered = sorted(sizes)
    report = {
        "schemaVersion": "1.0.0",
        "recordCount": len(sizes),
        "countsByType": counts,
        "baselineAllTablesBytes": baseline,
        "totalPayloadBytes": sum(sizes),
        "medianPayloadBytes": round(statistics.median(ordered)),
        "p95PayloadBytes": ordered[min(len(ordered) - 1, round(len(ordered) * 0.95))],
        "largestPayload": largest,
        "examples": examples,
    }
    write_compact_json(report_path, report)
    return report


def validate(root: Path) -> list[str]:
    public_root = root / "data/public/v1"
    output_root = root / "data/site/records"
    report_path = root / "data/site/record-report.json"
    errors = []
    if not report_path.is_file():
        return ["Missing record payload report"]
    report = read_json(report_path)
    builder = RecordPayloadBuilder(public_root)
    expected_paths = set()
    payload_sizes = []
    for record_type, table in RECORD_TYPES.items():
        records = builder.tables[table]
        for record in records:
            path = output_root / record_type / f"{record['id']}.json"
            expected_paths.add(path)
            if not path.is_file():
                errors.append(f"Missing record payload: {record_type}/{record['id']}")
                continue
            payload_sizes.append(path.stat().st_size)
            payload = read_json(path)
            if payload.get("type") != record_type or payload.get("id") != record["id"]:
                errors.append(f"Invalid record payload identity: {record_type}/{record['id']}")
            if set(payload.get("tables", {})) != set(TABLE_FILES):
                errors.append(f"Incomplete record payload tables: {record_type}/{record['id']}")
            if payload != builder.build(record_type, record["id"]):
                errors.append(f"Stale record payload: {record_type}/{record['id']}")
            if record_type == "person":
                payload_contribution_ids = {
                    item.get("id")
                    for item in payload.get("tables", {}).get("contributions", [])
                }
                expected_contribution_ids = set(record_ids(record, "contributionIds"))
                missing_contributions = expected_contribution_ids - payload_contribution_ids
                if missing_contributions:
                    errors.append(
                        f"Person payload omits contribution evidence: {record['id']} -> "
                        f"{', '.join(sorted(missing_contributions))}"
                    )
                payload_source_ids = {
                    item.get("id")
                    for item in payload.get("tables", {}).get("sources", [])
                }
                evidence_source_ids = {
                    source_id
                    for contribution_id in expected_contribution_ids
                    for source_id in record_ids(
                        builder.indexes["contributions"].get(contribution_id, {}),
                        "sourceIds",
                    )
                }
                missing_sources = evidence_source_ids - payload_source_ids
                if missing_sources:
                    errors.append(
                        f"Person payload omits credit sources: {record['id']} -> "
                        f"{', '.join(sorted(missing_sources))}"
                    )
    actual_paths = set(output_root.glob("*/*.json")) if output_root.is_dir() else set()
    for path in sorted(actual_paths - expected_paths):
        errors.append(f"Unexpected record payload: {path.relative_to(output_root)}")
    if report.get("recordCount") != len(expected_paths):
        errors.append("Record payload report count is stale")
    baseline = sum((public_root / filename).stat().st_size for filename in TABLE_FILES.values())
    if report.get("baselineAllTablesBytes") != baseline:
        errors.append("Record payload report baseline is stale")
    if report.get("totalPayloadBytes") != sum(payload_sizes):
        errors.append("Record payload report total is stale")
    if report.get("largestPayload", {}).get("bytes", 0) >= report.get("baselineAllTablesBytes", 0):
        errors.append("Largest record payload is not smaller than the all-table baseline")
    return errors


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--check", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    root = args.root.resolve()
    if args.check:
        errors = validate(root)
        print(json.dumps({"ok": not errors, "errors": errors}, ensure_ascii=False, indent=2))
        return 0 if not errors else 1
    report = build_all(root)
    print(json.dumps({"ok": True, **report}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

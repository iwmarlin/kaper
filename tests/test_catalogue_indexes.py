from __future__ import annotations

import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "data/public/v1"
INDEXES = ROOT / "data/site/indexes"

CONFIG = {
    "works": ("works.html", "work-results", "article", 36, "assets/site/works.js"),
    "people": ("people.html", "person-results", "article", 48, "assets/site/people.js"),
    "media": ("media.html", "media-results", "article", 27, "assets/site/gallery.js"),
    "sources": ("sources.html", "source-results", "article", 40, "assets/site/sources.js"),
}


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def node_binary() -> str | None:
    node = shutil.which("node")
    if node:
        return node
    bundled = Path.home() / ".cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node"
    return str(bundled) if bundled.is_file() else None


class CompactCatalogueIndexTests(unittest.TestCase):
    def test_each_index_is_complete_and_uses_the_public_schema_version(self) -> None:
        schema_version = read(PUBLIC / "manifest.json")["schemaVersion"]
        for name in CONFIG:
            with self.subTest(index=name):
                compact = read(INDEXES / f"{name}.json")
                canonical = read(PUBLIC / f"{name}.json")
                self.assertEqual(compact["schemaVersion"], schema_version)
                self.assertEqual(compact["count"], len(compact["records"]))
                self.assertEqual(
                    {record["id"] for record in compact["records"]},
                    {record["id"] for record in canonical["records"]},
                )

    def test_browse_scripts_load_one_compact_payload_not_relational_tables(self) -> None:
        for name, (_, _, _, _, script_name) in CONFIG.items():
            source = (ROOT / script_name).read_text(encoding="utf-8")
            with self.subTest(index=name):
                self.assertIn(f'loadSiteIndex("{name}")', source)
                self.assertNotIn("loadTables", source)

    def test_prerendered_first_results_are_present_in_the_html(self) -> None:
        for name, (page_name, target_id, element, limit, _) in CONFIG.items():
            text = (ROOT / page_name).read_text(encoding="utf-8")
            match = re.search(
                r"<!-- catalogue-prerender:start -->(.*?)<!-- catalogue-prerender:end -->",
                text,
                flags=re.DOTALL,
            )
            with self.subTest(index=name):
                self.assertIsNotNone(match)
                self.assertRegex(text, rf'<div[^>]+id="{target_id}"[^>]+data-prerendered="true"')
                block = match.group(1)
                self.assertEqual(block.count(f"<{element} "), limit)
                self.assertNotIn('class="loading"', block)

    def test_every_prerendered_count_keeps_its_own_closing_element(self) -> None:
        count_ids = {
            "works.html": "work-results-count",
            "people.html": "person-results-count",
            "media.html": "media-count",
            "sources.html": "source-results-count",
        }
        for page_name, element_id in count_ids.items():
            text = (ROOT / page_name).read_text(encoding="utf-8")
            with self.subTest(page=page_name):
                self.assertRegex(
                    text,
                    rf'<p[^>]+id="{element_id}"[^>]*>.*?</p>',
                    "a generated count must replace its contents without consuming its closing tag",
                )

    def test_compact_payloads_are_materially_smaller_than_previous_page_loads(self) -> None:
        old_loads = {
            "works": ("works.json", "people.json", "films.json", "songs.json", "other-works.json", "contributions.json", "title-variants.json"),
            "people": ("people.json", "works.json", "media.json", "sources.json", "timeline-events.json", "contributions.json", "person-name-variants.json"),
            "media": ("media.json", "sources.json"),
            "sources": ("sources.json",),
        }
        for name, filenames in old_loads.items():
            compact_size = (INDEXES / f"{name}.json").stat().st_size
            previous_size = sum((PUBLIC / filename).stat().st_size for filename in filenames)
            with self.subTest(index=name):
                self.assertLess(compact_size, previous_size * 0.7)

    def test_compact_indexes_keep_search_material_needed_for_browse_queries(self) -> None:
        works = {item["id"]: item for item in read(INDEXES / "works.json")["records"]}
        people = {item["id"]: item for item in read(INDEXES / "people.json")["records"]}
        sources = {item["id"]: item for item in read(INDEXES / "sources.json")["records"]}
        canonical_sources = {item["id"]: item for item in read(PUBLIC / "sources.json")["records"]}

        self.assertIn("Richard Tauber", works["W-S059"]["searchSupplement"])
        self.assertIn("Chwast", people["P009"]["searchSupplement"])

        # A source's short citation is not merely a display abbreviation: it
        # carries common research queries such as archive acronyms, catalogue
        # shorthands and shelfmarks. Every one must remain searchable after
        # replacing the full relational Sources payload with the compact index.
        for source_id, source in canonical_sources.items():
            short_citation = source.get("shortCitation")
            if short_citation:
                with self.subTest(source=source_id):
                    self.assertIn(short_citation, sources[source_id]["searchSupplement"])

    def test_work_rows_use_role_qualified_canonical_credits(self) -> None:
        works = {item["id"]: item for item in read(INDEXES / "works.json")["records"]}
        canonical_works = {item["id"]: item for item in read(PUBLIC / "works.json")["records"]}
        contributions = {
            item["id"]: item
            for item in read(PUBLIC / "contributions.json")["records"]
        }
        people = {item["id"]: item for item in read(PUBLIC / "people.json")["records"]}

        allowed = {
            "Film": {"film_director", "composer"},
            "Song": {"composer", "lyricist", "arranger"},
            "Other": {"composer", "lyricist", "arranger"},
        }
        for work_id, work in canonical_works.items():
            expected = []
            for contribution_id in work.get("contributionIds") or []:
                contribution = contributions[contribution_id]
                if contribution.get("role") not in allowed[work["workType"]]:
                    continue
                for person_id in contribution.get("personIds") or []:
                    entry = {
                        "role": contribution["role"],
                        "name": people[person_id]["displayName"],
                    }
                    certainty = contribution.get("certainty")
                    if certainty and certainty != "confirmed":
                        entry["certainty"] = certainty
                    if entry not in expected:
                        expected.append(entry)
            actual = [
                {"role": group["role"], **person}
                for group in works[work_id]["principalCredits"]
                for person in group["people"]
            ]
            with self.subTest(work=work_id):
                self.assertCountEqual(actual, expected)

        song_credits = {
            group["role"]: group["people"]
            for group in works["W-S152"]["principalCredits"]
        }
        self.assertEqual(
            [person["name"] for person in song_credits["composer"]],
            ["Bronisław Kaper", "Walter Jurmann"],
        )
        self.assertEqual(
            [person["name"] for person in song_credits["lyricist"]],
            ["Gus Kahn"],
        )
        self.assertNotIn("performer", song_credits)
        self.assertNotIn("publisher", song_credits)

        qualified = {
            group["role"]: group["people"]
            for group in works["W-F015"]["principalCredits"]
        }
        probable = next(
            person
            for person in qualified["composer"]
            if person["name"] == "Bronisław Kaper"
        )
        self.assertEqual(probable["certainty"], "probable")

    def test_people_rows_carry_exact_documentation_counts(self) -> None:
        people = {item["id"]: item for item in read(INDEXES / "people.json")["records"]}
        canonical = {item["id"]: item for item in read(PUBLIC / "people.json")["records"]}
        work_ids = {item["id"] for item in read(PUBLIC / "works.json")["records"]}
        event_ids = {item["id"] for item in read(PUBLIC / "timeline-events.json")["records"]}
        for person_id, person in canonical.items():
            with self.subTest(person=person_id):
                expected_works = len([
                    work_id
                    for work_id in person.get("workIds") or []
                    if work_id in work_ids
                ])
                expected_events = len([
                    event_id
                    for event_id in person.get("timelineEventIds") or []
                    if event_id in event_ids
                ])
                self.assertEqual(people[person_id]["workCount"], expected_works)
                self.assertEqual(people[person_id]["timelineEventCount"], expected_events)

    def test_people_context_rail_contains_all_period_badges(self) -> None:
        """The Kaper row is the only one spanning all three periods.

        Its right-hand rail used to be narrower than its non-wrapping badges,
        so HOLLYWOOD crossed the card border on desktop. Keep both parts of the
        layout contract: enough room for the normal three-badge line and a
        wrapping fallback for zoom, font substitution and future labels.
        """
        styles = (ROOT / "assets/site/styles.css").read_text(encoding="utf-8")
        person_row = re.search(r"\.person-row \{(.*?)\n\}", styles, re.DOTALL)
        context = re.search(r"\.person-row__context \{(.*?)\n\}", styles, re.DOTALL)
        periods = re.search(r"\.person-row__period \{(.*?)\n\}", styles, re.DOTALL)

        self.assertIsNotNone(person_row)
        self.assertIsNotNone(context)
        self.assertIsNotNone(periods)
        self.assertIn(
            "grid-template-columns: 3rem minmax(0, 1fr) 17.5rem",
            person_row.group(1),
        )
        self.assertIn("width: 100%", context.group(1))
        self.assertIn("width: 100%", periods.group(1))
        self.assertIn("flex-wrap: wrap", periods.group(1))
        self.assertNotIn("flex-wrap: nowrap", periods.group(1))

    def test_hero_does_not_duplicate_dynamic_result_totals(self) -> None:
        for page_name in ("works.html", "people.html", "media.html", "sources.html"):
            with self.subTest(page=page_name):
                text = (ROOT / page_name).read_text(encoding="utf-8")
                hero = re.search(r'<section class="page-hero.*?</section>', text, re.DOTALL)
                self.assertIsNotNone(hero)
                self.assertNotIn("documented people", hero.group(0))
                self.assertNotIn("documented sources", hero.group(0))

    def test_prerendered_rows_expose_the_same_context_without_javascript(self) -> None:
        works_page = (ROOT / "works.html").read_text(encoding="utf-8")
        people_page = (ROOT / "people.html").read_text(encoding="utf-8")
        self.assertIn('class="work-row__credits"', works_page)
        self.assertIn("Music: Bronisław Kaper", works_page)
        self.assertIn('class="person-row__documentation"', people_page)
        self.assertIn("2 documented works", people_page)
        # People without works carry this label. Whether one of them stands among the
        # prerendered rows depends on the alphabet.
        without_works = {
            item["id"] for item in read(PUBLIC / "people.json")["records"] if not item.get("workIds")
        }
        prerendered = set(re.findall(r"records/person/(P\d+)/", people_page))
        self.assertTrue(prerendered)
        if prerendered & without_works:
            self.assertIn("Documented in the timeline", people_page)
        self.assertIn(
            "Documented in the timeline",
            (ROOT / "assets/site/catalogue-results.js").read_text(encoding="utf-8"),
        )
        self.assertNotIn("0 documented works", people_page)

    def test_the_media_page_opens_with_every_kind_of_material(self) -> None:
        records = read(INDEXES / "media.json")["records"]
        script = (ROOT / "assets/site/catalogue-results.js").read_text(encoding="utf-8")
        block = script.split("export const MEDIA_GROUPS = [", 1)[1].split("\n];", 1)[0]
        groups = dict(zip(
            re.findall(r'key: "(\w+)"', block),
            [re.findall(r'"(M\d+)"', shown) for shown in re.findall(r"shown: \[(.*?)\]", block)],
            strict=True,
        ))
        self.assertEqual(list(groups), list(dict.fromkeys(item["group"] for item in records)))
        by_id = {item["id"]: item for item in records}
        page = (ROOT / "media.html").read_text(encoding="utf-8")
        self.assertIn(f"<strong>{len(records)}</strong> items", page)
        for key, shown in groups.items():
            with self.subTest(group=key):
                total = sum(item["group"] == key for item in records)
                self.assertIn(f'href="media.html?kind={key}"', page)
                self.assertIn(f">See all {total}</a>", page)
                self.assertIn(f'<span class="media-index__count">{total}</span>', page)
                self.assertEqual(len(shown), 3)
                for media_id in shown:
                    self.assertEqual(by_id[media_id]["group"], key)
                    self.assertNotIn(by_id[media_id]["rightsStatus"], {"restricted", "copyright_undetermined", "mixed_rights"})
                    self.assertIn(f'data-media-id="{media_id}"', page)

    def test_recordings_and_films_stand_in_rows(self) -> None:
        """A row names the year of the work and where its link leads."""
        page = (ROOT / "media.html").read_text(encoding="utf-8")
        script = (ROOT / "assets/site/catalogue-results.js").read_text(encoding="utf-8")
        hosts = set(re.findall(r'^  "([^"]+)": "(?:on|at) ', script, re.MULTILINE))
        items = {item["id"]: item for item in read(INDEXES / "media.json")["records"]}
        for item in items.values():
            if item["group"] in {"recordings", "video"} and item.get("externalUrl"):
                with self.subTest(media=item["id"]):
                    self.assertIn(item["externalUrl"].split("/")[2], hosts)
        self.assertEqual(page.count('class="media-row"'), 6)
        self.assertNotIn("media-preview--external", page)
        # The film gives the year of an excerpt, the song that of a disc.
        self.assertEqual(items["M029"]["year"], 1938)
        self.assertEqual(items["M396"]["year"], 1937)
        self.assertNotIn("year", items["M023"])

    def test_media_run_by_date_and_people_by_surname(self) -> None:
        records = read(INDEXES / "media.json")["records"]

        def ids(group: str) -> list[str]:
            return [item["id"] for item in records if item["group"] == group]

        press = ids("press")
        order = [press.index(key) for key in ("M083", "M085", "M101", "M100", "M062", "M210", "M202", "M525")]
        self.assertEqual(order, sorted(order))
        people = ids("people")
        order = [people.index(key) for key in ("M254", "M489", "M515", "M153", "M239", "M248")]
        self.assertEqual(order, sorted(order), "Śmidowicz stands under S")
        self.assertEqual(ids("kaper")[:2], ["M048", "M135"])


if __name__ == "__main__":
    unittest.main()


class StaticPlaceCountTests(unittest.TestCase):
    """The map explorer rewrites its two counts when it loads. If the page was
    written with a stale number, the reader watches it change on arrival."""

    def test_the_map_page_states_the_current_number_of_places(self):
        places = read(ROOT / "data/public/v1/places.json")["records"]
        text = (ROOT / "map.html").read_text(encoding="utf-8")
        for element_id in ("map-total", "place-count"):
            match = re.search(rf'id="{element_id}"[^>]*>([^<]*)<', text)
            self.assertIsNotNone(match, element_id)
            self.assertEqual(match.group(1), str(len(places)), element_id)

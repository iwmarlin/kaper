from __future__ import annotations

import json
import shutil
import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CORE = (ROOT / "assets/site/core.js").as_uri()


def run_module(script: str) -> dict:
    node = shutil.which("node")
    if not node:
        raise unittest.SkipTest("Node.js is required to exercise the browse index")
    result = subprocess.run(
        [node, "--input-type=module", "--eval", script],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(result.stdout)


class QueryReadingTests(unittest.TestCase):
    def read(self, query: str) -> dict:
        return run_module(f"""
          import {{ readQuery }} from {json.dumps((ROOT / "assets/site/search.js").as_uri())};
          const texts = ["a night at the opera 1935", "san francisco 1936", "du bist mein", "opera ball", "bist du es", "francis"];
          const reading = readQuery(texts, {json.dumps(query)});
          process.stdout.write(JSON.stringify({{
            found: texts.filter(reading.matches), corrected: reading.corrected,
          }}));
        """)

    def test_the_words_as_typed_come_first(self) -> None:
        self.assertEqual(self.read("du bist"), {"found": ["du bist mein"], "corrected": ""})

    def test_separate_words_are_found_when_the_phrase_is_not(self) -> None:
        self.assertEqual(self.read("night opera")["found"], ["a night at the opera 1935"])

    def test_one_wrong_letter_is_forgiven_and_named(self) -> None:
        for typed in ("san franciso", "San Francicso", "san franzisco"):
            with self.subTest(typed=typed):
                self.assertEqual(
                    self.read(typed), {"found": ["san francisco 1936"], "corrected": "san francisco"}
                )

    def test_years_and_unknown_words_are_not_guessed(self) -> None:
        for typed in ("19355", "chopin", "night chopin"):
            with self.subTest(typed=typed):
                self.assertEqual(self.read(typed), {"found": [], "corrected": ""})


class SearchNormalizationTests(unittest.TestCase):
    def test_punctuation_and_diacritics_do_not_hide_a_record(self) -> None:
        payload = run_module(f"""
          import {{ normalizeSearch, indexText }} from {json.dumps(CORE)};
          process.stdout.write(JSON.stringify({{
            comma: normalizeSearch("Così, cosa"),
            apostrophe: normalizeSearch("All God’s Chillun Got Rhythm"),
            guillemets: normalizeSearch("Quand les jeunes filles disent « non »"),
            sharpS: indexText("Vergißmeinnicht"),
            umlaut: indexText("Mühlhardt"),
            plain: indexText("Balalaika"),
            polish: normalizeSearch("Andrzej Włast"),
            polishTyped: normalizeSearch("wlast"),
            french: normalizeSearch("Le Valet de cœur"),
          }}));
        """)

        self.assertEqual(payload["comma"], "cosi cosa")
        self.assertEqual(payload["apostrophe"], "all gods chillun got rhythm")
        self.assertEqual(payload["guillemets"], "quand les jeunes filles disent non")
        # The index carries both spellings; a reader may type either.
        self.assertIn("vergissmeinnicht", payload["sharpS"])
        self.assertIn("vergißmeinnicht", payload["sharpS"])
        self.assertIn("muehlhardt", payload["umlaut"])
        self.assertEqual(payload["plain"], "balalaika")
        # ł and œ do not decompose; a reader without the key types l and oe.
        self.assertEqual(payload["polish"], "andrzej wlast")
        self.assertIn(payload["polishTyped"], payload["polish"])
        self.assertEqual(payload["french"], "le valet de coeur")

    def test_every_listing_indexes_both_german_spellings(self) -> None:
        fields = (ROOT / "assets/site/search.js").read_text(encoding="utf-8")
        for name, listing in (
            ("works.js", "works"),
            ("people.js", "people"),
            ("sources.js", "sources"),
            ("gallery.js", "media"),
            ("timeline-20260714.js", "timeline"),
        ):
            text = (ROOT / "assets/site" / name).read_text(encoding="utf-8")
            with self.subTest(script=name):
                self.assertIn(f"_search: LIST_SEARCH_TEXT.{listing}(", text)
                self.assertRegex(fields, rf"\n  {listing}: \(\w+\) => indexText\(\[")

    def test_every_listing_answers_to_a_record_identifier(self) -> None:
        """The citation page tells readers that every record has one."""
        fields = (ROOT / "assets/site/search.js").read_text(encoding="utf-8")
        for field in ("work.id", "person.id", "source.id", "item.id", "event.id"):
            with self.subTest(field=field):
                self.assertRegex(fields, rf"indexText\(\[\s*{field},")
        places = (ROOT / "assets/site/map-explorer-20260714.js").read_text(encoding="utf-8")
        self.assertIn("place.id", places.split("indexText([", 1)[1].split("]", 1)[0])

    def test_the_map_knows_a_city_by_its_other_names(self) -> None:
        text = (ROOT / "assets/site/map-explorer-20260714.js").read_text(encoding="utf-8")
        cities = {
            place.get("city")
            for place in json.loads((ROOT / "data/public/v1/places.json").read_text(encoding="utf-8"))["records"]
        }
        block = text.split("CITY_NAMES_ELSEWHERE = Object.freeze({", 1)[1].split("});", 1)[0]
        named = {line.split(":", 1)[0].strip().strip('"') for line in block.splitlines() if ":" in line}
        self.assertTrue(named)
        self.assertLessEqual(named, cities)
        self.assertIn("CITY_NAMES_ELSEWHERE[place.city]", text)


class WorkSearchIndexTests(unittest.TestCase):
    """The Works index answers for the record as the reader sees it."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.payload = run_module(f"""
          import fs from "node:fs";
          import {{ workSearchText, normalizeSearch, indexById }} from {json.dumps(CORE)};
          const read = (file) => JSON.parse(fs.readFileSync(`data/public/v1/${{file}}`, "utf8")).records;
          const works = read("works.json").filter((work) => work.displayOnSite !== false);
          const subtypeByWorkId = new Map();
          for (const subtype of [...read("films.json"), ...read("songs.json"), ...read("other-works.json")]) {{
            for (const id of subtype.workIds || []) subtypeByWorkId.set(id, subtype);
          }}
          const lookup = {{
            peopleById: indexById(read("people.json")),
            contributionsById: indexById(read("contributions.json")),
            titleVariantsById: indexById(read("title-variants.json")),
            organizationsById: indexById(read("organizations.json")),
            subtypeByWorkId,
          }};
          const index = works.map((work) => ({{ id: work.id, text: workSearchText(work, lookup) }}));
          const hits = (query) => index
            .filter((entry) => entry.text.includes(normalizeSearch(query)))
            .map((entry) => entry.id);
          process.stdout.write(JSON.stringify({{
            performer: hits("Richard Tauber"),
            printedPseudonym: hits("Fred Lustig"),
            titleVariant: hits("Love Is a Fairy Tale"),
            exportTitle: hits("Moonlight at Sanssouci"),
            punctuatedTitle: hits("cosi cosa"),
            filmCompany: hits("Metro-Goldwyn"),
            recordLabel: hits("Odeon"),
            sheetPublisher: hits("Alrobi"),
            holdingArchive: hits("American Heritage Center"),
            total: works.length,
          }}));
        """)

    def test_performing_credits_are_searchable(self) -> None:
        self.assertIn("W-S059", self.payload["performer"])

    def test_recording_only_name_is_not_indexed_as_a_work_credit(self) -> None:
        self.assertEqual(self.payload["printedPseudonym"], [])

    def test_recorded_title_variants_are_searchable(self) -> None:
        self.assertEqual(self.payload["titleVariant"], ["W-S059"])
        self.assertEqual(self.payload["exportTitle"], ["W-S047"])

    def test_punctuation_in_a_title_does_not_block_the_query(self) -> None:
        self.assertIn("W-S118", self.payload["punctuatedTitle"])

    def test_a_company_finds_the_works_that_credit_it(self) -> None:
        """Publishers, labels and studios are credited on the record itself."""
        self.assertIn("W-F036", self.payload["filmCompany"])
        for name in ("filmCompany", "recordLabel", "sheetPublisher"):
            with self.subTest(company=name):
                self.assertTrue(self.payload[name])
                # No house may stand for so much of the catalogue that its
                # name stops being a useful search.
                self.assertLess(len(self.payload[name]), self.payload["total"] / 4)

    def test_an_archive_that_holds_a_manuscript_does_not_answer(self) -> None:
        self.assertEqual(self.payload["holdingArchive"], [])

    def test_the_built_index_follows_the_same_rule(self) -> None:
        index = json.loads((ROOT / "data/site/indexes/works.json").read_text(encoding="utf-8"))["records"]
        for query, key in (
            ("Metro-Goldwyn", "filmCompany"),
            ("Odeon", "recordLabel"),
            ("Alrobi", "sheetPublisher"),
            ("American Heritage Center", "holdingArchive"),
        ):
            with self.subTest(company=query):
                found = [item["id"] for item in index if query.lower() in item["searchSupplement"].lower()]
                self.assertEqual(sorted(found), sorted(self.payload[key]))


if __name__ == "__main__":
    unittest.main()

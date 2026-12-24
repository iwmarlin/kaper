import json
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

# Every entry opens on its page. Each was placed on its scan by two signals
# that agree — its title, and its registration number or its entry number
# with the neighbouring entry numbers on the same scan — and the weaker
# matches were read on the page image.


class CopyrightCataloguePageLinkTests(unittest.TestCase):
    """A Catalog of Copyright Entries volume runs to well over a thousand
    pages. A citation that names the entry and links the volume leaves the
    reader to search it; each entry now opens on its page."""

    @classmethod
    def setUpClass(cls):
        sources = json.loads(
            (ROOT / "data/public/v1/sources.json").read_text(encoding="utf-8")
        )["records"]
        cls.cce = [
            s for s in sources
            if "archive.org/details/catalogofcopyrig" in (s.get("primaryUrl") or "")
        ]

    def test_every_entry_opens_on_its_page(self):
        self.assertEqual(len(self.cce), 125)
        for source in self.cce:
            with self.subTest(source=source["id"]):
                self.assertRegex(source["primaryUrl"], r"/page/n?\d+")

    def test_the_registration_numbers_read_on_the_scans_are_recorded(self):
        by_id = {s["id"]: s for s in self.cce}
        for source_id, number in (("SRC0257", "E unp. 136678"), ("SRC0259", "E unp. 137471")):
            with self.subTest(source=source_id):
                source = by_id[source_id]
                self.assertIn(number, source["fullCitation"])
                self.assertIn(number, [i["value"] for i in source.get("identifiers") or []])

    def test_figures_the_text_layer_misread_stay_as_the_printed_page_has_them(self):
        """The text layer of the scans confuses 3 with 8. These were read on
        the page images."""
        by_id = {s["id"]: s for s in self.cce}
        for source_id, printed in (
            ("SRC0254", "E unp. 133412"), ("SRC0270", "entry no. 18409"),
            ("SRC0271", "Sept. 13, 1937"), ("SRC0276", "Aug. 23, 1937"),
            ("SRC0311", "E pub. 52308"), ("SRC0465", "E for. 10343"),
            ("SRC0467", "July 23, 1930"), ("SRC0473", "E for. 15343"),
            ("SRC0872", "E for. 22553"), ("SRC0986", "E for. 24182"),
            ("SRC0987", "E for. 31725"), ("SRC1038", "Dec. 8, 1930"),
            ("SRC1050", "May 13, 1932"), ("SRC1065", "E for. 43973"),
        ):
            with self.subTest(source=source_id):
                source = by_id[source_id]
                self.assertIn(printed, source["fullCitation"])
                if printed.startswith("E "):
                    self.assertEqual([i["value"] for i in source["identifiers"]], [printed])

    def test_scan_index_links_name_the_volume_they_were_found_in(self):
        for source in self.cce:
            match = re.search(r"details/(catalogofcopyrig\w+)/page/n\d+", source["primaryUrl"])
            if match:
                with self.subTest(source=source["id"]):
                    self.assertTrue(match.group(1).endswith("libr"))


class WarsawPlateNumbersAndPrintedNamesTests(unittest.TestCase):
    """The covers and music pages print Br. Aspera (Altschuler, 1926) and
    B. Aspera (Gebethner i Wolff, 1927); none of them spells out Bruno."""

    def test_editions_are_cited_as_printed(self):
        def table(name):
            path = ROOT / "data/public/v1" / f"{name}.json"
            return {r["id"]: r for r in json.loads(path.read_text(encoding="utf-8"))["records"]}
        sources, credits = table("sources"), table("contributions")
        self.assertIn("Plate no. G. 6593 W.", sources["SRC0055"]["fullCitation"])
        self.assertIn("Plate no. G 6607 W.", sources["SRC0053"]["fullCitation"])
        for song, printed in (("S001", "Br. Asper"), ("S002", "Br. Asper"), ("S003", "Br. Asper"),
                              ("S005", "B. Asper"), ("S006", "B. Asper")):
            with self.subTest(song=song):
                self.assertEqual(credits[f"CON-{song}-C-P009"]["nameAsPrinted"], printed)


class StatementsReadFromTheScansTests(unittest.TestCase):
    """Dates and credits that the reproduced documents themselves print."""

    def test_documents_are_described_as_they_read(self):
        def table(name):
            path = ROOT / "data/public/v1" / f"{name}.json"
            return {r["id"]: r for r in json.loads(path.read_text(encoding="utf-8"))["records"]}
        sources, events, media = table("sources"), table("timeline-events"), table("media")
        self.assertEqual(sources["SRC0037"]["date"], "1936-01-02")
        self.assertEqual(sources["SRC0082"]["date"], "1925-06-10")
        self.assertIn("to 29 October 1935", events["TE0036"]["longDescription"])
        self.assertIn("three months later", events["TE0036"]["longDescription"])
        self.assertIn("new extended-term contracts", media["M210"]["publicCaption"])
        self.assertIn("Henri Manuel", media["M263"]["publicCreditLine"])
        self.assertIn("cinéma de la Restauration", sources["SRC0084"]["title"])

    def test_issue_dates_are_not_taken_for_dates_of_events(self):
        def table(name):
            path = ROOT / "data/public/v1" / f"{name}.json"
            return {r["id"]: r for r in json.loads(path.read_text(encoding="utf-8"))["records"]}
        sources, events = table("sources"), table("timeline-events")
        self.assertEqual(sources["SRC0370"]["date"], "1934-02-17")
        self.assertIn("does not give the day", events["TE0032"]["longDescription"])
        self.assertEqual(sources["SRC0451"]["date"], "1933")
        self.assertIn("no. 94", sources["SRC0451"]["fullCitation"])

    def test_the_hotel_in_new_york_rests_on_the_press_of_the_day(self):
        path = ROOT / "data/public/v1/places.json"
        places = {r["id"]: r for r in json.loads(path.read_text(encoding="utf-8"))["records"]}
        self.assertIn("SRC0550", places["PL045"]["sourceIds"])
        self.assertIn("“at the Edison”", places["PL045"]["publicNote"])

    def test_birthright_carries_the_year_its_own_source_gives(self):
        for table, record_id in (("works", "W-F051"), ("films", "F051")):
            path = ROOT / "data/public/v1" / f"{table}.json"
            records = {r["id"]: r for r in json.loads(path.read_text(encoding="utf-8"))["records"]}
            with self.subTest(table=table):
                self.assertEqual(records[record_id]["year"], 1938)

    def test_songs_found_through_the_volume_indexes_cite_their_entries(self):
        def table(name):
            path = ROOT / "data/public/v1" / f"{name}.json"
            return {r["id"]: r for r in json.loads(path.read_text(encoding="utf-8"))["records"]}
        sources, works, credits = table("sources"), table("works"), table("contributions")
        new = [f"SRC{number}" for number in range(1039, 1071)]
        for source_id in new:
            with self.subTest(source=source_id):
                source = sources[source_id]
                number = re.search(r"no\. (\d+)", source["shortCitation"]).group(1)
                self.assertIn(f"entry no. {number}: “", source["fullCitation"])
                self.assertIn(source["identifiers"][0]["value"], source["fullCitation"])
                for work_id in source["workIds"]:
                    self.assertIn(source_id, works[work_id]["sourceIds"])
                for credit_id in source["contributionIds"]:
                    self.assertIn(source_id, credits[credit_id]["sourceIds"])

    def test_marischka_is_an_author_of_ninon_by_the_entry_of_1933(self):
        path = ROOT / "data/public/v1/contributions.json"
        credits = {r["id"]: r for r in json.loads(path.read_text(encoding="utf-8"))["records"]}
        credit = credits["CON-S076-L-P017"]
        self.assertEqual((credit["certainty"], credit["sourceIds"]), ("confirmed", ["SRC0373", "SRC1064"]))

    def test_kaper_is_a_probable_author_of_the_words_of_the_birthday_song(self):
        path = ROOT / "data/public/v1/contributions.json"
        credits = {r["id"]: r for r in json.loads(path.read_text(encoding="utf-8"))["records"]}
        credit = credits["CON-S026-L-P009"]
        self.assertEqual((credit["role"], credit["certainty"], credit["sourceIds"]),
                         ("lyricist", "probable", ["SRC0292", "SRC0465"]))
        self.assertEqual(credits["CON-S026-L-P020"]["certainty"], "confirmed")


if __name__ == "__main__":
    unittest.main()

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
        self.assertEqual(len(self.cce), 93)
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


if __name__ == "__main__":
    unittest.main()

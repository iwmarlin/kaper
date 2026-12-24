from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "data/public/v1"
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from filmographic_sources import expected_imdb_source_type, source_hostname, normalize_filmographic_source  # noqa: E402


def records(filename: str) -> list[dict]:
    return json.loads((PUBLIC / filename).read_text(encoding="utf-8"))["records"]


class ImdbSourceTests(unittest.TestCase):
    def test_imdb_images_do_not_credit_database_contributors_as_artists(self) -> None:
        ids = ("SRC0338", "SRC0421", "SRC0422", "SRC0425", "SRC0426", "SRC0446", "SRC0447", "SRC0450")
        for source_id in ids:
            with self.subTest(source=source_id):
                source = self.sources[source_id]
                self.assertNotIn("creator", source)
                legacy = dict(source, creator="IMDb contributors")
                normalize_filmographic_source(legacy)
                self.assertNotIn("creator", legacy)
                self.assertEqual(legacy["repository"], "IMDb")

    def test_imdb_normalizer_preserves_independently_documented_image_creator(self) -> None:
        source = dict(self.sources["SRC0421"], creator="Documented poster artist")
        normalize_filmographic_source(source)
        self.assertEqual(source["creator"], "Documented poster artist")

    @classmethod
    def setUpClass(cls) -> None:
        cls.sources = {record["id"]: record for record in records("sources.json")}
        cls.media = {record["id"]: record for record in records("media.json")}
        cls.organizations = {
            record["id"]: record for record in records("organizations.json")
        }

    def test_imdb_page_kind_determines_source_type(self) -> None:
        imdb_sources = [
            source
            for source in self.sources.values()
            if source_hostname(source) in {"imdb.com", "www.imdb.com"}
        ]
        self.assertTrue(imdb_sources, "the IMDb-specific rules inspected no sources")
        for source in imdb_sources:
            self.assertEqual(
                expected_imdb_source_type(source),
                source.get("sourceType"),
                source["id"],
            )
            self.assertEqual("IMDb", source.get("repository"), source["id"])
            self.assertIn("ORG092", source.get("organizationIds") or [], source["id"])
            self.assertTrue(source.get("accessDate"), source["id"])

    def test_imdb_organization_contains_only_imdb_primary_records(self) -> None:
        linked_ids = self.organizations["ORG092"].get("sourceIds") or []
        for source_id in linked_ids:
            self.assertIn(source_id, self.sources)
            self.assertIn(
                source_hostname(self.sources[source_id]),
                {"imdb.com", "www.imdb.com"},
                source_id,
            )

    def test_obsolete_duplicate_image_sources_are_absent(self) -> None:
        for source_id in ("SRC0340", "SRC0342", "SRC0343"):
            self.assertNotIn(source_id, self.sources)

    def test_kind_lady_image_source_is_restored(self) -> None:
        source = self.sources["SRC0339"]
        medium = self.media["M145"]
        url = "https://www.imdb.com/title/tt0027845/mediaviewer/rm695734272/"
        self.assertEqual(url, source["primaryUrl"])
        self.assertEqual(url, medium["externalUrl"])
        self.assertIn("M145", source["mediaIds"])
        self.assertIn("SRC0339", medium["sourceIds"])
        self.assertIn("SRC0339", self.organizations["ORG092"]["sourceIds"])
        self.assertEqual("restricted", medium["rightsStatus"])

    def test_shot_at_dawn_medium_uses_its_direct_ucla_source(self) -> None:
        self.assertEqual(["SRC0166"], self.media["M151"].get("sourceIds"))
        self.assertIn("M151", self.sources["SRC0166"].get("mediaIds") or [])
        self.assertNotIn("mediaIds", self.sources["SRC0516"])

    def test_wikipedia_file_page_programme_covers_are_restricted(self) -> None:
        expected_sources = {
            "M077": "SRC0414",
            "M149": "SRC0413",
            "M164": "SRC0403",
            "M167": "SRC0412",
        }
        for media_id, source_id in expected_sources.items():
            medium = self.media[media_id]
            self.assertEqual("restricted", medium.get("rightsStatus"), media_id)
            self.assertEqual("detail_only", medium.get("galleryStatus"), media_id)
            self.assertEqual([source_id], medium.get("sourceIds"), media_id)
            self.assertEqual(
                "image_or_photograph",
                self.sources[source_id].get("sourceType"),
                source_id,
            )
            self.assertEqual(["ORG090"], self.sources[source_id].get("organizationIds"))

    def test_database_dates_are_those_the_databases_give(self):
        """Compared on 24 December 2026: filmportal.de has Le chant du destin as
        an Austrian film of 1933, and IMDb has Seitensprünge under 1931."""
        self.assertEqual(self.sources["SRC0136"]["date"], "1933")
        self.assertEqual(self.sources["SRC0426"]["date"], "1931")
        self.assertIn("“Hi-De-Ho”", self.sources["SRC0149"]["researchNote"])

    def test_swedish_discs_are_cited_as_discogs_names_them(self):
        """Read on the Discogs pages on 24 December 2026."""
        vernons = self.sources["SRC0990"]
        self.assertTrue(vernons["fullCitation"].startswith("Vernons Orkester, vocals by Olle Björling."))
        self.assertIn("issued in December 1933", vernons["fullCitation"])
        self.assertIn("vocals by Sten Aller", self.sources["SRC0989"]["fullCitation"])

    def test_gema_entries_carry_the_codes_read_in_december(self):
        for source_id, iswc in (("SRC0292", "T-801.251.894-5"), ("SRC0293", "T-801.249.860-2"),
                                ("SRC0294", "T-800.202.646-3"), ("SRC0295", "T-802.476.776-9")):
            with self.subTest(source=source_id):
                self.assertIn(iswc, self.sources[source_id]["fullCitation"])
        self.assertIn("Be 10225 for", self.sources["SRC0700"]["researchNote"])

    def test_washington_press_items_give_the_printed_page(self):
        for source_id, title, page in (("SRC0049", "“Studies Music.”", "13 July 1937, p. 22."),
                                       ("SRC0050", "“Song Assignment.”", "4 July 1937, part 4, p. F-4."),
                                       ("SRC0052", "Ed Sullivan, “Hollywood", "31 October 1938, p. 14.")):
            with self.subTest(source=source_id):
                citation = self.sources[source_id]["fullCitation"]
                self.assertTrue(citation.startswith(title))
                self.assertIn(page, citation)

    def test_stabikat_shelfmarks_and_the_other_side_of_the_monosson_disc(self):
        for source_id, shelfmark in (("SRC0505", "DMS 213056-11;"), ("SRC0508", "DMS 213056-9;"),
                                     ("SRC0509", "DMS 213056-7;"), ("SRC0510", "DMS 213056-6;")):
            with self.subTest(source=source_id):
                self.assertIn(shelfmark, self.sources[source_id]["fullCitation"])
        self.assertIn("1826706089", self.sources["SRC0003"]["researchNote"])
        self.assertIn("Paul Mann and Stephan Weiss", self.sources["SRC0700"]["researchNote"])
        self.assertIn("15 August 1932", self.sources["SRC0807"]["researchNote"])

    def test_printed_music_in_berlin_is_cited_by_record_number(self):
        added = [self.sources[f"SRC{n}"] for n in range(1071, 1096)]
        for source in added:
            with self.subTest(source=source["id"]):
                number = source["primaryUrl"].rsplit("/", 1)[1]
                self.assertIn(f"StabiKat, record no. {number}.", source["fullCitation"])
                self.assertIn("ORG065", source["organizationIds"])
                self.assertTrue(source["contributionIds"])
        urls = [s["primaryUrl"] for s in self.sources.values() if "stabikat.de/Record/" in s.get("primaryUrl", "")]
        self.assertEqual(len(urls), len(set(urls)))

    def test_the_two_marriage_films_share_the_authors_of_the_play(self):
        self.assertIn("Causa Kaiser", self.sources["SRC0161"]["researchNote"])
        self.assertIn("Film-Kurier, no. 17, 20 January 1932", self.sources["SRC0165"]["researchNote"])

    def test_afi_supports_only_the_credits_it_gives(self):
        # Kaper's AFI filmography lists Last of the Pagans, but neither of the other two films.
        self.assertIn("CON-F035-C-P009", self.sources["SRC0402"]["contributionIds"])
        for source_id, credit in (("SRC0480", "CON-F044-C-P009"), ("SRC0480", "CON-F044-C-P077"), ("SRC0167", "CON-F032-C-P009")):
            with self.subTest(credit=credit):
                self.assertNotIn(credit, self.sources[source_id]["contributionIds"])

    def test_voyage_de_noces_companies_rest_on_unifrance_not_filmportal(self):
        for credit in ("CON-F016-PC-ORG016", "CON-F016-PC-ORG024"):
            with self.subTest(credit=credit):
                self.assertIn(credit, self.sources["SRC0452"]["contributionIds"])
                self.assertNotIn(credit, self.sources["SRC0127"]["contributionIds"])

    def test_press_of_the_time_confirms_one_french_version(self):
        relations = {r["id"]: r for r in json.loads((ROOT / "data/public/v1/work-relations.json").read_text())["records"]}
        self.assertIn("in twee versies Duitsch en Fransch", self.sources["SRC1096"]["researchNote"])
        self.assertEqual(relations["REL0133"]["certainty"], "confirmed")
        self.assertIn("SRC1096", relations["REL0133"]["sourceIds"])
        self.assertIn("SRC1099", relations["REL0129"]["sourceIds"])
        for relation_id in ("REL0127", "REL0129", "REL0130", "REL0131", "REL0132"):
            with self.subTest(relation=relation_id):
                self.assertEqual(relations[relation_id]["certainty"], "probable")


if __name__ == "__main__":
    unittest.main()

"""A group portrait serves each sitter it names, but never displaces a portrait of one's own."""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build_catalogue_indexes import portrait_for


def records(filename):
    return {r["id"]: r for r in json.loads((ROOT / "data/public/v1" / filename).read_text(encoding="utf-8"))["records"]}


def page_media(person_id):
    path = ROOT / "data/site/records/person" / f"{person_id}.json"
    return path.read_text(encoding="utf-8")


class GroupPortraitTests(unittest.TestCase):
    def test_the_playboys_photograph_serves_both_composers_of_fiesta(self):
        people, sources, media = records("people.json"), records("sources.json"), records("media.json")
        self.assertEqual(media["M486"]["sourceIds"], ["SRC1104"])
        self.assertIn("without saying who is who", media["M486"]["description"])
        for person_id in ("P177", "P178"):
            with self.subTest(person=person_id):
                self.assertEqual(portrait_for(people[person_id], sources, media, ROOT)["mediaId"], "M486")
                self.assertIn('"M486"', page_media(person_id))

    def test_kaper_keeps_his_own_portrait(self):
        self.assertNotIn('"id":"M046"', page_media("P009").replace('"id": "', '"id":"'))


if __name__ == "__main__":
    unittest.main()

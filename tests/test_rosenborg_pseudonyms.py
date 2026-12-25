"""Arne Olovson and Per Silja are two pseudonyms of Einar Rosenborg."""

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "public" / "v1"


def table(name):
    return {r["id"]: r for r in json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))["records"]}


class RosenborgPseudonymsTest(unittest.TestCase):
    def test_one_person_carries_both_names(self):
        people, variants, credits = table("people"), table("person-name-variants"), table("contributions")
        self.assertNotIn("P217", people)
        person = people["P212"]
        self.assertEqual((person["displayName"], person["birthYear"], person["deathYear"]), ("Einar Rosenborg", 1882, 1960))
        self.assertEqual([variants[v]["variantName"] for v in person["nameVariantIds"]], ["Arne Olovson", "Per Silja"])
        printed = {c["workIds"][0]: c["nameAsPrinted"] for c in credits.values() if c.get("personIds") == ["P212"]}
        self.assertEqual(printed, {"W-S232": "Arne Olovson", "W-S233": "Arne Olovson", "W-S239": "Per Silja"})

    def test_old_address_leads_to_rosenborg(self):
        page = (ROOT / "records" / "person" / "P217" / "index.html").read_text(encoding="utf-8")
        self.assertIn("url=../P212/", page)


if __name__ == "__main__":
    unittest.main()

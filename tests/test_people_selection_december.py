"""People whose pages were added or withdrawn after the review of December 2026."""

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "public" / "v1"


def table(name: str) -> dict[str, dict]:
    return {r["id"]: r for r in json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))["records"]}


class PeopleSelectionTests(unittest.TestCase):
    def test_the_founders_of_the_film_fund_are_named_in_the_event_only(self) -> None:
        people, event = table("people"), table("timeline-events")["TE0041"]
        self.assertEqual(event["personIds"], ["P009"])
        for person_id, name in (("P125", "Lubitsch"), ("P161", "Laemmle"), ("P162", "Kohner")):
            with self.subTest(person=person_id):
                self.assertNotIn(person_id, people)
                self.assertIn(name, event["longDescription"])
                page = (ROOT / "records" / "person" / person_id / "index.html").read_text(encoding="utf-8")
                self.assertIn("event/TE0041/", page)

    def test_the_other_musicians_of_two_films_have_pages(self) -> None:
        works = table("works")
        self.assertIn("P231", works["W-F057"]["personIds"])
        self.assertLessEqual({"P232", "P233"}, set(works["W-F045"]["personIds"]))

    def test_balalaika_names_kaper_among_its_composers(self) -> None:
        self.assertEqual(table("contributions")["CON-F055-C-P009"]["personIds"], ["P009"])

    def test_a_single_known_year_does_not_read_as_an_open_life(self) -> None:
        for person_id, expected in (("P226", "born 1909"), ("P105", "born 1872"), ("P021", "died 1962"), ("P108", "died 1944")):
            with self.subTest(person=person_id):
                page = (ROOT / "records" / "person" / person_id / "index.html").read_text(encoding="utf-8")
                self.assertIn(expected, re.sub(r"<[^>]+>", " ", page))


if __name__ == "__main__":
    unittest.main()

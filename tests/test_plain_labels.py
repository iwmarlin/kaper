from __future__ import annotations

import json
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "assets/site"
PAGES = ("index", "works", "people", "life", "map", "media", "sources", "cite")


class PlainLabelTests(unittest.TestCase):
    """Capitals belong to the badges and to the two marks of the timeline. An
    arrow says that a link leaves the site, or that a journey led somewhere."""

    def test_only_badges_and_timeline_marks_are_set_in_capitals(self) -> None:
        found = set()
        for name in ("styles.css", "home.css"):
            css = re.sub(r"/\*.*?\*/", "", (SITE / name).read_text(encoding="utf-8"), flags=re.DOTALL)
            for selector, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
                if "text-transform: uppercase" in body:
                    found.add(selector.strip())
        self.assertEqual(found, {".badge", ".timeline-chapter__number", ".timeline-entry__kicker"})

    def test_no_small_label_stands_over_a_page_title(self) -> None:
        for page in PAGES:
            with self.subTest(page=page):
                html = (ROOT / f"{page}.html").read_text(encoding="utf-8")
                main = html[html.index("<main"):html.index("</main>")]
                self.assertNotRegex(main, r'<p class="eyebrow">')
                self.assertNotIn('aria-hidden="true">→</span></a>', main)

    def test_a_media_card_names_its_kind_once(self) -> None:
        html = (ROOT / "media.html").read_text(encoding="utf-8")
        cards = re.findall(r'<article class="media-card[" ].*?</article>', html, re.DOTALL)
        self.assertGreater(len(cards), 0)
        for card in cards:
            self.assertEqual(card.count("badge--type"), 1)
            self.assertNotIn("card__footer", card)
            self.assertEqual(card.count('class="media-card__id"'), 1)
        for card in cards:
            self.assertEqual("media-card--gallery" in card, ">Gallery</span>" in card)
        self.assertIn('<span class="badge badge--type">Gallery</span>', cards[0])
        self.assertIn(">View 11 images</a>", cards[0])

    def test_an_event_record_carries_a_heading_of_the_timeline(self) -> None:
        labels = {"Life &amp; Family", "Education", "Music &amp; Performance", "Film &amp; Career", "Migration"}
        for path in sorted((ROOT / "records/event").glob("*/index.html")):
            html = path.read_text(encoding="utf-8")
            if "<main" not in html or "badge--type" not in html:
                continue
            with self.subTest(event=path.parent.name):
                self.assertIn(re.search(r'badge--type">([^<]*)<', html).group(1), labels)
                self.assertNotIn("<dt>Category</dt>", html)

    def test_the_fact_box_does_not_repeat_the_badges(self) -> None:
        for kind, record, label in (("person", "P077", "Roles"), ("place", "PL013", "Place type")):
            html = (ROOT / f"records/{kind}/{record}/index.html").read_text(encoding="utf-8")
            self.assertNotIn(f"<dt>{label}</dt>", html)

    def test_the_residual_function_holds_only_the_family(self) -> None:
        """People labels this group "Family", so nobody else may fall into it."""
        page = json.loads((ROOT / "data/site/indexes/people.json").read_text(encoding="utf-8"))
        people = json.loads((ROOT / "data/public/v1/people.json").read_text(encoding="utf-8"))["records"]
        roles = {person["id"]: person.get("roles") or [person.get("primaryRole")] for person in people}
        residual = [row["id"] for row in page["records"] if row.get("functions") == ["documented"]]
        self.assertTrue(residual)
        for person_id in residual:
            self.assertEqual(roles[person_id], ["family member"], person_id)


if __name__ == "__main__":
    unittest.main()

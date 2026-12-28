"""The menu and the footer are part of the page, not something a script adds."""

from __future__ import annotations

import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MENU = {
    "index.html": "Home",
    "works.html": "Works",
    "people.html": "People",
    "life.html": "Timeline",
    "map.html": "Map",
    "media.html": "Media",
}


def region(text: str, tag: str) -> str:
    return text.split(f"<{tag} class=\"site-{tag}\" data-site-{tag}>", 1)[1].split(f"</{tag}>", 1)[0]


class StaticChromeTests(unittest.TestCase):
    def test_every_page_has_the_menu_and_the_licence_without_javascript(self) -> None:
        pages = [*ROOT.glob("*.html"), *(
            ROOT / "records" / path / "index.html"
            for path in ("work/W-F007", "person/P009", "source/SRC0477", "media/M227")
        )]
        self.assertGreater(len(pages), 10)
        for page in pages:
            text = page.read_text(encoding="utf-8")
            with self.subTest(page=str(page.relative_to(ROOT))):
                for label in MENU.values():
                    self.assertIn(f">{label}</a>", region(text, "header"))
                self.assertIn('href="cite.html#licence"', region(text, "footer"))
                self.assertIn('href="sources.html"', region(text, "footer"))

    def test_the_menu_marks_the_page_the_reader_is_on(self) -> None:
        for filename, label in MENU.items():
            header = region((ROOT / filename).read_text(encoding="utf-8"), "header")
            with self.subTest(page=filename):
                self.assertEqual(re.findall(r'aria-current="page">([^<]+)<', header), [label])

    def test_the_printed_footer_carries_no_year(self) -> None:
        """A year in the pages would make every one of them stale on 1 January."""
        self.assertIn("<span>© Bronisław Kaper", (ROOT / "works.html").read_text(encoding="utf-8"))

    def test_filters_wrap_when_the_text_is_enlarged(self) -> None:
        css = (ROOT / "assets/site/styles.css").read_text(encoding="utf-8")
        self.assertRegex(css, r"\.filters__advanced--works \{\s*display: flex;\s*flex-wrap: wrap;")
        self.assertRegex(css, r"@media \(max-width: 56\.25em\) \{\s*\.filters--catalogue \{\s*position: static;")
        self.assertRegex(css, r"\.filters__advanced--people \{\s*grid-template-columns: repeat\(auto-fit")


if __name__ == "__main__":
    unittest.main()

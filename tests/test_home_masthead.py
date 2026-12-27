from __future__ import annotations

import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class HomeMastheadTests(unittest.TestCase):
    """The masthead carries the name, the photograph and the signature, and no
    ornament beside them."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.page = (ROOT / "index.html").read_text(encoding="utf-8")
        cls.figure = re.search(r'<figure class="hero__portrait".*?</figure>', cls.page, re.S).group(0)

    def test_the_signature_leads_to_the_page_it_was_taken_from(self) -> None:
        self.assertIn('<a class="hero__signature" href="records/media/M227/">', self.figure)
        self.assertRegex(self.figure, r'alt="Signature of Bronisław Kaper[^"]*"')
        self.assertTrue((ROOT / "assets/site/kaper-signature.png").is_file())

    def test_the_ornaments_are_gone(self) -> None:
        css = (ROOT / "assets/site/styles.css").read_text(encoding="utf-8")
        for text in (self.page, css, (ROOT / "assets/site/core.js").read_text(encoding="utf-8")):
            self.assertNotIn("hero__arc", text)
            self.assertNotIn("brand__monogram", text)


if __name__ == "__main__":
    unittest.main()

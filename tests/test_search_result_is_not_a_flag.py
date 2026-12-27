"""readQuery answers with an object, which is never "empty".

The map asked `!query` to learn whether the search field was blank. After the
answer became an object that was always false, so the map was given no opening
view and stayed blank without any error."""

from __future__ import annotations

import re
import unittest
from pathlib import Path


SITE = Path(__file__).resolve().parents[1] / "assets/site"


class SearchResultTests(unittest.TestCase):
    def test_no_script_treats_the_answer_as_true_or_false(self) -> None:
        users = [p for p in SITE.glob("*.js") if "= readQuery(" in p.read_text(encoding="utf-8")]
        self.assertGreaterEqual(len(users), 5)
        for path in users:
            text = path.read_text(encoding="utf-8")
            for name in set(re.findall(r"\b(\w+) = readQuery\(", text)):
                with self.subTest(script=path.name, name=name):
                    self.assertNotRegex(text, rf"!{name}\b(?!\.)")
                    self.assertNotRegex(text, rf"\b{name}\s*(?:&&|\|\||\?(?!\.))")
                    self.assertNotRegex(text, rf"\(\s*{name}\s*\)")

    def test_the_map_opens_on_the_route_when_nothing_is_searched(self) -> None:
        text = (SITE / "map-explorer-20260714.js").read_text(encoding="utf-8")
        self.assertIn("const searching = Boolean(search.value.trim());", text)
        self.assertIn("firstView && !searching && journeyPoints.length > 1", text)


if __name__ == "__main__":
    unittest.main()

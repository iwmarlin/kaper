"""The licence is stated in five places. They must name the same one."""

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
URL = "https://creativecommons.org/licenses/by/4.0/"


class LicenceStatementTests(unittest.TestCase):
    def test_every_statement_names_the_same_licence(self):
        for name in ("cite.html", "index.html", "README.md", "LICENSE.md"):
            with self.subTest(name):
                self.assertIn(URL, (ROOT / name).read_text(encoding="utf-8"))
        manifest = json.loads((ROOT / "data/public/v1/manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["license"]["url"], URL)

    def test_the_reuse_page_says_what_is_left_out(self):
        page = (ROOT / "cite.html").read_text(encoding="utf-8")
        self.assertIn("The licence does not cover pictures", page)


if __name__ == "__main__":
    unittest.main()

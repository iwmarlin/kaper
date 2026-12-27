"""A size given in a rights note is the size of the copy that is shown."""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]


class StatedImageSizeTests(unittest.TestCase):
    def test_the_stated_size_is_the_size_of_the_file(self) -> None:
        records = json.loads((ROOT / "data/public/v1/media.json").read_text(encoding="utf-8"))["records"]
        checked = 0
        for record in records:
            path = str(record.get("assetPath") or "")
            if not path.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
                continue
            stated = re.findall(r"(\d{3,4}) × (\d{3,4})", str(record.get("rightsNote") or ""))
            if not stated:
                continue
            checked += 1
            with Image.open(ROOT / path) as image, self.subTest(media=record["id"]):
                self.assertIn(tuple(map(str, image.size)), stated)
        self.assertGreater(checked, 10)


if __name__ == "__main__":
    unittest.main()

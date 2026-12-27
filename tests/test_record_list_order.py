from __future__ import annotations

import html
import json
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/public/v1"
LINK = re.compile(r'<li[^>]*>\s*(?:<span>)?\s*<a href="[^"]*records/(work|event|person|organization)/([^/"]+)/"')


def table(name: str) -> dict[str, dict]:
    rows = json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))["records"]
    return {row["id"]: row for row in rows}


class RecordListOrderTests(unittest.TestCase):
    """Lists on record pages go by date or by name, not by identifier."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.works = table("works")
        cls.events = table("timeline-events")
        cls.lists = []
        for page in sorted(ROOT.glob("records/*/*/index.html")):
            text = page.read_text(encoding="utf-8")
            for section in re.findall(r'<section class="record-section[^"]*"[^>]*>.*?</section>', text, re.S):
                heading = re.search(r"<h2[^>]*>(.*?)</h2>", section, re.S)
                rows = LINK.findall(section)
                if heading and len(rows) > 1 and len({kind for kind, _ in rows}) == 1:
                    title = html.unescape(re.sub(r"<[^>]+>", "", heading[1].split("<span")[0])).strip()
                    cls.lists.append((page.parent.as_posix()[-24:], title, rows[0][0], [i for _, i in rows]))

    def check(self, kind: str, headings: tuple[str, ...], key) -> None:
        found = [row for row in self.lists if row[2] == kind and row[1].startswith(headings)]
        self.assertGreater(len(found), 5)
        for page, title, _, ids in found:
            with self.subTest(page=page, section=title):
                keys = [key(i) for i in ids]
                self.assertEqual(keys, sorted(keys))

    def test_works_go_by_year(self) -> None:
        self.check("work", ("Works", "Related works", "Supported works", "Works and their sources"), lambda i: self.works[i]["year"])

    def test_events_go_by_date(self) -> None:
        self.check("event", ("Timeline", "Documented"), lambda i: self.events[i].get("sortDate") or self.events[i]["dateStart"])


if __name__ == "__main__":
    unittest.main()

"""Findings of the site audit of 23 December 2026, held in place."""

import json
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/public/v1"


def table(name):
    return {r["id"]: r for r in json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))["records"]}


class SiteAuditTests(unittest.TestCase):
    def test_a_song_note_does_not_hide_the_fuller_work_note(self):
        """The record page shows the song's note and not the work's when both exist."""
        works = table("works")
        for song in table("songs").values():
            shown = (song.get("publicNote") or "").strip()
            full = (works[song["workIds"][0]].get("publicNote") or "").strip()
            if shown and full:
                with self.subTest(song=song["id"]):
                    self.assertFalse(shown != full and shown in full)

    def test_event_labels_carry_the_year_of_the_event(self):
        for event in table("timeline-events").values():
            label = re.findall(r"\b1[89]\d\d", event.get("label", "").split(" · ")[0])
            shown = re.findall(r"\b1[89]\d\d", event.get("displayDate", ""))
            if label and shown:
                with self.subTest(event=event["id"]):
                    self.assertIn(label[0], shown)

    def test_section_counts_are_read_in_words(self):
        page = (ROOT / "records/person/P009/index.html").read_text(encoding="utf-8")
        self.assertNotIn("1 records", re.sub(r"\d1 records", "", page))
        self.assertIn('<span class="sr-only">, 1 record</span>', page)

    def test_main_pages_declare_their_own_address(self):
        for name in ("life", "works", "media", "people", "sources", "cite", "map"):
            text = (ROOT / f"{name}.html").read_text(encoding="utf-8")
            with self.subTest(page=name):
                self.assertIn(f'<meta property="og:url" content="https://iwmarlin.github.io/kaper/{name}.html">', text)


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from build_static_records import media_schema_type, structured_data  # noqa: E402


class StaticMediaSchemaTests(unittest.TestCase):
    def test_controlled_media_types_have_distinct_schema_classes(self) -> None:
        expected = {
            "audio": "AudioObject",
            "video": "VideoObject",
            "image": "ImageObject",
            "sheet music": "ImageObject",
            "document_gallery": "CollectionPage",
        }
        for media_type, schema_type in expected.items():
            with self.subTest(media_type=media_type):
                self.assertEqual(
                    media_schema_type({"mediaType": media_type}), schema_type
                )

    def test_external_audio_uses_audio_object_and_same_as(self) -> None:
        markup = structured_data(
            "media",
            {
                "id": "MTEST",
                "mediaType": "audio",
                "externalUrl": "https://example.org/listen",
            },
            "https://example.org/records/media/MTEST/",
            "Listening reference",
            "A documented recording.",
        )
        payload = json.loads(markup.split(">", 1)[1].rsplit("<", 1)[0])
        self.assertEqual(payload["@type"], "AudioObject")
        self.assertEqual(payload["sameAs"], "https://example.org/listen")
        self.assertNotIn("contentUrl", payload)

    def test_gallery_is_a_collection_of_image_objects(self) -> None:
        markup = structured_data(
            "media",
            {
                "id": "MTEST",
                "mediaType": "document_gallery",
                "assetPath": "assets/images/one.jpg",
                "assetPaths": ["assets/images/one.jpg", "assets/images/two.jpg"],
            },
            "https://example.org/records/media/MTEST/",
            "Document gallery",
            "A curated document gallery.",
        )
        payload = json.loads(markup.split(">", 1)[1].rsplit("<", 1)[0])
        self.assertEqual(payload["@type"], "CollectionPage")
        self.assertEqual(len(payload["hasPart"]), 2)
        self.assertTrue(
            all(item["@type"] == "ImageObject" for item in payload["hasPart"])
        )
        self.assertNotIn("contentUrl", payload)


class PublishedSearchDataTests(unittest.TestCase):
    """What a page tells a search engine is no more than the record says."""

    @staticmethod
    def page(kind: str, record_id: str) -> dict:
        text = (ROOT / f"records/{kind}/{record_id}/index.html").read_text(encoding="utf-8")
        return json.loads(text.split('<script type="application/ld+json">', 1)[1].split("</script>", 1)[0])

    @staticmethod
    def names(value) -> list[str]:
        items = value if isinstance(value, list) else [value] if value else []
        return [item["name"] for item in items]

    def test_a_probable_credit_is_not_stated_as_a_fact(self) -> None:
        self.assertEqual(self.names(self.page("work", "W-S175").get("composer")), ["Bronisław Kaper"])
        self.assertNotIn("composer", self.page("work", "W-S135"))

    def test_a_song_in_a_film_does_not_make_its_author_the_composer_of_the_score(self) -> None:
        self.assertEqual(self.names(self.page("work", "W-F036").get("musicBy")), ["Herbert Stothart"])
        self.assertIn("Bronisław Kaper", self.names(self.page("work", "W-F033").get("musicBy")))

    def test_a_transcription_names_its_arranger(self) -> None:
        self.assertEqual(self.names(self.page("work", "W-O018").get("contributor")), ["Bronisław Kaper"])

    def test_an_unpublished_manuscript_has_no_date_of_publication(self) -> None:
        page = self.page("work", "W-O001")
        self.assertEqual(page["dateCreated"], "1923")
        self.assertNotIn("datePublished", page)

    def test_an_event_dated_by_its_year_keeps_the_year(self) -> None:
        self.assertEqual(self.page("event", "TE0028")["startDate"], "1933")
        self.assertEqual(self.page("event", "TE0005")["startDate"], "1920-07-14")

    def test_an_article_names_its_author(self) -> None:
        self.assertEqual(self.names(self.page("source", "SRC0490")["author"]), ["Iwona Lindstedt"])


if __name__ == "__main__":
    unittest.main()

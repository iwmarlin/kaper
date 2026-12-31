from __future__ import annotations

import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RENDERER = ROOT / "assets/site/record-detail-20260714.js"


def node_binary() -> str | None:
    node = shutil.which("node")
    if node:
        return node
    bundled = (
        Path.home()
        / ".cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node"
    )
    return str(bundled) if bundled.is_file() else None


def render_media(media: dict, derivatives: dict | None = None) -> tuple[dict, str]:
    node = node_binary()
    if not node:
        raise unittest.SkipTest("Node.js is required to exercise the public renderer")
    tables = {
        "people": [],
        "organizations": [],
        "sources": [],
        "media": [media],
        "works": [],
        "films": [],
        "songs": [],
        "otherWorks": [],
        "titleVariants": [],
        "workRelations": [],
        "timelineEvents": [],
        "places": [],
        "contributions": [],
        "personNameVariants": [],
    }
    script = f"""
      import {{ renderRecordMarkup, renderRecordView, registerRecordImageDerivatives }} from {json.dumps(RENDERER.as_uri())};
      registerRecordImageDerivatives({json.dumps(derivatives or {})});
      const tables = {json.dumps(tables)};
      const {{ view }} = renderRecordView("media", {json.dumps(media["id"])}, tables);
      process.stdout.write(JSON.stringify({{ view, markup: renderRecordMarkup(view, {json.dumps(media["id"])}, "media") }}));
    """
    result = subprocess.run(
        [node, "--input-type=module", "--eval", script],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    payload = json.loads(result.stdout)
    return payload["view"], payload["markup"]


def is_local_visual(media: dict) -> bool:
    return bool(
        media.get("assetPath")
        and media.get("storageType") != "external"
        and media.get("mediaType") in {"image", "sheet music"}
    )


def read_image_derivatives() -> dict:
    source = (ROOT / "assets/site/image-derivatives.js").read_text(encoding="utf-8")
    start = source.index("Object.freeze(") + len("Object.freeze(")
    return json.loads(source[start : source.rindex(")")])


class MediaRecordPresentationTests(unittest.TestCase):
    def test_every_canonical_media_card_uses_the_model_for_its_kind(self) -> None:
        records = json.loads(
            (ROOT / "data/public/v1/media.json").read_text(encoding="utf-8")
        )["records"]
        local_visual_count = 0
        for media in records:
            page = ROOT / "records/media" / media["id"] / "index.html"
            markup = page.read_text(encoding="utf-8")
            is_local_visual = bool(
                media.get("assetPath")
                and media.get("storageType") != "external"
                and media.get("mediaType") in {"image", "sheet music"}
            )
            with self.subTest(media_id=media["id"]):
                self.assertEqual(
                    'class="shell record-leading"' in markup,
                    is_local_visual,
                )
                if is_local_visual:
                    local_visual_count += 1
                    self.assertIn("record-media--primary", markup)
                    if 'class="media-lightbox"' in markup:
                        dialog = markup.split('class="media-lightbox"', 1)[1].split(
                            "</dialog>", 1
                        )[0]
                        self.assertIn("assets/generated/responsive/", dialog)
                        self.assertNotIn(media["assetPath"], dialog)
                else:
                    self.assertNotIn("record-media--primary", markup)
        self.assertGreater(local_visual_count, 250)

    def test_local_image_leads_the_record_and_uses_only_a_derivative_for_zoom(self) -> None:
        media = {
            "id": "MTEST",
            "title": "A documented portrait",
            "mediaType": "image",
            "category": "portrait",
            "storageType": "local",
            "assetPath": "assets/images/private-original.jpg",
            "rightsStatus": "copyright_undetermined",
        }
        derivatives = {
            media["assetPath"]: {
                "default": "assets/generated/640.webp",
                "width": 1600,
                "height": 1200,
                "variants": [
                    {"path": "assets/generated/320.webp", "width": 320, "height": 240},
                    {"path": "assets/generated/960.webp", "width": 960, "height": 720},
                ],
            }
        }
        view, markup = render_media(media, derivatives)
        self.assertIn("record-media--primary", view["leading"])
        self.assertNotIn("record-media--primary", view["aside"])
        # The enlargement names the largest derivative and never the original,
        # and holds it in a data attribute: a closed dialog has no layout box,
        # so an eager src would download the heaviest file on every visit.
        self.assertIn(
            'data-media-lightbox-src="assets/generated/960.webp"', view["leading"]
        )
        self.assertNotIn('<img src=', view["leading"].split("<dialog", 1)[1])
        self.assertNotIn("assets/images/private-original.jpg", view["leading"])
        self.assertLess(markup.index("record-leading"), markup.index("record-layout"))
        self.assertIn("data-media-lightbox-open", markup)
        self.assertIn("data-media-lightbox-close", markup)
        self.assertIn("data-media-view-fit", markup)
        self.assertIn("data-media-view-actual", markup)
        self.assertIn("Open viewer", markup)
        self.assertEqual(view["compactFactsLabel"], "Media details")

    def test_sheet_music_uses_the_same_visual_hierarchy(self) -> None:
        media = {
            "id": "MTEST",
            "title": "A score cover",
            "mediaType": "sheet music",
            "category": "sheet music",
            "storageType": "local",
            "assetPath": "assets/images/score.jpg",
            "rightsStatus": "restricted",
        }
        view, _ = render_media(media)
        self.assertIn("record-media--primary", view["leading"])
        self.assertNotIn("record-media", view["aside"])
        self.assertNotIn("data-media-lightbox-open", view["leading"])

    def test_external_audio_keeps_the_compact_aside_presentation(self) -> None:
        media = {
            "id": "MTEST",
            "title": "Listening reference",
            "mediaType": "audio",
            "category": "audio/video reference",
            "storageType": "external",
            "externalUrl": "https://example.org/listen",
            "rightsStatus": "external_content_not_rehosted",
        }
        view, markup = render_media(media)
        self.assertEqual(view["leading"], "")
        self.assertIn("Listen to recording", view["player"])
        self.assertNotIn("Listen to recording", view["aside"])
        # The link comes before the text, so a phone shows it first.
        self.assertLess(markup.index("Listen to recording"), markup.index("Rights and provenance"))
        self.assertNotIn("record-leading", markup)
        self.assertNotIn("data-media-lightbox", markup)

    def test_document_gallery_keeps_its_existing_full_width_model(self) -> None:
        media = {
            "id": "MTEST",
            "title": "Document gallery",
            "mediaType": "document_gallery",
            "category": "document gallery",
            "storageType": "multi_local_assets",
            "assetPaths": ["assets/images/one.jpg", "assets/images/two.jpg"],
            "rightsStatus": "mixed_rights",
        }
        view, markup = render_media(media)
        self.assertTrue(view["fullWidth"])
        self.assertNotIn("leading", view)
        self.assertNotIn("record-leading", markup)
        self.assertIn("record-layout--single", markup)

    def test_a_description_that_repeats_the_caption_is_printed_once(self) -> None:
        text = "“Herr Doktor!” played by an orchestra. The label shows Electrola E.G. 2400 and credits five people."
        base = {
            "id": "MTEST", "title": "Recording", "category": "x", "rightsStatus": "restricted",
            "description": text, "publicCaption": text,
        }
        _, audio = render_media({
            **base, "mediaType": "audio", "storageType": "external", "externalUrl": "https://example.org/a",
        })
        _, image = render_media({
            **base, "mediaType": "image", "storageType": "local", "assetPath": "assets/images/one.jpg",
        })
        for markup in (audio, image):
            self.assertEqual(markup.count(text), 1)
            # Abbreviations and quotation marks survive the split into sentences.
            self.assertNotIn("E. G.", markup)

    def test_a_print_with_two_pictures_shows_both(self) -> None:
        """A cover stored second was described on the page and never shown."""
        media = {
            "id": "MTEST",
            "title": "Song — sheet music",
            "mediaType": "sheet music",
            "category": "sheet music",
            "storageType": "multi_local_assets",
            "assetPath": "assets/images/cover.jpg",
            "assetPaths": ["assets/images/cover.jpg", "assets/images/music.jpg"],
            "altText": "Cover",
            "rightsStatus": "mixed_rights",
        }
        view, markup = render_media(media)
        self.assertIn("assets/images/cover.jpg", view["leading"])
        self.assertIn("assets/images/music.jpg", view["main"])
        self.assertNotIn("assets/images/cover.jpg", view["main"])
        self.assertIn("Image 2 of 2", markup)

    def test_the_covers_of_two_1927_prints_lead_their_records(self) -> None:
        media = json.loads((ROOT / "data/public/v1/media.json").read_text(encoding="utf-8"))["records"]
        by_id = {item["id"]: item for item in media}
        for media_id, cover in (
            ("M126", "assets/images/sheet-music/to-musza.png"),
            ("M206", "assets/images/sheet-music/ja-nie-mam-glosu.jpg"),
        ):
            with self.subTest(media_id=media_id):
                self.assertEqual(by_id[media_id]["assetPath"], cover)
                self.assertEqual(by_id[media_id]["assetPaths"][0], cover)

    def test_lightbox_controls_are_initialized_and_hidden_in_print(self) -> None:
        renderer = RENDERER.read_text(encoding="utf-8")
        styles = (ROOT / "assets/site/styles.css").read_text(encoding="utf-8")
        self.assertIn("function initializeMediaLightboxes()", renderer)
        self.assertIn('dialog.addEventListener("cancel"', renderer)
        self.assertIn("opener?.focus()", renderer)
        self.assertIn('dialog.dataset.mediaView = actual ? "actual" : "fit"', renderer)
        self.assertIn('trigger.addEventListener("pointerenter", loadImage)', renderer)
        self.assertIn('image.src = image.dataset.mediaLightboxSrc', renderer)
        # Safari and Firefox do not scroll a focused container with the arrow
        # keys, and at actual size the detail is the point of the view.
        self.assertIn('imageViewport?.addEventListener("keydown"', renderer)
        for key in ("ArrowDown", "PageDown", "Home", "End"):
            self.assertIn(f"{key}:", renderer)
        self.assertIn('<div class="media-lightbox__image" tabindex="0" role="region"', renderer)
        self.assertRegex(
            styles,
            r"\.record-media__expand\s*\{[^}]*display:\s*none;",
        )
        self.assertIn(".js .record-media__expand", styles)
        print_block = styles.split("@media print", 1)[1]
        self.assertIn(".record-media__expand", print_block)
        self.assertIn(".media-lightbox", print_block)


    def test_the_lead_image_is_never_shown_wider_than_its_derivative(self) -> None:
        # Two thirds of the archive's scans are smaller than the space this
        # presentation offers, so the figure publishes the width of the largest
        # derivative and the stylesheet stops there. Without it the lead image
        # is enlarged into blur, and the viewer's 100% shows less than the page.
        derivatives = read_image_derivatives()
        records = json.loads(
            (ROOT / "data/public/v1/media.json").read_text(encoding="utf-8")
        )["records"]
        checked = 0
        for media in records:
            if not is_local_visual(media):
                continue
            profile = derivatives.get(media["assetPath"])
            if not profile or not profile.get("variants"):
                continue
            widest = max(int(item["width"]) for item in profile["variants"])
            markup = (ROOT / "records/media" / media["id"] / "index.html").read_text(
                encoding="utf-8"
            )
            with self.subTest(media_id=media["id"]):
                self.assertIn(f"--media-natural-width: {widest}px", markup)
                slot = f"{widest}px" if widest < 1120 else "70rem"
                self.assertIn(
                    f"sizes=\"(max-width: 1180px) calc(100vw - 2.5rem), {slot}\"",
                    markup,
                )
            checked += 1
        self.assertGreater(checked, 250)

    def test_the_fitted_viewer_is_bounded_by_the_panel_row(self) -> None:
        # A fixed allowance for the header, toolbar and caption leaves the
        # fitted image overflowing once the caption wraps, so "Fit to window"
        # scrolls. The row itself is the bound.
        styles = (ROOT / "assets/site/styles.css").read_text(encoding="utf-8")
        viewport = styles.split(".media-lightbox__image {", 1)[1].split("}", 1)[0]
        self.assertIn("display: flex;", viewport)
        image = styles.split(".media-lightbox__image img {", 1)[1].split("}", 1)[0]
        self.assertIn("max-height: 100%;", image)
        self.assertNotIn("100dvh", image)
        actual = styles.split(
            '.media-lightbox[data-media-view="actual"] .media-lightbox__image {', 1
        )[1].split("}", 1)[0]
        # Plain centring would put the left edge of an oversized image out of
        # reach of the scroll origin.
        self.assertIn("justify-content: safe center;", actual)


class MediaProseRepetitionTests(unittest.TestCase):
    """The card prints About this item, then Credit, then the rights note, one
    after another. M051 came out of an import as "{category} image ({asset
    path}) {caption} {credit}", so a reader was shown the file on disk and then
    the same credit line three times down the page."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.media = json.loads(
            (ROOT / "data/public/v1/media.json").read_text(encoding="utf-8")
        )["records"]

    def test_no_description_shows_the_file_on_disk(self) -> None:
        offenders = [
            record["id"]
            for record in self.media
            if re.search(
                r"\([^)]*\.(?:jpg|jpeg|png|webp|gif|tiff?|pdf|mp3|wav|mp4)\)",
                str(record.get("description") or ""),
                re.I,
            )
        ]
        self.assertEqual(offenders, [], "a description exposes an asset path")

    def test_a_pledged_web_resolution_is_kept_by_the_build(self) -> None:
        """Twenty-six records tell the reader the item is reused in the
        accessible web resolution, or in a reduced one. For twenty-four the
        source is already under the ladder's ceiling and the sentence costs
        nothing. For M116 and M133 it does not: their scans are 1859px and
        2290px, so raising the ceiling to 2048 would have published more than
        the note says is published."""
        ladder = (ROOT / "scripts/build_site_assets.py").read_text(encoding="utf-8")
        pledged = re.search(
            r"PLEDGED_RESOLUTION_CEILINGS = \{(.*?)\}", ladder, re.S
        )
        self.assertIsNotNone(pledged, "the build has no pledged ceilings")
        derivatives = ROOT / "assets/generated/responsive"
        promise = re.compile(
            r"accessible web resolution|reduced-resolution|low-resolution"
            r"|modest source resolution",
            re.I,
        )
        offenders = []
        for record in self.media:
            if not promise.search(str(record.get("rightsNote") or "")):
                continue
            for path in dict.fromkeys(
                [record.get("assetPath"), *(record.get("assetPaths") or [])]
            ):
                if not path:
                    continue
                stem = re.sub(r"[^a-z0-9]+", "-", Path(path).stem.lower()).strip("-")[:44]
                for folder in derivatives.glob(f"{stem}-*"):
                    for variant in folder.glob("*.webp"):
                        if variant.stem.isdigit() and int(variant.stem) > 1440:
                            offenders.append(f"{record['id']}: {variant.name}")
        self.assertEqual(
            offenders, [], "a record published more than its rights note promises"
        )

    def test_no_rights_note_abbreviates_public_domain(self) -> None:
        """A rights note is read by whoever is deciding whether they may reuse
        an image, and twelve told them that "Anonymous works are PD 70 years
        after publication". The Commons tag names — PD-US, PD-anon-expired,
        PD-Poland — are the names of those tags and stay as they are, so this
        looks only for PD used as a predicate, which is the archive writing
        shorthand in its own sentence."""
        offenders = [
            record["id"]
            for record in self.media
            if re.search(r"\b(?:are|is|was|were|also)\s+PD\b", str(record.get("rightsNote") or ""))
        ]
        self.assertEqual(offenders, [], "a rights note abbreviates public domain")

    def test_no_rights_note_restates_the_credit_line(self) -> None:
        # Only the import's own shape is forbidden: a sentence that opens
        # "Credit <the credit line>", which the card has already printed under
        # Credit. A rights note may still name the body — M088 licenses the
        # item "under the terms of ANNO / Österreichische Nationalbibliothek",
        # and M187 says what English Wikipedia does and does not grant — and
        # those sentences say something the credit line does not.
        offenders = []
        for record in self.media:
            credit = str(record.get("publicCreditLine") or "").strip().rstrip(".")
            note = str(record.get("rightsNote") or "")
            if credit and f"Credit {credit}" in note:
                offenders.append(record["id"])
        self.assertEqual(offenders, [], "a rights note repeats the credit line")

class DisplayedNamesTest(unittest.TestCase):
    def test_letters_with_diacritics_do_not_start_a_new_word(self):
        node = node_binary()
        if not node:
            self.skipTest("Node.js is required to exercise the public renderer")
        core = ROOT / "assets/site/core.js"
        names = ["Łódź", "Kraków", "České Budějovice", "Österreichische Nationalbibliothek", "record_label", "film studio"]
        script = (f"import {{ humanize }} from {json.dumps(core.as_uri())};"
                  f"console.log(JSON.stringify({json.dumps(names)}.map(humanize)))")
        shown = json.loads(subprocess.run([node, "--input-type=module", "-e", script],
                                          capture_output=True, text=True, check=True).stdout)
        self.assertEqual(shown, names[:4] + ["Record Label", "Film Studio"])


if __name__ == "__main__":
    unittest.main()

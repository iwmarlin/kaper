import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
STYLES = ROOT / "assets/site/styles.css"
HOME = ROOT / "assets/site/home.css"


def rule_body(css: str, selector: str) -> str:
    """Return the declarations of the last rule written for this selector."""
    blocks = [
        match.group(1)
        for match in re.finditer(
            re.escape(selector) + r"\s*\{([^}]*)\}",
            css,
        )
    ]
    if not blocks:
        raise AssertionError(f"no rule for {selector}")
    return blocks[-1]


def declared_rem(body: str, property_name: str) -> float:
    match = re.search(property_name + r":\s*([0-9.]+)rem", body)
    if not match:
        raise AssertionError(f"{property_name} is not declared in rem: {body!r}")
    return float(match.group(1))


class FooterTargetTests(unittest.TestCase):
    """The six links in the footer are the only navigation on a phone once the
    page is scrolled, and they were the text alone: a 15px box with 6px to the
    next one. Measured at 375px, that is a 21px pitch — the 24px circles that
    WCAG 2.2's minimum target size asks for overlap, and a thumb aiming at Map
    can land on Media."""

    def test_the_footer_links_are_boxes_and_not_lines(self) -> None:
        body = rule_body(STYLES.read_text(encoding="utf-8"), ".site-footer .plain-list a")
        self.assertIn("display: block", body)
        # 0.4rem above and below a 21px line gives a 34px target at a 34px
        # pitch. Anything under 0.15rem drops the pitch back below 24px.
        self.assertGreaterEqual(declared_rem(body, "padding-block"), 0.3)


class HomeTypeFloorTests(unittest.TestCase):
    """The home page held the smallest visible type on the site: the link under
    the portrait at 9.6px, the pathway introduction and the hero buttons at
    11.7px, while the chronology reads at 14.4px and a record at 17.3px. The
    page a reader arrives on should not be the one they have to zoom."""

    #: Prose and controls, which a reader reads or presses. 0.72rem is the
    #: smallest ordinary step in the shared scale (--fs-2).
    PROSE_AND_CONTROLS = (
        ".home-page .hero__portrait figcaption",
        ".home-page .hero__actions .button",
        ".home-page .pathways-intro > p:not(.eyebrow)",
        ".home-page .pathway-row__description",
    )

    @classmethod
    def setUpClass(cls) -> None:
        cls.css = HOME.read_text(encoding="utf-8")

    def test_every_rule_for_prose_or_a_control_clears_the_floor(self) -> None:
        for selector in self.PROSE_AND_CONTROLS:
            for match in re.finditer(re.escape(selector) + r"\s*\{([^}]*)\}", self.css):
                body = match.group(1)
                if "font-size" not in body:
                    continue
                with self.subTest(selector=selector, line=self.css[: match.start()].count("\n") + 1):
                    self.assertGreaterEqual(declared_rem(body, "font-size"), 0.72)

    def test_no_rule_on_the_page_goes_below_the_label_size(self) -> None:
        # The eyebrows were once set at 0.64rem, in family with the badges the rest
        # of the site sets at --fs-1. That is the floor for a tracked uppercase
        # label, and nothing on the page has any business below it.
        offenders = [
            (float(match.group(1)), self.css[: match.start()].count("\n") + 1)
            for match in re.finditer(r"font-size:\s*([0-9.]+)rem", self.css)
            if float(match.group(1)) < 0.64
        ]
        self.assertEqual(offenders, [])



class PhoneReadingTests(unittest.TestCase):
    """Found on a 360px screen in December 2026: badges at 10.6px, link boxes
    of 16px, credits cut off, and the ends of the route outside the map."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.css = STYLES.read_text(encoding="utf-8")

    def test_the_smallest_label_is_larger_on_a_phone(self) -> None:
        phone = self.css[self.css.rindex("small capitals of the badges"):]
        self.assertIn("--fs-label: var(--fs-3)", rule_body(phone, ":root"))

    def test_links_on_their_own_line_have_a_box_under_a_finger(self) -> None:
        coarse = self.css[self.css.rindex("@media (pointer: coarse)"):]
        self.assertGreaterEqual(declared_rem(coarse, "min-height"), 1.5)
        for selector in (".source-row__id", ".record-back-link", ".media-disclosure__title"):
            self.assertIn(selector, coarse)

    def test_the_opening_map_can_zoom_out_to_the_whole_route(self) -> None:
        code = (ROOT / "assets/site/map-explorer-20260714.js").read_text(encoding="utf-8")
        self.assertIn("minZoom: narrow ? 1 : 2", code)
        self.assertIn("zoomSnap: narrow ? 0.25 : 1", code)

    def test_a_milestone_keeps_its_text_out_of_the_picture_column(self) -> None:
        # Between 441 and 680px the text used to be 104px wide beside an empty field.
        self.assertNotRegex(
            self.css,
            r"\.timeline-entry--milestone \.timeline-entry__(?:copy|media--feature) \{\s*grid-column: 2",
        )
        self.assertRegex(
            self.css,
            r"\.timeline-entry--milestone\.timeline-entry--has-media \.timeline-entry__body \{\s*"
            r"grid-template-columns: minmax\(0, 1fr\);",
        )

    def test_every_paged_index_remembers_how_far_it_was_opened(self) -> None:
        for name in ("works", "people", "sources", "gallery"):
            code = (ROOT / f"assets/site/{name}.js").read_text(encoding="utf-8")
            with self.subTest(index=name):
                self.assertIn("listDepth.watch(", code)
                self.assertIn("listDepth.restorePlace();", code)


if __name__ == "__main__":
    unittest.main()

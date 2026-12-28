from __future__ import annotations

import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def node_binary() -> str | None:
    node = shutil.which("node")
    if node:
        return node
    bundled = Path.home() / ".cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node"
    return str(bundled) if bundled.is_file() else None


class RecordNavigationMarkupTests(unittest.TestCase):
    INDEXES = {
        "work": ("works.html", "Works"),
        "person": ("people.html", "People"),
        "media": ("media.html", "Media"),
        "source": ("sources.html", "Sources"),
        "event": ("life.html", "Timeline"),
        "place": ("map.html", "Map"),
    }

    def test_every_indexed_record_type_has_a_prerendered_breadcrumb_and_back_link(self) -> None:
        for record_type, (filename, label) in self.INDEXES.items():
            pages = sorted((ROOT / "records" / record_type).glob("*/index.html"))
            self.assertTrue(pages, f"no generated {record_type} records")
            text = pages[0].read_text(encoding="utf-8")
            with self.subTest(record_type=record_type):
                self.assertIn('class="record-breadcrumbs" aria-label="Breadcrumb"', text)
                self.assertIn('<a href="index.html">Home</a>', text)
                self.assertIn(f'<a href="{filename}" data-record-index-link>{label}</a>', text)
                self.assertIn(f'<a class="record-back-link" href="{filename}" data-record-back-link>', text)
                self.assertIn('aria-current="page"', text)

    def test_organization_record_does_not_link_to_a_nonexistent_index(self) -> None:
        pages = sorted((ROOT / "records" / "organization").glob("*/index.html"))
        self.assertTrue(pages, "no generated organization records")
        text = pages[0].read_text(encoding="utf-8")
        self.assertIn('class="record-breadcrumbs" aria-label="Breadcrumb"', text)
        self.assertIn("<li><span>Organizations</span></li>", text)
        self.assertNotIn("data-record-index-link", text)
        self.assertNotIn("data-record-back-link", text)

    def test_every_filter_page_registers_the_index_it_can_return_to(self) -> None:
        scripts = {
            "assets/site/works.js": "work",
            "assets/site/people.js": "person",
            "assets/site/gallery.js": "media",
            "assets/site/sources.js": "source",
            "assets/site/timeline-20260714.js": "event",
            "assets/site/map-explorer-20260714.js": "place",
        }
        for path, record_type in scripts.items():
            text = (ROOT / path).read_text(encoding="utf-8")
            with self.subTest(path=path):
                self.assertIn(f'indexType: "{record_type}"', text)

    def test_narrow_record_headers_cannot_overflow_the_viewport(self) -> None:
        styles = (ROOT / "assets/site/styles.css").read_text(encoding="utf-8")
        self.assertRegex(
            styles,
            r"\.record-breadcrumbs li:not\(:last-child\)\s*\{[^}]*flex:\s*none;",
            "earlier breadcrumb levels must retain their readable width",
        )
        self.assertRegex(
            styles,
            r"\.record-breadcrumbs li:last-child\s*\{[^}]*flex:\s*1 1 auto;[^}]*overflow:\s*hidden;",
            "the current breadcrumb must absorb the remaining width and truncate",
        )
        hero_rule = re.search(r"\.record-hero h1\s*\{([^}]*)\}", styles)
        self.assertIsNotNone(hero_rule, "record headings need a shared responsive rule")
        self.assertIn(
            "overflow-wrap: anywhere;",
            hero_rule.group(1),
            "an indivisible title must not widen a narrow record page",
        )


class RecordReturnStateTests(unittest.TestCase):
    def test_saved_filters_are_restored_but_an_external_destination_is_rejected(self) -> None:
        node = node_binary()
        if not node:
            self.skipTest("Node.js is required to exercise catalogue navigation state")
        module_url = (ROOT / "assets/site/catalogue-filters.js").as_uri()
        script = f"""
          const values = new Map();
          globalThis.document = {{ baseURI: "https://archive.example/" }};
          globalThis.window = {{
            location: new URL("https://archive.example/works.html?type=song&period=european&sort=title"),
            sessionStorage: {{
              getItem: (key) => values.has(key) ? values.get(key) : null,
              setItem: (key, value) => values.set(key, value),
            }},
          }};
          const {{ rememberIndexLocation, recordIndexReturn }} = await import({json.dumps(module_url)});
          rememberIndexLocation("work");
          const restored = recordIndexReturn("work");
          values.set("kaper:index-return:work", "https://malicious.example/collect");
          const rejected = recordIndexReturn("work");
          process.stdout.write(JSON.stringify({{ restored, rejected }}));
        """
        result = subprocess.run(
            [node, "--input-type=module", "--eval", script],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
        output = json.loads(result.stdout)
        self.assertEqual(
            output["restored"]["href"],
            "works.html?type=song&period=european&sort=title",
        )
        self.assertTrue(output["restored"]["isFiltered"])
        self.assertEqual(output["restored"]["resolvedBackLabel"], "Back to filtered Works")
        self.assertEqual(output["rejected"]["href"], "works.html")
        self.assertFalse(output["rejected"]["isFiltered"])


class ListDepthTests(unittest.TestCase):
    """A list once opened to its end stayed so on every later visit, and its
    "Load more" and "Show all" buttons never came back."""

    def test_an_opened_list_is_kept_only_on_the_way_back(self) -> None:
        node = node_binary()
        if not node:
            self.skipTest("Node.js is required to exercise the list state")
        module_url = (ROOT / "assets/site/catalogue-filters.js").as_uri()
        script = f"""
          const values = new Map();
          let type = "navigate";
          globalThis.window = {{
            location: new URL("https://archive.example/media.html"),
            performance: {{ getEntriesByType: () => [{{ type }}] }},
            history: {{}},
            sessionStorage: {{
              getItem: (key) => values.has(key) ? values.get(key) : null,
              setItem: (key, value) => values.set(key, value),
              removeItem: (key) => values.delete(key),
            }},
          }};
          const {{ createListDepth, markListReturn }} = await import({json.dumps(module_url)});
          values.set("kaper:list-depth:media", JSON.stringify(
            {{ address: "/media.html", href: "records/media/M030/", visible: 90, showingAll: true }}));
          const open = (navigation) => {{
            type = navigation;
            return createListDepth("media", null).showingAll();
          }};
          const result = {{ menu: open("navigate"), reload: open("reload"), back: open("back_forward") }};
          markListReturn("media");
          result.link = open("navigate");
          result.menuAfterLink = open("navigate");
          markListReturn("work");
          result.otherList = open("navigate");
          process.stdout.write(JSON.stringify(result));
        """
        result = subprocess.run(
            [node, "--input-type=module", "--eval", script],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
        self.assertEqual(
            json.loads(result.stdout),
            {
                "menu": False,
                "reload": False,
                "back": True,
                "link": True,
                "menuAfterLink": False,
                "otherList": False,
            },
        )


if __name__ == "__main__":
    unittest.main()

"""The archive's own prose is written for readers. These checks keep out the
workflow formulas and mixed spellings that an editorial review removed."""

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "data/public/v1"

PROSE = {
    "publicNote", "researchNote", "scopeNote", "note", "shortDescription",
    "longDescription", "publicCaption", "description", "altText",
    "lifeDatesNote", "attributionNote", "rightsNote", "publicCreditLine",
}
FORMULAS = re.compile(
    r"structured (?:date|year)|listening[- ]reference|scholarly identification"
    r"|not independently (?:established|verified)|remains? unresolved"
    r"|retained as probable|uploader-(?:level|supplied)|project researcher"
    r"|do not mark rights|second Media record|archival trace",
    re.IGNORECASE,
)
SPELLINGS = re.compile(
    r"\bdigitis|\brecognis|\bnaturalis|\bbaptis(?:ed|ing)|\bLCNAF\b|\bFilmportal\b"
    r"|\bUniFrance\b|Rhein- und Ruhrzeitung|Kurier Warszawski|St\. Alexander|Skrynnikov"
    r"|UPenn/Ockerbloom|\breuse license\b|\bU\.S\. (?:Copyright term|Photograph)\b"
)


def prose():
    for path in sorted(PUBLIC.glob("*.json")):
        for record in json.loads(path.read_text(encoding="utf-8")).get("records") or []:
            for field in sorted(PROSE & record.keys()):
                if isinstance(record[field], str):
                    yield f"{path.stem} {record['id']} {field}", record[field]


class EditorialStyleTests(unittest.TestCase):
    def assert_absent(self, pattern):
        found = [f"{where}: {match.group(0)}" for where, text in prose()
                 for match in [pattern.search(text)] if match]
        self.assertEqual(found, [])

    def test_workflow_formulas_stay_out_of_the_prose(self):
        self.assert_absent(FORMULAS)

    def test_names_and_spellings_have_one_form(self):
        self.assert_absent(SPELLINGS)

    def test_sentences_are_cleanly_joined(self):
        self.assert_absent(re.compile(r"\w—\w|  | [,;.](?:\s|$)(?!\.)|(?<=[a-z])\.\.(?!\.)"))

    def test_links_are_not_rewritten_with_the_prose(self):
        """A link holds a file name as its host spells it. Making a name
        uniform in the prose must not put spaces or prose hyphenation into it."""
        found = []
        for path in sorted(PUBLIC.glob("*.json")):
            for record in json.loads(path.read_text(encoding="utf-8")).get("records") or []:
                for field, value in record.items():
                    if isinstance(value, str) and value.startswith("http") and re.search(r"\s", value):
                        found.append(f"{record.get('id')} {field}: {value}")
        self.assertEqual(found, [])


if __name__ == "__main__":
    unittest.main()

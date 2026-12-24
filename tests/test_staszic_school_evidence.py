import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def records(name):
    return {row['id']: row for row in json.loads((ROOT / 'data/public/v1' / (name + '.json')).read_text())['records']}


class StaszicSchoolEvidenceTest(unittest.TestCase):
    def test_admission_date_comes_from_the_matura_certificate_not_the_school_report(self):
        event = records('timeline-events')['TE0002']
        source = records('sources')['SRC0948']
        media = records('media')['M464']
        self.assertEqual(event['displayDate'], '1 September 1915')
        self.assertEqual(event['dateStart'], '1915-09-01')
        self.assertIn('6 September', event['longDescription'])
        self.assertIn('without naming them', event['longDescription'])
        self.assertIn('It does not name them', source['researchNote'])
        self.assertIn('M464', event['mediaIds'])
        self.assertIn('M464', source['mediaIds'])
        self.assertEqual(media['sourceIds'], ['SRC0948'])
        self.assertIn('TE0002', media['timelineEventIds'])
        self.assertTrue((ROOT / media['assetPath']).is_file())

    def test_later_school_site_is_linked_with_date_qualification(self):
        event = records('timeline-events')['TE0002']
        place = records('places')['PL009']
        self.assertIn('PL009', event['placeIds'])
        self.assertIn('TE0002', place['timelineEventIds'])
        self.assertIn('completed only in 1916', event['longDescription'])
        self.assertIn('completed in 1916, a year after he entered the school', place['publicNote'])

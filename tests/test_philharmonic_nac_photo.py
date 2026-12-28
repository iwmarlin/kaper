import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class PhilharmonicNacPhotoTests(unittest.TestCase):
    def test_photo_source_and_place_are_connected(self):
        def records(table):
            return {r['id']: r for r in json.loads((ROOT / 'data/public/v1' / (table + '.json')).read_text())['records']}

        media, sources, places = records('media'), records('sources'), records('places')
        photo = media['M463']
        self.assertTrue((ROOT / photo['assetPath']).is_file())
        self.assertEqual(photo['sourceIds'], ['SRC0014'])
        self.assertIn('M463', sources['SRC0014']['mediaIds'])
        self.assertIn('M463', places['PL017']['mediaIds'])
        self.assertEqual(photo['rightsStatus'], 'public_domain')

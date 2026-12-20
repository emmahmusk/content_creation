from unittest.mock import patch

from django.core.cache import cache
from django.test import SimpleTestCase

from .discovery import search_people


class PublicRecordDiscoveryTests(SimpleTestCase):
    def setUp(self):
        cache.clear()

    def test_all_search_keeps_people_and_brands_but_excludes_other_entities(self):
        search = {"search": [
            {"id": "Q101", "label": "Ada Artist", "description": "Nigerian singer"},
            {"id": "Q102", "label": "Example Co", "description": "clothing company"},
            {"id": "Q103", "label": "Example Film", "description": "film"},
        ]}
        entities = {"entities": {
            "Q101": self._entity("Q5"),
            "Q102": self._entity("Q783794"),
            "Q103": self._entity("Q11424"),
        }}
        with patch("apps.hub.discovery._request_json", side_effect=[search, entities]):
            results = search_people("example", "all")
        self.assertEqual([item["name"] for item in results], ["Ada Artist", "Example Co"])
        self.assertEqual(results[1]["wikidata_url"], "https://www.wikidata.org/wiki/Q102")

    def test_brand_category_accepts_brand_instance_without_matching_description(self):
        search = {"search": [
            {"id": "Q201", "label": "Example Label", "description": "sportswear"},
            {"id": "Q202", "label": "Sam Artist", "description": "singer and company founder"},
        ]}
        entities = {"entities": {"Q201": self._entity("Q431289"), "Q202": self._entity("Q5")}}
        with patch("apps.hub.discovery._request_json", side_effect=[search, entities]):
            results = search_people("example", "brands")
        self.assertEqual([item["name"] for item in results], ["Example Label"])

    @staticmethod
    def _entity(instance_id):
        return {"claims": {"P31": [{"mainsnak": {"datavalue": {"value": {"id": instance_id}}}}]}}

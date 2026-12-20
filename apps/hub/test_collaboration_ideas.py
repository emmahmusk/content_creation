import uuid
from unittest.mock import patch
from django.test import TestCase
from django.urls import reverse
from .models import CollaborationIdea, BrandBrief


class CollaborationIdeaFlowTests(TestCase):
    def payload(self, **overrides):
        data = dict(request_key=str(uuid.uuid4()), kind="artists", first_name="Tems", second_name="Rihanna", idea="A joint acoustic performance", contact_name="A fan", email="fan@example.com", consent="on")
        data.update(overrides)
        return data

    def test_fan_submission_and_replay(self):
        data = self.payload()
        url = reverse("hub:collaboration-idea")
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertRedirects(self.client.post(url, data), reverse("hub:collaboration-idea-received"))
        self.assertEqual(self.client.post(url, data).status_code, 302)
        self.assertEqual(CollaborationIdea.objects.count(), 1)
        self.assertIsNone(CollaborationIdea.objects.get().submitted_by)
        self.assertEqual(BrandBrief.objects.count(), 0)

    def test_brand_pairing_and_rate_limit(self):
        url = reverse("hub:collaboration-idea")
        self.assertEqual(self.client.post(url, self.payload(kind="brand", first_name="A brand")).status_code, 302)
        self.assertEqual(self.client.post(url, self.payload()).status_code, 400)
        self.assertEqual(CollaborationIdea.objects.count(), 1)

    def test_consent_and_distinct_names_required(self):
        url = reverse("hub:collaboration-idea")
        for data in [self.payload(consent=""), self.payload(second_name="tems"), self.payload(kind="invalid")]:
            self.assertEqual(self.client.post(url, data).status_code, 400)
        self.assertFalse(CollaborationIdea.objects.exists())

    @patch("apps.hub.views.search_collaboration_entities")
    def test_wikidata_assisted_search(self, search):
        search.return_value = [{"id": "Q42", "name": "A singer", "description": "musician", "url": "https://www.wikidata.org/wiki/Q42"}]
        response = self.client.get(reverse("hub:collaboration-search"), {"q": "A singer"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["results"][0]["id"], "Q42")
        self.assertEqual(self.client.get(reverse("hub:collaboration-search"), {"q": "a"}).json()["results"], [])

    def test_selected_wikidata_ids_are_saved(self):
        response = self.client.post(reverse("hub:collaboration-idea"), self.payload(first_wikidata_id="Q123", second_wikidata_id="Q456"))
        self.assertEqual(response.status_code, 302)
        idea = CollaborationIdea.objects.get()
        self.assertEqual((idea.first_wikidata_id, idea.second_wikidata_id), ("Q123", "Q456"))

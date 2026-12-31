from unittest.mock import MagicMock, patch

from django.core.cache import cache
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from .regulatory_guide import ai_context, answer_question, selection
from .regulatory_discovery import discovery_selection, wikidata_leads, official_source_leads, discovery_orientation
from .regulatory_retrieval import _read_source


@override_settings(SECURE_SSL_REDIRECT=False, ALLOWED_HOSTS=["testserver"],
    STORAGES={"default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
              "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}})
class RegulatoryGuideTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_brand_entry_and_selector_render(self):
        brand = self.client.get(reverse("hub:brands"))
        self.assertContains(brand, reverse("hub:regulatory-guide"))
        self.assertContains(brand, "Regulatory guide ↗")
        page = self.client.get(reverse("hub:regulatory-guide"))
        self.assertContains(page, "What do you do?")
        self.assertContains(page, "Ready to find a creator? Explore the Sprint")
        self.assertContains(page, 'name="csrfmiddlewaretoken"')
        self.assertContains(page, 'name="country" form="regulatory-form"')
        self.assertContains(page, '<option value="NG" selected>Nigeria</option>')
        self.assertContains(page, '<option value="GH">Ghana</option>')

    def test_other_country_is_discovery_only_and_nigeria_remains_source_backed(self):
        url = reverse("hub:regulatory-guide-map")
        nigeria = self.client.get(url, {"country": "NG", "business_type": "gateway"}).json()
        self.assertEqual(nigeria["jurisdiction"], "Nigeria (federal)")
        self.assertIn("pssp", {card["id"] for card in nigeria["cards"]})

        ghana = self.client.get(url, {"country": "GH", "business_type": "local_food", "niche": "snacks"}).json()
        self.assertEqual(ghana["mode"], "discovery")
        self.assertEqual(ghana["jurisdiction"], "Ghana")
        self.assertIn("made in Ghana", ghana["business_type"])
        self.assertEqual({card["id"] for card in ghana["cards"]}, {"registration", "sector"})
        self.assertTrue(all(not card["sources"] for card in ghana["cards"]))
        self.assertNotIn("NAFDAC", str(ghana))
        local_equipment = self.client.get(url, {"country": "GH", "business_type": "engineering_goods", "niche": "local"}).json()
        self.assertEqual(local_equipment["niche"], "Made in Ghana")
        self.assertEqual(self.client.get(url, {"country": "XX", "business_type": "gateway"}).status_code, 400)

    @patch("apps.hub.views.regulatory_discovery_orientation", return_value="Check the current official registry.")
    @patch("apps.hub.views.regulatory_wikidata_leads", return_value=[{"label": "Ghana agency", "url": "https://www.wikidata.org/wiki/Q1"}])
    def test_other_country_insight_returns_leads_without_nigeria_followup(self, leads, orientation):
        data = {"country": "GH", "business_type": "gateway", "niche": "merchant"}
        insight = self.client.post(reverse("hub:regulatory-guide-insight"), data)
        self.assertEqual(insight.status_code, 200)
        self.assertEqual(insight.json()["leads"][0]["label"], "Ghana agency")
        leads.assert_called_once()
        orientation.assert_called_once()
        question = self.client.post(reverse("hub:regulatory-guide-ask"), {**data, "question": "Where should I begin?"})
        self.assertEqual(question.status_code, 400)

    @patch("apps.hub.views.regulatory_discovery_orientation", return_value="")
    @patch("apps.hub.views.regulatory_wikidata_leads")
    def test_uk_medical_preview_uses_official_sources(self, wikidata, _orientation):
        result = discovery_selection("GB", "medical_practice", niche="doctor")
        leads = official_source_leads(result)
        self.assertEqual([item["label"] for item in leads],
                         ["UK government licence finder", "UK legislation", "General Medical Council"])
        self.assertTrue(all(item["source"] == "official" for item in leads))
        response = self.client.post(reverse("hub:regulatory-guide-insight"),
                                    {"country": "GB", "business_type": "medical_practice", "niche": "doctor"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["leads"], leads)
        wikidata.assert_not_called()

    @patch("apps.hub.regulatory_discovery.requests.get")
    def test_wikidata_country_leads_are_limited_to_matching_records(self, get):
        result = discovery_selection("GH", "local_food")

        def fake_get(_url, *, params, **_kwargs):
            response = MagicMock()
            if params["action"] == "wbsearchentities":
                data = {"search": [{"id": "Q117"}]}
            elif params["action"] == "wbgetentities" and params["props"] == "claims":
                data = {"entities": {"Q117": {"claims": {"P297": [
                    {"mainsnak": {"datavalue": {"value": "GH"}}}]}}}}
            elif params["action"] == "query":
                data = {"query": {"search": ([{"title": "Q123"}, {"title": "Q789"}]
                                             if "registrar" in params["srsearch"] else [{"title": "Q456"}])}}
            else:
                data = {"entities": {"Q123": {"labels": {"en": {"value": "Ghana business registry"}},
                                              "descriptions": {"en": {"value": "Government registry"}}},
                                     "Q456": {"labels": {"en": {"value": "A Ghanaian restaurant"}},
                                              "descriptions": {"en": {"value": "restaurant"}}},
                                     "Q789": {"labels": {"en": {"value": "Firm v. Registrar"}},
                                              "descriptions": {"en": {"value": "Supreme Court of Ghana case"}}}}}
            response.json.return_value = data
            return response

        get.side_effect = fake_get
        leads = wikidata_leads(result)
        self.assertEqual([item["url"] for item in leads], ["https://www.wikidata.org/wiki/Q123"])
        self.assertEqual(get.call_count, 5)

    @override_settings(GROQ_API_KEY="test-key")
    @patch("apps.hub.regulatory_discovery.groq_provider.generate_json", return_value={"overview": "A fee of ₦100 applies."})
    def test_discovery_ai_does_not_show_fee_claims(self, generate_json):
        result = discovery_selection("GH", "gateway")
        self.assertEqual(discovery_orientation(result, []), "")
        self.assertIn("Wikidata records in particular are unverified", generate_json.call_args.args[0])

    def test_business_type_filters_and_optional_duties(self):
        url = reverse("hub:regulatory-guide-map")
        response = self.client.get(url, {"business_type": "gateway", "advertises": "true", "processes_data": "true"})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual({card["id"] for card in data["cards"]}, {"company", "pssp", "advert", "privacy"})
        self.assertTrue(all(card["sources"] and all(s["url"].startswith("https://") for s in card["sources"]) for card in data["cards"]))
        self.assertIn("Capital is not a fee", next(card for card in data["cards"] if card["id"] == "pssp")["fee"])
        self.assertEqual(self.client.get(url, {"business_type": "unknown"}).status_code, 400)
        for business_type, expected in (("local_goods", "mancap"), ("imported_goods", "soncap"),
                                        ("local_drugs", "local_drugs"), ("imported_drugs", "imported_drugs")):
            cards = self.client.get(url, {"business_type": business_type}).json()["cards"]
            self.assertIn(expected, {card["id"] for card in cards})
            self.assertTrue(next(card for card in cards if card["id"] == expected)["sources"])
        imported_cosmetics = self.client.get(url, {"business_type": "imported_goods", "niche": "cosmetics"}).json()["cards"]
        self.assertIn("cosmetics_import", {card["id"] for card in imported_cosmetics})
        self.assertNotIn("soncap", {card["id"] for card in imported_cosmetics})
        self.assertEqual(self.client.get(url, {"business_type": "imported_goods", "niche": "invented"}).status_code, 400)
        for business_type, expected in (("engineering_firm", "coren"), ("medical_practice", "mdcn_practice"),
                                        ("law_practice", "legal_practice"), ("software_service", "privacy")):
            cards = self.client.get(url, {"business_type": business_type}).json()["cards"]
            self.assertIn(expected, {card["id"] for card in cards})

    def test_ai_failure_preserves_sourced_cards_and_csrf_is_enforced(self):
        client = Client(enforce_csrf_checks=True)
        insight = reverse("hub:regulatory-guide-insight")
        self.assertEqual(client.post(insight, {"business_type": "isp"}).status_code, 403)
        with override_settings(GROQ_API_KEY=""):
            response = self.client.post(insight, {"business_type": "isp"})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["enhanced"])
        self.assertEqual({card["id"] for card in selection("isp")["cards"]}, {"company", "isp"})

    @override_settings(GROQ_API_KEY="test-key")
    @patch("apps.hub.regulatory_guide.wikidata_discovery", return_value=[])
    @patch("apps.hub.regulatory_guide.groq_provider.generate_json")
    def test_ai_only_returns_existing_card_ids_and_rejects_fee_claims(self, generate_json, _discovery):
        generate_json.return_value = {"overview": "A licence costs ₦1 today.", "priority_ids": ["pssp", "made_up", "company", "pssp"]}
        result = ai_context("gateway", selection("gateway"))
        self.assertEqual(result["priority_ids"], ["pssp", "company"])
        self.assertEqual(result["overview"], "")
        self.assertEqual(generate_json.call_args.kwargs["timeout"], (4, 18))

    @patch("apps.hub.views.regulatory_answer_question")
    def test_follow_up_question_is_validated_and_returns_cited_answer(self, answer_question):
        url = reverse("hub:regulatory-guide-ask")
        self.assertEqual(self.client.post(url, {"business_type": "isp", "question": "Hi"}).status_code, 400)
        answer_question.return_value = {"answer": "Check the NCC application route.", "sources": [{"publisher": "NCC", "url": "https://ncc.gov.ng/", "title": "NCC"}]}
        response = self.client.post(url, {"business_type": "isp", "question": "Where do I start?"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["sources"][0]["publisher"], "NCC")

    @override_settings(GROQ_API_KEY="test-key")
    @patch("apps.hub.regulatory_guide.retrieve_passages", return_value=[{
        "source": {"title": "NCC guidance", "publisher": "NCC", "url": "https://ncc.gov.ng/operators/regulations-guidelines/regulations"},
        "location": "web page", "text": "The NCC guidance sets out the application route for internet service providers."}])
    @patch("apps.hub.regulatory_guide.groq_provider.generate_json")
    def test_question_rejects_uncited_answer(self, generate_json, _retrieve):
        generate_json.return_value = {"answer": "An unsupported legal claim.", "passage_ids": ["invented"]}
        answer = answer_question("What licence is required?", selection("isp"))
        self.assertIn("do not establish", answer["answer"])
        self.assertEqual(answer["sources"], [])

    @override_settings(GROQ_API_KEY="test-key")
    @patch("apps.hub.regulatory_guide.retrieve_passages", return_value=[{
        "source": {"title": "NCC guidance", "publisher": "NCC", "url": "https://ncc.gov.ng/operators/regulations-guidelines/regulations"},
        "location": "page 2", "text": "The NCC guidance sets out the application route for internet service providers."}])
    @patch("apps.hub.regulatory_guide.groq_provider.generate_json", return_value={"answer": "Check the NCC application route.", "passage_ids": ["P1"]})
    def test_question_returns_retrieved_excerpt_and_link(self, _generate, _retrieve):
        answer = answer_question("How do I apply?", selection("isp"))
        self.assertEqual(answer["sources"][0]["location"], "page 2")
        self.assertIn("application route", answer["sources"][0]["excerpt"])

    @patch("apps.hub.regulatory_retrieval.requests.get")
    def test_retriever_reads_official_html_and_rejects_other_hosts(self, get):
        response = MagicMock()
        response.status_code = 200
        response.headers = {"Content-Type": "text/html"}
        response.iter_content.return_value = [b"<html><main><p>NCC application guidance explains the licence application route and documents to prepare before submission.</p></main></html>"]
        response.__enter__.return_value = response
        get.return_value = response
        self.assertEqual(_read_source({"url": "https://example.com/licence"}), [])
        self.assertEqual(get.call_count, 0)
        passages = _read_source({"url": "https://ncc.gov.ng/test-guide"})
        self.assertIn("application route", passages[0]["text"])

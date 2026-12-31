import uuid
import re
from io import BytesIO
from unittest.mock import Mock
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from .models import CollaborationIdea, CollaborationIdeaVote, CollaborationShareVisit, BrandBrief


class CollaborationIdeaFlowTests(TestCase):
    @patch("apps.hub.collaboration_images.resolve_side_image")
    @override_settings(CLOUDINARY_CLOUD_NAME="demo", CLOUDINARY_API_KEY="test", CLOUDINARY_API_SECRET="test")
    def test_failed_artwork_storage_does_not_drop_an_idea(self, resolve):
        from .collaboration_images import CollaborationImageError

        resolve.side_effect = [CollaborationImageError(), {"url": "https://res.cloudinary.com/demo/second.jpg"}]
        response = self.client.post(reverse("hub:collaboration-idea"), self.payload(share_publicly="on"))
        self.assertEqual(response.status_code, 302)
        idea = CollaborationIdea.objects.get()
        self.assertEqual(idea.first_portrait, {})
        self.assertEqual(idea.second_portrait["url"], "https://res.cloudinary.com/demo/second.jpg")


    @patch("apps.hub.public_collaborations.wikidata_portraits", return_value={})
    def test_public_idea_share_link_opens_focused_vote_card_and_counts_daily_visitors(self, portraits):
        from .public_collaborations import pairing_key

        response = self.client.post(reverse("hub:collaboration-idea"), self.payload(share_publicly="on"))
        self.assertEqual(response.status_code, 302)
        idea = CollaborationIdea.objects.get()
        receipt = self.client.get(reverse("hub:collaboration-idea-received"))
        share_url = reverse("hub:collaboration-share-visit", args=[idea.request_key])
        self.assertContains(receipt, share_url)
        self.assertContains(receipt, "Download card")
        self.assertContains(receipt, 'href="#share-your-idea"')
        self.assertContains(receipt, 'id="share-your-idea"')
        self.assertContains(receipt, "social-platforms.svg#whatsapp")
        self.assertContains(receipt, "social-platforms.svg#x")
        self.assertContains(receipt, "social-platforms.svg#facebook")
        self.assertNotContains(receipt, idea.email)

        key = pairing_key(idea.kind, idea.first_name, idea.second_name, idea.debate_platform)
        expected = f"{reverse('hub:public-collaboration-ideas')}?focus={key}#pairing-{key}"
        self.assertEqual(self.client.get(share_url).url, expected)
        self.assertEqual(self.client.get(share_url).url, expected)
        self.assertEqual(CollaborationShareVisit.objects.filter(idea=idea).count(), 1)

        other_browser = Client()
        self.assertEqual(other_browser.get(share_url).url, expected)
        self.assertEqual(CollaborationShareVisit.objects.filter(idea=idea).count(), 2)
        self.assertEqual(Client(HTTP_USER_AGENT="facebookexternalhit/1.1").get(share_url).url, expected)
        self.assertEqual(CollaborationShareVisit.objects.filter(idea=idea).count(), 2)
        board = other_browser.get(expected)
        self.assertContains(board, f'id="pairing-{key}"')
        self.assertNotContains(board, "Log in to vote")
        self.assertContains(board, "Log in to upvote")
        self.assertContains(board, "| Vote on Kraftaa")
        self.assertEqual(CollaborationIdeaVote.objects.count(), 0)

    def test_private_idea_does_not_expose_a_share_link(self):
        response = self.client.post(reverse("hub:collaboration-idea"), self.payload())
        self.assertEqual(response.status_code, 302)
        idea = CollaborationIdea.objects.get()
        share_url = reverse("hub:collaboration-share-visit", args=[idea.request_key])
        self.assertNotContains(self.client.get(reverse("hub:collaboration-idea-received")), share_url)
        self.assertNotContains(self.client.get(reverse("hub:collaboration-idea-received")), 'href="#share-your-idea"')
        self.assertEqual(self.client.get(share_url).status_code, 404)
        self.assertFalse(CollaborationShareVisit.objects.exists())

    @patch("requests.get")
    def test_download_portrait_uses_saved_public_source_only(self, get):
        from PIL import Image

        idea = CollaborationIdea.objects.create(kind="artists", first_name="Davido", second_name="Wizkid",
            idea="A shared track", contact_name="A fan", email="fan@example.com",
            consented_at=timezone.now(), share_publicly=True, public_preview=True,
            first_portrait={"url": "https://thumb.wikimedia.org/wikipedia/commons/thumb/example.jpg"})
        path = reverse("hub:collaboration-share-portrait", args=[idea.request_key, "first"])
        self.assertEqual(self.client.get(path).status_code, 404)
        session = self.client.session
        session["hub_last_idea_key"] = str(idea.request_key)
        session.save()
        image = Image.new("RGB", (2, 2), "red")
        output = BytesIO()
        image.save(output, format="PNG")
        get.return_value = Mock(status_code=200, iter_content=lambda _: [output.getvalue()])
        result = self.client.get(path)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result["Content-Type"], "image/png")
        self.assertEqual(result.content, output.getvalue())
        self.assertEqual(self.client.get(reverse("hub:collaboration-share-portrait", args=[idea.request_key, "other"])).status_code, 404)
        idea.first_portrait = {"url": "https://example.com/private"}
        idea.save(update_fields=["first_portrait"])
        self.assertEqual(self.client.get(path).status_code, 404)
        self.assertEqual(get.call_count, 1)

    def test_public_community_pitches_link_is_in_signed_out_explore_menu(self):
        response = self.client.get(reverse("hub:collaboration-idea"))
        self.assertContains(response, "Community pitches")
        self.assertContains(response, reverse("hub:public-collaboration-ideas"))
        self.assertEqual(self.client.get(reverse("hub:public-collaboration-ideas")).status_code, 200)

    @patch("apps.hub.views.search_people", return_value=[])
    def test_public_talent_search_invites_missing_creator_to_register(self, search):
        response = self.client.get(reverse("hub:artist-opportunities"), {"q": "New Performer"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "New Performer isn’t showing up yet.")
        self.assertContains(response, "Get started with your profile")
        self.assertContains(response, reverse("register") + "?next=" + reverse("hub:creator-profile"))

    def payload(self, **overrides):
        data = dict(request_key=str(uuid.uuid4()), kind="artists", first_name="Tems", second_name="Rihanna", idea="A joint acoustic performance", contact_name="A fan", email="fan@example.com", consent="on")
        data.update(overrides)
        if data["kind"] == "debate" and "debate_topic" not in overrides:
            data["debate_topic"] = "Creativity in the age of AI"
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

    @patch("apps.hub.collaboration_images.store_collaboration_image")
    def test_fight_keeps_selected_wikidata_and_youtube_images(self, store_image):
        from .collaboration_images import with_portrait_tokens

        wikidata = with_portrait_tokens([{"name": "Anthony Joshua", "image": {"url": "https://upload.wikimedia.org/wikipedia/commons/a/aj.jpg"}}], "wikidata")[0]
        youtube = with_portrait_tokens([{"name": "Jake Paul", "image": {"url": "https://yt3.googleusercontent.com/jake=s240"}}], "youtube")[0]
        store_image.side_effect = lambda image, identity: {"url": "https://res.cloudinary.com/demo/image/upload/" + ("aj.jpg" if "Anthony" in identity else "jake.jpg"), "public_id": identity}
        response = self.client.post(reverse("hub:collaboration-idea"), self.payload(
            kind="fight", first_name="Anthony Joshua", first_wikidata_id="Q123",
            first_portrait_token=wikidata["portrait_token"], second_name="Jake Paul",
            second_source="youtube", second_youtube_channel_id="UC1234567890123456789012",
            second_portrait_token=youtube["portrait_token"], share_publicly="on",
        ))
        self.assertEqual(response.status_code, 302)
        idea = CollaborationIdea.objects.get()
        self.assertTrue(idea.first_portrait["url"].endswith("aj.jpg"))
        self.assertTrue(idea.second_portrait["url"].endswith("jake.jpg"))
        receipt = self.client.get(reverse("hub:collaboration-idea-received"))
        self.assertContains(receipt, idea.first_portrait["url"])
        self.assertContains(receipt, idea.second_portrait["url"])

    @patch("apps.hub.collaboration_images.resolve_side_image")
    def test_receipt_repairs_older_fight_without_saved_portraits(self, resolve):
        idea = CollaborationIdea.objects.create(
            kind="fight", first_name="Anthony Joshua", first_wikidata_id="Q123",
            second_name="Jake Paul", second_source="youtube",
            second_youtube_channel_id="UC1234567890123456789012", idea="A fight",
            contact_name="A fan", email="fan@example.com", consented_at=timezone.now(),
        )
        session = self.client.session
        session["hub_last_idea_key"] = str(idea.request_key)
        session.save()
        resolve.side_effect = lambda data, side: {"url": f"https://res.cloudinary.com/demo/image/upload/{side}.jpg", "public_id": side}
        response = self.client.get(reverse("hub:collaboration-idea-received"))
        self.assertEqual(response.status_code, 200)
        idea.refresh_from_db()
        self.assertTrue(idea.first_portrait["url"].endswith("first.jpg"))
        self.assertTrue(idea.second_portrait["url"].endswith("second.jpg"))

    @patch("apps.hub.management.commands.backfill_collaboration_portraits.resolve_side_image")
    def test_backfill_updates_older_board_idea_without_replacing_existing_art(self, resolve):
        existing = {"url": "https://res.cloudinary.com/demo/image/upload/first.jpg", "public_id": "first"}
        idea = CollaborationIdea.objects.create(
            kind="fight", first_name="Anthony Joshua", second_name="Jake Paul",
            second_source="youtube", second_youtube_channel_id="UC1234567890123456789012",
            first_portrait=existing, idea="A fight", contact_name="A fan",
            email="fan@example.com", consented_at=timezone.now(),
            share_publicly=True, public_preview=True,
        )
        resolve.return_value = {"url": "https://res.cloudinary.com/demo/image/upload/second.jpg", "public_id": "second"}
        call_command("backfill_collaboration_portraits")
        idea.refresh_from_db()
        self.assertEqual(idea.first_portrait, existing)
        self.assertEqual(idea.second_portrait, resolve.return_value)
        board = self.client.get(reverse("hub:public-collaboration-ideas"))
        self.assertContains(board, "https://res.cloudinary.com/demo/image/upload/second.jpg")

    @patch("apps.hub.collaboration_images.store_collaboration_image", side_effect=lambda image, identity: image)
    @patch("apps.hub.youtube_directory.search_youtube_channels")
    @patch("apps.hub.discovery.search_collaboration_entities")
    def test_legacy_name_only_pairing_resolves_only_unambiguous_exact_images(self, wikidata, youtube, store):
        from .collaboration_images import resolve_side_image

        wikidata.return_value = [{"name": "Anthony Joshua", "image": {"url": "https://upload.wikimedia.org/wikipedia/commons/a/aj.jpg"}}]
        youtube.return_value = [{"name": "Jake Paul", "image": {"url": "https://yt3.googleusercontent.com/jake=s240"}}]
        data = {"kind": "fight", "first_name": "Anthony Joshua", "first_source": "",
                "second_name": "Jake Paul", "second_source": "youtube"}
        self.assertIn("aj.jpg", resolve_side_image(data, "first")["url"])
        self.assertIn("jake=s240", resolve_side_image(data, "second")["url"])
        youtube.return_value.append({"name": "Jake Paul", "image": {"url": "https://yt3.googleusercontent.com/impostor=s240"}})
        self.assertEqual(resolve_side_image(data, "second"), {})

    def test_brand_pairing_and_rate_limit(self):
        url = reverse("hub:collaboration-idea")
        self.assertEqual(self.client.post(url, self.payload(kind="brand", first_name="A brand")).status_code, 302)
        self.assertEqual(self.client.post(url, self.payload()).status_code, 400)
        self.assertEqual(CollaborationIdea.objects.count(), 1)

    @patch("apps.hub.public_collaborations.wikidata_portraits", return_value={})
    def test_existing_public_pairing_shows_notice_and_opens_exact_vote_card(self, portraits):
        from .public_collaborations import pairing_key

        CollaborationIdea.objects.create(kind="artists", first_name="Tems", second_name="Rihanna",
                                         idea="A shared stage", contact_name="A fan", email="first@example.com",
                                         consented_at=timezone.now(), share_publicly=True, public_preview=True)
        key = pairing_key("artists", "Tems", "Rihanna")
        response = self.client.post(reverse("hub:collaboration-idea"),
                                    self.payload(first_name=" rihanna ", second_name="TEMS"))
        self.assertEqual(response.status_code, 409)
        self.assertContains(response, "ALREADY IN THE ROOM", status_code=409)
        self.assertContains(response, f"?focus={key}", status_code=409)
        self.assertEqual(CollaborationIdea.objects.count(), 1)
        preflight = self.client.get(reverse("hub:existing-collaboration-idea"),
                                    {"kind": "artists", "first": "Rihanna", "second": "Tems"})
        self.assertTrue(preflight.json()["exists"])
        self.assertEqual(preflight.json()["url"], f"{reverse('hub:public-collaboration-ideas')}?focus={key}")
        board = self.client.get(reverse("hub:public-collaboration-ideas"), {"focus": key})
        self.assertEqual(len(board.context["collaborations"]), 1)
        self.assertContains(board, f'id="pairing-{key}"')
        self.assertContains(board, "Browse all ideas")
        user = get_user_model().objects.create_user(username="focused_voter", password="test-password-123")
        self.client.force_login(user)
        voted = self.client.post(reverse("hub:public-collaboration-vote"),
                                 {"pairing_key": key, "choice": "up", "focus": key})
        self.assertEqual(voted.url, f"{reverse('hub:public-collaboration-ideas')}?focus={key}")

    def test_private_suggestion_is_not_exposed_by_duplicate_check(self):
        CollaborationIdea.objects.create(kind="artists", first_name="Tems", second_name="Rihanna",
                                         idea="Private idea", contact_name="A fan", email="first@example.com",
                                         consented_at=timezone.now(), share_publicly=False)
        preflight = self.client.get(reverse("hub:existing-collaboration-idea"),
                                    {"kind": "artists", "first": "Tems", "second": "Rihanna"})
        self.assertFalse(preflight.json()["exists"])
        response = self.client.post(reverse("hub:collaboration-idea"), self.payload(share_publicly="on"))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(CollaborationIdea.objects.count(), 2)

    def test_debate_stage_is_part_of_duplicate_match(self):
        CollaborationIdea.objects.create(kind="debate", first_name="Tems", second_name="Rihanna",
                                         debate_platform="YouTube Live", idea="A debate", contact_name="A fan",
                                         email="first@example.com", consented_at=timezone.now(),
                                         share_publicly=True, public_preview=True)
        response = self.client.post(reverse("hub:collaboration-idea"),
                                    self.payload(kind="debate", debate_platform="X Spaces"))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(CollaborationIdea.objects.count(), 2)

    @patch("apps.hub.public_collaborations.wikidata_portraits", return_value={})
    def test_curated_debate_topic_is_public_and_separates_votes(self, portraits):
        from .public_collaborations import pairing_key

        first = self.client.post(reverse("hub:collaboration-idea"), self.payload(
            kind="debate", debate_platform="YouTube Live", share_publicly="on", reasons=["debate_views"], idea="",
        ))
        self.assertEqual(first.status_code, 302)
        first_idea = CollaborationIdea.objects.get()
        self.assertEqual(first_idea.debate_topic, "Creativity in the age of AI")
        board = self.client.get(reverse("hub:public-collaboration-ideas"))
        self.assertContains(board, "Proposed topic")
        self.assertContains(board, "Creativity in the age of AI")
        first_key = pairing_key("debate", "Tems", "Rihanna", "YouTube Live", first_idea.debate_topic)
        self.assertContains(board, f'id="pairing-{first_key}"')
        share = self.client.get(reverse("hub:collaboration-share-visit", args=[first_idea.request_key]))
        self.assertIn(f"?focus={first_key}", share.url)

        other = Client()
        second = other.post(reverse("hub:collaboration-idea"), self.payload(
            kind="debate", debate_platform="YouTube Live", debate_topic="Trust in a digital world",
            share_publicly="on", reasons=["debate_views"], idea="",
        ))
        self.assertEqual(second.status_code, 302)
        self.assertEqual(CollaborationIdea.objects.count(), 2)
        board = self.client.get(reverse("hub:public-collaboration-ideas"))
        self.assertEqual(len(board.context["collaborations"]), 2)
        self.assertNotEqual(board.context["collaborations"][0]["key"], board.context["collaborations"][1]["key"])

    @patch("apps.hub.public_collaborations.wikidata_portraits", return_value={})
    def test_custom_debate_topic_waits_for_review(self, portraits):
        custom = "Should our cities create more public creative spaces?"
        response = self.client.post(reverse("hub:collaboration-idea"), self.payload(
            kind="debate", debate_platform="Oxford Union", debate_topic=custom,
            share_publicly="on", reasons=["debate_views"], idea="",
        ))
        self.assertEqual(response.status_code, 302)
        idea = CollaborationIdea.objects.get()
        self.assertEqual(idea.debate_topic, custom)
        pending = self.client.get(reverse("hub:public-collaboration-ideas"))
        self.assertContains(pending, "In review")
        self.assertNotContains(pending, custom)
        preflight = self.client.get(reverse("hub:existing-collaboration-idea"), {
            "kind": "debate", "first": "Tems", "second": "Rihanna", "stage": "Oxford Union", "topic": custom,
        })
        self.assertFalse(preflight.json()["exists"])
        idea.public_approved = True
        idea.save(update_fields=["public_approved"])
        approved = self.client.get(reverse("hub:public-collaboration-ideas"))
        self.assertContains(approved, custom)
        self.assertTrue(self.client.get(reverse("hub:existing-collaboration-idea"), {
            "kind": "debate", "first": "Tems", "second": "Rihanna", "stage": "Oxford Union", "topic": custom,
        }).json()["exists"])

    def test_debate_requires_topic_and_discards_it_for_other_categories(self):
        url = reverse("hub:collaboration-idea")
        missing = self.client.post(url, self.payload(kind="debate", debate_platform="YouTube Live", debate_topic=""))
        self.assertContains(missing, "Choose a theme or write a clear debate topic", status_code=400)
        saved = self.client.post(url, self.payload(debate_topic="A private unrelated topic"))
        self.assertEqual(saved.status_code, 302)
        self.assertEqual(CollaborationIdea.objects.get().debate_topic, "")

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

    @patch("apps.hub.discovery._request_json")
    def test_collaboration_search_resolves_wikidata_occupation(self, request_json):
        from .discovery import search_collaboration_entities
        request_json.side_effect = [
            {"search": [{"id": "Q987654321", "label": "Example Civic Leader", "description": "public figure"}]},
            {"entities": {"Q987654321": {"claims": {"P106": [{"mainsnak": {"datavalue": {"value": {"id": "Q82955"}}}}]}}}},
            {"entities": {"Q82955": {"labels": {"en": {"value": "politician"}}}}},
        ]
        result = search_collaboration_entities("Example Civic Leader")[0]
        self.assertEqual(result["profession"], "politician")

    def test_selected_wikidata_ids_are_saved(self):
        response = self.client.post(reverse("hub:collaboration-idea"), self.payload(first_wikidata_id="Q123", second_wikidata_id="Q456"))
        self.assertEqual(response.status_code, 302)
        idea = CollaborationIdea.objects.get()
        self.assertEqual((idea.first_wikidata_id, idea.second_wikidata_id), ("Q123", "Q456"))

    @patch("apps.hub.views.search_collaboration_entities")
    @patch("apps.hub.public_collaborations.wikidata_portraits", return_value={})
    def test_selected_professions_are_saved_and_shown_on_debate_board(self, portraits, search):
        search.side_effect = lambda query: [{
            "id": "Q123" if query == "Peter Obi" else "Q456", "name": query,
            "description": "Nigerian politician", "profession": "politician",
        }]
        first = self.client.get(reverse("hub:collaboration-search"), {"q": "Peter Obi"}).json()["results"][0]
        second = self.client.get(reverse("hub:collaboration-search"), {"q": "Oluremi Tinubu"}).json()["results"][0]
        self.assertEqual((first["profession_group"], second["profession_group"]), ("politics", "politics"))
        response = self.client.post(reverse("hub:collaboration-idea"), self.payload(
            kind="debate", first_name=first["name"], second_name=second["name"],
            first_wikidata_id=first["id"], second_wikidata_id=second["id"],
            first_profession_token=first["profession_token"], second_profession_token=second["profession_token"],
            debate_platform="YouTube Live", debate_topic="Building trust in public leadership", share_publicly="on",
        ))
        self.assertEqual(response.status_code, 302)
        idea = CollaborationIdea.objects.get()
        self.assertEqual((idea.first_profession, idea.second_profession), ("politician", "politician"))
        board = self.client.get(reverse("hub:public-collaboration-ideas"))
        self.assertContains(board, "FIRST VOICE")
        self.assertContains(board, "SECOND VOICE")
        self.assertContains(board, ">Politician</strong>", count=2)

    @patch("apps.hub.public_collaborations.wikidata_portraits", return_value={})
    def test_public_professions_also_appear_for_artists_and_fights(self, portraits):
        for kind, first, first_profession, second, second_profession in [
            ("artists", "Davido", "record producer", "Wizkid", "singer"),
            ("fight", "Anthony Joshua", "boxer", "Tyson Fury", "boxer"),
        ]:
            CollaborationIdea.objects.create(kind=kind, first_name=first, second_name=second,
                first_profession=first_profession, second_profession=second_profession,
                idea="A fan idea", contact_name="A fan", email=f"{kind}@example.com",
                consented_at=timezone.now(), share_publicly=True, public_preview=True)
        board = self.client.get(reverse("hub:public-collaboration-ideas"))
        self.assertContains(board, "FIRST ARTIST")
        self.assertContains(board, "SECOND ARTIST")
        self.assertContains(board, "Record producer")
        self.assertContains(board, "Singer")
        self.assertContains(board, "FIRST CONTENDER")
        self.assertContains(board, "SECOND CONTENDER")
        self.assertContains(board, ">Boxer</strong>", count=2)

    def test_unverified_profession_token_is_not_saved(self):
        response = self.client.post(reverse("hub:collaboration-idea"), self.payload(
            first_wikidata_id="Q123", first_profession_token="not-a-valid-token",
        ))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(CollaborationIdea.objects.get().first_profession, "")

    @patch("apps.hub.management.commands.backfill_collaboration_professions.wikidata_professions", return_value={"Q123": "politician", "Q456": "politician"})
    def test_existing_ideas_can_backfill_professions(self, lookup):
        idea = CollaborationIdea.objects.create(
            kind="debate", first_name="Peter Obi", second_name="Oluremi Tinubu",
            first_wikidata_id="Q123", second_wikidata_id="Q456", contact_name="A fan",
            email="fan@example.com", consented_at=timezone.now(), idea="A respectful conversation",
        )
        call_command("backfill_collaboration_professions", verbosity=0)
        idea.refresh_from_db()
        self.assertEqual((idea.first_profession, idea.second_profession), ("politician", "politician"))
        lookup.assert_called_once()

    @patch("apps.hub.podcast_directory.search_podcasts")
    def test_podcast_search_and_manual_show_submission(self, search):
        search.return_value = [{"id": "123", "name": "A real show", "creator": "A host", "artwork": ""}]
        results = self.client.get(reverse("hub:podcast-search"), {"q": "real show", "source": "apple"})
        self.assertEqual(results.json()["results"][0]["name"], "A real show")
        self.assertEqual(self.client.get(reverse("hub:podcast-search"), {"q": "r", "source": "apple"}).json()["results"], [])
        self.assertEqual(self.client.post(reverse("hub:collaboration-idea"), self.payload(kind="podcast", first_name="Tems", second_name="A real show", second_wikidata_id="", show_directory_id="123")).status_code, 302)
        idea = CollaborationIdea.objects.get()
        self.assertEqual(idea.show_directory_id, "123")
        self.assertEqual(idea.second_name, "A real show")

    def test_spotify_is_visible_as_show_source_and_saves_name_without_apple_id(self):
        form_page = self.client.get(reverse("hub:collaboration-idea"), {"kind": "podcast"})
        self.assertContains(form_page, '<option value="spotify">Spotify</option>')
        saved = self.client.post(reverse("hub:collaboration-idea"), self.payload(
            kind="podcast", first_name="Tems", second_name="A Spotify show", show_source="spotify",
            show_directory_id="", second_wikidata_id="",
        ))
        self.assertEqual(saved.status_code, 302)
        idea = CollaborationIdea.objects.get()
        self.assertEqual(idea.second_name, "A Spotify show")
        self.assertEqual(idea.show_directory_id, "")
        self.assertEqual(idea.show_source, "spotify")

    def test_artist_source_choices_save_without_a_wikidata_identity(self):
        page = self.client.get(reverse("hub:collaboration-idea"), {"kind": "podcast"})
        self.assertContains(page, 'data-artist-source-option')
        self.assertContains(page, '<option value="apple">Apple Music</option>')
        for source in ("spotify", "apple"):
            with self.subTest(source=source):
                response = self.client.post(reverse("hub:collaboration-idea"), self.payload(
                    first_source=source, first_wikidata_id="Q123", first_name="Tems",
                    second_name=f"A show on {source}", kind="podcast",
                ))
                self.assertEqual(response.status_code, 302)
                idea = CollaborationIdea.objects.latest("pk")
                self.assertEqual(idea.first_source, source)
                self.assertEqual(idea.first_wikidata_id, "")
                session = self.client.session
                session.pop("hub_last_idea", None)
                session.save()

    @patch("apps.hub.apple_artist_directory.search_apple_artists")
    @override_settings(CLOUDINARY_CLOUD_NAME="")
    def test_apple_artist_portrait_is_saved_for_receipt_and_download(self, search):
        portrait = {"url": "https://thumb.wikimedia.org/wikipedia/commons/thumb/t/Tems.jpg/420px-Tems.jpg",
                    "source_url": "https://commons.wikimedia.org/wiki/File:Tems.jpg",
                    "author": "A photographer", "license": "CC BY 4.0"}
        search.return_value = [{"id": "", "name": "Tems", "source": "Apple Music",
                                "url": "https://music.apple.com/us/artist/tems/1413909060",
                                "apple_artist_id": "1413909060", "description": "Artist", "image": portrait}]
        found = self.client.get(reverse("hub:collaboration-search"), {"q": "Tems", "source": "apple"})
        self.assertEqual(found.status_code, 200)
        row = found.json()["results"][0]
        self.assertEqual(row["image"], portrait)
        self.assertTrue(row["portrait_token"])
        saved = self.client.post(reverse("hub:collaboration-idea"), self.payload(
            first_source="apple", first_portrait_token=row["portrait_token"], share_publicly="on"))
        self.assertEqual(saved.status_code, 302)
        idea = CollaborationIdea.objects.get()
        self.assertEqual(idea.first_portrait, portrait)
        receipt = self.client.get(reverse("hub:collaboration-idea-received"))
        self.assertContains(receipt, portrait["url"])
        self.assertContains(receipt, portrait["author"])
        self.assertContains(receipt, reverse("hub:collaboration-share-portrait", args=[idea.request_key, "first"]))
        search.assert_called_once()

    @patch("apps.hub.apple_artist_directory.search_apple_artists")
    @override_settings(CLOUDINARY_CLOUD_NAME="")
    def test_apple_portrait_token_cannot_be_used_for_another_name_or_source(self, search):
        portrait = {"url": "https://thumb.wikimedia.org/example.jpg",
                    "source_url": "https://commons.wikimedia.org/wiki/File:Example.jpg", "author": "A", "license": "CC BY 4.0"}
        search.return_value = [{"id": "", "name": "Tems", "source": "Apple Music",
                                "url": "https://music.apple.com/us/artist/tems/1413909060",
                                "apple_artist_id": "1413909060", "description": "Artist", "image": portrait}]
        token = self.client.get(reverse("hub:collaboration-search"), {"q": "Tems", "source": "apple"}).json()["results"][0]["portrait_token"]
        saved = self.client.post(reverse("hub:collaboration-idea"), self.payload(
            first_source="spotify", first_portrait_token=token))
        self.assertEqual(saved.status_code, 302)
        self.assertEqual(CollaborationIdea.objects.get().first_portrait, {})

    @patch("apps.hub.apple_artist_directory.search_apple_artists")
    @override_settings(CLOUDINARY_CLOUD_NAME="")
    def test_second_apple_artist_portrait_is_saved(self, search):
        portrait = {"url": "https://thumb.wikimedia.org/wikipedia/commons/thumb/r/Rihanna.jpg/420px-Rihanna.jpg",
                    "source_url": "https://commons.wikimedia.org/wiki/File:Rihanna.jpg",
                    "author": "A photographer", "license": "CC BY 4.0"}
        search.return_value = [{"id": "", "name": "Rihanna", "source": "Apple Music",
                                "url": "https://music.apple.com/us/artist/rihanna/123",
                                "apple_artist_id": "123", "description": "Artist", "image": portrait}]
        token = self.client.get(reverse("hub:collaboration-search"), {"q": "Rihanna", "source": "apple"}).json()["results"][0]["portrait_token"]
        saved = self.client.post(reverse("hub:collaboration-idea"), self.payload(
            second_source="apple", second_portrait_token=token, share_publicly="on"))
        self.assertEqual(saved.status_code, 302)
        idea = CollaborationIdea.objects.get()
        self.assertEqual(idea.second_portrait, portrait)
        receipt = self.client.get(reverse("hub:collaboration-idea-received"))
        self.assertContains(receipt, reverse("hub:collaboration-share-portrait", args=[idea.request_key, "second"]))

    @patch("apps.hub.spotify_directory.search_spotify")
    @override_settings(CLOUDINARY_CLOUD_NAME="")
    def test_spotify_artist_receipt_displays_temporary_portrait(self, spotify):
        spotify.return_value = [{"name": "Tems", "image": {"url": "https://i.scdn.co/image/artist"},
                                 "url": "https://open.spotify.com/artist/example"}]
        saved = self.client.post(reverse("hub:collaboration-idea"), self.payload(
            first_source="spotify", kind="artists", first_name="Tems", second_name="Rihanna",
        ))
        self.assertEqual(saved.status_code, 302)
        receipt = self.client.get(reverse("hub:collaboration-idea-received"))
        self.assertContains(receipt, "https://i.scdn.co/image/artist")
        self.assertContains(receipt, "https://open.spotify.com/artist/example")
        self.assertEqual(CollaborationIdea.objects.get().first_portrait, {})

    @patch("apps.hub.spotify_directory.search_spotify")
    @override_settings(CLOUDINARY_CLOUD_NAME="")
    def test_spotify_artist_share_preview_reuses_artwork_without_exporting_it(self, spotify):
        spotify.return_value = [{"name": "Double Gee2x", "image": {"url": "https://i.scdn.co/image/artist"},
                                 "url": "https://open.spotify.com/artist/1rHgBi9laQFZlR4hhjeU4C"}]
        saved = self.client.post(reverse("hub:collaboration-idea"), self.payload(
            first_source="spotify", kind="artists", first_name="Double Gee2x", second_name="Another creator",
            share_publicly="on",
        ))
        self.assertEqual(saved.status_code, 302)
        receipt = self.client.get(reverse("hub:collaboration-idea-received"))
        self.assertContains(receipt, "https://i.scdn.co/image/artist")
        self.assertContains(receipt, 'data-card-preview="first" class="collaboration-share-spotify-art"><img src="https://i.scdn.co/image/artist"')
        self.assertContains(receipt, 'data-first-image=""')
        self.assertNotContains(receipt, 'data-card-upload')
        self.assertNotContains(receipt, 'class="collaboration-received-credits"')
        self.assertEqual(CollaborationIdea.objects.get().first_portrait, {})

    @patch("apps.hub.podcast_directory.search_podcasts")
    @patch("apps.hub.spotify_directory.search_spotify")
    @override_settings(CLOUDINARY_CLOUD_NAME="")
    def test_spotify_receipt_uses_temporary_artwork_without_saving_it(self, spotify, apple):
        spotify.return_value = [{"name": "A Spotify show", "artwork": "https://i.scdn.co/image/example",
                                 "url": "https://open.spotify.com/show/example"}]
        saved = self.client.post(reverse("hub:collaboration-idea"), self.payload(
            kind="podcast", first_name="Tems", second_name="A Spotify show", show_source="spotify",
            share_publicly="on",
        ))
        self.assertEqual(saved.status_code, 302)
        receipt = self.client.get(reverse("hub:collaboration-idea-received"))
        self.assertContains(receipt, "https://i.scdn.co/image/example")
        self.assertContains(receipt, "https://open.spotify.com/show/example")
        self.assertContains(receipt, 'data-card-preview="second" class="collaboration-share-spotify-art"><img src="https://i.scdn.co/image/example"')
        self.assertContains(receipt, 'data-second-image=""')
        self.assertNotContains(receipt, 'data-card-upload')
        self.assertEqual(CollaborationIdea.objects.get().second_portrait, {})
        apple.assert_not_called()

    def test_unselected_show_source_displays_wikidata_and_saves_its_id(self):
        form_page = self.client.get(reverse("hub:collaboration-idea"), {"kind": "podcast"})
        self.assertContains(form_page, '<option value="" selected>Wikidata (default)</option>')
        saved = self.client.post(reverse("hub:collaboration-idea"), self.payload(
            kind="podcast", first_name="Tems", second_name="A Wikidata show", show_source="",
            second_wikidata_id="Q123", show_directory_id="",
        ))
        self.assertEqual(saved.status_code, 302)
        idea = CollaborationIdea.objects.get()
        self.assertEqual(idea.second_wikidata_id, "Q123")
        self.assertEqual(idea.show_directory_id, "")

    @patch("apps.hub.twitch_directory._get")
    def test_twitch_search_is_separate_and_cached(self, get):
        from .twitch_directory import search_twitch_channels
        get.return_value = [{"id": "141981764", "display_name": "ExampleStreamer", "thumbnail_url": "https://static-cdn.jtvnw.net/example.jpg", "is_live": True}]
        self.assertEqual(search_twitch_channels("ExampleStreamer")[0]["creator"], "Live now")
        self.assertEqual(search_twitch_channels("ExampleStreamer")[0]["id"], "141981764")
        get.assert_called_once()
        with patch("apps.hub.twitch_directory.search_twitch_channels", return_value=search_twitch_channels("ExampleStreamer")):
            response = self.client.get(reverse("hub:twitch-search"), {"q": "ExampleStreamer"})
        self.assertEqual(response.json()["results"][0]["source"], "Twitch")
        self.assertEqual(self.client.get(reverse("hub:twitch-search"), {"q": "E"}).json()["results"], [])

    def test_twitch_search_without_credentials_keeps_manual_entry_available(self):
        from .twitch_directory import TwitchUnavailable
        with patch("apps.hub.twitch_directory._credentials", side_effect=TwitchUnavailable("Twitch search is unavailable. Enter the channel name yourself.")):
            response = self.client.get(reverse("hub:twitch-search"), {"q": "UnlistedStreamer"})
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["results"], [])

    @patch("apps.hub.youtube_directory._get")
    def test_youtube_show_search_and_submission(self, get):
        from .youtube_directory import search_youtube_shows

        channel_id = "UC" + "a" * 22
        get.return_value = [{"id": {"channelId": channel_id}, "snippet": {"title": "A YouTube Show", "thumbnails": {"medium": {"url": "https://example.com/show.jpg"}}}}]
        self.assertEqual(search_youtube_shows("A YouTube Show")[0]["id"], channel_id)
        self.assertEqual(search_youtube_shows("A YouTube Show")[0]["artwork"], "https://example.com/show.jpg")
        get.assert_called_once()
        with patch("apps.hub.youtube_directory.search_youtube_shows", return_value=search_youtube_shows("A YouTube Show")):
            response = self.client.get(reverse("hub:youtube-search"), {"q": "A YouTube Show"})
        self.assertEqual(response.json()["results"][0]["source"], "YouTube")
        self.assertContains(self.client.get(reverse("hub:collaboration-idea"), {"kind": "podcast"}), "YouTube")
        response = self.client.post(reverse("hub:collaboration-idea"), self.payload(
            kind="podcast", first_name="Tems", second_name="A YouTube Show", second_wikidata_id="",
            show_source="youtube", youtube_channel_id=channel_id, show_directory_id="123",
        ))
        self.assertEqual(response.status_code, 302)
        idea = CollaborationIdea.objects.get()
        self.assertTrue(idea.is_youtube_show)
        self.assertEqual(idea.youtube_channel_id, channel_id)
        self.assertEqual(idea.show_directory_id, "")

    @patch("apps.hub.youtube_directory._get")
    def test_youtube_channels_can_search_people_and_brands_on_both_sides(self, get):
        from django.core.cache import cache

        cache.clear()
        first_id = "UC" + "a" * 22
        second_id = "UC" + "b" * 22
        get.return_value = [
            {"id": {"channelId": first_id}, "snippet": {"title": "A brand", "description": "Official channel", "thumbnails": {"medium": {"url": "https://yt3.ggpht.com/brand"}}}},
            {"id": {"channelId": second_id}, "snippet": {"title": "A creator", "thumbnails": {"default": {"url": "https://yt3.ggpht.com/creator"}}}},
        ]
        response = self.client.get(reverse("hub:collaboration-search"), {"q": "A brand", "source": "youtube", "category": "brand"})
        self.assertEqual(response.status_code, 200)
        results = response.json()["results"]
        self.assertEqual(results[0]["image"]["url"], "https://yt3.ggpht.com/brand")
        self.assertEqual(results[0]["url"], f"https://www.youtube.com/channel/{first_id}")
        self.assertEqual(results[1]["source"], "YouTube")
        self.assertEqual(get.call_args.args[0], "search")
        self.assertEqual(get.call_args.args[1]["type"], "channel")

        page = self.client.get(reverse("hub:collaboration-idea"), {"kind": "brands"})
        self.assertContains(page, 'id="id_first_source"')
        self.assertContains(page, 'id="id_second_source"')
        self.assertContains(page, '<option value="youtube">YouTube</option>', count=4)
        saved = self.client.post(reverse("hub:collaboration-idea"), self.payload(
            kind="brands", first_name="A brand", second_name="Another brand",
            first_source="youtube", first_youtube_channel_id=first_id,
            second_source="youtube", second_youtube_channel_id=second_id,
            first_wikidata_id="Q123", second_wikidata_id="Q456",
        ))
        self.assertEqual(saved.status_code, 302)
        idea = CollaborationIdea.objects.get()
        self.assertEqual(idea.first_source, "youtube")
        self.assertEqual(idea.second_source, "youtube")
        self.assertEqual(idea.first_youtube_channel_id, first_id)
        self.assertEqual(idea.second_youtube_channel_id, second_id)
        self.assertEqual(idea.first_wikidata_id, "")
        self.assertEqual(idea.second_wikidata_id, "")

    @patch("apps.hub.youtube_directory._get")
    def test_short_youtube_query_does_not_spend_a_search_request(self, get):
        from .youtube_directory import search_youtube_channels

        self.assertEqual(search_youtube_channels("ab"), [])
        get.assert_not_called()

    @patch("apps.hub.spotify_directory.search_spotify")
    @patch("apps.hub.views.search_collaboration_entities", return_value=[])
    def test_brand_wikidata_search_does_not_fall_back_to_music(self, wikidata, spotify):
        response = self.client.get(reverse("hub:collaboration-search"), {"q": "A brand", "category": "brand"})
        self.assertEqual(response.json()["results"], [])
        spotify.assert_not_called()

    @patch("apps.hub.youtube_directory.lookup_youtube_channel_artwork")
    @override_settings(CLOUDINARY_CLOUD_NAME="")
    def test_youtube_person_receipt_uses_selected_channel_without_saving_thumbnail(self, artwork):
        artwork.return_value = "https://yt3.ggpht.com/creator"
        channel_id = "UC" + "c" * 22
        saved = self.client.post(reverse("hub:collaboration-idea"), self.payload(
            kind="artists", first_name="A creator", second_name="Another creator",
            first_source="youtube", first_youtube_channel_id=channel_id,
        ))
        self.assertEqual(saved.status_code, 302)
        receipt = self.client.get(reverse("hub:collaboration-idea-received"))
        self.assertContains(receipt, "https://yt3.ggpht.com/creator")
        self.assertContains(receipt, f"https://www.youtube.com/channel/{channel_id}")
        self.assertEqual(CollaborationIdea.objects.get().first_portrait, {})
        artwork.assert_called_once_with(channel_id)

    def test_brand_source_rejects_music_and_channel_ids_must_be_valid(self):
        response = self.client.post(reverse("hub:collaboration-idea"), self.payload(
            kind="brand", first_name="A brand", first_source="spotify",
        ))
        self.assertEqual(response.status_code, 400)
        self.assertContains(response, "Choose Wikidata or YouTube for a brand.", status_code=400)
        response = self.client.post(reverse("hub:collaboration-idea"), self.payload(
            first_source="youtube", first_youtube_channel_id="invalid",
        ))
        self.assertEqual(response.status_code, 400)
        self.assertContains(response, "Choose a listed YouTube channel", status_code=400)

    def test_youtube_unavailable_and_manual_show_entry(self):
        from .youtube_directory import YouTubeUnavailable

        with patch("apps.hub.youtube_directory._get", side_effect=YouTubeUnavailable("YouTube search is not configured yet. Enter the show name yourself.")):
            response = self.client.get(reverse("hub:youtube-search"), {"q": "An unlisted show"})
        self.assertEqual(response.status_code, 503)
        self.assertIn("Enter the show name yourself", response.json()["error"])
        response = self.client.post(reverse("hub:collaboration-idea"), self.payload(
            kind="podcast", first_name="A guest", second_name="An unlisted show", second_wikidata_id="",
            show_source="youtube",
        ))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(CollaborationIdea.objects.get().is_youtube_show)
        self.assertEqual(CollaborationIdea.objects.get().youtube_channel_id, "")

    @patch("apps.hub.twitch_directory.search_twitch_channels", side_effect=Exception("should not search on submit"))
    def test_twitch_stream_selection_and_manual_fallback(self, search):
        url = reverse("hub:collaboration-idea")
        self.assertContains(self.client.get(url, {"kind": "podcast"}), "Twitch")
        response = self.client.post(url, self.payload(kind="podcast", first_name="Tems", second_name="ExampleStreamer", second_wikidata_id="", is_twitch_stream="on", twitch_channel_id="141981764", show_directory_id="123"))
        self.assertEqual(response.status_code, 302)
        idea = CollaborationIdea.objects.get()
        self.assertTrue(idea.is_twitch_stream)
        self.assertEqual(idea.twitch_channel_id, "141981764")
        self.assertEqual(idea.show_directory_id, "")
        search.assert_not_called()
        manual = Client().post(url, self.payload(kind="podcast", first_name="A guest", second_name="UnlistedStreamer", second_wikidata_id="", is_twitch_stream="on"))
        self.assertEqual(manual.status_code, 302)
        self.assertTrue(CollaborationIdea.objects.get(second_name="UnlistedStreamer").is_twitch_stream)
        self.assertEqual(CollaborationIdea.objects.get(second_name="UnlistedStreamer").twitch_channel_id, "")

    @patch("apps.hub.views.search_debate_places")
    def test_debate_stage_search_returns_wikidata_places(self, search):
        search.return_value = [{"id": "Q123", "name": "Oxford Union", "description": "debating society", "url": "https://www.wikidata.org/wiki/Q123"}]
        response = self.client.get(reverse("hub:debate-place-search"), {"q": "Oxford Union"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["results"][0]["name"], "Oxford Union")
        self.assertEqual(self.client.get(reverse("hub:debate-place-search"), {"q": "O"}).json()["results"], [])

    @patch("apps.hub.discovery._request_json")
    def test_debate_stage_search_filters_out_people(self, request_json):
        from .discovery import search_debate_places
        request_json.return_value = {"search": [
            {"id": "Q123", "label": "Oxford Union", "description": "debating society"},
            {"id": "Q124", "label": "An Artist", "description": "Nigerian singer"},
            {"id": "Q125", "label": "World Economic Forum", "description": "international organization"},
        ]}
        results = search_debate_places("unique venue filter check")
        self.assertEqual([row["name"] for row in results], ["Oxford Union", "World Economic Forum"])

    def test_debate_uses_person_search_and_not_show_id(self):
        response = self.client.post(reverse("hub:collaboration-idea"), self.payload(kind="debate", show_directory_id="123", debate_platform="YouTube Live"))
        self.assertEqual(response.status_code, 302)
        idea = CollaborationIdea.objects.get()
        self.assertEqual(idea.kind, CollaborationIdea.Kind.DEBATE)
        self.assertEqual(idea.show_directory_id, "")
        self.assertEqual(idea.debate_platform, "YouTube Live")

    def test_debate_requires_a_venue_and_saves_a_selected_show(self):
        url = reverse("hub:collaboration-idea")
        self.assertContains(self.client.get(url, {"kind": "debate"}), "Where should the debate happen?")
        missing = self.client.post(url, self.payload(kind="debate"))
        self.assertContains(missing, "Choose where you would like this debate to happen.", status_code=400)
        saved = self.client.post(url, self.payload(kind="debate", debate_platform="The HonestBunch Podcast", debate_platform_directory_id="123"))
        self.assertEqual(saved.status_code, 302)
        idea = CollaborationIdea.objects.get()
        self.assertEqual((idea.debate_platform, idea.debate_platform_directory_id), ("The HonestBunch Podcast", "123"))
        self.assertContains(self.client.get(reverse("hub:collaboration-idea-received")), "The HonestBunch Podcast")

    def test_debate_saves_selected_wikidata_stage(self):
        response = self.client.post(reverse("hub:collaboration-idea"), self.payload(
            kind="debate", debate_platform="Oxford Union", debate_platform_wikidata_id="Q123"))
        self.assertEqual(response.status_code, 302)
        idea = CollaborationIdea.objects.get()
        self.assertEqual((idea.debate_platform, idea.debate_platform_wikidata_id), ("Oxford Union", "Q123"))

    @patch("apps.hub.public_collaborations.wikidata_portraits", return_value={})
    def test_debate_venues_are_distinct_and_searchable_on_public_board(self, portraits):
        base = dict(kind="debate", first_name="Tems", second_name="Rihanna", idea="A conversation",
                    contact_name="A fan", consented_at=timezone.now(), share_publicly=True, public_approved=True)
        CollaborationIdea.objects.create(**base, email="one@example.com", debate_platform="YouTube Live")
        CollaborationIdea.objects.create(**base, email="two@example.com", debate_platform="X Spaces")
        board = self.client.get(reverse("hub:public-collaboration-ideas"))
        self.assertEqual(len(board.context["collaborations"]), 2)
        self.assertContains(board, "YouTube Live")
        self.assertContains(board, "X Spaces")
        filtered = self.client.get(reverse("hub:public-collaboration-ideas"), {"q": "YouTube"})
        self.assertEqual(len(filtered.context["collaborations"]), 1)
        self.assertContains(filtered, "YouTube Live")

    def test_category_reasons_build_a_pitch_without_free_text(self):
        response = self.client.post(reverse("hub:collaboration-idea"), self.payload(
            kind="podcast", second_name="A show", idea="", reasons=["podcast_story", "podcast_questions"],
        ))
        self.assertEqual(response.status_code, 302)
        idea = CollaborationIdea.objects.get()
        self.assertEqual(idea.idea, "A story worth hearing; Questions fans have.")
        self.assertEqual(idea.reason_keys, ["podcast_story", "podcast_questions"])
        self.assertEqual(idea.idea_detail, "")

    def test_each_idea_type_has_its_own_visible_description(self):
        descriptions = {
            "artists": "song, live set or shared story",
            "brand": "campaign this brand and talent",
            "brands": "product, event or campaign",
            "fight": "both people’s agreement and professional organization",
            "podcast": "A guest, a host and a conversation",
            "debate": "platform, event or venue for the exchange",
        }
        for kind, phrase in descriptions.items():
            with self.subTest(kind=kind):
                html = self.client.get(reverse("hub:collaboration-idea"), {"kind": kind}).content.decode()
                note = re.search(rf'<p data-kind-note="{kind}"([^>]*)>(.*?)</p>', html, re.S)
                self.assertIsNotNone(note)
                self.assertNotIn("hidden", note.group(1))
                self.assertIn(phrase, note.group(2))
                for other in descriptions.keys() - {kind}:
                    inactive = re.search(rf'<p data-kind-note="{other}"([^>]*)>', html)
                    self.assertIn("hidden", inactive.group(1))

    @patch("apps.hub.public_collaborations.wikidata_portraits", return_value={})
    def test_public_board_shows_selected_reasons_before_written_angle_is_approved(self, portraits):
        response = self.client.post(reverse("hub:collaboration-idea"), self.payload(
            reasons=["artists_sound", "artists_stage"], idea="A rooftop concert", share_publicly="on",
        ))
        self.assertEqual(response.status_code, 302)
        idea = CollaborationIdea.objects.get()
        self.assertEqual(idea.reason_keys, ["artists_sound", "artists_stage"])
        self.assertEqual(idea.idea_detail, "A rooftop concert")
        board_url = reverse("hub:public-collaboration-ideas")
        pending = self.client.get(board_url)
        self.assertContains(pending, "A fresh sound")
        self.assertContains(pending, "A live moment")
        self.assertContains(pending, "The written pitch is being reviewed.")
        self.assertNotContains(pending, "A rooftop concert")
        idea.public_approved = True
        idea.save(update_fields=["public_approved"])
        approved = self.client.get(board_url)
        self.assertContains(approved, "A rooftop concert")
        self.assertNotContains(approved, "A fresh sound; A live moment. A rooftop concert")

    @patch("apps.hub.public_collaborations.wikidata_portraits", return_value={})
    def test_reason_badges_follow_all_idea_categories(self, portraits):
        selections = (
            ("artists", "artists_sound", "A fresh sound"),
            ("brand", "brand_fit", "Natural brand fit"),
            ("brands", "brands_product", "A joint product"),
            ("fight", "fight_rivalry", "A compelling rivalry"),
            ("podcast", "podcast_story", "A story worth hearing"),
            ("debate", "debate_views", "Different viewpoints"),
        )
        for index, (kind, key, label) in enumerate(selections):
            CollaborationIdea.objects.create(kind=kind, first_name=f"First {index}", second_name=f"Second {index}",
                                             debate_platform="YouTube Live" if kind == "debate" else "",
                                             idea=label, reason_keys=[key], contact_name="A fan",
                                             email=f"fan{index}@example.com", consented_at=timezone.now(),
                                             share_publicly=True, public_preview=True)
        board = self.client.get(reverse("hub:public-collaboration-ideas"))
        self.assertEqual(len(board.context["collaborations"]), len(selections))
        for _, _, label in selections:
            self.assertContains(board, label)

    def test_reasons_must_match_category_and_stay_concise(self):
        url = reverse("hub:collaboration-idea")
        wrong = self.client.post(url, self.payload(kind="debate", idea="", reasons=["podcast_story"]))
        self.assertEqual(wrong.status_code, 400)
        self.assertContains(wrong, "Choose reasons for the selected idea type.", status_code=400)
        many = self.client.post(url, self.payload(kind="debate", idea="", reasons=["debate_views", "debate_topic", "debate_fans"]))
        self.assertEqual(many.status_code, 400)
        self.assertContains(many, "Choose up to two reasons.", status_code=400)
        self.assertFalse(CollaborationIdea.objects.exists())

    @patch("apps.hub.podcast_directory.lookup_podcast_artwork", return_value="https://example.com/show-cover.jpg")
    @patch("apps.hub.discovery.wikidata_portraits", return_value={})
    @override_settings(CLOUDINARY_CLOUD_NAME="")
    def test_receipt_resolves_selected_show_cover(self, portraits, artwork):
        data = self.payload(kind="podcast", second_name="The HonestBunch Podcast", second_wikidata_id="", show_directory_id="123")
        self.client.post(reverse("hub:collaboration-idea"), data)
        receipt = self.client.get(reverse("hub:collaboration-idea-received"))
        self.assertContains(receipt, "https://example.com/show-cover.jpg")
        self.assertContains(receipt, "PROPOSED APPEARANCE")
        artwork.assert_called_once_with("123")

    @patch("apps.hub.podcast_directory.lookup_podcast_artwork", side_effect=OSError)
    @patch("apps.hub.discovery.wikidata_portraits", return_value={})
    def test_receipt_uses_show_placeholder_when_directory_is_unavailable(self, portraits, artwork):
        self.client.post(reverse("hub:collaboration-idea"), self.payload(kind="podcast", second_name="A show", show_directory_id="123"))
        receipt = self.client.get(reverse("hub:collaboration-idea-received"))
        self.assertContains(receipt, "show-placeholder.svg")

    @patch("apps.hub.podcast_directory.search_podcasts", return_value=[{"name": "A show", "artwork": "https://example.com/exact-cover.jpg"}])
    @patch("apps.hub.discovery.wikidata_portraits", return_value={})
    def test_receipt_can_resolve_exact_typed_show(self, portraits, search):
        self.client.post(reverse("hub:collaboration-idea"), self.payload(kind="podcast", second_name="A show"))
        receipt = self.client.get(reverse("hub:collaboration-idea-received"))
        self.assertContains(receipt, "https://example.com/exact-cover.jpg")

    def test_public_sharing_choice_previews_pairing_without_publishing_pitch(self):
        response = self.client.post(reverse("hub:collaboration-idea"), self.payload(share_publicly="on"))
        self.assertEqual(response.status_code, 302)
        idea = CollaborationIdea.objects.get()
        self.assertTrue(idea.share_publicly)
        self.assertTrue(idea.public_preview)
        self.assertFalse(idea.public_approved)
        with patch("apps.hub.public_collaborations.wikidata_portraits", return_value={}):
            board = self.client.get(reverse("hub:public-collaboration-ideas"))
        self.assertContains(board, "Tems")
        self.assertContains(board, "Rihanna")
        self.assertContains(board, "The written pitch is being reviewed.")
        self.assertNotContains(board, "A joint acoustic performance")
        self.assertNotContains(board, "fan@example.com")

    @patch("apps.hub.discovery.wikidata_portraits", return_value={})
    @patch("apps.hub.public_collaborations.wikidata_portraits", return_value={})
    def test_fight_uses_the_same_reviewed_idea_flow(self, board_portraits, receipt_portraits):
        url = reverse("hub:collaboration-idea")
        choice = self.client.get(url, {"kind": "fight"})
        self.assertEqual(choice.status_code, 200)
        self.assertContains(choice, 'value="fight" selected')
        self.assertContains(choice, "Celebrity fight")
        self.assertContains(choice, 'data-kind-choice="podcast"')
        self.assertContains(choice, 'data-kind-choice="debate"')
        self.assertContains(choice, 'data-idea-canvas')
        self.assertContains(choice, 'data-canvas-icon')
        response = self.client.post(url, self.payload(kind="fight", first_name="Celebrity A", second_name="Celebrity B", share_publicly="on"))
        self.assertRedirects(response, reverse("hub:collaboration-idea-received"))
        idea = CollaborationIdea.objects.get()
        self.assertEqual(idea.kind, CollaborationIdea.Kind.FIGHT)
        self.assertTrue(idea.share_publicly)
        self.assertTrue(idea.public_preview)
        self.assertFalse(idea.public_approved)
        self.assertContains(self.client.get(reverse("hub:collaboration-idea-received")), "PROPOSED RING MATCHUP")
        board_url = reverse("hub:public-collaboration-ideas")
        pending = self.client.get(board_url)
        self.assertContains(pending, "Celebrity A")
        self.assertContains(pending, "The written pitch is being reviewed.")
        idea.public_approved = True
        idea.save(update_fields=["public_approved"])
        published = self.client.get(board_url)
        self.assertContains(published, "CELEBRITY FIGHT")
        self.assertContains(published, "Celebrity A")
        self.assertContains(published, "Celebrity B")

    @patch("apps.hub.discovery.wikidata_portraits", return_value={})
    def test_receipt_shows_only_the_current_sessions_pairing(self, portraits):
        url = reverse("hub:collaboration-idea-received")
        self.assertNotContains(self.client.get(url), "Tems")
        self.client.post(reverse("hub:collaboration-idea"), self.payload())
        response = self.client.get(url)
        self.assertContains(response, "Tems")
        self.assertContains(response, "Rihanna")
        self.assertNotContains(response, "fan@example.com")
        self.assertNotContains(response, "01 / IDEA RECEIVED")
        self.assertNotContains(response, "collaboration-received-status-dot")
        self.assertContains(response, "Possible introduction")

    @patch("apps.hub.public_collaborations.wikidata_portraits", return_value={})
    def test_public_board_requires_opt_in_and_review_and_counts_distinct_people(self, portraits):
        base = dict(kind="artists", first_name="Tems", second_name="Rihanna", idea="A joint performance",
                    contact_name="Private fan", email="fan@example.com", consented_at=timezone.now())
        CollaborationIdea.objects.create(**base, share_publicly=True, public_approved=True)
        CollaborationIdea.objects.create(**{**base, "first_name": "Rihanna", "second_name": "Tems", "email": "FAN@example.com"}, share_publicly=True, public_approved=True)
        CollaborationIdea.objects.create(**{**base, "email": "another@example.com"}, share_publicly=True, public_approved=True)
        CollaborationIdea.objects.create(**{**base, "email": "private@example.com", "idea": "Private text"}, share_publicly=False, public_approved=True)
        CollaborationIdea.objects.create(**{**base, "email": "unreviewed@example.com", "idea": "Unreviewed text"}, share_publicly=True)
        response = self.client.get(reverse("hub:public-collaboration-ideas"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["collaborations"]), 1)
        self.assertEqual(response.context["collaborations"][0]["count"], 2)
        self.assertContains(response, "Tems")
        self.assertNotContains(response, "fan@example.com")
        self.assertNotContains(response, "Private text")
        self.assertNotContains(response, "Unreviewed text")

    @patch("apps.hub.public_collaborations.wikidata_portraits", return_value={})
    def test_public_board_searches_pairings_and_shows_no_match_state(self, portraits):
        base = dict(kind="podcast", first_name="Anthony Joshua", second_name="A Conversation Show",
                    idea="A long interview", contact_name="A fan", email="fan@example.com",
                    consented_at=timezone.now(), share_publicly=True, public_approved=True)
        CollaborationIdea.objects.create(**base)
        board_url = reverse("hub:public-collaboration-ideas")
        for term in ("Anthony", "conversation", "podcast", "interview"):
            self.assertContains(self.client.get(board_url, {"q": term}), "A Conversation Show")
        missing = self.client.get(board_url, {"q": "Davido"})
        self.assertContains(missing, "Try another name.")
        self.assertNotContains(missing, "A Conversation Show")

    @patch("apps.hub.public_collaborations.wikidata_portraits", side_effect=Exception("Portrait lookup should not run"))
    def test_public_board_uses_saved_portrait_when_discovery_is_unavailable(self, portraits):
        image = {"url": "https://upload.wikimedia.org/example.jpg", "source_url": "https://commons.wikimedia.org/wiki/File:Example.jpg", "author": "Example photographer", "license": "CC BY 4.0"}
        CollaborationIdea.objects.create(kind="artists", first_name="Tems", second_name="Rihanna",
                                         first_wikidata_id="Q123", first_portrait=image, idea="A joint performance",
                                         contact_name="A fan", email="fan@example.com", consented_at=timezone.now(),
                                         share_publicly=True, public_approved=True)
        response = self.client.get(reverse("hub:public-collaboration-ideas"))
        self.assertContains(response, image["url"])
        self.assertContains(response, "REPRESENTATIVE VISUALS")
        self.assertContains(response, "public-collaboration-avatar--second")
        portraits.assert_not_called()

    @patch("apps.hub.public_collaborations.wikidata_portraits")
    def test_public_board_does_not_fetch_missing_portraits(self, portraits):
        image = {"url": "https://upload.wikimedia.org/example.jpg", "source_url": "https://commons.wikimedia.org/wiki/File:Example.jpg", "author": "Example photographer", "license": "CC BY 4.0"}
        portraits.return_value = {"Q123": image}
        idea = CollaborationIdea.objects.create(kind="artists", first_name="Tems", second_name="Rihanna",
                                                first_wikidata_id="Q123", idea="A joint performance",
                                                contact_name="A fan", email="fan@example.com", consented_at=timezone.now(),
                                                share_publicly=True, public_approved=True)
        board_url = reverse("hub:public-collaboration-ideas")
        self.assertNotContains(self.client.get(board_url), image["url"])
        idea.refresh_from_db()
        self.assertEqual(idea.first_portrait, {})
        portraits.assert_not_called()

    @patch("apps.hub.spotify_directory.search_spotify", side_effect=Exception("Board must not block on Spotify"))
    def test_public_board_marks_spotify_artwork_for_lazy_loading(self, spotify):
        CollaborationIdea.objects.create(
            kind="podcast", first_name="Young Qing", second_name="99 TO BEAT...AFTER THE GAMES",
            first_source="spotify", show_source="spotify", idea="A guest appearance",
            contact_name="A fan", email="fan@example.com", consented_at=timezone.now(),
            share_publicly=True, public_approved=True,
        )
        response = self.client.get(reverse("hub:public-collaboration-ideas"))
        self.assertContains(response, 'data-spotify-art-name="Young Qing" data-spotify-art-kind="artist"')
        self.assertContains(response, 'data-spotify-art-name="99 TO BEAT...AFTER THE GAMES" data-spotify-art-kind="show"')
        self.assertContains(response, 'data-spotify-sources hidden')
        spotify.assert_not_called()

    def test_board_cache_keeps_votes_private_and_invalidates_on_new_idea(self):
        from apps.hub.public_collaborations import collaboration_board
        from apps.hub.models import CollaborationIdeaVote

        idea = CollaborationIdea.objects.create(kind="artists", first_name="Tems", second_name="Rihanna",
                                                idea="A joint performance", contact_name="A fan", email="fan@example.com",
                                                consented_at=timezone.now(), share_publicly=True, public_approved=True)
        voter = get_user_model().objects.create_user(username="board_voter", password="test-password-123")
        other = get_user_model().objects.create_user(username="board_other", password="test-password-123")
        self.assertEqual(len(collaboration_board(user=voter)), 1)
        from django.core.cache import caches
        cached = caches["public_board"].get("cards-v3")
        self.assertNotIn("fan@example.com", repr(cached))
        self.assertNotIn("supporters", cached[0])
        self.assertNotIn("member_vote", cached[0])
        CollaborationIdeaVote.objects.create(user=voter, pairing_key=idea.pairing_key, choice=1)
        self.assertEqual(collaboration_board(user=voter)[0]["member_vote"], 1)
        self.assertEqual(collaboration_board(user=other)[0]["member_vote"], 0)
        self.assertEqual(collaboration_board(user=other)[0]["upvotes"], 1)
        CollaborationIdea.objects.create(kind="artists", first_name="Burna Boy", second_name="Wizkid",
                                         idea="Another collaboration", contact_name="A fan", email="other@example.com",
                                         consented_at=timezone.now(), share_publicly=True, public_approved=True)
        self.assertEqual(len(collaboration_board(user=other)), 2)

    def test_board_limits_default_cards_but_searches_beyond_first_page(self):
        from apps.hub.public_collaborations import collaboration_board

        for index in range(25):
            CollaborationIdea.objects.create(kind="artists", first_name=f"Artist {index}", second_name="Rihanna",
                                             idea="A joint performance", contact_name="A fan", email=f"fan{index}@example.com",
                                             consented_at=timezone.now(), share_publicly=True, public_approved=True)
        self.assertEqual(len(collaboration_board()), 24)
        self.assertEqual(len(collaboration_board(query="Artist 0")), 1)

    def test_home_preview_only_counts_visible_cards(self):
        from django.core.cache import caches
        from apps.hub.public_collaborations import collaboration_board

        for index in range(4):
            CollaborationIdea.objects.create(kind="artists", first_name=f"Preview {index}", second_name="Rihanna",
                                             idea="A joint performance", contact_name="A fan", email=f"preview{index}@example.com",
                                             consented_at=timezone.now(), share_publicly=True, public_approved=True)
        with patch("apps.hub.public_collaborations.pairing_vote_totals") as vote_totals, \
             patch("apps.hub.public_collaborations.pairing_comment_totals") as comment_totals:
            vote_totals.side_effect = lambda keys: {key: {1: 0, -1: 0} for key in keys}
            comment_totals.return_value = {}
            cards = collaboration_board(preview_limit=3)
        self.assertEqual(len(cards), 3)
        self.assertEqual(len(caches["public_board"].get("cards-v3")), 4)
        self.assertEqual(len(vote_totals.call_args.args[0]), 3)
        self.assertEqual(len(comment_totals.call_args.args[0]), 3)

    @patch("apps.hub.public_collaborations.wikidata_portraits", return_value={})
    def test_one_vote_per_member_can_switch_or_remove_and_requires_login(self, portraits):
        CollaborationIdea.objects.create(kind="artists", first_name="Tems", second_name="Rihanna",
                                         idea="A joint performance", contact_name="A fan", email="fan@example.com",
                                         consented_at=timezone.now(), share_publicly=True, public_approved=True)
        board_url = reverse("hub:public-collaboration-ideas")
        key = self.client.get(board_url).context["collaborations"][0]["key"]
        vote_url = reverse("hub:public-collaboration-vote")
        self.assertEqual(self.client.post(vote_url, {"pairing_key": key, "choice": "up"}).status_code, 302)
        self.assertEqual(CollaborationIdeaVote.objects.count(), 0)
        user = get_user_model().objects.create_user(username="idea_voter", email="voter@example.com", password="test-password-123")
        self.client.force_login(user)
        self.client.post(vote_url, {"pairing_key": key, "choice": "up"})
        self.assertContains(self.client.get(board_url), 'aria-pressed="true"><span class="public-collaboration-vote-icon" aria-hidden="true">👍</span><span>1</span>')
        self.client.post(vote_url, {"pairing_key": key, "choice": "down"})
        self.assertEqual(CollaborationIdeaVote.objects.get().choice, -1)
        self.client.post(vote_url, {"pairing_key": key, "choice": "down"})
        self.assertFalse(CollaborationIdeaVote.objects.exists())
        self.assertEqual(self.client.post(vote_url, {"pairing_key": "0" * 64, "choice": "up"}).status_code, 404)

    @patch("apps.hub.public_collaborations.wikidata_portraits", return_value={})
    def test_rendered_vote_forms_submit_both_choices_with_csrf(self, portraits):
        CollaborationIdea.objects.create(kind="artists", first_name="Tems", second_name="Rihanna",
                                         idea="A joint performance", contact_name="A fan", email="fan@example.com",
                                         consented_at=timezone.now(), share_publicly=True, public_approved=True)
        user = get_user_model().objects.create_user(username="form_voter", email="form@example.com", password="test-password-123")
        browser = Client(enforce_csrf_checks=True)
        browser.force_login(user)
        board = browser.get(reverse("hub:public-collaboration-ideas"))
        forms = re.findall(r'<form method="post" action="[^"]*/vote/"[^>]*>(.*?)</form>', board.content.decode(), re.S)
        self.assertEqual(len(forms), 2)
        for expected_choice, form_html in zip(("up", "down"), forms):
            payload = dict(re.findall(r'name="([^"]+)" value="([^"]*)"', form_html))
            self.assertEqual(payload["choice"], expected_choice)
            self.assertEqual(len(payload["pairing_key"]), 64)
            self.assertEqual(browser.post(reverse("hub:public-collaboration-vote"), payload).status_code, 302)
        self.assertEqual(CollaborationIdeaVote.objects.get().choice, -1)

    @patch("apps.hub.public_collaborations.wikidata_portraits", return_value={})
    def test_vote_json_returns_saved_counts_without_redirect(self, portraits):
        CollaborationIdea.objects.create(kind="artists", first_name="Tems", second_name="Rihanna",
                                         idea="A joint performance", contact_name="A fan", email="fan@example.com",
                                         consented_at=timezone.now(), share_publicly=True, public_approved=True)
        key = self.client.get(reverse("hub:public-collaboration-ideas")).context["collaborations"][0]["key"]
        user = get_user_model().objects.create_user(username="instant_voter", password="test-password-123")
        self.client.force_login(user)
        url = reverse("hub:public-collaboration-vote")
        for choice, expected in (("up", (1, 0, 1)), ("down", (0, 1, -1)), ("down", (0, 0, 0))):
            response = self.client.post(url, {"pairing_key": key, "choice": choice}, HTTP_ACCEPT="application/json")
            self.assertEqual(response.status_code, 200)
            self.assertEqual((response.json()["upvotes"], response.json()["downvotes"], response.json()["member_vote"]), expected)
        for desired, expected in (("1", (1, 0, 1)), ("1", (1, 0, 1)), ("-1", (0, 1, -1)), ("0", (0, 0, 0))):
            response = self.client.post(url, {"pairing_key": key, "choice": "up", "desired_vote": desired}, HTTP_ACCEPT="application/json")
            self.assertEqual(response.status_code, 200)
            self.assertEqual((response.json()["upvotes"], response.json()["downvotes"], response.json()["member_vote"]), expected)

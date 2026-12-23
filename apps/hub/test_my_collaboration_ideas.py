from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import CollaborationIdea


class MyCollaborationIdeasTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.member = User.objects.create_user(username="member-one", email="member@example.com", password="test-password")
        self.other = User.objects.create_user(username="member-two", email="other@example.com", password="test-password")
        self.url = reverse("hub:my-collaboration-ideas")

    def idea(self, first, *, user=None, email="member@example.com", **kwargs):
        return CollaborationIdea.objects.create(
            kind=CollaborationIdea.Kind.ARTISTS, first_name=first, second_name="Second artist",
            idea="A live performance worth seeing", contact_name="A fan", email=email,
            consented_at=timezone.now(), submitted_by=user, **kwargs,
        )

    def test_only_signed_in_members_see_their_own_ideas(self):
        own = self.idea(
            "My artist", user=self.member, share_publicly=True, public_preview=True,
            first_profession="singer", reason_keys=["artists_audience"],
            first_portrait={"url": "https://example.com/artist.jpg", "source_url": "https://example.com/credit", "author": "A photographer", "license": "CC BY 4.0"},
        )
        self.idea("Someone else's artist", user=self.other)
        self.idea("Guest artist", user=None)

        anonymous = self.client.get(self.url)
        self.assertEqual(anonymous.status_code, 302)
        self.assertIn(reverse("login"), anonymous.url)

        self.client.force_login(self.member)
        response = self.client.get(self.url)
        self.assertContains(response, "My artist")
        self.assertNotContains(response, "Someone else&#x27;s artist")
        self.assertNotContains(response, "Guest artist")
        self.assertContains(response, f"?focus={own.pairing_key}")
        self.assertContains(response, "Pairing visible")
        self.assertContains(response, "public-collaboration-visual")
        self.assertContains(response, "https://example.com/artist.jpg")
        self.assertContains(response, "Fans want both voices")
        self.assertNotContains(response, "“Fans want both voices.”")
        self.assertContains(response, "Portrait credits")
        self.assertNotContains(response, "member suggested this")
        self.assertNotContains(response, "data-instant-vote")
        self.assertIn("no-store", response.headers["Cache-Control"])

    def test_private_and_pending_ideas_are_listed_without_public_link(self):
        self.idea("Private artist", user=self.member)
        self.idea("Pending artist", user=self.member, share_publicly=True)
        self.client.force_login(self.member)
        response = self.client.get(self.url)
        self.assertContains(response, "Private suggestion")
        self.assertContains(response, "Waiting to appear on the board")
        self.assertNotContains(response, "View on the board")

    def test_empty_state_and_pagination(self):
        self.client.force_login(self.member)
        self.assertContains(self.client.get(self.url), "Share your first idea")
        for number in range(13):
            self.idea(f"Artist {number}", user=self.member)
        first_page = self.client.get(self.url)
        self.assertContains(first_page, "Page 1 of 2")
        self.assertEqual(len(first_page.context["page"].object_list), 12)
        second_page = self.client.get(self.url, {"page": 2})
        self.assertEqual(len(second_page.context["page"].object_list), 1)

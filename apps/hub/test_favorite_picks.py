from django.contrib.auth import get_user_model
from django.core import signing
from django.test import TestCase
from django.urls import reverse

from .models import FanFavoritePick


class FavoritePicksTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="fan", password="safe-test-password")
        self.url = reverse("hub:favorite-picks")

    def token(self, number):
        return signing.dumps({"id": f"Q{number}", "name": f"Creator {number}", "source": "wikidata", "category": "creator"}, salt="hub-favorite-pick")

    def test_login_redirect_and_five_pick_limit(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)
        self.assertIn(f"next={self.url}", response.url)
        self.client.force_login(self.user)
        for number in range(1, 7):
            self.assertRedirects(self.client.post(self.url, {"action": "add", "token": self.token(number)}), self.url)
        self.assertEqual(FanFavoritePick.objects.filter(user=self.user).count(), 5)
        self.assertContains(self.client.get(self.url), "5/5")

    def test_invalid_token_and_other_members_pick_cannot_be_used(self):
        other = get_user_model().objects.create_user(username="other")
        pick = FanFavoritePick.objects.create(user=other, source="wikidata", external_id="Q7", name="Other", category="creator")
        self.client.force_login(self.user)
        self.client.post(self.url, {"action": "add", "token": "invalid"})
        self.client.post(self.url, {"action": "remove", "pick_id": str(pick.pk)})
        self.assertEqual(FanFavoritePick.objects.count(), 1)


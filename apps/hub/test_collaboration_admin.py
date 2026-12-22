from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import CollaborationIdea, CollaborationIdeaVote


class CollaborationIdeaAdminTests(TestCase):
    def setUp(self):
        self.staff = get_user_model().objects.create_superuser(
            username="idea-editor", email="editor@example.com", password="test-password"
        )
        self.client.force_login(self.staff)
        self.idea = CollaborationIdea.objects.create(
            kind=CollaborationIdea.Kind.ARTISTS, first_name="First artist", second_name="Second artist",
            idea="Original pitch", contact_name="A fan", email="fan@example.com",
            consented_at=timezone.now(), share_publicly=True, public_preview=True,
        )
        self.url = reverse("admin:hub_collaborationidea_change", args=[self.idea.pk])

    def payload(self, **overrides):
        data = {
            "kind": self.idea.kind, "first_name": self.idea.first_name,
            "second_name": self.idea.second_name, "first_profession": "",
            "second_profession": "", "debate_platform": "", "debate_topic": "",
            "reason_keys": "[]", "idea_detail": "", "idea": self.idea.idea,
            "public_preview": "on", "status": self.idea.status, "internal_notes": "",
            "_save": "Save",
        }
        data.update(overrides)
        return data

    def test_admin_can_edit_pitch_and_review_state(self):
        response = self.client.post(self.url, self.payload(idea="A better pitch", status="reviewing", internal_notes="Contact host"))
        self.assertEqual(response.status_code, 302)
        self.idea.refresh_from_db()
        self.assertEqual(self.idea.idea, "A better pitch")
        self.assertEqual(self.idea.status, "reviewing")
        self.assertEqual(self.idea.internal_notes, "Contact host")

    def test_admin_cannot_change_pairing_with_existing_votes(self):
        CollaborationIdeaVote.objects.create(user=self.staff, pairing_key=self.idea.pairing_key, choice=1)
        response = self.client.post(self.url, self.payload(first_name="Another artist"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "This pairing has votes")
        self.idea.refresh_from_db()
        self.assertEqual(self.idea.first_name, "First artist")

    def test_admin_name_correction_clears_old_identity(self):
        self.idea.first_wikidata_id = "Q123"
        self.idea.first_portrait = {"url": "https://example.com/old.jpg"}
        self.idea.first_profession = "singer"
        self.idea.save()
        response = self.client.post(self.url, self.payload(first_name="Corrected artist", first_profession="singer"))
        self.assertEqual(response.status_code, 302)
        self.idea.refresh_from_db()
        self.assertEqual(self.idea.first_name, "Corrected artist")
        self.assertEqual(self.idea.first_wikidata_id, "")
        self.assertEqual(self.idea.first_portrait, {})
        self.assertEqual(self.idea.first_profession, "")

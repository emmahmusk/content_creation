from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import CollaborationIdea, CollaborationIdeaComment


class CollaborationCommentTests(TestCase):
    def setUp(self):
        self.idea = CollaborationIdea.objects.create(
            kind=CollaborationIdea.Kind.ARTISTS,
            first_name="First artist",
            second_name="Second artist",
            idea="A shared performance",
            contact_name="A fan",
            email="fan@example.com",
            consented_at=timezone.now(),
            share_publicly=True,
            public_approved=True,
        )
        self.member = get_user_model().objects.create_user(
            username="idea-commenter", email="commenter@example.com", password="test-password"
        )
        self.board_url = reverse("hub:public-collaboration-ideas")
        self.comment_url = reverse("hub:public-collaboration-comment")

    def test_card_links_to_focused_discussion_without_changing_vote_controls(self):
        response = self.client.get(self.board_url)
        self.assertContains(response, f"?focus={self.idea.pairing_key}#community-comments")
        self.assertContains(response, "Discuss")
        self.assertContains(response, "Log in to vote")

        focused = self.client.get(self.board_url, {"focus": self.idea.pairing_key})
        self.assertContains(focused, 'id="community-comments"')
        self.assertContains(focused, "Log in to comment")

    def test_member_can_add_and_update_one_reaction(self):
        self.client.force_login(self.member)
        payload = {"pairing_key": self.idea.pairing_key, "body": "I'd love to hear them together."}
        response = self.client.post(self.comment_url, payload)
        self.assertRedirects(
            response, f"{self.board_url}?focus={self.idea.pairing_key}#community-comments",
            fetch_redirect_response=False,
        )
        self.assertEqual(CollaborationIdeaComment.objects.count(), 1)
        focused = self.client.get(self.board_url, {"focus": self.idea.pairing_key})
        self.assertContains(focused, "love to hear them together.")
        self.assertContains(focused, "1 reaction")

        self.client.post(self.comment_url, {**payload, "body": "This would be brilliant live."})
        self.assertEqual(CollaborationIdeaComment.objects.count(), 1)
        self.assertEqual(CollaborationIdeaComment.objects.get().body, "This would be brilliant live.")

    def test_private_idea_and_invalid_body_are_rejected(self):
        self.client.force_login(self.member)
        self.assertEqual(self.client.post(self.comment_url, {
            "pairing_key": "bad", "body": "Good idea",
        }).status_code, 400)
        self.idea.share_publicly = False
        self.idea.save(update_fields=["share_publicly"])
        self.assertEqual(self.client.post(self.comment_url, {
            "pairing_key": self.idea.pairing_key, "body": "Good idea",
        }).status_code, 404)
        self.idea.share_publicly = True
        self.idea.save(update_fields=["share_publicly"])
        self.client.post(self.comment_url, {"pairing_key": self.idea.pairing_key, "body": "  "})
        self.client.post(self.comment_url, {"pairing_key": self.idea.pairing_key, "body": "x" * 301})
        self.assertFalse(CollaborationIdeaComment.objects.exists())

    def test_hidden_reaction_is_not_shown_or_editable(self):
        comment = CollaborationIdeaComment.objects.create(
            user=self.member, pairing_key=self.idea.pairing_key, body="Hidden reaction", is_visible=False
        )
        self.client.force_login(self.member)
        focused = self.client.get(self.board_url, {"focus": self.idea.pairing_key})
        self.assertNotContains(focused, "Hidden reaction")
        self.assertContains(focused, "0 reactions")
        self.assertContains(focused, "currently hidden")
        self.client.post(self.comment_url, {"pairing_key": self.idea.pairing_key, "body": "Changed reaction"})
        comment.refresh_from_db()
        self.assertEqual(comment.body, "Hidden reaction")

    def test_commenting_requires_login(self):
        response = self.client.post(self.comment_url, {
            "pairing_key": self.idea.pairing_key, "body": "Good idea",
        })
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response.url)
        self.assertFalse(CollaborationIdeaComment.objects.exists())

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import CollaborationIdea, CollaborationIdeaComment, CollaborationIdeaCommentReaction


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
        self.assertContains(response, "Read comments")
        self.assertNotContains(response, "Log in to vote")
        self.assertContains(response, f"?next={self.board_url}%3Ffocus%3D{self.idea.pairing_key}%23pairing-{self.idea.pairing_key}", count=2)
        self.assertLess(response.content.index(b"Log in to upvote"), response.content.index(b"Read comments"))

        focused = self.client.get(self.board_url, {"focus": self.idea.pairing_key})
        self.assertContains(focused, 'id="community-comments"')
        self.assertContains(focused, "Log in to comment")
        self.assertContains(focused, "No comments available yet.")
        self.assertContains(focused, "Be the first to comment")

        home = self.client.get(reverse("home"))
        self.assertContains(home, f"?focus={self.idea.pairing_key}#community-comments")
        self.assertContains(home, "0 comments")

    def test_comment_panel_shows_pair_portraits_without_repeating_visible_names(self):
        self.idea.first_portrait = {"url": "https://example.com/first.jpg"}
        self.idea.second_portrait = {"url": "https://example.com/second.jpg"}
        self.idea.save(update_fields=["first_portrait", "second_portrait"])
        focused = self.client.get(self.board_url, {"focus": self.idea.pairing_key})
        self.assertContains(focused, 'class="public-collaboration-comments-pair"')
        self.assertContains(focused, 'src="https://example.com/first.jpg"')
        self.assertContains(focused, 'src="https://example.com/second.jpg"')
        self.assertContains(focused, 'class="public-collaboration-comments-accessible-title"')
        self.assertNotContains(focused, '<h2 id="community-comments-title">')

    def test_comments_show_member_usernames_but_mask_superusers(self):
        admin = get_user_model().objects.create_superuser(
            username="private-owner", email="admin@example.com", password="test-password"
        )
        regular = CollaborationIdeaComment.objects.create(
            user=self.member, pairing_key=self.idea.pairing_key, body="A member comment."
        )
        CollaborationIdeaComment.objects.create(
            user=admin, pairing_key=self.idea.pairing_key, body="An admin comment."
        )
        CollaborationIdeaComment.objects.create(
            user=self.member, pairing_key=self.idea.pairing_key, parent=regular, body="A member reply."
        )
        for viewer in (None, self.member, admin):
            if viewer:
                self.client.force_login(viewer)
            else:
                self.client.logout()
            focused = self.client.get(self.board_url, {"focus": self.idea.pairing_key})
            self.assertContains(focused, "<strong>idea-commenter</strong>", count=2)
            self.assertContains(focused, "<strong>Kraftaan</strong>", count=1)
            self.assertNotContains(focused, "<strong>private-owner</strong>")
            self.assertContains(focused, 'aria-hidden="true">I</div>', count=2)
            self.assertContains(focused, 'aria-hidden="true">K</div>', count=1)

    def test_idea_pages_keep_search_and_show_all_suggestions(self):
        for index in range(13):
            CollaborationIdea.objects.create(
                kind=CollaborationIdea.Kind.ARTISTS,
                first_name=f"First artist {index}", second_name="Second artist",
                idea="A shared performance", contact_name="A fan",
                email=f"fan-{index}@example.com", consented_at=timezone.now(),
                share_publicly=True, public_approved=True,
            )
        first = self.client.get(self.board_url, {"q": "First artist"})
        second = self.client.get(self.board_url, {"q": "First artist", "page": 2})
        self.assertEqual(first.context["idea_page"].paginator.count, 14)
        self.assertEqual(len(first.context["collaborations"]), 12)
        self.assertEqual(len(second.context["collaborations"]), 2)
        self.assertContains(first, "Page 1 of 2")
        self.assertContains(first, "q=First%20artist&amp;page=2#ideas-list")
        self.assertContains(second, "Page 2 of 2")

    def test_older_comments_remain_readable(self):
        user_model = get_user_model()
        members = user_model.objects.bulk_create([
            user_model(username=f"comment-reader-{index}", email=f"reader-{index}@example.com")
            for index in range(31)
        ])
        CollaborationIdeaComment.objects.bulk_create([
            CollaborationIdeaComment(user=member, pairing_key=self.idea.pairing_key, body=f"Comment {index}")
            for index, member in enumerate(members)
        ])
        first = self.client.get(self.board_url, {"focus": self.idea.pairing_key})
        self.assertEqual(len(first.context["comments"]), 30)
        self.assertContains(first, "Older")
        second = self.client.get(self.board_url, {"focus": self.idea.pairing_key, "comments_page": 2})
        self.assertEqual(len(second.context["comments"]), 1)
        self.assertContains(second, "Newer")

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
        self.assertContains(focused, "1 comment")

        self.client.post(self.comment_url, {**payload, "body": "This would be brilliant live."})
        self.assertEqual(CollaborationIdeaComment.objects.count(), 1)
        self.assertEqual(CollaborationIdeaComment.objects.get().body, "This would be brilliant live.")

    def test_comment_and_reply_submit_return_markup_without_page_reload(self):
        self.client.force_login(self.member)
        payload = {"pairing_key": self.idea.pairing_key, "body": "I'd love to see this."}
        created = self.client.post(self.comment_url, payload, HTTP_ACCEPT="application/json")
        self.assertEqual(created.status_code, 200)
        self.assertEqual(created.json()["comment_count"], 1)
        self.assertIn('data-own-comment', created.json()["html"])
        self.assertEqual(created.json()["body"], "I'd love to see this.")
        self.assertIn("I&#x27;d love to see this.", created.json()["html"])
        root_id = created.json()["comment_id"]
        focused = self.client.get(self.board_url, {"focus": self.idea.pairing_key})
        self.assertContains(focused, 'class="public-collaboration-own-compose has-own-comment"')
        self.assertContains(focused, "Your take is live")
        updated = self.client.post(self.comment_url, {**payload, "body": "This would be brilliant live."}, HTTP_ACCEPT="application/json")
        self.assertEqual(updated.json()["comment_id"], root_id)
        self.assertEqual(updated.json()["comment_count"], 1)
        reply = self.client.post(self.comment_url, {
            **payload, "parent_id": root_id, "body": "I agree with this."
        }, HTTP_ACCEPT="application/json")
        self.assertEqual(reply.status_code, 200)
        self.assertEqual(reply.json()["parent_id"], root_id)
        self.assertEqual(reply.json()["comment_count"], 2)
        self.assertIn("public-collaboration-comment--reply", reply.json()["html"])
        self.assertEqual(CollaborationIdeaComment.objects.count(), 2)
        invalid = self.client.post(self.comment_url, {**payload, "body": "x"}, HTTP_ACCEPT="application/json")
        self.assertEqual(invalid.status_code, 400)
        self.assertIn("error", invalid.json())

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
        self.assertContains(focused, "0 comments")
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

    def test_replies_and_likes_are_visible_and_require_login(self):
        root = CollaborationIdeaComment.objects.create(
            user=self.member, pairing_key=self.idea.pairing_key, body="This could work."
        )
        other = get_user_model().objects.create_user(username="another-fan", password="test-password")
        reaction_url = reverse("hub:public-collaboration-comment-reaction")
        payload = {"pairing_key": self.idea.pairing_key, "comment_id": root.id}
        self.assertIn(reverse("login"), self.client.post(reaction_url, payload).url)
        self.assertIn(reverse("login"), self.client.post(self.comment_url, {
            "pairing_key": self.idea.pairing_key, "parent_id": root.id, "body": "Agreed!"
        }).url)
        self.client.force_login(other)
        self.client.post(self.comment_url, {
            "pairing_key": self.idea.pairing_key, "parent_id": root.id, "body": "Agreed!"
        })
        reply = CollaborationIdeaComment.objects.get(parent=root)
        self.client.post(reaction_url, payload)
        self.assertTrue(CollaborationIdeaCommentReaction.objects.filter(user=other, comment=root).exists())
        focused = self.client.get(self.board_url, {"focus": self.idea.pairing_key})
        self.assertContains(focused, "Agreed!")
        self.assertContains(focused, 'aria-pressed="true"')
        self.assertContains(focused, "2 comments")
        self.client.post(reaction_url, payload)
        self.assertFalse(CollaborationIdeaCommentReaction.objects.filter(user=other, comment=root).exists())
        self.assertEqual(self.client.post(self.comment_url, {
            "pairing_key": self.idea.pairing_key, "parent_id": reply.id, "body": "Nested"
        }).status_code, 400)

    def test_comment_and_reply_reactions_return_current_state_without_reload(self):
        root = CollaborationIdeaComment.objects.create(
            user=self.member, pairing_key=self.idea.pairing_key, body="This could work."
        )
        reply = CollaborationIdeaComment.objects.create(
            user=self.member, pairing_key=self.idea.pairing_key, parent=root, body="I agree."
        )
        self.client.force_login(self.member)
        focused = self.client.get(self.board_url, {"focus": self.idea.pairing_key})
        self.assertContains(focused, "data-instant-comment-reaction", count=2)
        reaction_url = reverse("hub:public-collaboration-comment-reaction")
        for comment in (root, reply):
            payload = {"pairing_key": self.idea.pairing_key, "comment_id": comment.id}
            like = self.client.post(reaction_url, {**payload, "desired_reacted": "1"}, HTTP_ACCEPT="application/json")
            self.assertEqual(like.status_code, 200)
            self.assertEqual(like.json(), {"reacted": True, "reaction_count": 1})
            repeat = self.client.post(reaction_url, {**payload, "desired_reacted": "1"}, HTTP_ACCEPT="application/json")
            self.assertEqual(repeat.json(), {"reacted": True, "reaction_count": 1})
            unlike = self.client.post(reaction_url, {**payload, "desired_reacted": "0"}, HTTP_ACCEPT="application/json")
            self.assertEqual(unlike.json(), {"reacted": False, "reaction_count": 0})
            self.assertFalse(CollaborationIdeaCommentReaction.objects.filter(user=self.member, comment=comment).exists())
        invalid = self.client.post(reaction_url, {**payload, "desired_reacted": "maybe"}, HTTP_ACCEPT="application/json")
        self.assertEqual(invalid.status_code, 400)

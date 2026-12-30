from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from .models import CollaborationIdea
from .public_collaborations import portrait_display_url


class PublicBoardImageTests(SimpleTestCase):
    def test_known_image_hosts_use_card_sized_artwork(self):
        cases = {
            "https://res.cloudinary.com/demo/image/upload/v123/ideas/portrait.jpg":
                "https://res.cloudinary.com/demo/image/upload/f_auto,q_auto,w_240,h_240,c_limit/v123/ideas/portrait.jpg",
            "https://thumb.wikimedia.org/wikipedia/commons/thumb/a/ab/Person.jpg/500px-Person.jpg":
                "https://thumb.wikimedia.org/wikipedia/commons/thumb/a/ab/Person.jpg/240px-Person.jpg",
            "https://upload.wikimedia.org/wikipedia/commons/a/ab/Person.jpg":
                "https://thumb.wikimedia.org/wikipedia/commons/thumb/a/ab/Person.jpg/240px-Person.jpg",
            "https://is1-ssl.mzstatic.com/image/thumb/Music/portrait/600x600bb.jpg":
                "https://is1-ssl.mzstatic.com/image/thumb/Music/portrait/240x240bb.jpg",
        }
        for original, expected in cases.items():
            with self.subTest(original=original):
                self.assertEqual(portrait_display_url({"url": original}), expected)

    def test_unknown_urls_are_preserved(self):
        original = "https://example.com/portrait.jpg?size=large"
        self.assertEqual(portrait_display_url({"url": original}), original)
        self.assertEqual(portrait_display_url({}), "")


class PublicBoardRenderingTests(TestCase):
    def test_first_card_prioritizes_optimized_images_and_keeps_original_fallback(self):
        original = "https://res.cloudinary.com/demo/image/upload/v123/ideas/portrait.jpg"
        CollaborationIdea.objects.create(
            kind="artists", first_name="Artist One", second_name="Artist Two",
            first_portrait={"url": original}, idea="A shared song", contact_name="Fan",
            email="fan@example.com", consented_at=timezone.now(),
            share_publicly=True, public_approved=True,
        )
        response = self.client.get(reverse("hub:public-collaboration-ideas"))
        self.assertContains(response, 'src="' + portrait_display_url({"url": original}) + '"')
        self.assertContains(response, 'data-fallback-src="' + original + '"')
        self.assertContains(response, 'loading="eager" fetchpriority="high"')
        self.assertContains(response, "localStorage.getItem('recast-theme')||'dark'")
        self.assertContains(response, "localStorage.getItem('recast-palette')||'teal'")

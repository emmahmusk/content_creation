from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import CreatorPartnershipMedia
from .youtube import youtube_video_id


class YoutubeVideoIdTests(TestCase):
    def test_supported_direct_links(self):
        expected = "dQw4w9WgXcQ"
        for url in (
            f"https://www.youtube.com/watch?v={expected}&t=30",
            f"https://youtu.be/{expected}",
            f"https://youtube.com/shorts/{expected}",
            f"https://www.youtube.com/live/{expected}",
            f"https://www.youtube-nocookie.com/embed/{expected}",
        ):
            with self.subTest(url=url):
                self.assertEqual(youtube_video_id(url), expected)

    def test_rejects_non_youtube_and_malformed_links(self):
        for url in (
            "http://www.youtube.com/watch?v=dQw4w9WgXcQ",
            "https://youtube.com.evil.example/watch?v=dQw4w9WgXcQ",
            "https://www.youtube.com/watch?v=bad",
            "https://www.youtube.com/playlist?list=dQw4w9WgXcQ",
            "https://user:pass@www.youtube.com/watch?v=dQw4w9WgXcQ",
        ):
            with self.subTest(url=url):
                self.assertIsNone(youtube_video_id(url))

    def test_model_validation_rejects_invalid_link(self):
        media = CreatorPartnershipMedia(youtube_url="https://example.com/watch?v=dQw4w9WgXcQ")
        with self.assertRaises(ValidationError):
            media.full_clean()


@override_settings(SECURE_SSL_REDIRECT=False)
class PartnershipYoutubePageTests(TestCase):
    def test_youtube_link_uses_real_thumbnail_and_hides_uploaded_video_controls(self):
        CreatorPartnershipMedia.objects.create(
            youtube_url="https://youtu.be/dQw4w9WgXcQ",
            video_url="https://example.com/older.mp4",
        )
        response = self.client.get(reverse("creator-partnerships"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg")
        self.assertContains(response, 'data-youtube-id="dQw4w9WgXcQ"')
        self.assertNotContains(response, 'id="partnership-film"')
        self.assertNotContains(response, 'id="transcript-text"')

    def test_without_youtube_link_keeps_uploaded_video(self):
        CreatorPartnershipMedia.objects.create(video_url="https://example.com/film.mp4")
        response = self.client.get(reverse("creator-partnerships"))
        self.assertContains(response, 'id="partnership-film"')
        self.assertContains(response, "https://example.com/film.mp4")

"""Apple Music artist names and links from the public iTunes directory."""

from io import BytesIO
from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase

from .apple_artist_directory import apple_artist_portraits, search_apple_artists


class AppleArtistSearchTests(TestCase):
    @patch("apps.hub.apple_artist_directory.apple_artist_portraits", return_value={})
    def test_artist_search_uses_artist_entity_and_does_not_invent_portraits(self, portraits):
        cache.clear()
        payload = (b'{"results":[{"artistName":"Tems","artistLinkUrl":'
                   b'"https://music.apple.com/us/artist/tems/123","primaryGenreName":"Afrobeats"},'
                   b'{"artistName":"Unsafe","artistLinkUrl":"https://example.com/artist"}]}')
        with patch("apps.hub.apple_artist_directory.urlopen") as urlopen:
            urlopen.return_value.__enter__.return_value = BytesIO(payload)
            first = search_apple_artists("Tems")
            second = search_apple_artists("Tems")
        self.assertEqual(first, second)
        self.assertEqual(len(first), 1)
        self.assertEqual(first[0]["source"], "Apple Music")
        self.assertIsNone(first[0]["image"])
        self.assertIn("entity=musicArtist", urlopen.call_args.args[0].full_url)
        urlopen.assert_called_once()

    @patch("apps.hub.apple_artist_directory._commons_images")
    @patch("apps.hub.apple_artist_directory.requests.get")
    def test_portrait_is_verified_by_apple_id_and_cached(self, get, commons):
        cache.clear()
        image = {"url": "https://thumb.wikimedia.org/wikipedia/commons/thumb/t/tems.jpg/420px-tems.jpg",
                 "source_url": "https://commons.wikimedia.org/wiki/File:Tems.jpg", "author": "Photographer", "license": "CC BY 4.0"}
        get.return_value.json.return_value = {"results": {"bindings": [
            {"appleId": {"value": "1413909060"},
             "image": {"value": "http://commons.wikimedia.org/wiki/Special:FilePath/Tems.jpg"}},
        ]}}
        commons.return_value = {"Tems.jpg": image}
        self.assertEqual(apple_artist_portraits(["1413909060"]), {"1413909060": image})
        self.assertEqual(apple_artist_portraits(["1413909060"]), {"1413909060": image})
        get.assert_called_once()
        commons.assert_called_once_with(["Tems.jpg"])

    @patch("apps.hub.apple_artist_directory._commons_images", return_value={})
    @patch("apps.hub.apple_artist_directory.requests.get")
    def test_unlicensed_or_missing_portrait_is_not_used(self, get, commons):
        cache.clear()
        get.return_value.json.return_value = {"results": {"bindings": []}}
        self.assertEqual(apple_artist_portraits(["1413909060"]), {})
        self.assertEqual(apple_artist_portraits(["1413909060"]), {})
        commons.assert_not_called()
        get.assert_called_once()

"""Artist and show discovery keeps working when the primary directory has no match."""

from unittest.mock import Mock, patch

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from .spotify_directory import search_spotify


SPOTIFY_SETTINGS = {
    "SPOTIFY_SEARCH_ENABLED": True,
    "SPOTIFY_CLIENT_ID": "test-client",
    "SPOTIFY_CLIENT_SECRET": "test-secret",
}


@override_settings(**SPOTIFY_SETTINGS)
class SpotifySearchTests(TestCase):
    def setUp(self):
        cache.clear()

    @patch("apps.hub.spotify_directory.requests.get")
    @patch("apps.hub.spotify_directory.requests.post")
    def test_artist_search_uses_server_credentials_and_caches_names(self, token_post, search_get):
        token_post.return_value = Mock(status_code=200)
        token_post.return_value.json.return_value = {"access_token": "test-token", "expires_in": 3600}
        search_get.return_value = Mock(status_code=200)
        search_get.return_value.json.return_value = {"artists": {"items": [
            {"name": "Artist Example", "external_urls": {"spotify": "https://open.spotify.com/artist/123"}},
        ]}}

        first = search_spotify("Artist Example", "artist")
        second = search_spotify("Artist Example", "artist")

        self.assertEqual(first, second)
        self.assertEqual(first[0]["name"], "Artist Example")
        self.assertEqual(first[0]["id"], "")
        self.assertEqual(first[0]["artwork"], "")
        self.assertEqual(first[0]["url"], "https://open.spotify.com/artist/123")
        self.assertEqual(token_post.call_args.kwargs["auth"], ("test-client", "test-secret"))
        self.assertEqual(search_get.call_args.kwargs["params"]["type"], "artist")
        token_post.assert_called_once()
        search_get.assert_called_once()

    @patch("apps.hub.spotify_directory.search_spotify")
    @patch("apps.hub.views.search_collaboration_entities", return_value=[])
    def test_artist_endpoint_uses_spotify_after_empty_wikidata(self, wikidata, spotify):
        spotify.return_value = [{"id": "", "name": "Artist Example", "source": "Spotify", "url": "https://open.spotify.com/artist/123"}]
        result = self.client.get(reverse("hub:collaboration-search"), {"q": "Artist Example"}).json()["results"]
        self.assertEqual(result[0]["source"], "Spotify")
        self.assertEqual(result[0]["profession_token"], "")
        spotify.assert_called_once_with("Artist Example", "artist")

    @patch("apps.hub.spotify_directory.search_spotify")
    @patch("apps.hub.views.search_collaboration_entities", return_value=[{"id": "Q123", "name": "Artist Example"}])
    def test_artist_endpoint_keeps_wikidata_first(self, wikidata, spotify):
        result = self.client.get(reverse("hub:collaboration-search"), {"q": "Artist Example"}).json()["results"]
        self.assertEqual(result[0]["id"], "Q123")
        spotify.assert_not_called()

    @patch("apps.hub.spotify_directory.search_spotify")
    @patch("apps.hub.podcast_directory.search_podcasts", return_value=[])
    def test_podcast_endpoint_uses_spotify_after_empty_apple(self, apple, spotify):
        spotify.return_value = [{"id": "", "name": "Show Example", "source": "Spotify", "url": "https://open.spotify.com/show/123"}]
        result = self.client.get(reverse("hub:podcast-search"), {"q": "Show Example"}).json()["results"]
        self.assertEqual(result[0]["name"], "Show Example")
        spotify.assert_called_once_with("Show Example", "show")

    @patch("apps.hub.spotify_directory.search_spotify")
    @patch("apps.hub.podcast_directory.search_podcasts", return_value=[{"id": "123", "name": "Show Example"}])
    def test_podcast_endpoint_keeps_apple_first(self, apple, spotify):
        result = self.client.get(reverse("hub:podcast-search"), {"q": "Show Example"}).json()["results"]
        self.assertEqual(result[0]["id"], "123")
        spotify.assert_not_called()

    @override_settings(SPOTIFY_SEARCH_ENABLED=False)
    @patch("apps.hub.spotify_directory.requests.get")
    def test_disabled_search_does_not_contact_spotify(self, search_get):
        self.assertEqual(search_spotify("Artist Example", "artist"), [])
        search_get.assert_not_called()

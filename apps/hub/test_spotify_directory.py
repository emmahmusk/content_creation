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

    @patch("apps.hub.spotify_directory.requests.get")
    @patch("apps.hub.spotify_directory.requests.post")
    def test_show_search_returns_temporary_artwork_for_preview(self, token_post, search_get):
        token_post.return_value = Mock(status_code=200)
        token_post.return_value.json.return_value = {"access_token": "test-token", "expires_in": 3600}
        search_get.return_value = Mock(status_code=200)
        search_get.return_value.json.return_value = {"shows": {"items": [
            {"name": "Show Example", "publisher": "Example host", "external_urls": {"spotify": "https://open.spotify.com/show/123"},
             "images": [{"url": "https://i.scdn.co/image/example", "width": 300, "height": 300}]},
        ]}}

        result = search_spotify("Show Example", "show")
        self.assertEqual(result[0]["artwork"], "https://i.scdn.co/image/example")
        self.assertEqual(result[0]["image"], {"url": "https://i.scdn.co/image/example"})
        self.assertEqual(result[0]["url"], "https://open.spotify.com/show/123")
        self.assertEqual(search_spotify("Show Example", "show"), result)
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

    @patch("apps.hub.views.search_collaboration_entities")
    @patch("apps.hub.spotify_directory.search_spotify")
    def test_explicit_spotify_artist_source_skips_wikidata(self, spotify, wikidata):
        spotify.return_value = [{"id": "", "name": "Tems", "source": "Spotify", "image": {"url": "https://i.scdn.co/image/artist"}}]
        response = self.client.get(reverse("hub:collaboration-search"), {"q": "Tems", "source": "spotify"})
        self.assertEqual(response.json()["results"][0]["image"]["url"], "https://i.scdn.co/image/artist")
        spotify.assert_called_once_with("Tems", "artist")
        wikidata.assert_not_called()

    @patch("apps.hub.views.search_collaboration_entities")
    @patch("apps.hub.apple_artist_directory.search_apple_artists")
    def test_explicit_apple_artist_source_skips_wikidata(self, apple, wikidata):
        apple.return_value = [{"id": "", "name": "Tems", "source": "Apple Music", "image": None,
                               "url": "https://music.apple.com/artist/tems/123"}]
        response = self.client.get(reverse("hub:collaboration-search"), {"q": "Tems", "source": "apple"})
        self.assertEqual(response.json()["results"][0]["source"], "Apple Music")
        apple.assert_called_once_with("Tems")
        wikidata.assert_not_called()

    @patch("apps.hub.spotify_directory.search_spotify")
    @patch("apps.hub.podcast_directory.search_podcasts", return_value=[])
    def test_podcast_endpoint_uses_spotify_after_empty_apple(self, apple, spotify):
        spotify.return_value = [{"id": "", "name": "Show Example", "source": "Spotify", "url": "https://open.spotify.com/show/123"}]
        result = self.client.get(reverse("hub:podcast-search"), {"q": "Show Example", "source": "apple"}).json()["results"]
        self.assertEqual(result[0]["name"], "Show Example")
        spotify.assert_called_once_with("Show Example", "show")

    @patch("apps.hub.spotify_directory.search_spotify")
    @patch("apps.hub.podcast_directory.search_podcasts")
    def test_explicit_spotify_source_skips_apple(self, apple, spotify):
        spotify.return_value = [{"id": "", "name": "Show Example", "source": "Spotify", "url": "https://open.spotify.com/show/123"}]
        result = self.client.get(reverse("hub:podcast-search"), {"q": "Show Example", "source": "spotify"}).json()["results"]
        self.assertEqual(result[0]["source"], "Spotify")
        spotify.assert_called_once_with("Show Example", "show")
        apple.assert_not_called()

    @override_settings(SPOTIFY_SEARCH_ENABLED=False)
    @patch("apps.hub.spotify_directory.search_spotify")
    def test_explicit_spotify_source_explains_missing_setup(self, spotify):
        response = self.client.get(reverse("hub:podcast-search"), {"q": "Show Example", "source": "spotify"})
        self.assertEqual(response.status_code, 503)
        self.assertIn("being set up", response.json()["error"])
        spotify.assert_not_called()

    @patch("apps.hub.spotify_directory.search_spotify")
    @patch("apps.hub.podcast_directory.search_podcasts", return_value=[{"id": "123", "name": "Show Example"}])
    def test_podcast_endpoint_keeps_apple_first(self, apple, spotify):
        result = self.client.get(reverse("hub:podcast-search"), {"q": "Show Example", "source": "apple"}).json()["results"]
        self.assertEqual(result[0]["id"], "123")
        spotify.assert_not_called()

    @patch("apps.hub.spotify_directory.search_spotify")
    @patch("apps.hub.discovery.search_wikidata_shows", return_value=[{"id": "Q123", "name": "Show Example", "source": "Wikidata"}])
    @patch("apps.hub.podcast_directory.search_podcasts")
    def test_unselected_source_uses_wikidata_first(self, apple, wikidata, spotify):
        result = self.client.get(reverse("hub:podcast-search"), {"q": "Show Example"}).json()["results"]
        self.assertEqual(result[0]["id"], "Q123")
        wikidata.assert_called_once_with("Show Example")
        apple.assert_not_called()
        spotify.assert_not_called()

    @patch("apps.hub.spotify_directory.search_spotify", return_value=[{"id": "", "name": "Show Example", "source": "Spotify"}])
    @patch("apps.hub.discovery.search_wikidata_shows", return_value=[])
    def test_unselected_source_falls_back_to_spotify(self, wikidata, spotify):
        result = self.client.get(reverse("hub:podcast-search"), {"q": "Show Example"}).json()["results"]
        self.assertEqual(result[0]["source"], "Spotify")
        spotify.assert_called_once_with("Show Example", "show")

    @patch("apps.hub.discovery._request_json")
    def test_wikidata_show_search_excludes_unrelated_people(self, request_json):
        from .discovery import search_wikidata_shows

        request_json.return_value = {"search": [
            {"id": "Q1", "label": "Example Show", "description": "Nigerian podcast"},
            {"id": "Q2", "label": "Example Host", "description": "Nigerian podcaster"},
            {"id": "Q3", "label": "Example Place", "description": "music venue"},
        ]}
        result = search_wikidata_shows("Example")
        self.assertEqual([item["id"] for item in result], ["Q1"])

    @patch("apps.hub.discovery.wikidata_portraits", return_value={"Q123": {"url": "https://upload.wikimedia.org/example.jpg", "source_url": "https://commons.wikimedia.org/wiki/File:Example.jpg", "author": "Example", "license": "CC BY 4.0"}})
    @patch("apps.hub.discovery._request_json", return_value={"search": [{"id": "Q123", "label": "Example Podcast", "description": "podcast"}]})
    def test_wikidata_show_search_includes_licensed_artwork(self, request_json, portraits):
        from .discovery import search_wikidata_shows

        result = search_wikidata_shows("Example Podcast")
        self.assertEqual(result[0]["artwork"], "https://upload.wikimedia.org/example.jpg")
        self.assertEqual(result[0]["image"]["source_url"], "https://commons.wikimedia.org/wiki/File:Example.jpg")

    @override_settings(SPOTIFY_SEARCH_ENABLED=False)
    @patch("apps.hub.spotify_directory.requests.get")
    def test_disabled_search_does_not_contact_spotify(self, search_get):
        self.assertEqual(search_spotify("Artist Example", "artist"), [])
        search_get.assert_not_called()

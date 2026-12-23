"""YouTube channel discovery requires an API key even for public results."""

from unittest.mock import patch

from django.test import SimpleTestCase

from .youtube_directory import YouTubeUnavailable, _get


class YouTubeRequestTests(SimpleTestCase):
    @patch.dict("os.environ", {"YOUTUBE_DATA_API_KEY": ""})
    def test_missing_key_explains_configuration(self):
        with self.assertRaisesMessage(YouTubeUnavailable, "needs a Google API key"):
            _get("search", {"q": "Fola", "part": "snippet", "type": "channel"})

    @patch("apps.hub.youtube_directory.requests.get")
    @patch.dict("os.environ", {"YOUTUBE_DATA_API_KEY": "test-key"})
    def test_keyed_search_requests_public_channels(self, get):
        get.return_value.json.return_value = {"items": [{"id": {"channelId": "UC" + "a" * 22}}]}
        rows = _get("search", {"q": "Fola", "part": "snippet", "type": "channel"})
        self.assertEqual(len(rows), 1)
        self.assertEqual(get.call_args.kwargs["params"]["key"], "test-key")
        self.assertEqual(get.call_args.kwargs["params"]["type"], "channel")

    @patch("apps.hub.youtube_directory.requests.get")
    @patch.dict("os.environ", {"YOUTUBE_DATA_API_KEY": "test-key"})
    def test_quota_error_has_specific_fallback(self, get):
        get.return_value.status_code = 403
        get.return_value.json.return_value = {"error": {"errors": [{"reason": "quotaExceeded"}]}}
        with self.assertRaisesMessage(YouTubeUnavailable, "quota is temporarily exhausted"):
            _get("search", {"q": "Fola", "part": "snippet", "type": "channel"})

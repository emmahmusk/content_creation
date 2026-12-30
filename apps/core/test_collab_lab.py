from datetime import date
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from django.contrib.auth.models import AnonymousUser
from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings
from django.urls import path, reverse

from .collab_lab import build_snapshot, credited_artists, is_in_period
from .collab_analysis import song_debate, song_title_key
from .collab_catalog import catalog_summary
from .collab_lab import MusicBrainzClient
from .artist_images import ArtistImageClient, attach_portraits, is_wikimedia_url, plain_credit
from .views import collab_clash_lab
from config.urls import urlpatterns as app_urlpatterns


urlpatterns = [*app_urlpatterns, path("labs/collab-clash/", collab_clash_lab, name="collab-clash-lab")]


ARTIST_A = {"id": "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa", "name": "Artist A"}
ARTIST_B = {"id": "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb", "name": "Artist B"}
ARTIST_C = {"id": "cccccccc-cccc-cccc-cccc-cccccccccccc", "name": "Artist C"}
ARTIST_D = {"id": "dddddddd-dddd-dddd-dddd-dddddddddddd", "name": "Artist D"}


class CollabLabAnalysisTests(SimpleTestCase):
    def test_song_analysis_groups_versions_and_multi_artist_track(self):
        def track(name, key):
            return {
                "title": name, "recording_url": f"https://musicbrainz.org/recording/{key}",
                "release_title": "Same release", "release_date": "2026-06-01",
                "release_url": "https://musicbrainz.org/release/example",
            }

        original = track("Together", "original")
        remix = track("Together (Radio remix)", "remix")
        second = track("Another song", "second")
        snapshot = {"pairs": [
            {"artists": [ARTIST_A, ARTIST_B], "tracks": [original, remix, second]},
            {"artists": [ARTIST_A, ARTIST_C], "tracks": [original, remix]},
            {"artists": [ARTIST_B, ARTIST_C], "tracks": [original, remix]},
        ]}
        debate = song_debate(snapshot)
        self.assertEqual(debate["recording_count"], 3)
        self.assertEqual(debate["song_count"], 2)
        self.assertEqual(debate["spotlight"]["collaborator_count"], 2)
        together = next(song for song in debate["spotlight"]["songs"] if song["title"] == "Together")
        self.assertEqual(together["version_count"], 2)
        self.assertEqual(len(together["artists"]), 3)
        self.assertEqual(song_title_key("Together (Spanish version)"), "together")
        self.assertEqual(song_title_key("Vision Remix"), "vision")
        self.assertEqual(song_title_key("Vision (Remix)"), "vision")
        self.assertEqual(song_title_key("Ole (Sped Up)"), "ole")

    def test_one_song_has_no_manufactured_debate(self):
        track = {"title": "One", "recording_url": "https://musicbrainz.org/recording/one", "release_title": "Solo", "release_date": "2026-01-01"}
        debate = song_debate({"pairs": [{"artists": [ARTIST_A, ARTIST_B], "tracks": [track]}]})
        self.assertIsNone(debate["spotlight"])
        self.assertEqual(debate["song_count"], 1)

    def test_unrelated_tracks_on_one_release_do_not_invent_a_lead(self):
        def track(name):
            return {"title": name, "recording_url": f"https://musicbrainz.org/recording/{name}", "release_title": "Compilation", "release_url": "https://musicbrainz.org/release/one", "release_date": "2026-01-01"}

        debate = song_debate({"pairs": [
            {"artists": [ARTIST_A, ARTIST_B], "tracks": [track("First")]},
            {"artists": [ARTIST_C, ARTIST_D], "tracks": [track("Second")]},
        ]})
        self.assertIsNone(debate["spotlight"])
        self.assertEqual(len(debate["outside"]), 2)

    def test_selected_artist_ballot_spans_releases(self):
        def track(name, release):
            return {"title": name, "recording_url": f"https://musicbrainz.org/recording/{name}", "release_title": release, "release_url": f"https://musicbrainz.org/release/{release}", "release_date": "2026-01-01"}
        snapshot = {"focus_artist_id": ARTIST_A["id"], "pairs": [
            {"artists": [ARTIST_A, ARTIST_B], "tracks": [track("First", "One")]},
            {"artists": [ARTIST_A, ARTIST_C], "tracks": [track("Second", "Two")]},
        ]}
        debate = song_debate(snapshot)
        self.assertEqual(debate["spotlight"]["kind"], "artist")
        self.assertEqual(debate["spotlight"]["release_count"], 2)
        self.assertEqual(debate["spotlight"]["collaborator_count"], 2)

    def test_catalog_counts_titles_without_double_counting_versions(self):
        def recording(key, title, partners=()):
            return {"id": key, "title": title, "artist-credit": [
                {"artist": artist} for artist in (ARTIST_A, *partners)
            ]}
        items = [
            recording("one", "Same Song"),
            recording("two", "Same Song (Radio edit)", (ARTIST_B,)),
            recording("three", "Another Song", (ARTIST_C,)),
            recording("four", "Another Song (Live version)", (ARTIST_C,)),
        ]
        result = catalog_summary(ARTIST_A, items, date(2026, 12, 8), 4)
        self.assertEqual(result["distinct_titles"], 2)
        self.assertEqual((result["solo_only"], result["collab_only"], result["both"]), (0, 1, 1))
        self.assertEqual(result["collaborator_count"], 2)
        self.assertEqual([song["title"] for song in result["collab_songs"]], ["Another Song", "Same Song (Radio edit)"])

    def test_catalog_ballot_uses_documented_titles(self):
        catalog = {
            "schema_version": 3, "artist": ARTIST_A, "collaborator_count": 2,
            "distinct_titles": 3, "recording_count": 4,
            "collab_songs": [
                {"title": "First", "recording_url": "https://musicbrainz.org/recording/one", "collaborators": [ARTIST_B]},
                {"title": "Second", "recording_url": "https://musicbrainz.org/recording/two", "collaborators": [ARTIST_C]},
            ],
        }
        debate = song_debate({"focus_artist_id": ARTIST_A["id"], "catalog": catalog})
        self.assertEqual(debate["spotlight"]["kind"], "catalog")
        self.assertEqual(len(debate["spotlight"]["songs"]), 2)

    def test_artist_recordings_browse_all_pages(self):
        client = MusicBrainzClient("support@example.com")
        client.get = Mock(side_effect=[
            {"recordings": [{"id": "a"}], "recording-count": 2},
            {"recordings": [{"id": "b"}], "recording-count": 2},
        ])
        items, total = client.artist_recordings(ARTIST_A["id"])
        self.assertEqual(([item["id"] for item in items], total), (["a", "b"], 2))
        self.assertEqual(client.get.call_args_list[1].args[1]["offset"], 1)

    def test_date_requires_full_date_within_current_year(self):
        self.assertTrue(is_in_period("2026-06-01", date(2026, 12, 8)))
        for value in ("2026", "2026-12", "2027-01-01", "2026-12-09", "bad"):
            with self.subTest(value=value):
                self.assertFalse(is_in_period(value, date(2026, 12, 8)))

    def test_credits_ignore_join_phrases_and_duplicate_artists(self):
        track = {"artist-credit": [{"artist": ARTIST_A}, " feat. ", {"artist": ARTIST_B}, {"artist": ARTIST_A}]}
        self.assertEqual([artist["name"] for artist in credited_artists(track)], ["Artist A", "Artist B"])

    def test_snapshot_filters_future_and_reissue_deduplicates_recording(self):
        release_a = {"id": "release-a", "title": "Good", "date": "2026-06-01", "status": "Official"}
        release_b = {"id": "release-b", "title": "Reissue", "date": "2026-07-01", "status": "Official"}
        future = {"id": "release-future", "date": "2026-12-09", "status": "Official"}
        track = {"title": "Together", "recording": {"id": "recording-1"}, "artist-credit": [{"artist": ARTIST_A}, " & ", {"artist": ARTIST_B}]}
        client = Mock()
        client.resolve_artist.side_effect = [ARTIST_A, ARTIST_B]
        client.releases.side_effect = [[release_a, release_b, future], [release_a]]
        client.release.side_effect = lambda release_id: {
            "release-a": {**release_a, "media": [{"tracks": [track]}]},
            "release-b": {**release_b, "media": [{"tracks": [track]}]},
            "release-future": {**future, "media": [{"tracks": [track]}]},
        }[release_id]
        snapshot = build_snapshot(client, ["Artist A", "Artist B"], date(2026, 12, 8))
        self.assertEqual(len(snapshot["pairs"]), 1)
        self.assertEqual(snapshot["pairs"][0]["track_count"], 1)
        self.assertEqual(client.release.call_count, 3)


class ArtistPortraitTests(SimpleTestCase):
    def test_wikidata_id_is_verified_before_using_commons_image(self):
        client = ArtistImageClient("support@example.com")
        client.get = Mock(side_effect=[
            {"query": {"search": [{"title": "Q123"}]}},
            {"entities": {"Q123": {"claims": {
                "P434": [{"mainsnak": {"datavalue": {"value": ARTIST_A["id"]}}}],
                "P18": [{"mainsnak": {"datavalue": {"value": "Artist portrait.jpg"}}}],
            }}}},
            {"query": {"pages": {"1": {"imageinfo": [{
                "thumburl": "https://thumb.wikimedia.org/portrait.jpg",
                "descriptionurl": "https://commons.wikimedia.org/wiki/File:Artist_portrait.jpg",
                "extmetadata": {
                    "Artist": {"value": "<a>Photographer</a>"},
                    "LicenseShortName": {"value": "CC BY-SA 4.0"},
                    "LicenseUrl": {"value": "https://creativecommons.org/licenses/by-sa/4.0/"},
                },
            }]}}}},
        ])
        portrait = client.portrait(ARTIST_A["id"])
        self.assertEqual(portrait["author"], "Photographer")
        self.assertEqual(portrait["license"], "CC BY-SA 4.0")
        self.assertEqual(client.get.call_count, 3)

    def test_wrong_artist_and_untrusted_host_are_rejected(self):
        client = ArtistImageClient("support@example.com")
        client.get = Mock(side_effect=[
            {"query": {"search": [{"title": "Q123"}]}},
            {"entities": {"Q123": {"claims": {"P434": [{"mainsnak": {"datavalue": {"value": ARTIST_B["id"]}}}]}}}},
        ])
        self.assertIsNone(client.portrait(ARTIST_A["id"]))
        self.assertEqual(client.get.call_count, 2)
        self.assertFalse(is_wikimedia_url("https://commons.wikimedia.org.evil.example/photo.jpg"))
        self.assertEqual(plain_credit("<b>Photographer</b> &amp; team"), "Photographer & team")

    def test_portrait_attaches_to_repeated_artist_and_credit_list_once(self):
        snapshot = {"sampled_artists": [ARTIST_A.copy()], "pairs": [
            {"artists": [ARTIST_A.copy(), ARTIST_B.copy()]},
            {"artists": [ARTIST_A.copy(), ARTIST_B.copy()]},
        ]}
        image = {"url": "https://thumb.wikimedia.org/a.jpg", "author": "Someone", "license": "CC BY 4.0"}
        attach_portraits(snapshot, {ARTIST_A["id"]: image})
        self.assertEqual(len(snapshot["image_credits"]), 1)
        self.assertTrue(all(pair["artists"][0]["image"] == image for pair in snapshot["pairs"]))
        self.assertEqual(snapshot["sampled_artists"][0]["image"], image)


@override_settings(DEBUG=True, SECURE_SSL_REDIRECT=False, ROOT_URLCONF="apps.core.test_collab_lab")
class CollabLabViewTests(TestCase):
    def test_artist_comparison_and_ballot_pagination(self):
        with TemporaryDirectory() as folder, override_settings(BASE_DIR=Path(folder)):
            sample_dir = Path(folder) / "tmp" / "collab-clash"
            sample_dir.mkdir(parents=True)
            def snapshot(artist, count):
                return {"focus_artist_id": artist["id"], "catalog": {
                    "schema_version": 3, "artist": artist, "as_of": "2026-12-08",
                    "distinct_titles": count, "solo_only": 0, "collab_only": count,
                    "both": 0, "collaborator_count": 1, "recording_count": count,
                    "collab_songs": [
                        {"title": f"Song {number:02d}", "recording_url": f"https://musicbrainz.org/recording/{number}", "collaborators": [ARTIST_C]}
                        for number in range(count)
                    ],
                }}
            left = f"artist-{ARTIST_A['id']}"
            right = f"artist-{ARTIST_B['id']}"
            (sample_dir / f"{left}.json").write_text(json.dumps(snapshot(ARTIST_A, 13)), encoding="utf-8")
            (sample_dir / f"{right}.json").write_text(json.dumps(snapshot(ARTIST_B, 3)), encoding="utf-8")
            response = self.client.get(f"/fan-room/?sample={left}&compare={right}&page=2")
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, "Artist A <em>vs</em> Artist B", html=True)
            self.assertContains(response, "Page 2 of 2")
            self.assertContains(response, "Song 12")
            self.assertNotContains(response, "Song 00</h3>")

    def test_local_artist_search_builds_cached_profile(self):
        with TemporaryDirectory() as folder, override_settings(BASE_DIR=Path(folder)):
            with patch("apps.core.collab_lab.MusicBrainzClient") as client_type, patch(
                "apps.core.views._collab_artist_portrait", return_value=None
            ):
                client = client_type.return_value
                client.search_artists.return_value = [ARTIST_A.copy()]
                client.artist.return_value = ARTIST_A
                client.artist_recordings.return_value = ([{"id": "one", "title": "Solo", "artist-credit": [{"artist": ARTIST_A}]}], 1)
                search = self.client.post("/fan-room/", {"artist_name": "Artist A"}, REMOTE_ADDR="127.0.0.1")
                self.assertEqual(search.status_code, 200)
                self.assertContains(search, "Choose the artist you mean")
                response = self.client.post("/fan-room/", {"artist_name": "Artist A", "artist_id": ARTIST_A["id"]}, REMOTE_ADDR="127.0.0.1")
                self.assertEqual(response.status_code, 302)
                target = Path(folder) / "tmp" / "collab-clash" / f"artist-{ARTIST_A['id']}.json"
                self.assertTrue(target.exists())
                self.assertEqual(json.loads(target.read_text(encoding="utf-8"))["catalog"]["distinct_titles"], 1)
                self.assertIn(f"sample=artist-{ARTIST_A['id']}", response["Location"])

    def test_local_page_has_noindex(self):
        response = self.client.get("/fan-room/", REMOTE_ADDR="127.0.0.1")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["X-Robots-Tag"], "noindex, nofollow")
        self.assertContains(response, "Welcome to the <em>Fan Room.</em>")
        self.assertContains(response, f'class="nav-clash-pill" href="{reverse("collab-clash-lab")}"')

    def test_remote_address_can_open_public_fan_room(self):
        response = self.client.get("/fan-room/", REMOTE_ADDR="192.0.2.1")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("X-Robots-Tag", response)

    def test_invalid_sample_name_is_denied(self):
        response = collab_clash_lab(RequestFactory().get("/labs/collab-clash/?sample=../secrets", REMOTE_ADDR="127.0.0.1"))
        self.assertEqual(response.status_code, 404)

"""MusicBrainz sampling helpers for the Kraftaa Fan Room."""

from collections import defaultdict
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
from itertools import combinations
import re
import time

import requests


API_ROOT = "https://musicbrainz.org/ws/2"
MIN_INTERVAL_SECONDS = 1.1
MUSICBRAINZ_CONTACT_EMAIL = "support@kraftaa.com"


class MusicBrainzClient:
    def __init__(self, contact, session=None, sleep=time.sleep, clock=time.monotonic):
        self.session = session or requests.Session()
        self.sleep = sleep
        self.clock = clock
        self.last_request = None
        self.user_agent = f"KraftaaCollabLab/0.2 ({contact})"

    def get(self, resource, params=None):
        retryable_statuses = {429, 502, 503, 504}
        max_attempts = 5
        for attempt in range(max_attempts):
            if self.last_request is not None:
                self.sleep(max(0, MIN_INTERVAL_SECONDS - (self.clock() - self.last_request)))
            self.last_request = self.clock()
            response = self.session.get(
                f"{API_ROOT}/{resource}",
                params={**(params or {}), "fmt": "json"},
                headers={"User-Agent": self.user_agent, "Accept": "application/json"},
                timeout=18,
            )
            if response.status_code in retryable_statuses and attempt < max_attempts - 1:
                retry_after = response.headers.get("Retry-After", "").strip()
                try:
                    delay = float(retry_after)
                except ValueError:
                    try:
                        delay = (parsedate_to_datetime(retry_after) - datetime.now(timezone.utc)).total_seconds()
                    except (TypeError, ValueError, OverflowError):
                        delay = min(60, 2 ** (attempt + 1))
                delay = max(MIN_INTERVAL_SECONDS, min(300, delay))
                self.sleep(delay)
                continue
            response.raise_for_status()
            return response.json()

    def resolve_artist(self, name):
        results = self.search_artists(name)
        if not results:
            raise ValueError(f"No MusicBrainz artist results for {name!r}. Try another spelling.")
        exact = [item for item in results if item.get("name", "").casefold() == name.casefold()]
        return max(exact or results, key=lambda item: int(item.get("score", 0)))

    def search_artists(self, query):
        results = self.get("artist/", {"query": query, "limit": 10}).get("artists", [])
        top_score = max((int(item.get("score", 0)) for item in results), default=0)
        if top_score < 90:
            # Retry misspellings as conservative Lucene fuzzy terms. Only use
            # plain word tokens here so user input cannot inject query syntax.
            words = re.findall(r"[\w]+", query, flags=re.UNICODE)
            fuzzy_words = [word for word in words if len(word) >= 3]
            if fuzzy_words:
                fuzzy_query = " AND ".join(
                    f"(artist:{word}~0.8 OR alias:{word}~0.8)" for word in fuzzy_words
                )
                fuzzy_results = self.get("artist/", {"query": fuzzy_query, "limit": 10}).get("artists", [])
                by_id = {item.get("id"): item for item in [*results, *fuzzy_results] if item.get("id")}
                results = list(by_id.values())
        return sorted(results, key=lambda item: int(item.get("score", 0)), reverse=True)[:10]

    def artist(self, artist_id):
        return self.get(f"artist/{artist_id}")

    def releases(self, artist_id, as_of, limit):
        query = f"arid:{artist_id} AND date:[{as_of.year}-01-01 TO {as_of.isoformat()}] AND status:official"
        results = self.get("release/", {"query": query, "limit": min(limit, 100)}).get("releases", [])
        return [item for item in results if is_in_period(item.get("date"), as_of) and item.get("status", "").casefold() == "official"]

    def release(self, release_id):
        return self.get(f"release/{release_id}", {"inc": "recordings+artist-credits"})

    def artist_recordings(self, artist_id, max_recordings=5000):
        """Browse the artist's credited recordings, stopping before a partial count."""
        recordings = []
        offset = 0
        while True:
            page = self.get("recording/", {
                "artist": artist_id, "inc": "artist-credits", "limit": 100, "offset": offset,
            })
            items = page.get("recordings", [])
            total = int(page.get("recording-count", 0))
            if total > max_recordings:
                raise ValueError(f"MusicBrainz lists {total} recordings for this artist, above the local {max_recordings:,}-recording limit. An exact title count is unavailable.")
            recordings.extend(items)
            offset += len(items)
            if not items or offset >= total:
                return recordings, total


def is_in_period(value, as_of):
    try:
        released = date.fromisoformat(value or "")
    except ValueError:
        return False
    return released.year == as_of.year and released <= as_of


def credited_artists(track):
    recording = track.get("recording") or {}
    credit = track.get("artist-credit") or recording.get("artist-credit") or []
    artists = {}
    for part in credit:
        if not isinstance(part, dict):
            continue
        artist = part.get("artist") or {}
        artist_id = artist.get("id")
        if artist_id and artist.get("name") and artist.get("name") != "Various Artists":
            artists[artist_id] = {"id": artist_id, "name": part.get("name") or artist["name"]}
    return sorted(artists.values(), key=lambda artist: artist["id"])


def build_snapshot(client, artist_names, as_of, max_releases_per_artist=8, resolved_artists=None):
    resolved = resolved_artists if resolved_artists is not None else [client.resolve_artist(name) for name in artist_names]
    releases = {}
    for artist in resolved:
        for release in client.releases(artist["id"], as_of, max_releases_per_artist):
            releases[release["id"]] = release

    pair_tracks = defaultdict(dict)
    seen_recordings = set()
    scanned_releases = 0
    skipped_releases = 0
    for summary in releases.values():
        try:
            release = client.release(summary["id"])
        except (requests.RequestException, ValueError):
            skipped_releases += 1
            continue
        release_date = release.get("date") or summary.get("date")
        if not is_in_period(release_date, as_of) or release.get("status", "").casefold() != "official":
            continue
        scanned_releases += 1
        for medium in release.get("media", []):
            for track in medium.get("tracks", []):
                recording = track.get("recording") or {}
                recording_id = recording.get("id")
                if not recording_id or recording_id in seen_recordings:
                    continue
                artists = credited_artists(track)
                if len(artists) < 2:
                    continue
                seen_recordings.add(recording_id)
                for first, second in combinations(artists, 2):
                    pair_tracks[(first["id"], second["id"])][recording_id] = {
                        "title": track.get("title") or recording.get("title") or "Untitled",
                        "recording_url": f"https://musicbrainz.org/recording/{recording_id}",
                        "release_date": release_date,
                        "release_title": release.get("title") or "",
                        "release_url": f"https://musicbrainz.org/release/{release['id']}",
                        "artists": [first, second],
                    }

    pairs = []
    for tracks in pair_tracks.values():
        songs = sorted(tracks.values(), key=lambda item: (item["release_date"], item["title"]), reverse=True)
        pairs.append({"artists": songs[0]["artists"], "track_count": len(songs), "tracks": songs})
    pairs.sort(key=lambda pair: (-pair["track_count"], pair["artists"][0]["name"].casefold()))
    return {
        "year": as_of.year,
        "as_of": as_of.isoformat(),
        "source": "MusicBrainz official release and track artist credits",
        "sampled_artists": [{"name": item["name"], "id": item["id"]} for item in resolved],
        "release_count": scanned_releases,
        "skipped_release_count": skipped_releases,
        "pairs": pairs,
    }

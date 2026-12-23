"""Optional Spotify catalog fallback for artist and podcast discovery."""

import hashlib

import requests
from django.conf import settings
from django.core.cache import cache


class SpotifyUnavailable(Exception):
    pass


def configured():
    return bool(settings.SPOTIFY_SEARCH_ENABLED and settings.SPOTIFY_CLIENT_ID and settings.SPOTIFY_CLIENT_SECRET)


def _token():
    token = cache.get("hub-spotify-app-token:v1")
    if token:
        return token
    try:
        response = requests.post(
            "https://accounts.spotify.com/api/token",
            auth=(settings.SPOTIFY_CLIENT_ID, settings.SPOTIFY_CLIENT_SECRET),
            data={"grant_type": "client_credentials"},
            timeout=(3, 5),
        )
        response.raise_for_status()
        payload = response.json()
        token = payload["access_token"]
        cache.set("hub-spotify-app-token:v1", token, max(30, int(payload.get("expires_in", 3600)) - 60))
        return token
    except (requests.RequestException, ValueError, KeyError, TypeError) as error:
        raise SpotifyUnavailable from error


def search_spotify(query, item_type):
    """Return search artwork temporarily; Spotify content is not saved to pitches."""
    if not configured() or item_type not in {"artist", "show"}:
        return []
    query = " ".join(query.split())[:80]
    if len(query) < 2:
        return []
    digest = hashlib.sha256(f"{item_type}:{query.casefold()}".encode()).hexdigest()
    key = f"hub-spotify-search:v2:{digest}"
    cached = cache.get(key)
    if cached is not None:
        return cached
    try:
        response = requests.get(
            "https://api.spotify.com/v1/search",
            headers={"Authorization": f"Bearer {_token()}"},
            params={"q": query, "type": item_type, "limit": 8},
            timeout=(3, 5),
        )
        response.raise_for_status()
        rows = (response.json().get("artists" if item_type == "artist" else "shows") or {}).get("items") or []
    except (requests.RequestException, ValueError, TypeError, AttributeError) as error:
        raise SpotifyUnavailable from error
    results = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        name = str(row.get("name") or "").strip()[:160]
        url = str((row.get("external_urls") or {}).get("spotify") or "")
        if not name or not url.startswith("https://open.spotify.com/"):
            continue
        images = row.get("images") or []
        artwork = next((str(image.get("url") or "") for image in images
                        if isinstance(image, dict) and str(image.get("url") or "").startswith("https://i.scdn.co/image/")), "")
        results.append({"id": "", "name": name, "creator": str(row.get("publisher") or "")[:120],
                        "description": "Spotify artist" if item_type == "artist" else "Spotify show",
                        "source": "Spotify", "url": url, "artwork": artwork,
                        "image": {"url": artwork} if artwork else None})
    cache.set(key, results, 60 * (15 if results else 2))
    return results

"""Small server-side proxy for public YouTube show/channel discovery."""

import os
import re
import hashlib

import requests
from django.core.cache import cache


class YouTubeUnavailable(Exception):
    pass


def _get(path, params):
    api_key = os.getenv("YOUTUBE_DATA_API_KEY", "").strip()
    if not api_key:
        raise YouTubeUnavailable("YouTube search is not configured yet. Enter the show name yourself.")
    try:
        response = requests.get(
            f"https://www.googleapis.com/youtube/v3/{path}",
            params={**params, "key": api_key}, timeout=(3, 5),
        )
        response.raise_for_status()
        return response.json().get("items", [])
    except (requests.RequestException, ValueError, TypeError) as error:
        raise YouTubeUnavailable("YouTube search is unavailable. Enter the show name yourself.") from error


def search_youtube_shows(query):
    query = " ".join(query.split())[:80]
    if len(query) < 2:
        return []
    digest = hashlib.sha256(query.casefold().encode("utf-8")).hexdigest()
    key = f"hub-youtube-shows:v1:{digest}"
    cached = cache.get(key)
    if cached is not None:
        return cached
    rows = _get("search", {"part": "snippet", "type": "channel", "q": query, "maxResults": 8})
    results = []
    for row in rows:
        channel_id = (row.get("id") or {}).get("channelId", "")
        snippet = row.get("snippet") or {}
        if re.fullmatch(r"UC[a-zA-Z0-9_-]{22}", channel_id) and snippet.get("title"):
            thumbs = snippet.get("thumbnails") or {}
            artwork = (thumbs.get("medium") or thumbs.get("default") or {}).get("url", "")
            results.append({"id": channel_id, "name": snippet["title"], "creator": "YouTube channel", "artwork": artwork, "source": "YouTube"})
    cache.set(key, results, 60 * (30 if results else 2))
    return results


def lookup_youtube_channel_artwork(channel_id):
    if not re.fullmatch(r"UC[a-zA-Z0-9_-]{22}", str(channel_id)):
        return ""
    key = f"hub-youtube-artwork:v1:{channel_id}"
    cached = cache.get(key)
    if cached is not None:
        return cached
    rows = _get("channels", {"part": "snippet", "id": channel_id})
    artwork = next((
        ((row.get("snippet") or {}).get("thumbnails") or {}).get("medium", {}).get("url", "")
        for row in rows if row.get("id") == channel_id
    ), "")
    cache.set(key, artwork, 60 * 60)
    return artwork

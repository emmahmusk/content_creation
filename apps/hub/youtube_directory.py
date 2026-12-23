"""Small server-side proxy for public YouTube channel discovery."""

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
        raise YouTubeUnavailable("YouTube channel search needs a Google API key. Enter the name yourself for now.")
    try:
        response = requests.get(
            f"https://www.googleapis.com/youtube/v3/{path}",
            params={**params, "key": api_key}, timeout=(3, 5),
        )
        if response.status_code in {400, 403}:
            try:
                reasons = {detail.get("reason", "") for detail in response.json().get("error", {}).get("errors", [])}
            except (ValueError, TypeError, AttributeError):
                reasons = set()
            if reasons & {"quotaExceeded", "dailyLimitExceeded", "rateLimitExceeded", "userRateLimitExceeded"}:
                raise YouTubeUnavailable("YouTube search quota is temporarily exhausted. Enter the name yourself or try again later.")
            if reasons & {"keyInvalid", "accessNotConfigured", "ipRefererBlocked", "forbidden"}:
                raise YouTubeUnavailable("YouTube search credentials need attention. Enter the name yourself for now.")
        response.raise_for_status()
        return response.json().get("items", [])
    except (requests.RequestException, ValueError, TypeError) as error:
        raise YouTubeUnavailable("YouTube search is unavailable. Enter the name yourself.") from error


def search_youtube_channels(query):
    query = " ".join(query.split())[:80]
    if len(query) < 3:
        return []
    digest = hashlib.sha256(query.casefold().encode("utf-8")).hexdigest()
    key = f"hub-youtube-channels:v2:{digest}"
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
            results.append({"id": channel_id, "name": snippet["title"], "creator": "YouTube channel",
                            "description": (snippet.get("description") or "YouTube channel")[:120],
                            "artwork": artwork, "image": {"url": artwork} if artwork else None,
                            "url": f"https://www.youtube.com/channel/{channel_id}", "source": "YouTube"})
    cache.set(key, results, 60 * (30 if results else 2))
    return results


def search_youtube_shows(query):
    """Keep the existing show search route while sharing the channel lookup."""
    return search_youtube_channels(query)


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

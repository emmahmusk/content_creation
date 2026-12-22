"""Cached Twitch channel discovery for proposed guest appearances."""

import os
import re

import requests
from django.core.cache import cache


class TwitchUnavailable(Exception):
    pass


def _credentials():
    client_id = os.getenv("TWITCH_CLIENT_ID", "").strip()
    client_secret = os.getenv("TWITCH_CLIENT_SECRET", "").strip()
    if not client_id or not client_secret:
        raise TwitchUnavailable("Twitch search is unavailable. Enter the channel name yourself.")
    return client_id, client_secret


def _token(client_id, client_secret):
    key = "hub-twitch-app-token:v1"
    token = cache.get(key)
    if token:
        return token
    try:
        response = requests.post(
            "https://id.twitch.tv/oauth2/token",
            data={"client_id": client_id, "client_secret": client_secret, "grant_type": "client_credentials"},
            timeout=(3, 5),
        )
        response.raise_for_status()
        payload = response.json()
        token = payload["access_token"]
        cache.set(key, token, max(60, int(payload.get("expires_in", 3600)) - 120))
        return token
    except (requests.RequestException, ValueError, KeyError, TypeError) as error:
        raise TwitchUnavailable("Twitch search is unavailable. Enter the channel name yourself.") from error


def _get(path, params):
    client_id, client_secret = _credentials()
    try:
        response = requests.get(
            f"https://api.twitch.tv/helix/{path}",
            params=params,
            headers={"Client-Id": client_id, "Authorization": f"Bearer {_token(client_id, client_secret)}"},
            timeout=(3, 5),
        )
        response.raise_for_status()
        return response.json().get("data", [])
    except (requests.RequestException, ValueError, TypeError) as error:
        raise TwitchUnavailable("Twitch search is unavailable. Enter the channel name yourself.") from error


def search_twitch_channels(query):
    query = " ".join(query.split())[:80]
    if len(query) < 2:
        return []
    key = f"hub-twitch-channels:v1:{query.casefold()}"
    cached = cache.get(key)
    if cached is not None:
        return cached
    rows = _get("search/channels", {"query": query, "first": 8})
    results = [
        {"id": str(row["id"]), "name": row.get("display_name") or row.get("broadcaster_login", ""),
         "creator": "Live now" if row.get("is_live") else "Twitch channel",
         "artwork": row.get("thumbnail_url", ""), "source": "Twitch"}
        for row in rows if str(row.get("id", "")).isdigit()
    ]
    cache.set(key, results, 60 * (15 if results else 2))
    return results


def lookup_twitch_channel_artwork(channel_id):
    if not re.fullmatch(r"[0-9]{1,32}", str(channel_id)):
        return ""
    key = f"hub-twitch-artwork:v1:{channel_id}"
    cached = cache.get(key)
    if cached is not None:
        return cached
    rows = _get("users", {"id": str(channel_id)})
    image = next((row.get("profile_image_url", "") for row in rows if str(row.get("id")) == str(channel_id)), "")
    cache.set(key, image, 60 * 60)
    return image

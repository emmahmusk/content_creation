"""Small, cached proxy for Apple's public podcast title search."""
import json
import re
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.core.cache import cache


def search_podcasts(query):
    query = " ".join(query.split())[:80]
    if len(query) < 2:
        return []
    key = f"hub-podcast-search:{query.casefold()}"
    cached = cache.get(key)
    if cached is not None:
        return cached
    url = "https://itunes.apple.com/search?" + urlencode({"term": query, "media": "podcast", "entity": "podcast", "limit": 8})
    request = Request(url, headers={"User-Agent": "Kraftaa/1.0", "Accept": "application/json"})
    with urlopen(request, timeout=5) as response:
        data = json.load(response)
    results = [
        {"id": str(row["collectionId"]), "name": row.get("collectionName", ""), "creator": row.get("artistName", ""), "artwork": row.get("artworkUrl100", "")}
        for row in data.get("results", []) if row.get("collectionId") and row.get("collectionName")
    ]
    cache.set(key, results, 60 * 60)
    return results


def lookup_podcast_artwork(directory_id):
    """Resolve a saved Apple podcast ID for display after submission."""
    if not re.fullmatch(r"[0-9]{1,20}", str(directory_id)):
        return ""
    key = f"hub-podcast-artwork:{directory_id}"
    cached = cache.get(key)
    if cached is not None:
        return cached
    url = "https://itunes.apple.com/lookup?" + urlencode({"id": directory_id, "entity": "podcast"})
    request = Request(url, headers={"User-Agent": "Kraftaa/1.0", "Accept": "application/json"})
    with urlopen(request, timeout=5) as response:
        data = json.load(response)
    artwork = next((row.get("artworkUrl600") or row.get("artworkUrl100") or "" for row in data.get("results", []) if str(row.get("collectionId")) == str(directory_id)), "")
    cache.set(key, artwork, 60 * 60)
    return artwork

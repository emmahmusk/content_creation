"""Small Apple Music artist-name search through the public iTunes Search API."""

import json
import re
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

import requests
from django.core.cache import cache

from .discovery import _commons_images, DiscoveryUnavailable, USER_AGENT


SPARQL_ENDPOINT = "https://query.wikidata.org/sparql"


def apple_artist_portraits(artist_ids):
    """Find commercially reusable Commons portraits by exact Apple Music ID."""
    ids = list(dict.fromkeys(str(value) for value in artist_ids if re.fullmatch(r"[1-9][0-9]{0,19}", str(value))))[:8]
    portraits = {}
    missing = []
    for artist_id in ids:
        cached = cache.get(f"hub-apple-artist-portrait:v1:{artist_id}")
        if cached is None:
            missing.append(artist_id)
        elif cached is not False:
            portraits[artist_id] = cached
    if not missing:
        return portraits
    values = " ".join(f'"{artist_id}"' for artist_id in missing)
    query = ("SELECT ?appleId ?image WHERE { VALUES ?appleId { " + values + " } "
             "?artist <http://www.wikidata.org/prop/direct/P2850> ?appleId . "
             "OPTIONAL { ?artist <http://www.wikidata.org/prop/direct/P18> ?image . } }")
    try:
        response = requests.get(SPARQL_ENDPOINT, params={"query": query, "format": "json"},
                                headers={"User-Agent": USER_AGENT, "Accept": "application/sparql-results+json"},
                                timeout=(2, 4))
        response.raise_for_status()
        bindings = response.json().get("results", {}).get("bindings", [])
        filenames = {}
        for row in bindings:
            artist_id = (row.get("appleId") or {}).get("value", "")
            image_url = (row.get("image") or {}).get("value", "")
            if artist_id in missing and image_url.startswith(("http://commons.wikimedia.org/wiki/Special:FilePath/", "https://commons.wikimedia.org/wiki/Special:FilePath/")):
                from urllib.parse import unquote
                filenames[artist_id] = unquote(image_url.rsplit("/", 1)[-1]).replace("_", " ")
        images = _commons_images(list(dict.fromkeys(filenames.values()))) if filenames else {}
    except (requests.RequestException, ValueError, DiscoveryUnavailable):
        return portraits
    for artist_id in missing:
        portrait = images.get(filenames.get(artist_id, ""))
        cache.set(f"hub-apple-artist-portrait:v1:{artist_id}", portrait or False, 60 * 60 * 24)
        if portrait:
            portraits[artist_id] = portrait
    return portraits


def search_apple_artists(query):
    query = " ".join(query.split())[:80]
    if len(query) < 2:
        return []
    key = f"hub-apple-artist-search:v2:{query.casefold()}"
    cached = cache.get(key)
    if cached is not None:
        return cached
    url = "https://itunes.apple.com/search?" + urlencode({
        "term": query, "media": "music", "entity": "musicArtist", "attribute": "artistTerm", "limit": 8,
    })
    request = Request(url, headers={"User-Agent": "Kraftaa/1.0", "Accept": "application/json"})
    with urlopen(request, timeout=5) as response:
        payload = json.load(response)
    results = []
    for row in payload.get("results", []):
        name = str(row.get("artistName") or "").strip()[:160]
        artist_url = str(row.get("artistLinkUrl") or "")
        parsed = urlparse(artist_url)
        if not name or parsed.scheme != "https" or parsed.hostname not in {"music.apple.com", "itunes.apple.com"}:
            continue
        artist_id = str(row.get("artistId") or "")
        results.append({"id": "", "apple_artist_id": artist_id if re.fullmatch(r"[1-9][0-9]{0,19}", artist_id) else "",
                        "name": name, "description": str(row.get("primaryGenreName") or "Artist")[:80],
                        "source": "Apple Music", "url": artist_url, "image": None})
    portraits = apple_artist_portraits([row["apple_artist_id"] for row in results])
    for row in results:
        row["image"] = portraits.get(row["apple_artist_id"])
    cache.set(key, results, 60 * (60 * 6 if results and all(row["image"] for row in results if row["apple_artist_id"]) else 5))
    return results

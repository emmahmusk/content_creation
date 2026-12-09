"""Resolve MusicBrainz artist IDs to credited Wikimedia Commons portraits."""

import html
import re
import time
from urllib.parse import urlparse

import requests
from django.utils.html import strip_tags


WIKIDATA_API = "https://www.wikidata.org/w/api.php"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"


def plain_credit(value):
    return re.sub(r"\s+", " ", html.unescape(strip_tags(value or ""))).strip()[:160]


def is_wikimedia_url(url):
    parsed = urlparse(url or "")
    return parsed.scheme == "https" and parsed.hostname in {
        "commons.wikimedia.org", "upload.wikimedia.org", "thumb.wikimedia.org"
    }


class ArtistImageClient:
    def __init__(self, contact, session=None, sleep=time.sleep, clock=time.monotonic):
        self.session = session or requests.Session()
        self.sleep = sleep
        self.clock = clock
        self.last_request = None
        self.user_agent = f"KraftaaCollabLab/0.2 ({contact})"

    def get(self, endpoint, params):
        for attempt in range(2):
            if self.last_request is not None:
                self.sleep(max(0, .5 - (self.clock() - self.last_request)))
            self.last_request = self.clock()
            response = self.session.get(
                endpoint,
                params={**params, "format": "json"},
                headers={"User-Agent": self.user_agent, "Accept": "application/json"},
                timeout=18,
            )
            if response.status_code not in {429, 502, 503, 504} or attempt == 1:
                response.raise_for_status()
                return response.json()
            self.sleep(2)

    def portrait(self, artist_id):
        search = self.get(WIKIDATA_API, {
            "action": "query", "list": "search", "srsearch": f"haswbstatement:P434={artist_id}",
            "srlimit": 5,
        })
        for result in search.get("query", {}).get("search", []):
            qid = result.get("title", "")
            if not re.fullmatch(r"Q[1-9]\d*", qid):
                continue
            entity = self.get(WIKIDATA_API, {
                "action": "wbgetentities", "ids": qid, "props": "claims",
            }).get("entities", {}).get(qid, {})
            claims = entity.get("claims", {})
            mbids = [claim.get("mainsnak", {}).get("datavalue", {}).get("value") for claim in claims.get("P434", [])]
            if artist_id not in mbids:
                continue
            images = [claim.get("mainsnak", {}).get("datavalue", {}).get("value") for claim in claims.get("P18", [])]
            filename = next((value for value in images if isinstance(value, str) and value), None)
            if not filename:
                continue
            pages = self.get(COMMONS_API, {
                "action": "query", "prop": "imageinfo", "iiprop": "url|extmetadata",
                "iiurlwidth": 420, "titles": f"File:{filename}",
            }).get("query", {}).get("pages", {})
            for page in pages.values():
                info = (page.get("imageinfo") or [{}])[0]
                url = info.get("thumburl") or info.get("url")
                source_url = info.get("descriptionurl")
                metadata = info.get("extmetadata") or {}
                license_name = plain_credit(metadata.get("LicenseShortName", {}).get("value"))
                author = plain_credit(metadata.get("Artist", {}).get("value")) or "Wikimedia Commons contributor"
                license_url = metadata.get("LicenseUrl", {}).get("value", "")
                if is_wikimedia_url(url) and is_wikimedia_url(source_url) and license_name:
                    return {
                        "url": url,
                        "source_url": source_url,
                        "author": author,
                        "license": license_name,
                        "license_url": license_url if license_url.startswith("https://") else "",
                        "display_note": "cropped for display",
                    }
        return None


def attach_portraits(snapshot, portraits):
    for pair in snapshot.get("pairs", []):
        for artist in pair.get("artists", []):
            if artist.get("id") in portraits:
                artist["image"] = portraits[artist["id"]]
    for artist in snapshot.get("sampled_artists", []):
        if artist.get("id") in portraits:
            artist["image"] = portraits[artist["id"]]
    seen = set()
    credits = []
    for pair in snapshot.get("pairs", []):
        for artist in pair.get("artists", []):
            if artist.get("image") and artist["id"] not in seen:
                credits.append({"name": artist["name"], **artist["image"]})
                seen.add(artist["id"])
    snapshot["image_credits"] = sorted(credits, key=lambda credit: credit["name"].casefold())
    return snapshot

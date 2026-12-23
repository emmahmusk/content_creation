"""Low-volume Wikidata and Wikimedia Commons discovery for people and brands."""
from html import unescape
from hashlib import sha256
import re

import requests
from django.core.cache import cache
from django.utils.html import strip_tags


WIKIDATA_API = "https://www.wikidata.org/w/api.php"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
USER_AGENT = "KraftaaTalentDiscovery/1.0 (https://kraftaa.com; support@kraftaa.com)"
SEARCH_TIMEOUT = (3.05, 7)
CACHE_SECONDS = 60 * 60 * 6
MAX_RESULTS = 10
SEARCH_LIMIT = 50

CATEGORIES = {
    "all": ("All people and brands", ()),
    "music": ("Music artists", ("singer", "musician", "rapper", "songwriter", "record producer", "composer", "disc jockey", "vocalist", "instrumentalist", "music artist")),
    "entertainment": ("Celebrities and entertainers", ("celebrity", "actor", "actress", "film director", "television", "comedian", "screenwriter", "filmmaker", "model", "singer", "musician", "rapper")),
    "sports": ("Sportspeople", ("athlete", "footballer", "basketball player", "tennis player", "boxer", "sprinter", "wrestler", "sportsman", "sportswoman", "racing driver", "cricketer")),
    "digital": ("Digital creators", ("influencer", "internet personality", "youtuber", "streamer", "content creator", "blogger", "tiktoker", "video blogger")),
    "brands": ("Brands and organizations", ("brand", "company", "corporation", "business", "organization", "organisation", "enterprise", "record label", "fashion house", "sports club", "football club", "agency", "manufacturer", "retailer")),
}

# Wikidata instance types for common commercial names and organizations.
# Descriptions also help find subclasses whose P31 value is more specific.
ORGANIZATION_INSTANCE_IDS = {"Q431289", "Q783794", "Q43229", "Q4830453", "Q6881511"}


class DiscoveryUnavailable(Exception):
    pass


def _request_json(url, params):
    try:
        response = requests.get(
            url,
            params=params,
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            timeout=SEARCH_TIMEOUT,
        )
        if response.status_code == 429:
            raise DiscoveryUnavailable("The public discovery service is busy. Please wait a little and try again.")
        response.raise_for_status()
        return response.json()
    except DiscoveryUnavailable:
        raise
    except (requests.RequestException, ValueError) as exc:
        raise DiscoveryUnavailable("Public-record search is temporarily unavailable. Please try again shortly.") from exc


def _plain(value, max_length=160):
    if not value:
        return ""
    return unescape(strip_tags(str(value))).strip()[:max_length]


def _profession_from_description(description):
    """Use an explicit Wikidata description term when occupation claims are absent."""
    value = (description or "").casefold()
    for term in ("politician", "singer", "rapper", "musician", "songwriter", "actor", "actress", "boxer", "footballer", "athlete", "entrepreneur"):
        if term in value:
            return term
    return ""


def _commercial_reuse_license(name, url):
    """Only use image licenses that explicitly permit commercial reuse."""
    label = (name or "").casefold()
    license_url = (url or "").casefold()
    if "public domain" in label or "cc0" in label or "creativecommons.org/publicdomain/" in license_url:
        return True
    if "noncommercial" in label or "non-commercial" in label or "no derivatives" in label or "no-derivatives" in label:
        return False
    return ("creativecommons.org/licenses/by/" in license_url
            or "creativecommons.org/licenses/by-sa/" in license_url
            or "cc by 4" in label or "cc by-sa 4" in label)


def _commons_images(filenames):
    if not filenames:
        return {}
    titles = "|".join("File:" + filename.replace("|", "") for filename in filenames[:MAX_RESULTS])
    payload = _request_json(COMMONS_API, {
        "action": "query", "format": "json", "formatversion": 2,
        "titles": titles, "prop": "imageinfo", "iiprop": "url|extmetadata", "iiurlwidth": 420,
    })
    images = {}
    for page in (payload.get("query") or {}).get("pages", []):
        info = (page.get("imageinfo") or [{}])[0]
        metadata = info.get("extmetadata") or {}
        license_name = _plain((metadata.get("LicenseShortName") or {}).get("value"), 60)
        license_url = (metadata.get("LicenseUrl") or {}).get("value") or ""
        image_url = info.get("thumburl") or info.get("url")
        source_url = info.get("descriptionurl")
        if not image_url or not source_url or not license_name or not _commercial_reuse_license(license_name, license_url):
            continue
        if not image_url.startswith("https://") or not source_url.startswith("https://commons.wikimedia.org/"):
            continue
        artist = _plain((metadata.get("Artist") or {}).get("value"), 120)
        credit = _plain((metadata.get("Credit") or {}).get("value"), 120)
        if not license_url.startswith("https://creativecommons.org/") and not license_url.startswith("https://commons.wikimedia.org/"):
            license_url = ""
        images[page.get("title", "").removeprefix("File:")] = {
            "url": image_url,
            "source_url": source_url,
            "author": artist or credit or "See source file page",
            "license": license_name,
            "license_url": license_url,
        }
    return images


def search_people(query, category="all"):
    category = category if category in CATEGORIES else "all"
    query = " ".join(query.split())[:100]
    if len(query) < 2:
        return []
    cache_key = f"hub-public-figure-search:v2:{category}:{query.casefold()}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    search = _request_json(WIKIDATA_API, {
        "action": "wbsearchentities", "search": query, "language": "en", "uselang": "en",
        "type": "item", "limit": SEARCH_LIMIT, "format": "json",
    })
    hits = [hit for hit in search.get("search", []) if hit.get("id", "").startswith("Q")]
    if not hits:
        cache.set(cache_key, [], CACHE_SECONDS)
        return []

    entities = _request_json(WIKIDATA_API, {
        "action": "wbgetentities", "ids": "|".join(hit["id"] for hit in hits),
        "props": "claims", "format": "json",
    }).get("entities", {})

    matching = []
    image_names = []
    terms = CATEGORIES[category][1]
    organization_terms = CATEGORIES["brands"][1]
    for hit in hits:
        if len(matching) >= MAX_RESULTS:
            break
        entity = entities.get(hit["id"], {})
        label = hit.get("label", "").strip()
        description = hit.get("description", "").strip()
        searchable = f"{label} {description}".casefold()
        if category != "brands" and terms and not any(term in searchable for term in terms):
            continue
        claims = entity.get("claims", {})
        # Keep people and organization-like records; exclude works and venues.
        # Wikidata classes vary, so descriptions supplement direct P31 values.
        instances = claims.get("P31", [])
        instance_ids = {
            claim.get("mainsnak", {}).get("datavalue", {}).get("value", {}).get("id")
            for claim in instances
        }
        is_person = "Q5" in instance_ids
        is_organization = bool(instance_ids & ORGANIZATION_INSTANCE_IDS) or any(
            term in description.casefold() for term in organization_terms
        )
        if category == "brands":
            if is_person or not is_organization:
                continue
        elif category == "all":
            if instances and not (is_person or is_organization):
                continue
        elif instances and not is_person:
            continue
        image_claims = claims.get("P18", [])
        image_name = ""
        if image_claims:
            image_name = image_claims[0].get("mainsnak", {}).get("datavalue", {}).get("value", "")
        if isinstance(image_name, str) and image_name:
            image_names.append(image_name)
        matching.append({
            "id": hit["id"],
            "name": label or hit["id"],
            "description": description,
            # Wikidata's concepturi is sometimes returned as HTTP. Publish a
            # canonical HTTPS URL so it also passes the interest form's URL check.
            "wikidata_url": f"https://www.wikidata.org/wiki/{hit['id']}",
            "image_name": image_name,
        })

    image_info = _commons_images(image_names)
    for person in matching:
        person["image"] = image_info.get(person.pop("image_name", ""))
    cache.set(cache_key, matching, CACHE_SECONDS)
    return matching


def wikidata_portrait(qid):
    """Return Commons portrait metadata for a Wikidata QID, if one is known."""
    import re

    if not re.fullmatch(r"Q[1-9]\d*", qid or ""):
        return None
    cache_key = f"hub-wikidata-portrait:v1:{qid}"
    cached = cache.get(cache_key)
    if cached is not None:
        return None if cached is False else cached
    entities = _request_json(WIKIDATA_API, {
        "action": "wbgetentities", "ids": qid, "props": "claims", "format": "json",
    }).get("entities", {})
    claims = (entities.get(qid) or {}).get("claims", {})
    image_claims = claims.get("P18", [])
    filename = ""
    if image_claims:
        filename = image_claims[0].get("mainsnak", {}).get("datavalue", {}).get("value", "")
    image = _commons_images([filename]).get(filename) if isinstance(filename, str) and filename else None
    cache.set(cache_key, image or False, CACHE_SECONDS)
    return image


def search_collaboration_entities(query):
    """Lightweight name suggestions, including people and organizations."""
    query = " ".join(query.split())[:80]
    if len(query) < 2:
        return []
    key = "hub-collaboration-search:v3:" + sha256(query.casefold().encode("utf-8")).hexdigest()
    cached = cache.get(key)
    if cached is not None:
        return cached
    payload = _request_json(WIKIDATA_API, {
        "action": "wbsearchentities", "search": query, "language": "en", "uselang": "en",
        "type": "item", "limit": 8, "format": "json",
    })
    results = [{"id": hit["id"], "name": _plain(hit.get("label"), 160),
                "description": _plain(hit.get("description"), 180),
                "url": f"https://www.wikidata.org/wiki/{hit['id']}"}
               for hit in payload.get("search", [])
               if hit.get("id", "").startswith("Q") and hit.get("id", "")[1:].isdigit() and hit.get("label")]
    if results:
        try:
            entities = _request_json(WIKIDATA_API, {
                "action": "wbgetentities", "ids": "|".join(item["id"] for item in results),
                "props": "claims", "format": "json",
            }).get("entities", {})
            filenames = {}
            occupation_ids = {}
            for item in results:
                claims = (entities.get(item["id"]) or {}).get("claims", {})
                occupation_ids[item["id"]] = [
                    claim.get("mainsnak", {}).get("datavalue", {}).get("value", {}).get("id")
                    for claim in claims.get("P106", [])
                ][:4]
                image_claims = claims.get("P18", [])
                if image_claims:
                    filename = image_claims[0].get("mainsnak", {}).get("datavalue", {}).get("value", "")
                    if isinstance(filename, str) and filename:
                        filenames[item["id"]] = filename
            images = _commons_images(list(filenames.values())) if filenames else {}
            occupation_qids = list(dict.fromkeys(qid for ids in occupation_ids.values() for qid in ids if qid))
            try:
                occupation_entities = _request_json(WIKIDATA_API, {
                    "action": "wbgetentities", "ids": "|".join(occupation_qids),
                    "props": "labels", "languages": "en", "format": "json",
                }).get("entities", {}) if occupation_qids else {}
            except DiscoveryUnavailable:
                occupation_entities = {}
            for item in results:
                item["image"] = images.get(filenames.get(item["id"], ""))
                labels = [_plain((occupation_entities.get(qid, {}).get("labels", {}).get("en") or {}).get("value"), 80)
                          for qid in occupation_ids.get(item["id"], []) if qid]
                item["profession"] = next((label for label in labels if "politician" in label.casefold()), "") or next((label for label in labels if label), "") or _profession_from_description(item["description"])
        except DiscoveryUnavailable:
            pass
    for item in results:
        item.setdefault("profession", _profession_from_description(item["description"]))
        if item["profession"]:
            cache.set(f"hub-wikidata-profession:v1:{item['id']}", item["profession"], CACHE_SECONDS)
    cache.set(key, results, CACHE_SECONDS)
    return results


SHOW_TERMS = ("podcast", "talk show", "radio show", "radio program", "radio programme",
              "television show", "television program", "television programme", "web series",
              "webcast", "livestream", "live stream", "streaming channel")


def search_wikidata_shows(query):
    """Find named shows without mixing people or unrelated Wikidata records into results."""
    query = " ".join(query.split())[:80]
    if len(query) < 2:
        return []
    key = "hub-wikidata-shows:v1:" + sha256(query.casefold().encode("utf-8")).hexdigest()
    cached = cache.get(key)
    if cached is not None:
        return cached
    payload = _request_json(WIKIDATA_API, {
        "action": "wbsearchentities", "search": query, "language": "en", "uselang": "en",
        "type": "item", "limit": 20, "format": "json",
    })
    results = []
    for hit in payload.get("search", []):
        qid = hit.get("id", "")
        name = _plain(hit.get("label"), 160)
        description = _plain(hit.get("description"), 180)
        if not (qid.startswith("Q") and qid[1:].isdigit() and name):
            continue
        searchable = f"{name} {description}".casefold()
        if not any(re.search(rf"\b{re.escape(term)}\b", searchable) for term in SHOW_TERMS):
            continue
        results.append({"id": qid, "name": name, "description": description,
                        "source": "Wikidata", "url": f"https://www.wikidata.org/wiki/{qid}",
                        "artwork": ""})
        if len(results) == 8:
            break
    if results:
        try:
            images = wikidata_portraits([item["id"] for item in results])
        except DiscoveryUnavailable:
            images = {}
        for item in results:
            image = images.get(item["id"])
            item["image"] = image
            item["artwork"] = image["url"] if image else ""
    cache.set(key, results, CACHE_SECONDS)
    return results


def wikidata_professions(qids):
    """Resolve occupations for previously saved collaboration QIDs in batches."""
    import re

    ids = list(dict.fromkeys(qid for qid in qids if re.fullmatch(r"Q[1-9]\d*", qid or "")))
    if not ids:
        return {}
    result = {}
    missing = []
    for qid in ids:
        cached = cache.get(f"hub-wikidata-profession:v1:{qid}")
        if cached is None:
            missing.append(qid)
        else:
            result[qid] = cached
    for start in range(0, len(missing), 30):
        batch = missing[start:start + 30]
        entities = _request_json(WIKIDATA_API, {
            "action": "wbgetentities", "ids": "|".join(batch),
            "props": "claims|descriptions", "languages": "en", "format": "json",
        }).get("entities", {})
        occupations = {}
        for qid in batch:
            entity = entities.get(qid) or {}
            occupations[qid] = [
                claim.get("mainsnak", {}).get("datavalue", {}).get("value", {}).get("id")
                for claim in (entity.get("claims") or {}).get("P106", [])
            ][:4]
        occupation_qids = list(dict.fromkeys(oid for values in occupations.values() for oid in values if oid))
        labels = _request_json(WIKIDATA_API, {
            "action": "wbgetentities", "ids": "|".join(occupation_qids),
            "props": "labels", "languages": "en", "format": "json",
        }).get("entities", {}) if occupation_qids else {}
        for qid in batch:
            values = [_plain((labels.get(oid, {}).get("labels", {}).get("en") or {}).get("value"), 80)
                      for oid in occupations[qid] if oid]
            description = ((entities.get(qid) or {}).get("descriptions", {}).get("en") or {}).get("value", "")
            profession = next((value for value in values if "politician" in value.casefold()), "") or next((value for value in values if value), "") or _profession_from_description(description)
            result[qid] = profession
            cache.set(f"hub-wikidata-profession:v1:{qid}", profession, CACHE_SECONDS)
    return result


DEBATE_PLACE_TERMS = (
    "debate", "forum", "conference", "summit", "festival", "convention", "event",
    "venue", "auditorium", "arena", "stadium", "theatre", "theater", "hall",
    "university", "union", "society", "club", "organization", "organisation",
    "podcast", "talk show", "television program", "television programme", "broadcast",
    "performance space", "cultural center", "cultural centre",
)


def search_debate_places(query):
    """Find named Wikidata events, institutions and venues suitable as proposed stages."""
    query = " ".join(query.split())[:80]
    if len(query) < 2:
        return []
    key = "hub-debate-places:v1:" + sha256(query.casefold().encode("utf-8")).hexdigest()
    cached = cache.get(key)
    if cached is not None:
        return cached
    payload = _request_json(WIKIDATA_API, {
        "action": "wbsearchentities", "search": query, "language": "en", "uselang": "en",
        "type": "item", "limit": 20, "format": "json",
    })
    results = []
    for hit in payload.get("search", []):
        qid = hit.get("id", "")
        name = _plain(hit.get("label"), 160)
        description = _plain(hit.get("description"), 180)
        if not (qid.startswith("Q") and qid[1:].isdigit() and name and description):
            continue
        if not any(term in f"{name} {description}".casefold() for term in DEBATE_PLACE_TERMS):
            continue
        results.append({"id": qid, "name": name, "description": description,
                        "url": f"https://www.wikidata.org/wiki/{qid}"})
        if len(results) == 8:
            break
    cache.set(key, results, CACHE_SECONDS)
    return results


def wikidata_portraits(qids):
    """Fetch licensed Commons portraits for a small public pairing batch."""
    ids = list(dict.fromkeys(qid for qid in qids if qid.startswith("Q") and qid[1:].isdigit()))
    if not ids:
        return {}
    key = "hub-collaboration-portraits:v1:" + "|".join(sorted(ids))
    cached = cache.get(key)
    if cached is not None:
        return cached
    entities = {}
    for start in range(0, len(ids), MAX_RESULTS):
        entities.update(_request_json(WIKIDATA_API, {
            "action": "wbgetentities", "ids": "|".join(ids[start:start + MAX_RESULTS]),
            "props": "claims", "format": "json",
        }).get("entities", {}))
    filenames = {}
    for qid in ids:
        claims = (entities.get(qid) or {}).get("claims", {})
        image_claims = claims.get("P18", [])
        if image_claims:
            filename = image_claims[0].get("mainsnak", {}).get("datavalue", {}).get("value", "")
            if isinstance(filename, str) and filename:
                filenames[qid] = filename
    images = {}
    values = list(filenames.values())
    for start in range(0, len(values), MAX_RESULTS):
        images.update(_commons_images(values[start:start + MAX_RESULTS]))
    portraits = {qid: images[filename] for qid, filename in filenames.items() if filename in images}
    cache.set(key, portraits, CACHE_SECONDS)
    return portraits

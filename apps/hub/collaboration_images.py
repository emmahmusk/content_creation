"""Resolve collaboration artwork once and persist it in Cloudinary."""

import hashlib
import logging
import re
from urllib.parse import urlsplit

from django.conf import settings
from django.core.cache import cache
from django.core import signing


class CollaborationImageError(RuntimeError):
    pass


def with_portrait_tokens(rows, source):
    """Bind search artwork to its displayed name and provider for submission."""
    signed = []
    for row in rows:
        item = dict(row)
        actual_source = {"Spotify": "spotify", "Wikidata": "wikidata", "YouTube": "youtube", "Apple Music": "apple", "Apple Podcasts": "apple", "Twitch": "twitch"}.get(item.get("source"), source)
        image = item.get("image") or ({"url": item.get("artwork", "")} if item.get("artwork") else {})
        if image and _trusted_image_url(image.get("url", "")):
            item["portrait_token"] = signing.dumps(
                {"name": item.get("name", ""), "source": actual_source, "image": image},
                salt="hub-collaboration-selected-image",
            )
        signed.append(item)
    return signed


def _trusted_image_url(url):
    parsed = urlsplit(url or "")
    host = (parsed.hostname or "").lower()
    try:
        port_ok = parsed.port in (None, 443)
    except ValueError:
        return False
    allowed = (host in {"upload.wikimedia.org", "thumb.wikimedia.org", "i.scdn.co", "static-cdn.jtvnw.net"}
               or host.endswith(".mzstatic.com") or host == "mzstatic.com"
               or host.endswith(".yt3.ggpht.com") or host == "yt3.ggpht.com"
               or host.endswith(".yt3.googleusercontent.com") or host == "yt3.googleusercontent.com")
    return parsed.scheme == "https" and allowed and port_ok and not parsed.username and not parsed.password


def store_collaboration_image(image, identity):
    """Upload the original provider image to Cloudinary, with source provenance."""
    if not isinstance(image, dict):
        return {}
    source_url = image.get("url") or image.get("artwork") or ""
    if not _trusted_image_url(source_url):
        return {}
    digest = hashlib.sha256(source_url.encode("utf-8")).hexdigest()[:32]
    cache_key = f"hub-collaboration-cloudinary-image:v1:{digest}"
    stored = cache.get(cache_key)
    if stored and stored.get("url") and stored.get("public_id"):
        return {**stored, "source_url": source_url, "source": image.get("source", "")}
    try:
        from apps.processing.services.cloudinary_media import _configure
        if not all((settings.CLOUDINARY_CLOUD_NAME, settings.CLOUDINARY_API_KEY, settings.CLOUDINARY_API_SECRET)):
            raise CollaborationImageError("Cloudinary is not configured for collaboration artwork.")
        _configure()
        import cloudinary.uploader
        result = cloudinary.uploader.upload(
            source_url, resource_type="image", folder="kraftaa/collaboration-ideas",
            public_id=f"asset-{digest}", overwrite=True, unique_filename=False,
            use_filename=False, allowed_formats=["jpg", "jpeg", "png", "webp", "gif"],
        )
        url, public_id = result.get("secure_url", ""), result.get("public_id", "")
        if not url.startswith("https://res.cloudinary.com/") or not public_id:
            raise CollaborationImageError("Cloudinary did not return a durable artwork reference.")
        stored = {"url": url, "public_id": public_id, "source_url": source_url,
                  "source": str(image.get("source") or "")[:40],
                  "credit": str(image.get("author") or image.get("credit") or "")[:240],
                  "license": str(image.get("license") or "")[:80]}
        cache.set(cache_key, stored, 60 * 60 * 24 * 30)
        return stored
    except CollaborationImageError:
        raise
    except Exception as error:
        raise CollaborationImageError("Could not persist collaboration artwork in Cloudinary.") from error


def _exact(rows, name):
    return next((row for row in rows if row.get("name", "").strip().casefold() == name.strip().casefold()), None)


def _unique_exact(rows, name):
    matches = [row for row in rows if row.get("name", "").strip().casefold() == name.strip().casefold()]
    return matches[0] if len(matches) == 1 else None


def submission_portrait(data, side):
    """A failed optional artwork upload must not discard a fan's proposal."""
    selected = data.get(f"{side}_portrait") or {}
    configured = all((settings.CLOUDINARY_CLOUD_NAME, settings.CLOUDINARY_API_KEY, settings.CLOUDINARY_API_SECRET))
    if configured or selected:
        try:
            return resolve_side_image(data, side) or {}
        except CollaborationImageError:
            logging.getLogger(__name__).warning("Collaboration artwork unavailable for %s side", side)

    # Retain only a form-verified Wikimedia selection with its original credits.
    # Other providers can still supply temporary previews on the receipt.
    url = selected.get("url", "")
    if _trusted_image_url(url) and urlsplit(url).hostname in {"upload.wikimedia.org", "thumb.wikimedia.org"}:
        return selected
    return {}


def resolve_side_image(data, side):
    """Resolve a person, brand, show or stream image from the selected provider."""
    name = data.get(f"{side}_name", "")
    submitted = data.get(f"{side}_portrait") or {}
    if submitted:
        return store_collaboration_image(submitted, f"{side}:{name}")
    source = data.get("show_source", "") if side == "second" and data.get("kind") == "podcast" else data.get(f"{side}_source", "")
    image = {}
    try:
        if side == "second" and data.get("kind") == "podcast":
            if source == "twitch" and data.get("twitch_channel_id"):
                from .twitch_directory import lookup_twitch_channel_artwork
                url = lookup_twitch_channel_artwork(data["twitch_channel_id"])
                image = {"url": url, "source": "Twitch"}
            elif source == "youtube" and data.get("youtube_channel_id"):
                from .youtube_directory import lookup_youtube_channel_artwork
                url = lookup_youtube_channel_artwork(data["youtube_channel_id"])
                image = {"url": url, "source": "YouTube"}
            elif source == "spotify":
                from .spotify_directory import search_spotify
                row = _exact(search_spotify(name, "show"), name) or {}
                image = {"url": row.get("artwork", ""), "source": "Spotify"}
            elif source == "apple" and data.get("show_directory_id"):
                from .podcast_directory import lookup_podcast_artwork
                image = {"url": lookup_podcast_artwork(data["show_directory_id"]), "source": "Apple Podcasts"}
            elif source == "wikidata" and data.get("second_wikidata_id"):
                from .discovery import wikidata_portrait
                image = wikidata_portrait(data["second_wikidata_id"]) or {}
        elif source == "spotify":
            from .spotify_directory import search_spotify
            row = _exact(search_spotify(name, "artist"), name) or {}
            image = row.get("image") or {"url": row.get("artwork", ""), "source": "Spotify"}
        elif source == "apple":
            from .apple_artist_directory import search_apple_artists
            row = _exact(search_apple_artists(name), name) or {}
            image = row.get("image") or {}
        elif source == "youtube" and data.get(f"{side}_youtube_channel_id"):
            from .youtube_directory import lookup_youtube_channel_artwork
            image = {"url": lookup_youtube_channel_artwork(data[f"{side}_youtube_channel_id"]), "source": "YouTube"}
            if not image["url"] and name:
                from .youtube_directory import search_youtube_channels
                row = _unique_exact(search_youtube_channels(name), name) or {}
                image = row.get("image") or {}
        elif source == "youtube" and name:
            # Older ideas may have saved the name/source but not the channel ID.
            # Do not assign an image when multiple channels use the same name.
            from .youtube_directory import search_youtube_channels
            row = _unique_exact(search_youtube_channels(name), name) or {}
            image = row.get("image") or {}
        elif data.get(f"{side}_wikidata_id"):
            from .discovery import wikidata_portrait
            image = wikidata_portrait(data[f"{side}_wikidata_id"]) or {}
        elif source in {"", "wikidata"} and name:
            from .discovery import search_collaboration_entities
            row = _unique_exact(search_collaboration_entities(name), name) or {}
            image = row.get("image") or {}
    except Exception:
        image = {}
    return store_collaboration_image(image, f"{side}:{name}") if image else {}

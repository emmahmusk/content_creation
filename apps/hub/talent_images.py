"""Cloudinary storage for Wikidata portraits; no local files are created."""

import re

from django.core.cache import cache


class TalentImageStorageError(RuntimeError):
    """Raised when a validated Wikimedia portrait cannot be copied to Cloudinary."""


def store_wikimedia_portrait(talent_key, image_url):
    match = re.fullmatch(r"wikidata:(Q[1-9]\d*)", talent_key or "")
    if not match:
        raise TalentImageStorageError("Portrait is not attached to a Wikidata record.")
    # This value is also strictly validated by the form. Keep the helper safe
    # when called from backfill code or future internal callers.
    from urllib.parse import urlsplit
    parsed = urlsplit(image_url or "")
    try:
        valid_port = parsed.port in (None, 443)
    except ValueError:
        valid_port = False
    if (parsed.scheme != "https" or parsed.hostname not in {"upload.wikimedia.org", "thumb.wikimedia.org"}
            or parsed.username or parsed.password or not valid_port
            or not parsed.path.startswith("/wikipedia/commons/")):
        raise TalentImageStorageError("Portrait source is not a trusted Wikimedia Commons image.")

    qid = match.group(1)
    cached = cache.get(f"hub-cloudinary-portrait:v1:{qid}")
    if cached and cached.get("secure_url") and cached.get("public_id"):
        return cached
    try:
        from django.conf import settings
        from apps.processing.services.cloudinary_media import _configure

        if not all((settings.CLOUDINARY_CLOUD_NAME, settings.CLOUDINARY_API_KEY, settings.CLOUDINARY_API_SECRET)):
            raise TalentImageStorageError("Cloudinary is not configured.")
        _configure()
        import cloudinary.uploader

        result = cloudinary.uploader.upload(
            image_url,
            resource_type="image",
            folder="kraftaa/brand-talent",
            public_id=f"wikidata-{qid}",
            overwrite=True,
            unique_filename=False,
            use_filename=False,
            allowed_formats=["jpg", "jpeg", "png", "webp", "gif"],
        )
        secure_url = result.get("secure_url", "")
        public_id = result.get("public_id", "")
        if not secure_url.startswith("https://res.cloudinary.com/") or not public_id:
            raise TalentImageStorageError("Cloudinary did not return a usable portrait URL.")
        stored = {"secure_url": secure_url, "public_id": public_id}
        cache.set(f"hub-cloudinary-portrait:v1:{qid}", stored, 60 * 60 * 24 * 30)
        return stored
    except TalentImageStorageError:
        raise
    except Exception as exc:
        raise TalentImageStorageError("Cloudinary could not store this portrait.") from exc

"""Stable identity for a public collaboration pairing."""

from hashlib import sha256


def pairing_key(kind, first_name, second_name, debate_platform="", debate_topic=""):
    sides = [" ".join(name.split()).casefold() for name in (first_name, second_name)]
    if kind not in ("brand", "podcast"):
        sides.sort()
    parts = (kind, *sides)
    if kind == "debate" and debate_platform:
        parts = (*parts, " ".join(debate_platform.split()).casefold())
    if kind == "debate" and debate_topic:
        parts = (*parts, " ".join(debate_topic.split()).casefold())
    return sha256("\x1f".join(parts).encode("utf-8")).hexdigest()

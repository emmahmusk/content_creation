"""Accept only direct, HTTPS YouTube video links for partnership embeds."""

import re
from urllib.parse import parse_qs, urlsplit


VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
YOUTUBE_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be", "www.youtu.be", "youtube-nocookie.com", "www.youtube-nocookie.com"}


def youtube_video_id(value):
    if not value:
        return None
    try:
        url = urlsplit(value.strip())
        if url.scheme != "https" or url.username or url.password or url.port not in (None, 443):
            return None
        host = (url.hostname or "").lower()
        if host not in YOUTUBE_HOSTS:
            return None
        parts = [part for part in url.path.split("/") if part]
        if host.endswith("youtu.be"):
            candidate = parts[0] if len(parts) == 1 else ""
        elif parts == ["watch"]:
            ids = parse_qs(url.query).get("v", [])
            candidate = ids[0] if len(ids) == 1 else ""
        elif len(parts) == 2 and parts[0] in {"shorts", "live", "embed"}:
            candidate = parts[1]
        else:
            return None
        return candidate if VIDEO_ID.fullmatch(candidate) else None
    except ValueError:
        return None

"""Turn sampled recording credits into song-level debate evidence."""

from collections import Counter, defaultdict
import re


VERSION_SUFFIX = re.compile(r"\s*\([^)]*\b(?:remix|edit|mix|version|sped\s+up|slowed)\b[^)]*\)$", re.IGNORECASE)
PLAIN_VERSION_SUFFIX = re.compile(r"\s+(?:remix|radio\s+edit|sped\s+up|slowed)$", re.IGNORECASE)


def song_title_key(title):
    """Group labelled edits and remixes without calling them separate songs."""
    title = (title or "").strip()
    while VERSION_SUFFIX.search(title) or PLAIN_VERSION_SUFFIX.search(title):
        title = VERSION_SUFFIX.sub("", title).strip()
        title = PLAIN_VERSION_SUFFIX.sub("", title).strip()
    return title.casefold()


def song_debate(snapshot):
    """Build a release-led debate from the records already in a local snapshot."""
    catalog = snapshot.get("catalog") or {}
    if snapshot.get("focus_artist_id") and catalog.get("schema_version") == 3:
        choices = catalog.get("collab_songs", [])
        spotlight = {
            "kind": "catalog",
            "lead": catalog["artist"],
            "songs": choices,
            "collaborator_count": catalog["collaborator_count"],
        } if len(choices) >= 2 else None
        return {
            "spotlight": spotlight,
            "outside": [],
            "song_count": catalog["distinct_titles"],
            "recording_count": catalog["recording_count"],
        }
    recordings = {}
    for pair in snapshot.get("pairs", []):
        for track in pair.get("tracks", []):
            key = track.get("recording_url")
            if not key:
                continue
            entry = recordings.setdefault(key, {"track": track, "artists": {}})
            for artist in pair.get("artists", []):
                entry["artists"][artist["id"]] = artist

    families = defaultdict(list)
    for entry in recordings.values():
        artist_ids = tuple(sorted(entry["artists"]))
        if len(artist_ids) >= 2:
            families[(song_title_key(entry["track"].get("title")), artist_ids)].append(entry)

    songs = []
    for (title_key, artist_ids), entries in families.items():
        # Prefer the plain title when both an original and an edit/remix were sampled.
        source = min(entries, key=lambda item: (
            item["track"]["title"].casefold() != title_key,
            item["track"].get("release_date", ""),
            item["track"]["title"].casefold(),
        ))
        track = source["track"]
        songs.append({
            "family_key": (title_key, artist_ids),
            "title": track["title"],
            "artists": sorted(source["artists"].values(), key=lambda artist: artist["name"].casefold()),
            "recording_url": track["recording_url"],
            "release_title": track.get("release_title", ""),
            "release_url": track.get("release_url", ""),
            "release_date": track.get("release_date", ""),
            "version_count": len(entries),
            "recordings": [item["track"] for item in entries],
        })

    focus_id = snapshot.get("focus_artist_id")
    if focus_id:
        focus_songs = [song for song in songs if any(artist["id"] == focus_id for artist in song["artists"])]
        focus_songs.sort(key=lambda song: song["title"].casefold())
        spotlight = None
        if len(focus_songs) >= 2:
            lead = next(artist for song in focus_songs for artist in song["artists"] if artist["id"] == focus_id)
            ballot = [{
                **song,
                "collaborators": [artist for artist in song["artists"] if artist["id"] != focus_id],
            } for song in focus_songs]
            spotlight = {
                "kind": "artist",
                "lead": lead,
                "songs": ballot,
                "collaborator_count": len({artist["id"] for song in ballot for artist in song["collaborators"]}),
                "release_count": len({song["release_url"] for song in ballot if song["release_url"]}),
            }
        return {"spotlight": spotlight, "outside": focus_songs if not spotlight else [], "song_count": len(focus_songs), "recording_count": len(recordings)}

    by_release = defaultdict(list)
    for song in songs:
        for release_key in {(track.get("release_url"), track.get("release_title")) for track in song["recordings"]}:
            if release_key[0] and release_key[1]:
                by_release[release_key].append(song)

    spotlight = None
    for release_key, release_songs in sorted(
        by_release.items(), key=lambda item: (-len(item[1]), item[0][1].casefold(), item[0][0])
    ):
        if len(release_songs) >= 2:
            common_artists = set.intersection(*(set(artist["id"] for artist in song["artists"]) for song in release_songs))
            if not common_artists:
                continue
            counts = Counter(artist["id"] for song in release_songs for artist in song["artists"])
            lead_id = min(common_artists, key=lambda artist_id: (-counts[artist_id], artist_id))
            lead = next(artist for song in release_songs for artist in song["artists"] if artist["id"] == lead_id)
            ballot = []
            for song in release_songs:
                source = next(track for track in song["recordings"] if track.get("release_url") == release_key[0])
                ballot.append({
                    **song,
                    "recording_url": source["recording_url"],
                    "release_url": source.get("release_url", ""),
                    "release_date": source.get("release_date", ""),
                    "collaborators": [artist for artist in song["artists"] if artist["id"] != lead_id],
                })
            ballot.sort(key=lambda song: song["title"].casefold())
            spotlight = {
                "kind": "release",
                "release_title": release_key[1],
                "release_url": release_key[0],
                "release_date": ballot[0]["release_date"],
                "lead": lead,
                "songs": ballot,
                "collaborator_count": len({artist["id"] for song in ballot for artist in song["collaborators"]}),
            }
            break

    spotlight_keys = {song["family_key"] for song in spotlight["songs"]} if spotlight else set()
    outside = [song for song in songs if song["family_key"] not in spotlight_keys]
    outside.sort(key=lambda song: (song["release_date"], song["title"].casefold()), reverse=True)
    return {"spotlight": spotlight, "outside": outside, "song_count": len(songs), "recording_count": len(recordings)}

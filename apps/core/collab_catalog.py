"""Conservative artist-credit counts for the local Collab Clash experiment."""

from collections import defaultdict

from .collab_analysis import song_title_key


def catalog_summary(artist, recordings, as_of, total_recordings):
    """Count distinct credited titles, keeping solo/collab overlap explicit.

    MusicBrainz recordings are audio versions, not unique songs. Title grouping is
    therefore an approximation and is always described as such in the UI.
    """
    titles = defaultdict(lambda: {"solo": False, "collab": False, "partners": set(), "recordings": set(), "candidate": None})
    for recording in recordings:
        recording_id = recording.get("id")
        title = recording.get("title", "").strip()
        if not recording_id or not title:
            continue
        credit = recording.get("artist-credit") or []
        credited = {
            part["artist"]["id"]: part["artist"].get("name", "")
            for part in credit
            if isinstance(part, dict) and isinstance(part.get("artist"), dict) and part["artist"].get("id")
        }
        if artist["id"] not in credited:
            continue
        key = song_title_key(title)
        entry = titles[key]
        entry["recordings"].add(recording_id)
        partners = set(credited) - {artist["id"]}
        entry["collab" if partners else "solo"] = True
        entry["partners"].update(partners)
        if partners:
            candidate = {
                "title": title,
                "recording_url": f"https://musicbrainz.org/recording/{recording_id}",
                "collaborators": [{"id": partner_id, "name": credited[partner_id]} for partner_id in sorted(partners)],
            }
            current = entry["candidate"]
            if current is None or (title.casefold() != key, title.casefold()) < (current["title"].casefold() != key, current["title"].casefold()):
                entry["candidate"] = candidate

    solo_only = sum(value["solo"] and not value["collab"] for value in titles.values())
    collab_only = sum(value["collab"] and not value["solo"] for value in titles.values())
    both = sum(value["solo"] and value["collab"] for value in titles.values())
    return {
        "artist": {"id": artist["id"], "name": artist["name"]},
        "as_of": as_of.isoformat(),
        "recording_count": len({recording.get("id") for recording in recordings if recording.get("id")}),
        "source_recording_count": total_recordings,
        "distinct_titles": len(titles),
        "solo_only": solo_only,
        "collab_only": collab_only,
        "both": both,
        "collaborator_count": len(set().union(*(value["partners"] for value in titles.values()))) if titles else 0,
        "collab_songs": sorted((value["candidate"] for value in titles.values() if value["candidate"]), key=lambda song: song["title"].casefold()),
        "schema_version": 3,
    }

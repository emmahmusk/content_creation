"""Enrich a persisted Fan Room snapshot with credited Commons portraits."""

import json
from pathlib import Path
import re

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
import requests

from apps.core.artist_images import ArtistImageClient, attach_portraits
from apps.core.collab_lab import MUSICBRAINZ_CONTACT_EMAIL
from apps.core.models import CollabArtistSnapshot


class Command(BaseCommand):
    help = "Add credited Wikimedia Commons portraits to a persisted Fan Room snapshot."

    def add_arguments(self, parser):
        parser.add_argument("--name", default=str(timezone.localdate().year), help="Artist snapshot slug")

    def handle(self, *args, **options):
        name = options["name"]
        if not re.fullmatch(r"[a-z0-9-]{1,50}", name):
            raise CommandError("--name must contain only lowercase letters, digits, or hyphens.")
        target = Path(settings.BASE_DIR) / "tmp" / "collab-clash" / f"{name}.json"
        snapshot_row = CollabArtistSnapshot.objects.filter(slug=name).first()
        if snapshot_row:
            snapshot = snapshot_row.data
        elif target.exists():
            snapshot = json.loads(target.read_text(encoding="utf-8"))
        else:
            raise CommandError(f"No persisted or local snapshot named {name!r}. Seed it with collab_clash first.")
        artists = {}
        for pair in snapshot.get("pairs", []):
            artists.update({artist["id"]: artist for artist in pair.get("artists", []) if artist.get("id")})
        for artist in snapshot.get("sampled_artists", []):
            if artist.get("id"):
                artists.setdefault(artist["id"], artist)
        catalog_artist = (snapshot.get("catalog") or {}).get("artist")
        if catalog_artist and catalog_artist.get("id"):
            artists.setdefault(catalog_artist["id"], catalog_artist)
        portraits = {artist_id: artist["image"] for artist_id, artist in artists.items() if artist.get("image")}
        client = ArtistImageClient(settings.KRAFTAA_SUPPORT_EMAIL or MUSICBRAINZ_CONTACT_EMAIL)
        unavailable = 0
        failed = 0
        for artist_id, artist in artists.items():
            if artist_id in portraits:
                continue
            try:
                image = client.portrait(artist_id)
            except (requests.RequestException, ValueError, KeyError) as error:
                failed += 1
                self.stdout.write(self.style.WARNING(f"Image lookup failed for {artist['name']}: {error}"))
                continue
            if image:
                portraits[artist_id] = image
                self.stdout.write(f"Found portrait: {artist['name']}")
            else:
                unavailable += 1
                self.stdout.write(f"No licensed portrait found: {artist['name']}")
        attach_portraits(snapshot, portraits)
        CollabArtistSnapshot.objects.update_or_create(slug=name, defaults={"data": snapshot})
        if target.exists():
            pending = target.with_suffix(".json.tmp")
            pending.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")
            pending.replace(target)
        self.stdout.write(self.style.SUCCESS(f"Saved credited portraits for snapshot {name}; {unavailable} unavailable, {failed} lookups failed."))

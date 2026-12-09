"""Refresh the shareable Collab Clash snapshot."""

from datetime import date
import json
from pathlib import Path
import re

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.core.collab_lab import MUSICBRAINZ_CONTACT_EMAIL, MusicBrainzClient, build_snapshot
from apps.core.models import CollabArtistSnapshot
from apps.core.artist_images import attach_portraits


class Command(BaseCommand):
    help = "Sample MusicBrainz collaboration credits for the Collab Clash page."

    def add_arguments(self, parser):
        parser.add_argument("--artists", default="Burna Boy,Ayra Starr,Tems,Wizkid,Asake,Davido", help="Comma-separated seed artist names")
        parser.add_argument("--as-of", default=timezone.localdate().isoformat(), help="End date (YYYY-MM-DD)")
        parser.add_argument("--max-releases-per-artist", type=int, default=8)
        parser.add_argument("--name", default="", help="Optional local snapshot name, e.g. davido-2026")

    def handle(self, *args, **options):
        try:
            as_of = date.fromisoformat(options["as_of"])
        except ValueError as error:
            raise CommandError("--as-of must be YYYY-MM-DD.") from error
        names = list(dict.fromkeys(name.strip() for name in options["artists"].split(",") if name.strip()))
        if not names or len(names) > 12:
            raise CommandError("Choose 1 to 12 seed artists.")
        limit = options["max_releases_per_artist"]
        if not 1 <= limit <= 25:
            raise CommandError("--max-releases-per-artist must be between 1 and 25.")
        name = options["name"] or str(as_of.year)
        if not re.fullmatch(r"[a-z0-9-]{1,40}", name):
            raise CommandError("--name must contain only lowercase letters, digits, or hyphens.")
        client = MusicBrainzClient(MUSICBRAINZ_CONTACT_EMAIL)
        self.stdout.write(f"Sampling {len(names)} artists through {as_of}; MusicBrainz requests are paced to one per second.")
        try:
            snapshot = build_snapshot(client, names, as_of, limit)
        except Exception as error:
            raise CommandError(f"MusicBrainz refresh failed: {error}") from error
        target = Path(settings.BASE_DIR) / "tmp" / "collab-clash" / f"{name}.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            previous = json.loads(target.read_text(encoding="utf-8"))
            existing = {artist["id"]: artist["image"] for pair in previous.get("pairs", []) for artist in pair.get("artists", []) if artist.get("image")}
            attach_portraits(snapshot, existing)
        pending = target.with_suffix(".json.tmp")
        pending.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")
        pending.replace(target)
        CollabArtistSnapshot.objects.update_or_create(slug=name, defaults={"data": snapshot})
        self.stdout.write(self.style.SUCCESS(f"Saved {len(snapshot['pairs'])} artist pairs from {snapshot['release_count']} scanned releases to {target}"))
        if snapshot["skipped_release_count"]:
            self.stdout.write(self.style.WARNING(f"MusicBrainz temporarily failed on {snapshot['skipped_release_count']} release lookups; refresh again before trusting this sample."))

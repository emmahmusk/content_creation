"""Persist legacy collaboration artwork without fetching images on board views."""

from django.core.cache import caches
from django.core.management.base import BaseCommand
from django.db.models import Q

from apps.hub.collaboration_images import CollaborationImageError, resolve_side_image
from apps.hub.models import CollaborationIdea


class Command(BaseCommand):
    help = "Upload missing legacy collaboration portraits to Cloudinary and save their references."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=None, help="Process at most this many incomplete ideas.")

    def handle(self, *args, **options):
        ideas = CollaborationIdea.objects.filter(Q(first_portrait={}) | Q(second_portrait={})).order_by("-created_at")
        if options["limit"] is not None:
            ideas = ideas[:max(0, options["limit"])]
        examined = updated = unresolved = 0
        for idea in ideas.iterator(chunk_size=100):
            examined += 1
            fields = []
            for side in ("first", "second"):
                if getattr(idea, f"{side}_portrait"):
                    continue
                try:
                    image = resolve_side_image(vars(idea), side)
                except CollaborationImageError as error:
                    self.stderr.write(f"Idea {idea.pk}, {side}: {error}")
                    image = {}
                if image:
                    setattr(idea, f"{side}_portrait", image)
                    fields.append(f"{side}_portrait")
                else:
                    unresolved += 1
            if fields:
                idea.save(update_fields=fields)
                updated += 1
        if updated:
            caches["public_board"].delete("cards-v3")
        self.stdout.write(f"Examined {examined} ideas; updated {updated}; {unresolved} image slots remain without a verified source.")

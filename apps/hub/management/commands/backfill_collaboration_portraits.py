"""Refresh missing board portraits outside visitor requests."""

from django.core.cache import caches
from django.core.management.base import BaseCommand
from django.db.models import Q

from apps.hub.discovery import DiscoveryUnavailable, wikidata_portraits
from apps.hub.models import CollaborationIdea
from apps.hub.podcast_directory import lookup_podcast_artwork
from apps.hub.twitch_directory import TwitchUnavailable, lookup_twitch_channel_artwork


class Command(BaseCommand):
    help = "Fetch missing collaboration portraits ahead of public board views."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=100)

    def handle(self, *args, **options):
        limit = max(0, options["limit"])
        ideas = list(CollaborationIdea.objects.filter(share_publicly=True).filter(
            Q(public_approved=True) | Q(public_preview=True)
        ).filter(
            Q(first_wikidata_id__gt="", first_portrait={}) |
            Q(second_wikidata_id__gt="", second_portrait={}) |
            Q(kind=CollaborationIdea.Kind.PODCAST, second_portrait={})
        ).order_by("-created_at")[:limit])
        qids = {qid for idea in ideas for qid, image in (
            (idea.first_wikidata_id, idea.first_portrait),
            (idea.second_wikidata_id, idea.second_portrait),
        ) if qid and not image}
        try:
            portraits = wikidata_portraits(qids) if qids else {}
        except DiscoveryUnavailable as error:
            self.stderr.write(str(error))
            portraits = {}
        updated = 0
        for idea in ideas:
            fields = []
            if not idea.first_portrait and idea.first_wikidata_id in portraits:
                idea.first_portrait = portraits[idea.first_wikidata_id]
                fields.append("first_portrait")
            if not idea.second_portrait and idea.second_wikidata_id in portraits:
                idea.second_portrait = portraits[idea.second_wikidata_id]
                fields.append("second_portrait")
            if not idea.second_portrait and idea.kind == CollaborationIdea.Kind.PODCAST:
                try:
                    if idea.is_twitch_stream and idea.twitch_channel_id:
                        url = lookup_twitch_channel_artwork(idea.twitch_channel_id)
                    elif idea.is_twitch_stream:
                        url = ""
                    elif idea.show_directory_id:
                        url = lookup_podcast_artwork(idea.show_directory_id)
                    else:
                        url = ""
                except (OSError, ValueError, TimeoutError, TwitchUnavailable):
                    url = ""
                if url:
                    idea.second_portrait = {"url": url}
                    fields.append("second_portrait")
            if fields:
                idea.save(update_fields=fields)
                updated += 1
        if updated:
            caches["public_board"].delete("cards-v2")
        self.stdout.write(f"Updated portraits on {updated} collaboration ideas.")

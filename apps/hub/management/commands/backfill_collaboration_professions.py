"""Populate profession snapshots for older collaboration suggestions."""

from django.core.management.base import BaseCommand
from django.core.cache import caches
from django.db import transaction
from django.db.models import Q

from apps.hub.discovery import DiscoveryUnavailable, wikidata_professions
from apps.hub.models import CollaborationIdea


class Command(BaseCommand):
    help = "Fetch Wikidata occupations for older collaboration ideas with saved Wikidata IDs."

    def handle(self, *args, **options):
        ideas = list(CollaborationIdea.objects.filter(
            Q(first_wikidata_id__gt="", first_profession="") |
            Q(second_wikidata_id__gt="", second_profession="")
        ).only("id", "first_wikidata_id", "second_wikidata_id", "first_profession", "second_profession"))
        qids = [qid for idea in ideas for qid in (idea.first_wikidata_id, idea.second_wikidata_id) if qid]
        try:
            professions = wikidata_professions(qids)
        except DiscoveryUnavailable as error:
            self.stderr.write(str(error))
            return
        changed = []
        for idea in ideas:
            before = (idea.first_profession, idea.second_profession)
            if not idea.first_profession and idea.first_wikidata_id:
                idea.first_profession = professions.get(idea.first_wikidata_id, "")
            if not idea.second_profession and idea.second_wikidata_id:
                idea.second_profession = professions.get(idea.second_wikidata_id, "")
            if (idea.first_profession, idea.second_profession) != before:
                changed.append(idea)
        if changed:
            with transaction.atomic():
                CollaborationIdea.objects.bulk_update(changed, ["first_profession", "second_profession"])
            caches["public_board"].delete_many(["cards-v3", "cards-v3-all"])
        self.stdout.write(f"Updated {len(changed)} collaboration ideas with available profession data.")

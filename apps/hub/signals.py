"""Invalidate the shared public board projection when suggestions change."""

from django.core.cache import caches
from django.db import transaction
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from .models import CollaborationIdea


@receiver((post_save, post_delete), sender=CollaborationIdea)
def invalidate_public_board(sender, **kwargs):
    cache = caches["public_board"]
    cache.delete_many(["cards-v3", "cards-v3-all"])
    transaction.on_commit(lambda: cache.delete_many(["cards-v3", "cards-v3-all"]))

from django.db.models import F

from .models import HubUsageMetric


def increment(key):
    metric, _ = HubUsageMetric.objects.get_or_create(key=key)
    HubUsageMetric.objects.filter(pk=metric.pk).update(count=F("count") + 1)


def total(key):
    return HubUsageMetric.objects.filter(key=key).values_list("count", flat=True).first() or 0

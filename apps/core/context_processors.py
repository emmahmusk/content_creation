import json

from apps.orders.models import ContentOrder
from django.conf import settings
from django.utils import timezone


def navigation(request):
    social_links = {
        name: url for name, url in settings.KRAFTAA_SOCIAL_LINKS.items() if url
    }
    organization = {
        "@type": "Organization",
        "@id": f"{settings.KRAFTAA_PUBLIC_BASE_URL}/#organization",
        "name": "Kraftaa",
        "url": f"{settings.KRAFTAA_PUBLIC_BASE_URL}/",
        "logo": f"{settings.KRAFTAA_PUBLIC_BASE_URL}/static/images/kraftaa-wordmark.png",
        "description": "Kraftaa is a community and creator platform where fans pitch and back collaboration ideas, brands and creators explore clear partnerships, and video creators turn long recordings into short clips.",
        "sameAs": list(social_links.values()),
    }
    website = {
        "@type": "WebSite",
        "@id": f"{settings.KRAFTAA_PUBLIC_BASE_URL}/#website",
        "url": f"{settings.KRAFTAA_PUBLIC_BASE_URL}/",
        "name": "Kraftaa",
        "publisher": {"@id": organization["@id"]},
    }
    identity_schema = json.dumps(
        {"@context": "https://schema.org", "@graph": [organization, website]},
        ensure_ascii=False,
    ).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    today = timezone.localdate()
    context = {
        "kraftaa_festive_season": today.month == 12 or (today.month == 1 and today.day <= 6),
        "public_base_url": settings.KRAFTAA_PUBLIC_BASE_URL,
        "kraftaa_support_visible": settings.KRAFTAA_SUPPORT_VISIBLE,
        "kraftaa_social_links": social_links,
        "kraftaa_identity_schema": identity_schema,
        "collab_lab_available": True,
    }
    if not request.user.is_authenticated:
        return {**context, "nav_has_projects": False}
    return {**context, "nav_has_projects": ContentOrder.objects.filter(customer_id=request.user.pk).exists()}

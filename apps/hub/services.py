from .models import CreatorProfile, HubSettings, Industry


def community_settings():
    # Public reads never create records or fabricate analytics from unrelated account counts.
    return HubSettings.objects.filter(pk=1).first() or HubSettings()


def matching_creators(brief, limit=12):
    """Interest overlap suggests candidates; staff still review scope, audience and availability."""
    matches = []
    categories = set(brief.interests)
    labels = dict(Industry.choices)
    candidates = CreatorProfile.objects.filter(status=CreatorProfile.Status.APPROVED, accepting_briefs=True,
        user__is_active=True).select_related("user")
    for profile in candidates.iterator():
        shared = categories.intersection(profile.interests)
        if shared:
            matches.append({"profile": profile, "shared": [labels[item] for item in Industry.values if item in shared], "score": len(shared)})
    matches.sort(key=lambda match: (-match["score"], match["profile"].pk))
    return matches[:limit]

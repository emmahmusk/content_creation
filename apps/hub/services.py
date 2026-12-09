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
        user__is_active=True, user__social_handles__hub_verified=True).select_related("user").prefetch_related("user__social_handles").distinct()
    for profile in candidates:
        shared = categories.intersection(profile.interests)
        if shared:
            verified_profiles = [handle for handle in profile.user.social_handles.all() if handle.hub_verified]
            matches.append({"profile": profile, "verified_profiles": verified_profiles,
                "shared": [labels[item] for item in Industry.values if item in shared], "score": len(shared)})
    matches.sort(key=lambda match: (-match["score"], match["profile"].pk))
    return matches[:limit]

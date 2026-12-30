from django.contrib import admin
from django.utils import timezone
from django.utils.html import format_html
from urllib.parse import quote, urlsplit
from .models import CustomerProfile, SocialHandle, TikTokAccount, YouTubeAccount
admin.site.register(CustomerProfile)


@admin.register(SocialHandle)
class SocialHandleAdmin(admin.ModelAdmin):
    list_display = ("user", "platform", "handle", "profile_link", "hub_verified", "hub_verified_at", "hub_verified_by")
    list_filter = ("platform", "hub_verified")
    search_fields = ("user__username", "user__email", "handle")
    readonly_fields = ("hub_verified_at", "hub_verified_by", "created_at", "updated_at")
    fields = ("user", "platform", "handle", "hub_verified", "hub_verified_at", "hub_verified_by", "created_at", "updated_at")

    @admin.display(description="Public profile")
    def profile_link(self, obj):
        domains = {
            "youtube": {"youtube.com", "www.youtube.com"},
            "instagram": {"instagram.com", "www.instagram.com"},
            "tiktok": {"tiktok.com", "www.tiktok.com"},
            "x": {"x.com", "www.x.com", "twitter.com", "www.twitter.com"},
            "linkedin": {"linkedin.com", "www.linkedin.com"},
            "facebook": {"facebook.com", "www.facebook.com"},
            "threads": {"threads.net", "www.threads.net"},
        }
        value = obj.handle.strip()
        parsed = urlsplit(value if "://" in value else "")
        if parsed.scheme == "https" and parsed.hostname in domains.get(obj.platform, set()):
            url = value
        elif not parsed.scheme:
            username = quote(value.lstrip("@/"), safe=".-_")
            bases = {
                "youtube": f"https://www.youtube.com/@{username}" if not username.startswith("UC") else f"https://www.youtube.com/channel/{username}",
                "instagram": f"https://www.instagram.com/{username}/",
                "tiktok": f"https://www.tiktok.com/@{username}",
                "x": f"https://x.com/{username}",
                "linkedin": f"https://www.linkedin.com/in/{username}/",
                "facebook": f"https://www.facebook.com/{username}",
                "threads": f"https://www.threads.net/@{username}",
            }
            url = bases.get(obj.platform)
        else:
            url = None
        return format_html('<a href="{}" target="_blank" rel="noopener noreferrer">Open profile ↗</a>', url) if url else "N/A"

    def save_model(self, request, obj, form, change):
        previous = SocialHandle.objects.filter(pk=obj.pk).values("user_id", "platform", "handle").first() if change else None
        if previous and any(previous[field] != getattr(obj, field) for field in ("user_id", "platform", "handle")):
            obj.hub_verified = False
            obj.hub_verified_at = None
            obj.hub_verified_by = None
        elif obj.hub_verified:
            if not previous or not SocialHandle.objects.filter(pk=obj.pk, hub_verified=True).exists():
                obj.hub_verified_at = timezone.now()
                obj.hub_verified_by = request.user
        else:
            obj.hub_verified_at = None
            obj.hub_verified_by = None
        super().save_model(request, obj, form, change)


admin.site.register(YouTubeAccount)
admin.site.register(TikTokAccount)

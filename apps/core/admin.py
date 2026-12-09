from django.contrib import admin
from django.conf import settings

from .models import CreatorPartnershipMedia, FanCaptainCampaign, FanCaptainChallenge, FanCaptainReferral
from .partnership_upload import VIDEO_EXTENSIONS


@admin.register(CreatorPartnershipMedia)
class CreatorPartnershipMediaAdmin(admin.ModelAdmin):
    fields = ("title", "youtube_url", "cloudinary_public_id", "video_url", "poster_url", "captions_url", "updated_at")
    readonly_fields = ("updated_at",)
    change_form_template = "admin/core/creatorpartnershipmedia/change_form.html"

    def render_change_form(self, request, context, *args, **kwargs):
        context.update({
            "partnership_video_extensions": ",".join(VIDEO_EXTENSIONS),
            "partnership_video_accept": ",".join(f".{extension}" for extension in VIDEO_EXTENSIONS) + ",video/*",
            "partnership_video_max_bytes": settings.CREATOR_PARTNERSHIP_UPLOAD_MAX_BYTES,
        })
        return super().render_change_form(request, context, *args, **kwargs)

    def has_add_permission(self, request):
        return super().has_add_permission(request) and not CreatorPartnershipMedia.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(FanCaptainChallenge)
class FanCaptainChallengeAdmin(admin.ModelAdmin):
    list_display = ("title", "slug", "starts_at", "closes_at", "is_active")
    list_filter = ("is_active",)
    search_fields = ("title", "slug")
    readonly_fields = ("created_at",)
    fieldsets = (
        (None, {"fields": ("title", "slug", "is_active", "starts_at", "closes_at")}),
        ("Confirmed reward and rules", {"fields": ("prize_details",), "description": "Only publish rewards and eligibility terms that have been confirmed."}),
        ("System", {"fields": ("created_at",)}),
    )


@admin.register(FanCaptainCampaign)
class FanCaptainCampaignAdmin(admin.ModelAdmin):
    list_display = ("public_label", "artist_name", "captain", "challenge", "mobilized_count", "created_at")
    list_filter = ("challenge",)
    search_fields = ("artist_name", "captain__username", "token")
    readonly_fields = ("token", "captain", "challenge", "artist_id", "artist_name", "artist_image_url", "sample_name", "created_at")

    @admin.display(description="Fans mobilized")
    def mobilized_count(self, obj):
        return obj.referrals.count()


@admin.register(FanCaptainReferral)
class FanCaptainReferralAdmin(admin.ModelAdmin):
    list_display = ("campaign", "artist_id", "voter", "attributed_at")
    list_filter = ("challenge",)
    search_fields = ("artist_id", "campaign__artist_name", "voter__username")
    readonly_fields = ("challenge", "campaign", "voter", "artist_id", "attributed_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

from django.contrib import admin
from django.conf import settings

from .models import CreatorPartnershipMedia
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

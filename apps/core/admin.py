from django.contrib import admin

from .models import CreatorPartnershipMedia


@admin.register(CreatorPartnershipMedia)
class CreatorPartnershipMediaAdmin(admin.ModelAdmin):
    fields = ("title", "cloudinary_public_id", "video_url", "poster_url", "captions_url", "updated_at")
    readonly_fields = ("updated_at",)
    change_form_template = "admin/core/creatorpartnershipmedia/change_form.html"

    def has_add_permission(self, request):
        return not CreatorPartnershipMedia.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False

import csv

from django.contrib import admin
from django.http import HttpResponse
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils.html import format_html

from .models import ArtistOpportunity, BrandBrief, BrandTalentInterest, CreatorProfile, HubSettings
from .services import matching_creators


@admin.register(ArtistOpportunity)
class ArtistOpportunityAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "is_published", "display_order", "updated_at")
    list_filter = ("is_published",)
    search_fields = ("name", "category", "summary")
    fields = ("name", "image_url", "profile_url", "category", "summary", "is_published", "display_order")
    change_form_template = "admin/hub/artistopportunity/change_form.html"

    class Media:
        js = ("admin/js/artist-opportunity-upload.js",)

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser or request.user.has_perm("hub.delete_artistopportunity")


@admin.register(HubSettings)
class HubSettingsAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return super().has_add_permission(request) and not HubSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(CreatorProfile)
class CreatorProfileAdmin(admin.ModelAdmin):
    list_display = ("display_name", "user", "status", "social_verification", "accepting_briefs", "updated_at")
    list_filter = ("status", "accepting_briefs")
    search_fields = ("display_name", "user__email", "audience", "about")
    readonly_fields = ("user", "display_name", "portfolio_url", "interests", "audience", "about", "consented_at", "created_at", "updated_at")

    def has_add_permission(self, request):
        return False

    @admin.display(description="Social verification", boolean=True)
    def social_verification(self, obj):
        return obj.user.social_handles.filter(hub_verified=True).exists()


@admin.register(BrandBrief)
class BrandBriefAdmin(admin.ModelAdmin):
    list_display = ("brand_name", "contact_name", "talent", "sprint_requested", "status", "created_at", "shortlist_link")
    list_filter = ("status", "talent", "sprint_requested")
    search_fields = ("brand_name", "email", "objective")
    readonly_fields = ("submitted_by", "brand_name", "contact_name", "email", "interests", "objective", "audience", "budget", "talent", "requested_talent", "sprint_requested", "request_key", "consented_at", "created_at", "shortlist_link")

    def has_add_permission(self, request):
        return False

    def get_urls(self):
        return [path("<uuid:object_id>/matches/", self.admin_site.admin_view(self.matches), name="hub_brandbrief_matches"), *super().get_urls()]

    @admin.display(description="Interest matches")
    def shortlist_link(self, obj):
        return format_html('<a href="{}">Review matching creators →</a>', reverse("admin:hub_brandbrief_matches", args=[obj.pk]))

    def matches(self, request, object_id):
        from django.core.exceptions import PermissionDenied
        from django.shortcuts import get_object_or_404
        brief = get_object_or_404(BrandBrief, pk=object_id)
        if not self.has_view_permission(request, brief) or not request.user.has_perm("hub.view_creatorprofile"):
            raise PermissionDenied
        return TemplateResponse(request, "admin/hub/brandbrief/matches.html", {
            **self.admin_site.each_context(request), "title": f"Creator interest matches · {brief.brand_name}",
            "brief": brief, "matches": matching_creators(brief), "opts": self.model._meta})


@admin.register(BrandTalentInterest)
class BrandTalentInterestAdmin(admin.ModelAdmin):
    list_display = ("brand_name", "talent_name", "talent_category", "is_active", "review_status", "contact_email", "updated_at")
    list_filter = ("is_active", "review_status", "talent_category")
    search_fields = ("brand_name", "contact_email", "talent_name", "submitted_by__username", "submitted_by__email")
    readonly_fields = ("submitted_by", "brand_name", "contact_email", "talent_key", "talent_name", "talent_category", "source_url", "talent_image_url", "talent_image_public_id", "talent_image_source_url", "talent_image_credit", "talent_image_license", "consented_at", "created_at", "updated_at")
    fields = readonly_fields + ("is_active", "review_status", "internal_notes")
    actions = ("export_interests_csv",)

    def has_add_permission(self, request):
        return False

    @admin.action(description="Export selected talent interests as CSV", permissions=["view"])
    def export_interests_csv(self, request, queryset):
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="kraftaa-brand-talent-interests.csv"'
        response.write("\ufeff")
        writer = csv.writer(response)
        writer.writerow(("Brand", "Contact email", "Account", "Talent", "Category", "Source URL", "Portrait URL", "Portrait source", "Portrait credit", "Portrait license", "Active", "Review status", "Consent recorded at", "Created at", "Updated at", "Internal notes"))

        def safe_cell(value):
            value = "" if value is None else str(value)
            return "'" + value if value.startswith(("=", "+", "-", "@", "\t", "\r")) else value

        for interest in queryset.select_related("submitted_by").iterator():
            writer.writerow(safe_cell(value) for value in (
                interest.brand_name, interest.contact_email, interest.submitted_by.get_username(),
                interest.talent_name, interest.talent_category, interest.source_url, interest.talent_image_url,
                interest.talent_image_source_url, interest.talent_image_credit, interest.talent_image_license,
                "Yes" if interest.is_active else "No", interest.get_review_status_display(),
                interest.consented_at.isoformat(), interest.created_at.isoformat(), interest.updated_at.isoformat(), interest.internal_notes,
            ))
        return response

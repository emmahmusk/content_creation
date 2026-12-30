import csv
from decimal import Decimal, ROUND_HALF_UP

from django.contrib import admin
from django import forms
from django.core.exceptions import ValidationError
from django.http import HttpResponse
from django.db.models import Count, Q
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils import timezone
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
    class Form(forms.ModelForm):
        class Meta:
            model = BrandBrief
            fields = "__all__"

        def clean(self):
            data = super().clean()
            fee_received = data.get("fan_scout_fee_received_at")
            completed = data.get("fan_scout_introduction_completed_at")
            refunded = data.get("fan_scout_fee_refunded_at")
            fee = data.get("fan_scout_connection_fee")
            currency = data.get("fan_scout_fee_currency")
            partner = data.get("fan_scout_partner")
            if completed and not (fee_received and fee and fee > 0 and currency in {"NGN", "USD"} and partner):
                raise ValidationError("To record a completed Referral Partner introduction, record its partner, paid connection fee, currency and fee-received date first.")
            if completed and fee_received and completed < fee_received:
                raise ValidationError("The introduction completion date cannot precede fee receipt.")
            if refunded and not fee_received:
                raise ValidationError("Only record a refund after the connection fee has been received.")
            if refunded and fee_received and refunded < fee_received:
                raise ValidationError("The refund date cannot precede fee receipt.")
            if completed and fee and (fee * Decimal("25.00") / 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) <= 0:
                raise ValidationError("This connection fee is too small to generate a Referral Partner reward.")
            if completed and partner and not partner.is_active and not refunded and not hasattr(self.instance, "fan_scout_commission"):
                raise ValidationError("The referring partner is inactive. Review or reactivate the attribution before completing this introduction.")
            return data

    form = Form
    list_display = ("brand_name", "contact_name", "talent", "sprint_requested", "fan_scout_talent", "fan_scout_partner", "fan_scout_fee_currency", "fan_scout_connection_fee", "status", "created_at", "shortlist_link")
    list_filter = ("status", "talent", "sprint_requested", "fan_scout_partner")
    search_fields = ("brand_name", "email", "objective")
    readonly_fields = ("submitted_by", "brand_name", "contact_name", "email", "interests", "objective", "audience", "budget", "talent", "requested_talent", "sprint_requested", "fan_scout_partner", "fan_scout_talent", "request_key", "consented_at", "created_at", "shortlist_link")
    fieldsets = (
        ("Brand brief", {"fields": ("brand_name", "contact_name", "email", "interests", "objective", "audience", "budget", "talent", "requested_talent", "sprint_requested", "fan_scout_partner", "fan_scout_talent")}),
        ("Referral Partner fee and outcome · finance review", {"fields": ("fan_scout_fee_currency", "fan_scout_connection_fee", "fan_scout_fee_received_at", "fan_scout_introduction_completed_at", "fan_scout_fee_refunded_at")}),
        ("Kraftaa review", {"fields": ("status", "internal_notes", "shortlist_link")}),
        ("Submission record", {"fields": ("submitted_by", "request_key", "consented_at", "created_at")}),
    )

    def get_readonly_fields(self, request, obj=None):
        fields = list(self.readonly_fields)
        if not request.user.is_superuser:
            fields.extend(("fan_scout_fee_currency", "fan_scout_connection_fee", "fan_scout_fee_received_at",
                           "fan_scout_introduction_completed_at", "fan_scout_fee_refunded_at"))
        elif obj and hasattr(obj, "fan_scout_commission"):
            fields.extend(("fan_scout_fee_currency", "fan_scout_connection_fee", "fan_scout_fee_received_at",
                           "fan_scout_introduction_completed_at"))
            if obj.fan_scout_fee_refunded_at or obj.fan_scout_commission.reversals.exists():
                fields.append("fan_scout_fee_refunded_at")
        elif obj and obj.fan_scout_fee_refunded_at:
            fields.append("fan_scout_fee_refunded_at")
        return tuple(fields)

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if obj.fan_scout_partner_id:
            from apps.referrals.services import sync_fan_scout_reward
            sync_fan_scout_reward(obj, request.user)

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


from .models import CollaborationIdea, CollaborationIdeaComment, CollaborationIdeaVote
from .pairing_keys import pairing_key
from .idea_reasons import REASON_DETAILS


class CollaborationIdeaAdminForm(forms.ModelForm):
    class Meta:
        model = CollaborationIdea
        fields = "__all__"

    def clean(self):
        data = super().clean()
        first = " ".join((data.get("first_name") or "").split())
        second = " ".join((data.get("second_name") or "").split())
        data["first_name"], data["second_name"] = first, second
        if first and second and first.casefold() == second.casefold():
            self.add_error("second_name", "Choose a different second party.")
        if data.get("kind") == CollaborationIdea.Kind.DEBATE:
            if not (data.get("debate_platform") or "").strip():
                self.add_error("debate_platform", "Add the platform or venue for this debate.")
            if len((data.get("debate_topic") or "").strip()) < 8:
                self.add_error("debate_topic", "Add a debate topic of at least 8 characters.")
        if data.get("public_approved") and "public_approved" in self.changed_data and not self.instance.share_publicly:
            self.add_error("public_approved", "This member did not opt to share the idea publicly.")
        if data.get("public_preview") and "public_preview" in self.changed_data and not self.instance.share_publicly:
            self.add_error("public_preview", "This member did not opt to share the idea publicly.")
        if self.instance.pk and first and second:
            new_key = pairing_key(data.get("kind") or self.instance.kind, first, second,
                                  data.get("debate_platform") or "", data.get("debate_topic") or "")
            if new_key != self.instance.pairing_key and (
                CollaborationIdeaVote.objects.filter(pairing_key=self.instance.pairing_key).exists()
                or CollaborationIdeaComment.objects.filter(pairing_key=self.instance.pairing_key).exists()
            ):
                raise ValidationError("This pairing has votes or comments. Its names, category, debate venue and topic cannot be changed without moving that activity.")
        return data


@admin.register(CollaborationIdea)
class CollaborationIdeaAdmin(admin.ModelAdmin):
    form = CollaborationIdeaAdminForm
    list_display = ("first_name", "second_name", "kind", "debate_platform", "debate_topic", "share_publicly", "public_approved", "share_visits_today", "share_visits_total", "status", "created_at")
    list_filter = ("kind", "share_publicly", "public_approved", "status", "created_at")
    search_fields = ("first_name", "second_name", "first_profession", "second_profession", "debate_platform", "debate_topic", "contact_name", "email", "idea")
    readonly_fields = ("request_key", "submitted_by", "contact_name", "email", "first_wikidata_id", "second_wikidata_id", "show_directory_id", "is_twitch_stream", "twitch_channel_id", "is_youtube_show", "youtube_channel_id", "debate_platform_directory_id", "debate_platform_wikidata_id", "share_publicly", "consented_at", "created_at", "updated_at")
    fields = ("request_key", "submitted_by", "contact_name", "email", "share_publicly", "consented_at", "created_at", "updated_at",
              "kind", "first_name", "first_wikidata_id", "first_profession", "second_name", "second_wikidata_id", "second_profession",
              "show_directory_id", "is_twitch_stream", "twitch_channel_id", "is_youtube_show", "youtube_channel_id",
              "debate_platform", "debate_platform_directory_id", "debate_platform_wikidata_id", "debate_topic",
              "reason_keys", "idea_detail", "idea", "public_preview", "public_approved", "status", "internal_notes")

    def save_model(self, request, obj, form, change):
        if change:
            before = CollaborationIdea.objects.get(pk=obj.pk)
            for side in ("first", "second"):
                if getattr(before, f"{side}_name").strip().casefold() != getattr(obj, f"{side}_name").strip().casefold():
                    setattr(obj, f"{side}_wikidata_id", "")
                    setattr(obj, f"{side}_portrait", {})
                    if f"{side}_profession" not in form.changed_data:
                        setattr(obj, f"{side}_profession", "")
            if before.kind != obj.kind:
                obj.reason_keys = [key for key in (obj.reason_keys or []) if key in REASON_DETAILS.get(obj.kind, {})][:2]
                if obj.kind != CollaborationIdea.Kind.PODCAST:
                    obj.show_directory_id = ""
                    obj.is_twitch_stream = False
                    obj.twitch_channel_id = ""
                    obj.is_youtube_show = False
                    obj.youtube_channel_id = ""
                if obj.kind != CollaborationIdea.Kind.DEBATE:
                    obj.debate_platform = ""
                    obj.debate_platform_directory_id = ""
                    obj.debate_platform_wikidata_id = ""
                    obj.debate_topic = ""
        super().save_model(request, obj, form, change)

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(
            _share_visits_total=Count("share_visits"),
            _share_visits_today=Count("share_visits", filter=Q(share_visits__day=timezone.localdate())),
        )

    @admin.display(description="Link visits today")
    def share_visits_today(self, obj):
        return obj._share_visits_today

    @admin.display(description="Link visits total")
    def share_visits_total(self, obj):
        return obj._share_visits_total

    def has_add_permission(self, request):
        return False


@admin.register(CollaborationIdeaComment)
class CollaborationIdeaCommentAdmin(admin.ModelAdmin):
    list_display = ("pairing_key", "user", "short_body", "is_visible", "created_at")
    list_filter = ("is_visible", "created_at")
    search_fields = ("body", "user__username", "pairing_key")
    readonly_fields = ("user", "pairing_key", "body", "created_at", "updated_at")
    fields = ("user", "pairing_key", "body", "is_visible", "created_at", "updated_at")
    actions = ("hide_comments", "show_comments")

    @admin.display(description="Comment")
    def short_body(self, obj):
        return obj.body[:90]

    @admin.action(description="Hide selected comments")
    def hide_comments(self, request, queryset):
        queryset.update(is_visible=False)

    @admin.action(description="Show selected comments")
    def show_comments(self, request, queryset):
        queryset.update(is_visible=True)

    def has_add_permission(self, request):
        return False

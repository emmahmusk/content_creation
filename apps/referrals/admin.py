from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.http import HttpResponseRedirect

from .models import (CommissionReversal, FanScoutCommission, FanScoutCommissionReversal,
                     Referral, ReferralCommission, ReferralPartner, ReferralPayout)
from .services import payout_bank_details, reverse_commission, review_payout


class FinanceAdmin(admin.ModelAdmin):
    def has_module_permission(self, request):
        return request.user.is_active and request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_active and request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_active and request.user.is_superuser

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ReferralPartner)
class PartnerAdmin(FinanceAdmin):
    list_display = ("user", "joined_at", "is_active", "terms_version")
    search_fields = ("user__username", "user__email", "code")
    readonly_fields = ("user", "code", "joined_at", "terms_version")


@admin.register(Referral)
class ReferralAdmin(FinanceAdmin):
    list_display = ("id", "partner", "user", "created_at", "expires_at", "rate")
    readonly_fields = ("partner", "user", "created_at", "expires_at", "rate")
    search_fields = ("user__username", "partner__user__username")


@admin.register(ReferralCommission)
class CommissionAdmin(FinanceAdmin):
    list_display = ("referral", "payment", "currency", "amount", "earned_at", "available_at")
    list_filter = ("currency", "available_at")
    search_fields = ("referral__partner__user__username", "payment__payment_reference")
    readonly_fields = tuple(field.name for field in ReferralCommission._meta.fields)
    actions = ("reverse_rewards",)

    @admin.action(description="Reverse remaining commission for fully refunded or fraudulent purchases")
    def reverse_rewards(self, request, queryset):
        count = 0
        for commission in queryset:
            try:
                reverse_commission(commission.pk, request.user, "Purchase fully refunded or invalidated after finance review")
                count += 1
            except ValidationError:
                continue
        self.message_user(request, f"Recorded {count} commission reversal(s). Review pending payouts affected by these adjustments.", messages.WARNING)


@admin.register(CommissionReversal)
class ReversalAdmin(FinanceAdmin):
    list_display = ("commission", "amount", "reason", "created_by", "created_at")
    readonly_fields = tuple(field.name for field in CommissionReversal._meta.fields)


@admin.register(FanScoutCommission)
class FanScoutCommissionAdmin(FinanceAdmin):
    list_display = ("partner", "brief", "currency", "connection_fee", "rate", "amount", "earned_at", "available_at")
    list_filter = ("currency", "available_at")
    search_fields = ("partner__user__username", "brief__fan_scout_talent", "brief__brand_name")
    readonly_fields = tuple(field.name for field in FanScoutCommission._meta.fields)


@admin.register(FanScoutCommissionReversal)
class FanScoutCommissionReversalAdmin(FinanceAdmin):
    list_display = ("commission", "amount", "reason", "created_by", "created_at")
    readonly_fields = tuple(field.name for field in FanScoutCommissionReversal._meta.fields)


@admin.register(ReferralPayout)
class PayoutAdmin(FinanceAdmin):
    list_display = ("created_at", "partner", "amount", "currency", "bank_summary", "status", "transfer_reference")
    list_filter = ("status", "currency")
    search_fields = ("partner__user__username", "transfer_reference")
    readonly_fields = ("id", "partner", "amount", "currency", "bank_summary", "bank_transfer_details", "status", "created_at", "reviewed_at", "reviewed_by")
    fields = (*readonly_fields, "transfer_reference", "review_note")
    actions = ("decline_requests",)

    @admin.display(description="Bank details for manual transfer · restricted to finance administrators")
    def bank_transfer_details(self, obj):
        try:
            data = payout_bank_details(obj)
            return f"{data['bank']} · {data['name']} · {data['number']} · {obj.currency}"
        except Exception:
            return "Bank details could not be decrypted. Check SECRET_KEY continuity; contact the partner securely."

    def get_readonly_fields(self, request, obj=None):
        if obj and obj.status != ReferralPayout.Status.REQUESTED:
            return (*self.readonly_fields, "transfer_reference", "review_note")
        return self.readonly_fields

    def save_model(self, request, obj, form, change):
        if obj.status == ReferralPayout.Status.REQUESTED and obj.transfer_reference:
            try:
                review_payout(obj.pk, request.user, paid=True,
                              reference=obj.transfer_reference or "", note=obj.review_note)
            except (ValidationError, IntegrityError) as error:
                request._referral_review_failed = True
                self.message_user(request, " ".join(error.messages) if isinstance(error, ValidationError) else "This transfer reference is already recorded.", messages.ERROR)
        elif obj.status == ReferralPayout.Status.REQUESTED:
            request._referral_review_failed = True
            self.message_user(request, "No payment was recorded. Complete the bank transfer and enter its reference to mark this request as paid, or use the decline action.", messages.WARNING)
        # All financial changes go through the locked review operation. Never save stale form state.

    def response_change(self, request, obj):
        if getattr(request, "_referral_review_failed", False):
            return HttpResponseRedirect(request.path)
        return super().response_change(request, obj)

    def log_change(self, request, obj, message):
        if not getattr(request, "_referral_review_failed", False):
            return super().log_change(request, obj, message)

    @admin.action(description="Decline selected pending payout requests")
    def decline_requests(self, request, queryset):
        count = 0
        for payout in queryset:
            count += int(review_payout(payout.pk, request.user, note="Declined after finance review. Contact support for details."))
        self.message_user(request, f"Declined {count} pending request(s). Reserved balances were released.", messages.WARNING)

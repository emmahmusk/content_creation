import uuid
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Q


def referral_code():
    return uuid.uuid4().hex


class ReferralPartner(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="referral_partner")
    code = models.CharField(max_length=32, unique=True, default=referral_code, editable=False)
    terms_version = models.CharField(max_length=32, default="direct-2026-12-v1", editable=False)
    joined_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.user.get_username()


class Referral(models.Model):
    partner = models.ForeignKey(ReferralPartner, on_delete=models.PROTECT, related_name="referrals")
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="referral_attribution")
    created_at = models.DateTimeField()
    expires_at = models.DateTimeField()
    rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("25.00"))

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.CheckConstraint(condition=Q(rate__gt=0, rate__lte=100), name="referral_rate_in_range")]

    def __str__(self):
        return f"Referral {self.pk} · {self.partner}"


class ReferralCommission(models.Model):
    referral = models.ForeignKey(Referral, on_delete=models.PROTECT, related_name="commissions")
    payment = models.OneToOneField("credits.PaymentRequest", on_delete=models.PROTECT, related_name="referral_commission")
    receipt_key = models.CharField(max_length=64, unique=True, editable=False)
    currency = models.CharField(max_length=3, choices=[("NGN", "NGN"), ("USD", "USD")])
    purchase_amount = models.DecimalField(max_digits=14, decimal_places=2)
    rate = models.DecimalField(max_digits=5, decimal_places=2)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    earned_at = models.DateTimeField()
    available_at = models.DateTimeField(db_index=True)

    class Meta:
        ordering = ["-earned_at", "-pk"]
        constraints = [models.CheckConstraint(condition=Q(amount__gt=0), name="positive_referral_commission")]

    def __str__(self):
        return f"{self.currency} {self.amount} · {self.referral.partner}"


class FanScoutCommission(models.Model):
    """Reward earned only after a paid Referral Partner introduction is completed."""
    partner = models.ForeignKey(ReferralPartner, on_delete=models.PROTECT, related_name="fan_scout_commissions")
    brief = models.OneToOneField("hub.BrandBrief", on_delete=models.PROTECT, related_name="fan_scout_commission")
    currency = models.CharField(max_length=3, choices=[("NGN", "NGN"), ("USD", "USD")])
    connection_fee = models.DecimalField(max_digits=14, decimal_places=2)
    rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("25.00"))
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    earned_at = models.DateTimeField()
    available_at = models.DateTimeField(db_index=True)

    class Meta:
        ordering = ["-earned_at", "-pk"]
        constraints = [models.CheckConstraint(condition=Q(connection_fee__gt=0), name="positive_fan_scout_fee"),
                       models.CheckConstraint(condition=Q(amount__gt=0), name="positive_fan_scout_commission")]

    def __str__(self):
        return f"{self.currency} {self.amount} · Referral Partner · {self.partner}"


class FanScoutCommissionReversal(models.Model):
    commission = models.ForeignKey(FanScoutCommission, on_delete=models.PROTECT, related_name="reversals")
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    reason = models.CharField(max_length=240)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(amount__gt=0), name="positive_fan_scout_reversal")]


class CommissionReversal(models.Model):
    commission = models.ForeignKey(ReferralCommission, on_delete=models.PROTECT, related_name="reversals")
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    reason = models.CharField(max_length=240)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(amount__gt=0), name="positive_referral_reversal")]


class ReferralPayout(models.Model):
    class Status(models.TextChoices):
        REQUESTED = "requested", "Awaiting review"
        PAID = "paid", "Paid"
        REJECTED = "rejected", "Declined"
        CANCELLED = "cancelled", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    partner = models.ForeignKey(ReferralPartner, on_delete=models.PROTECT, related_name="payouts")
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    currency = models.CharField(max_length=3, choices=[("NGN", "NGN"), ("USD", "USD")])
    bank_details_encrypted = models.TextField(editable=False)
    bank_summary = models.CharField(max_length=180, editable=False)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.REQUESTED)
    transfer_reference = models.CharField(max_length=140, null=True, blank=True, unique=True)
    review_note = models.CharField(max_length=240, blank=True)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.CheckConstraint(condition=Q(amount__gt=0), name="positive_referral_payout")]

    def __str__(self):
        return f"{self.currency} {self.amount} · {self.get_status_display()}"

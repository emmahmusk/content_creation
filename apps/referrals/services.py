import base64
import calendar
import hashlib
import hmac
import json
from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP

from cryptography.fernet import Fernet
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.utils import timezone

from .models import (CommissionReversal, FanScoutCommission, FanScoutCommissionReversal,
                     Referral, ReferralCommission, ReferralPartner, ReferralPayout)

COOKIE_NAME = "kraftaa_referral"
COOKIE_SALT = "kraftaa-direct-referral-v1"
ATTRIBUTION_SECONDS = 30 * 24 * 60 * 60
HOLD_DAYS = 30
RATE = Decimal("25.00")
ZERO = Decimal("0.00")


def first_anniversary(value):
    year = value.year + 1
    day = min(value.day, calendar.monthrange(year, value.month)[1])
    return value.replace(year=year, day=day)


def cookie_code(request):
    return request.get_signed_cookie(COOKIE_NAME, default="", salt=COOKIE_SALT, max_age=ATTRIBUTION_SECONDS)


def active_partner(code):
    if not isinstance(code, str) or len(code) != 32:
        return None
    return ReferralPartner.objects.select_related("user").filter(code=code, is_active=True, user__is_active=True).first()


@transaction.atomic
def attribute_signup(user, code):
    partner = active_partner(code)
    if not partner or partner.user_id == user.pk:
        return None
    # Existing accounts cannot be retroactively attributed, including duplicate emails.
    if user.email and (partner.user.email.casefold() == user.email.casefold() or
                      user.__class__.objects.filter(email__iexact=user.email).exclude(pk=user.pk).exists()):
        return None
    created = timezone.now()
    referral, _ = Referral.objects.get_or_create(user=user, defaults={
        "partner": partner, "created_at": created, "expires_at": first_anniversary(created), "rate": RATE,
    })
    return referral


@transaction.atomic
def accrue_commission(payment):
    """Called inside payment approval's transaction; one commission per receipt."""
    if payment.status != "approved" or not payment.reviewed_at or payment.amount <= 0:
        return None
    referral = Referral.objects.select_related("partner__user", "user").filter(user_id=payment.user_id).first()
    if not referral or not (referral.created_at <= payment.reviewed_at < referral.expires_at):
        return None
    partner = ReferralPartner.objects.select_for_update().get(pk=referral.partner_id)
    if not partner.is_active or not partner.user.is_active or partner.user_id == payment.user_id:
        return None
    if referral.user.email and partner.user.email.casefold() == referral.user.email.casefold():
        return None
    receipt = payment.payment_reference.strip().casefold()
    if not receipt or payment.currency not in {"NGN", "USD"}:
        return None
    amount = (payment.amount * referral.rate / 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if not amount:
        return None
    try:
        with transaction.atomic():
            commission, _ = ReferralCommission.objects.get_or_create(payment=payment, defaults={
                "referral": referral, "receipt_key": hashlib.sha256(receipt.encode()).hexdigest(),
                "purchase_amount": payment.amount, "rate": referral.rate, "amount": amount,
                "currency": payment.currency, "earned_at": payment.reviewed_at,
                "available_at": payment.reviewed_at + timedelta(days=HOLD_DAYS),
            })
            return commission
    except IntegrityError:
        # A receipt reused on a different purchase must never earn twice.
        return None


def _sum(queryset, field="amount"):
    return queryset.aggregate(total=Sum(field))["total"] or ZERO


def balances(partner, currency, now=None):
    now = now or timezone.now()
    all_commissions = ReferralCommission.objects.filter(referral__partner=partner, currency=currency)
    fan_scout_commissions = FanScoutCommission.objects.filter(partner=partner, currency=currency)
    mature = all_commissions.filter(available_at__lte=now)
    pending = all_commissions.filter(available_at__gt=now)
    fan_mature = fan_scout_commissions.filter(available_at__lte=now)
    fan_pending = fan_scout_commissions.filter(available_at__gt=now)
    mature_total = (_sum(mature) - _sum(CommissionReversal.objects.filter(commission__in=mature))
                    + _sum(fan_mature) - _sum(FanScoutCommissionReversal.objects.filter(commission__in=fan_mature)))
    pending_total = (_sum(pending) - _sum(CommissionReversal.objects.filter(commission__in=pending))
                     + _sum(fan_pending) - _sum(FanScoutCommissionReversal.objects.filter(commission__in=fan_pending)))
    payouts = partner.payouts.filter(currency=currency)
    reserved = _sum(payouts.filter(status=ReferralPayout.Status.REQUESTED))
    paid = _sum(payouts.filter(status=ReferralPayout.Status.PAID))
    return {"currency": currency, "pending": pending_total, "available": mature_total - reserved - paid,
            "requested": reserved, "paid": paid, "earned": mature_total + pending_total}


@transaction.atomic
def sync_fan_scout_reward(brief, reviewer):
    """Finance records fee receipt, completed intro and any refund on the brief."""
    if not reviewer.is_active or not reviewer.is_superuser:
        raise ValidationError("Only a finance administrator can record Referral Partner rewards.")
    from apps.hub.models import BrandBrief
    initial = BrandBrief.objects.select_related("fan_scout_partner").get(pk=brief.pk)
    if not initial.fan_scout_partner_id:
        return None
    partner = ReferralPartner.objects.select_for_update().get(pk=initial.fan_scout_partner_id)
    brief = BrandBrief.objects.select_for_update().get(pk=initial.pk)
    commission = FanScoutCommission.objects.select_for_update().filter(brief=brief).first()
    if brief.fan_scout_fee_refunded_at:
        if commission:
            remaining = commission.amount - _sum(commission.reversals.all())
            if remaining > 0:
                FanScoutCommissionReversal.objects.create(
                    commission=commission, amount=remaining,
                    reason="Referral Partner connection fee refunded to the brand", created_by=reviewer)
        return commission
    if commission or not (brief.fan_scout_fee_received_at and brief.fan_scout_introduction_completed_at):
        return commission
    if not partner.is_active or not partner.user.is_active:
        raise ValidationError("The referring partner is inactive. Review the attribution before recording a reward.")
    if brief.fan_scout_fee_currency not in {"NGN", "USD"} or not brief.fan_scout_connection_fee or brief.fan_scout_connection_fee <= 0:
        raise ValidationError("Record a positive NGN or USD Kraftaa connection fee before marking the introduction complete.")
    if brief.fan_scout_connection_fee.as_tuple().exponent < -2:
        raise ValidationError("The connection fee can have at most two decimal places.")
    amount = (brief.fan_scout_connection_fee * Decimal("25.00") / 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if amount <= 0:
        raise ValidationError("The connection fee is too small to produce a reward.")
    earned_at = brief.fan_scout_introduction_completed_at
    return FanScoutCommission.objects.create(
        partner=partner, brief=brief, currency=brief.fan_scout_fee_currency,
        connection_fee=brief.fan_scout_connection_fee, rate=Decimal("25.00"), amount=amount,
        earned_at=earned_at, available_at=earned_at + timedelta(days=HOLD_DAYS))


def _cipher():
    # Separate encryption domain from Django signing. Keep SECRET_KEY stable across deploys.
    key = hmac.new(settings.SECRET_KEY.encode(), b"kraftaa:referral-bank-details:v1", hashlib.sha256).digest()
    return Fernet(base64.urlsafe_b64encode(key))


def payout_bank_details(payout):
    return json.loads(_cipher().decrypt(payout.bank_details_encrypted.encode()))


@transaction.atomic
def request_payout(partner, amount, currency, bank_name, account_name, account_number):
    partner = ReferralPartner.objects.select_for_update().select_related("user").get(pk=partner.pk)
    amount = Decimal(amount)
    if not partner.is_active or not partner.user.is_active:
        raise ValidationError("Your partner account is under review. Contact support before requesting a payout.")
    if currency not in {"NGN", "USD"} or not amount.is_finite() or amount <= 0 or amount.as_tuple().exponent < -2:
        raise ValidationError("Choose a currency and enter a positive amount with at most two decimal places.")
    if not bank_name.strip() or not account_name.strip() or len(account_number) != 10 or not account_number.isascii() or not account_number.isdigit():
        raise ValidationError("Enter a bank, account holder name and 10-digit account number.")
    if amount > balances(partner, currency)["available"]:
        raise ValidationError("This amount exceeds your available commission balance. Pending rewards cannot be withdrawn yet.")
    encrypted = _cipher().encrypt(json.dumps({"bank": bank_name.strip(), "name": account_name.strip(), "number": account_number}).encode()).decode()
    return ReferralPayout.objects.create(partner=partner, amount=amount, currency=currency,
        bank_details_encrypted=encrypted, bank_summary=f"{bank_name.strip()[:100]} · ending {account_number[-4:]}")


@transaction.atomic
def review_payout(payout_id, reviewer, *, paid=False, reference="", note=""):
    if not reviewer.is_active or not reviewer.is_superuser:
        raise ValidationError("Only a finance administrator can review referral payouts.")
    initial = ReferralPayout.objects.get(pk=payout_id)
    partner = ReferralPartner.objects.select_for_update().get(pk=initial.partner_id)
    payout = ReferralPayout.objects.select_for_update().get(pk=payout_id)
    if payout.status != ReferralPayout.Status.REQUESTED:
        return False
    if paid:
        if not partner.is_active or balances(partner, payout.currency)["available"] < 0:
            raise ValidationError("This payout cannot be completed while the partner is suspended or refunds have reduced the available balance. Review or decline the request.")
        reference = reference.strip()
        if not reference:
            raise ValidationError("Record the bank transfer reference after completing the transfer.")
        payout.transfer_reference = reference
    payout.status = ReferralPayout.Status.PAID if paid else ReferralPayout.Status.REJECTED
    payout.reviewed_at = timezone.now()
    payout.reviewed_by = reviewer
    payout.review_note = note.strip()[:240]
    payout.save(update_fields=["transfer_reference", "status", "reviewed_at", "reviewed_by", "review_note"])
    return True


@transaction.atomic
def cancel_payout(payout_id, user):
    initial = ReferralPayout.objects.get(pk=payout_id, partner__user=user)
    ReferralPartner.objects.select_for_update().get(pk=initial.partner_id)
    return ReferralPayout.objects.filter(pk=payout_id, status=ReferralPayout.Status.REQUESTED).update(
        status=ReferralPayout.Status.CANCELLED, reviewed_at=timezone.now())


@transaction.atomic
def reverse_commission(commission_id, reviewer, reason, amount=None):
    if not reviewer.is_active or not reviewer.is_superuser:
        raise ValidationError("Only a finance administrator can reverse referral commissions.")
    initial = ReferralCommission.objects.select_related("referral").get(pk=commission_id)
    ReferralPartner.objects.select_for_update().get(pk=initial.referral.partner_id)
    commission = ReferralCommission.objects.select_for_update().get(pk=commission_id)
    remaining = commission.amount - _sum(commission.reversals.all())
    value = remaining if amount is None else Decimal(amount)
    if not reason.strip() or not value.is_finite() or value <= 0 or value > remaining or value.as_tuple().exponent < -2:
        raise ValidationError("Enter a reason and an amount no greater than the unreversed commission.")
    return CommissionReversal.objects.create(commission=commission, amount=value, reason=reason.strip()[:240], created_by=reviewer)

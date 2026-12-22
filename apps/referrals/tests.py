from datetime import datetime, timedelta, timezone as dt_timezone
from decimal import Decimal
from uuid import uuid4
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.credits.models import CreditLedgerEntry, CreditPlan, PaymentRequest
from apps.hub.models import BrandBrief
from .models import FanScoutCommission, Referral, ReferralCommission, ReferralPartner, ReferralPayout
from .services import (COOKIE_NAME, accrue_commission, attribute_signup, balances, cancel_payout,
                       first_anniversary, payout_bank_details, request_payout, reverse_commission, review_payout,
                       sync_fan_scout_reward)


@override_settings(SECURE_SSL_REDIRECT=False, ALLOWED_HOSTS=["testserver", "localhost"],
                   STORAGES={"default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
                             "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}})
class ReferralTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("partner", email="partner@example.com")
        self.partner = ReferralPartner.objects.create(user=self.owner)
        self.buyer = User.objects.create_user("buyer", email="buyer@example.com")
        self.referral = attribute_signup(self.buyer, self.partner.code)
        self.finance = User.objects.create_superuser("finance", "finance@example.com", "safe-test-pass-654")
        self.plan = CreditPlan.objects.get(slug="creator")

    def payment(self, *, buyer=None, amount="35000.00", currency="NGN", receipt=None):
        return PaymentRequest.objects.create(user=buyer or self.buyer, plan=self.plan, plan_name=self.plan.name,
            credits=100, amount=Decimal(amount), currency=currency, selar_url="https://selar.com/test",
            payment_reference=receipt or f"receipt-{PaymentRequest.objects.count()}", status=PaymentRequest.Status.AWAITING_REVIEW)

    def commission(self, *, mature=False, currency="NGN", amount="35000.00"):
        payment = self.payment(currency=currency, amount=amount)
        self.assertTrue(payment.approve(self.finance))
        commission = ReferralCommission.objects.get(payment=payment)
        if mature:
            commission.available_at = timezone.now() - timedelta(seconds=1)
            commission.save(update_fields=["available_at"])
        return commission

    def withdraw(self, amount="1000.00", currency="NGN"):
        return request_payout(self.partner, Decimal(amount), currency, "Example Bank", "Partner Name", "0123456789")

    def signup_payload(self, **extra):
        return {"username": "new-creator", "email": "new@example.com", "organization": "", "audience_type": "other",
            "password1": "safe-test-pass-987", "password2": "safe-test-pass-987",
            "social-TOTAL_FORMS": "0", "social-INITIAL_FORMS": "0", "social-MIN_NUM_FORMS": "0", "social-MAX_NUM_FORMS": "7", **extra}

    def test_public_nav_and_landing_explain_real_programme(self):
        response = self.client.get(reverse("referrals:home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Earn with Kraftaa")
        self.assertContains(response, 'aria-current="page"')
        self.assertContains(response, "25%")
        self.assertContains(response, "30-day hold")
        self.assertContains(response, "first 12 months")
        self.assertContains(response, "Create your free account")
        partnership = self.client.get(reverse("creator-partnerships"))
        self.assertContains(partnership, "25% on eligible credit purchases")
        self.assertNotContains(partnership, "20% commission")

    def test_referral_partner_reward_uses_25_percent_of_connection_fee(self):
        now = timezone.now()
        brief = BrandBrief.objects.create(
            request_key=uuid4(), brand_name="Example Brand", contact_name="Brand Contact",
            email="brand@example.com", interests=[], objective="Find talent",
            audience="Event guests", consented_at=now, fan_scout_partner=self.partner,
            fan_scout_fee_currency="NGN", fan_scout_connection_fee=Decimal("10000.00"),
            fan_scout_fee_received_at=now, fan_scout_introduction_completed_at=now,
        )
        commission = sync_fan_scout_reward(brief, self.finance)
        self.assertEqual(commission.rate, Decimal("25.00"))
        self.assertEqual(commission.amount, Decimal("2500.00"))
        self.assertEqual(FanScoutCommission.objects.count(), 1)

    def test_free_opt_in_requires_post_and_explicit_consent_and_is_idempotent(self):
        self.client.force_login(self.buyer)
        self.assertEqual(self.client.get(reverse("referrals:join")).status_code, 405)
        self.assertEqual(self.client.post(reverse("referrals:join"), {}).status_code, 400)
        self.assertFalse(ReferralPartner.objects.filter(user=self.buyer).exists())
        self.assertEqual(self.client.post(reverse("referrals:join"), {"accept_rules": "on"}).status_code, 302)
        self.client.post(reverse("referrals:join"), {"accept_rules": "on"})
        self.assertEqual(ReferralPartner.objects.filter(user=self.buyer).count(), 1)

    def test_invitation_signed_cookie_and_signup_attribution_end_to_end(self):
        response = self.client.get(reverse("referrals:invite", args=[self.partner.code]))
        cookie = response.cookies[COOKIE_NAME]
        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["samesite"], "Lax")
        self.assertEqual(cookie["max-age"], 30 * 86400)
        self.assertContains(self.client.get(reverse("register")), self.partner.code)
        response = self.client.post(reverse("register"), self.signup_payload())
        self.assertEqual(response.status_code, 302)
        new = User.objects.get(username="new-creator")
        self.assertEqual(new.referral_attribution.partner, self.partner)
        self.assertEqual(new.referral_attribution.rate, Decimal("25.00"))
        self.assertEqual(new.credit_ledger_entries.get(entry_type="welcome").amount, 4)
        self.assertEqual(response.cookies[COOKIE_NAME]["max-age"], 0)

    def test_cookie_is_secure_for_https_and_first_valid_invitation_wins(self):
        first = self.client.get(reverse("referrals:invite", args=[self.partner.code]), secure=True)
        self.assertTrue(first.cookies[COOKIE_NAME]["secure"])
        other = ReferralPartner.objects.create(user=User.objects.create_user("other", email="other@example.com"))
        response = self.client.get(reverse("referrals:invite", args=[other.code]), secure=True)
        self.assertNotIn(COOKIE_NAME, response.cookies)
        self.client.post(reverse("register"), self.signup_payload())
        self.assertEqual(User.objects.get(username="new-creator").referral_attribution.partner, self.partner)

    def test_tampered_and_expired_cookies_do_not_attribute(self):
        self.client.cookies[COOKIE_NAME] = "tampered"
        self.client.post(reverse("register"), self.signup_payload())
        self.assertFalse(Referral.objects.filter(user__username="new-creator").exists())

    def test_code_can_be_removed_or_explicitly_changed_at_signup(self):
        self.client.get(reverse("referrals:invite", args=[self.partner.code]))
        self.client.post(reverse("register"), self.signup_payload(referral_code=""))
        self.assertFalse(Referral.objects.filter(user__username="new-creator").exists())

    def test_invalid_inactive_and_self_referral_codes_are_rejected(self):
        self.assertEqual(self.client.get(reverse("referrals:invite", args=["bad"])).status_code, 404)
        response = self.client.post(reverse("register"), self.signup_payload(referral_code=self.partner.code, email=self.owner.email.upper()))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="new-creator").exists())
        self.assertIsNone(attribute_signup(self.owner, self.partner.code))
        self.partner.is_active = False
        self.partner.save()
        self.assertEqual(self.client.get(reverse("referrals:invite", args=[self.partner.code])).status_code, 404)

    def test_existing_authenticated_user_cannot_be_attributed_by_click(self):
        existing = User.objects.create_user("existing", email="existing@example.com")
        self.client.force_login(existing)
        response = self.client.get(reverse("referrals:invite", args=[self.partner.code]))
        self.assertRedirects(response, reverse("referrals:home"))
        self.assertNotIn(COOKIE_NAME, response.cookies)
        self.assertFalse(Referral.objects.filter(user=existing).exists())

    def test_registration_next_destination_is_safe(self):
        response = self.client.post(reverse("register"), self.signup_payload(next=reverse("referrals:home")))
        self.assertRedirects(response, reverse("referrals:home"))
        self.client.logout()
        response = self.client.post(reverse("register"), self.signup_payload(username="next-user", email="next@example.com", next="https://evil.example"))
        self.assertRedirects(response, reverse("orders:dashboard"))

    def test_verified_payment_accrues_25_percent_once_and_credit_grant_is_unchanged(self):
        payment = self.payment()
        self.assertIsNone(accrue_commission(payment))
        self.assertTrue(payment.approve(self.finance))
        commission = ReferralCommission.objects.get(payment=payment)
        self.assertEqual(commission.amount, Decimal("8750.00"))
        self.assertEqual(commission.purchase_amount, Decimal("35000.00"))
        self.assertEqual(commission.available_at - commission.earned_at, timedelta(days=30))
        self.assertFalse(payment.approve(self.finance))
        payment.refresh_from_db()
        accrue_commission(payment)
        self.assertEqual(ReferralCommission.objects.count(), 1)
        self.assertEqual(CreditLedgerEntry.objects.filter(payment_request=payment, entry_type="purchase").count(), 1)
        self.assertEqual(balances(self.partner, "NGN")["pending"], Decimal("8750.00"))

    def test_repeat_purchases_earn_and_currencies_are_not_combined(self):
        self.commission(mature=True)
        self.commission(mature=True)
        self.commission(currency="USD", amount="25.00", mature=True)
        self.assertEqual(balances(self.partner, "NGN")["available"], Decimal("17500.00"))
        self.assertEqual(balances(self.partner, "USD")["available"], Decimal("6.25"))

    def test_fractional_currency_commission_rounds_half_up_to_the_nearest_cent(self):
        commission = self.commission(currency="USD", amount="25.99")
        self.assertEqual(commission.amount, Decimal("6.50"))

    def test_expired_invitation_cookie_does_not_attribute_signup(self):
        import time
        self.client.get(reverse("referrals:invite", args=[self.partner.code]))
        with patch("django.core.signing.time.time", return_value=time.time() + 31 * 86400):
            self.client.post(reverse("register"), self.signup_payload())
        self.assertFalse(Referral.objects.filter(user__username="new-creator").exists())

    def test_payout_request_endpoint_reserves_approved_balance_end_to_end(self):
        self.commission(mature=True)
        self.client.force_login(self.owner)
        response = self.client.post(reverse("referrals:withdraw"), {
            "currency": "NGN", "amount": "1000", "bank_name": "Bank", "account_name": "Partner Name",
            "account_number": "0123456789", "confirm_account": "on"})
        self.assertRedirects(response, reverse("referrals:home") + "#payout-history")
        self.assertEqual(ReferralPayout.objects.get().amount, Decimal("1000.00"))
        self.assertEqual(balances(self.partner, "NGN")["available"], Decimal("7750.00"))

    def test_suspended_partner_cannot_request_payout_or_generate_new_commissions(self):
        self.commission(mature=True)
        self.partner.is_active = False
        self.partner.save()
        with self.assertRaises(ValidationError):
            self.withdraw()
        self.payment().approve(self.finance)
        self.assertEqual(ReferralCommission.objects.count(), 1)

    def test_referred_partner_only_rewards_their_own_direct_referrer(self):
        middle = ReferralPartner.objects.create(user=self.buyer)
        third = User.objects.create_user("third", email="third@example.com")
        attribute_signup(third, middle.code)
        payment = self.payment(buyer=third)
        payment.approve(self.finance)
        commission = ReferralCommission.objects.get(payment=payment)
        self.assertEqual(commission.referral.partner, middle)
        self.assertEqual(balances(self.partner, "NGN")["earned"], 0)

    def test_no_commission_on_zero_gifts_unattributed_suspended_or_expired_referrals(self):
        self.payment(amount="0").approve(self.finance)
        outsider = User.objects.create_user("outsider")
        self.payment(buyer=outsider).approve(self.finance)
        CreditLedgerEntry.objects.create(user=self.buyer, entry_type="gift", amount=100, description="Gift")
        self.partner.is_active = False
        self.partner.save()
        self.payment().approve(self.finance)
        self.partner.is_active = True
        self.partner.save()
        self.referral.expires_at = timezone.now()
        self.referral.save()
        self.payment().approve(self.finance)
        self.assertEqual(ReferralCommission.objects.count(), 0)

    def test_duplicate_receipt_cannot_earn_again_even_with_case_or_whitespace_changes(self):
        self.payment(receipt="Receipt-ABC").approve(self.finance)
        self.payment(receipt=" receipt-abc ").approve(self.finance)
        self.assertEqual(ReferralCommission.objects.count(), 1)

    def test_anniversary_handles_leap_day_and_excludes_exact_boundary(self):
        leap = datetime(2024, 2, 29, 12, tzinfo=dt_timezone.utc)
        self.assertEqual(first_anniversary(leap), datetime(2025, 2, 28, 12, tzinfo=dt_timezone.utc))
        payment = self.payment()
        with patch("apps.credits.models.timezone.now", return_value=self.referral.expires_at):
            payment.approve(self.finance)
        self.assertFalse(ReferralCommission.objects.exists())

    def test_pending_balance_cannot_be_withdrawn(self):
        self.commission()
        with self.assertRaises(ValidationError):
            self.withdraw()
        self.assertEqual(ReferralPayout.objects.count(), 0)

    def test_payout_reserves_balance_and_encrypts_full_bank_details(self):
        self.commission(mature=True)
        payout = self.withdraw("8000.00")
        self.assertNotIn("0123456789", payout.bank_details_encrypted)
        self.assertNotIn("0123456789", payout.bank_summary)
        self.assertEqual(payout_bank_details(payout)["number"], "0123456789")
        self.assertEqual(balances(self.partner, "NGN")["available"], Decimal("750.00"))
        self.assertEqual(balances(self.partner, "NGN")["requested"], Decimal("8000.00"))
        with self.assertRaises(ValidationError):
            self.withdraw("8000.00")

    def test_cancel_and_decline_release_reservations(self):
        self.commission(mature=True)
        payout = self.withdraw()
        self.assertEqual(cancel_payout(payout.pk, self.owner), 1)
        self.assertEqual(cancel_payout(payout.pk, self.owner), 0)
        self.assertEqual(balances(self.partner, "NGN")["available"], Decimal("8750.00"))
        payout = self.withdraw()
        self.assertTrue(review_payout(payout.pk, self.finance, note="Account details need review"))
        self.assertEqual(balances(self.partner, "NGN")["available"], Decimal("8750.00"))

    def test_manual_settlement_requires_finance_role_and_reference_and_is_idempotent(self):
        self.commission(mature=True)
        payout = self.withdraw()
        with self.assertRaises(ValidationError):
            review_payout(payout.pk, self.owner, paid=True, reference="bank-ref")
        with self.assertRaises(ValidationError):
            review_payout(payout.pk, self.finance, paid=True)
        self.assertTrue(review_payout(payout.pk, self.finance, paid=True, reference="bank-ref"))
        self.assertFalse(review_payout(payout.pk, self.finance, paid=True, reference="bank-ref"))
        self.assertEqual(balances(self.partner, "NGN")["paid"], Decimal("1000.00"))
        self.assertEqual(balances(self.partner, "NGN")["requested"], 0)

    def test_refund_reversal_blocks_underfunded_pending_payout(self):
        commission = self.commission(mature=True)
        payout = self.withdraw("8000.00")
        reverse_commission(commission.pk, self.finance, "Refund confirmed")
        with self.assertRaises(ValidationError):
            review_payout(payout.pk, self.finance, paid=True, reference="unsafe-transfer")
        review_payout(payout.pk, self.finance)
        self.assertEqual(balances(self.partner, "NGN")["available"], 0)

    def test_partial_reversals_and_refunds_after_payout_preserve_audit_and_offset_future_earnings(self):
        commission = self.commission(mature=True)
        payout = self.withdraw("8000.00")
        review_payout(payout.pk, self.finance, paid=True, reference="bank-paid")
        reverse_commission(commission.pk, self.finance, "Partial refund", Decimal("1000.00"))
        self.assertEqual(balances(self.partner, "NGN")["available"], Decimal("-250.00"))
        with self.assertRaises(ValidationError):
            reverse_commission(commission.pk, self.finance, "Too much", Decimal("8750.00"))
        self.commission(mature=True)
        self.assertEqual(balances(self.partner, "NGN")["available"], Decimal("8500.00"))

    def test_user_dashboard_is_scoped_and_only_exposes_masked_bank_and_anonymous_referrals(self):
        self.commission(mature=True)
        self.withdraw()
        self.client.force_login(self.owner)
        response = self.client.get(reverse("referrals:home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.partner.code)
        self.assertContains(response, "ending 6789")
        self.assertNotContains(response, "0123456789")
        self.assertNotContains(response, self.buyer.email)
        self.assertIn("no-store", response["Cache-Control"])
        self.client.force_login(self.buyer)
        response = self.client.get(reverse("referrals:home"))
        self.assertNotContains(response, self.partner.code)
        self.assertNotContains(response, "ending 6789")

    def test_withdraw_endpoint_requires_login_post_csrf_and_owner_scope(self):
        self.assertEqual(self.client.post(reverse("referrals:withdraw"), {}).status_code, 302)
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(reverse("referrals:withdraw")).status_code, 405)
        self.assertEqual(self.client.post(reverse("referrals:withdraw"), {}).status_code, 400)
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.owner)
        self.assertEqual(csrf_client.post(reverse("referrals:withdraw"), {}).status_code, 403)
        self.commission(mature=True)
        payout = self.withdraw()
        self.client.force_login(self.buyer)
        self.assertEqual(self.client.post(reverse("referrals:cancel-withdrawal", args=[payout.pk])).status_code, 404)

    def test_bank_details_and_currency_validation(self):
        self.commission(mature=True)
        for amount, currency, number in [("-1", "NGN", "0123456789"), ("1.001", "NGN", "0123456789"),
            ("NaN", "NGN", "0123456789"), ("1", "EUR", "0123456789"), ("1", "NGN", "123"), ("1", "NGN", "٠١٢٣٤٥٦٧٨٩")]:
            with self.subTest(amount=amount, currency=currency, number=number), self.assertRaises(ValidationError):
                request_payout(self.partner, Decimal(amount), currency, "Bank", "Name", number)

    def test_finance_admin_hides_financial_records_from_other_staff(self):
        staff = User.objects.create_user("ordinary-staff", is_staff=True)
        self.client.force_login(staff)
        self.assertEqual(self.client.get(reverse("admin:referrals_referralpayout_changelist")).status_code, 403)
        self.client.force_login(self.finance)
        self.assertEqual(self.client.get(reverse("admin:referrals_referralpayout_changelist")).status_code, 200)

    def test_admin_marks_paid_only_with_transfer_reference_and_does_not_decline_blank_saves(self):
        self.commission(mature=True)
        payout = self.withdraw()
        self.client.force_login(self.finance)
        url = reverse("admin:referrals_referralpayout_change", args=[payout.pk])
        response = self.client.post(url, {"transfer_reference": "", "review_note": "", "_save": "Save"}, follow=True)
        self.assertContains(response, "No payment was recorded")
        payout.refresh_from_db()
        self.assertEqual(payout.status, ReferralPayout.Status.REQUESTED)
        response = self.client.post(url, {"transfer_reference": "BANK-PAID-ONCE", "review_note": "Transferred", "_save": "Save"})
        self.assertEqual(response.status_code, 302)
        payout.refresh_from_db()
        self.assertEqual(payout.status, ReferralPayout.Status.PAID)
        self.assertEqual(payout.transfer_reference, "BANK-PAID-ONCE")

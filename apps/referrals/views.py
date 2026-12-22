from django.contrib import messages
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db.models import Count, Sum
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST
from urllib.parse import urlencode

from .forms import PartnerJoinForm, PayoutForm
from .models import FanScoutCommission, ReferralCommission, ReferralPartner, ReferralPayout
from .services import ATTRIBUTION_SECONDS, COOKIE_NAME, COOKIE_SALT, active_partner, balances, cancel_payout, cookie_code, request_payout


@never_cache
@require_GET
def invitation(request, code):
    partner = active_partner(code)
    if not partner:
        raise Http404("This referral invitation is no longer available.")
    if request.user.is_authenticated:
        messages.info(request, "Referral invitations apply to new accounts. You can join as a partner to share your own link.")
        return redirect("referrals:home")
    response = redirect("register")
    # First valid introduction wins for 30 days; users can change/remove the code at signup.
    if not active_partner(cookie_code(request)):
        response.set_signed_cookie(COOKIE_NAME, code, salt=COOKIE_SALT, max_age=ATTRIBUTION_SECONDS,
                                   httponly=True, samesite="Lax", secure=settings.SESSION_COOKIE_SECURE or request.is_secure())
    return response


@never_cache
@require_GET
def fan_scout_invitation(request, code):
    partner = active_partner(code)
    if not partner:
        raise Http404("This Referral Partner invitation is no longer available.")
    talent = request.GET.get("talent", "").strip()[:160]
    request.session["fan_scout_partner_id"] = partner.pk
    request.session["fan_scout_talent"] = talent
    request.session["fan_scout_active"] = True
    return redirect(reverse("hub:brands") + "?fan_scout=1#brand-brief")


def _context(request, join_form=None, payout_form=None):
    partner = ReferralPartner.objects.filter(user=request.user).first() if request.user.is_authenticated else None
    context = {"partner": partner, "join_form": join_form or PartnerJoinForm(), "payout_form": payout_form or PayoutForm()}
    if partner:
        link = request.build_absolute_uri(reverse("referrals:invite", args=[partner.code]))
        fan_scout_link = request.build_absolute_uri(reverse("referrals:fan-scout-invitation", args=[partner.code]))
        context.update({"referral_link": link,
            "fan_scout_link": fan_scout_link,
            "whatsapp_link": "https://wa.me/?" + urlencode({"text": f"Try Kraftaa to turn recordings into finished clips: {link}\nI may earn a commission on eligible purchases through my link."}),
            "balances": [balances(partner, currency) for currency in ("NGN", "USD")],
            "referral_count": partner.referrals.count(),
            "paying_count": partner.referrals.filter(commissions__isnull=False).distinct().count(),
            # No referred creator's contact information is exposed on the dashboard.
            "referral_rows": partner.referrals.annotate(purchases=Count("commissions")).order_by("-created_at")[:30],
            "commissions": ReferralCommission.objects.filter(
                referral__partner=partner).annotate(reversed_amount=Sum("reversals__amount")).order_by("-earned_at")[:30],
            "fan_scout_commissions": FanScoutCommission.objects.filter(partner=partner).annotate(
                reversed_amount=Sum("reversals__amount")).select_related("brief").order_by("-earned_at")[:30],
            "fan_scout_briefs": partner.fan_scout_briefs.only(
                "id", "fan_scout_talent", "status", "created_at").order_by("-created_at")[:20],
            "payouts": partner.payouts.all()[:20], "now": timezone.now()})
    return context


@never_cache
@require_GET
def home(request):
    return render(request, "referrals/home.html", _context(request))


@login_required
@require_POST
def join(request):
    form = PartnerJoinForm(request.POST)
    if not form.is_valid():
        return render(request, "referrals/home.html", _context(request, join_form=form), status=400)
    partner, created = ReferralPartner.objects.get_or_create(user=request.user)
    messages.success(request, "You’re a Kraftaa referral partner. Your personal link is ready." if created else "Your referral partner account already exists.")
    return redirect("referrals:home")


@never_cache
@login_required
@require_POST
def withdraw(request):
    partner = ReferralPartner.objects.filter(user=request.user).first()
    if not partner:
        messages.info(request, "Join the free rewards programme before requesting a withdrawal.")
        return redirect(reverse("referrals:home") + "#join")
    form = PayoutForm(request.POST)
    if form.is_valid():
        try:
            request_payout(partner, form.cleaned_data["amount"], form.cleaned_data["currency"],
                           form.cleaned_data["bank_name"], form.cleaned_data["account_name"], form.cleaned_data["account_number"])
        except ValidationError as error:
            form.add_error(None, error)
        else:
            messages.success(request, "Payout requested. Our team will review your rewards and bank details before making the transfer.")
            return redirect(reverse("referrals:home") + "#payout-history")
    return render(request, "referrals/home.html", _context(request, payout_form=form), status=400)


@login_required
@require_POST
def cancel_withdrawal(request, pk):
    get_object_or_404(ReferralPayout, pk=pk, partner__user=request.user)
    cancelled = cancel_payout(pk, request.user)
    messages.info(request, "Payout request cancelled; the reserved amount is available again." if cancelled else "This payout has already been reviewed.")
    return redirect("referrals:home")

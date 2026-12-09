import uuid
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods

from .forms import BrandBriefForm, CreatorProfileForm
from .models import BrandBrief, CreatorProfile, Industry
from .services import community_settings


@require_GET
def home(request):
    return render(request, "hub/home.html", {"community": community_settings(), "industries": Industry.choices})


@never_cache
@require_GET
def creators(request):
    profile = CreatorProfile.objects.filter(user=request.user).first() if request.user.is_authenticated else None
    has_verified_social_profile = request.user.social_handles.filter(hub_verified=True).exists() if request.user.is_authenticated else False
    profile_match_eligible = bool(profile and profile.status == CreatorProfile.Status.APPROVED and profile.accepting_briefs and has_verified_social_profile)
    return render(request, "hub/creators.html", {
        "profile": profile,
        "has_verified_social_profile": has_verified_social_profile,
        "profile_match_eligible": profile_match_eligible,
        "community": community_settings(),
    })


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def creator_profile(request):
    profile = CreatorProfile.objects.filter(user=request.user).first()
    form = CreatorProfileForm(request.POST if request.method == "POST" else None, instance=profile,
        initial={"display_name": request.user.get_full_name() or request.user.get_username()})
    if request.method == "POST" and form.is_valid():
        profile = form.save(commit=False)
        profile.user = request.user
        profile.consented_at = timezone.now()
        profile.status = CreatorProfile.Status.PENDING
        profile.save()
        messages.success(request, "Your creator profile is saved for review. We’ll assess relevant brand opportunities against your interests and audience.")
        return redirect("hub:creators")
    social_handles = request.user.social_handles.all()
    return render(request, "hub/creator_profile.html", {
        "form": form,
        "profile": profile,
        "social_handles": social_handles,
        "has_verified_social_profile": social_handles.filter(hub_verified=True).exists(),
    },
                  status=400 if request.method == "POST" else 200)


@never_cache
@require_http_methods(["GET", "POST"])
def brands(request):
    initial = {"request_key": uuid.uuid4()}
    if request.user.is_authenticated:
        initial.update({"email": request.user.email, "contact_name": request.user.get_full_name() or request.user.get_username()})
    form = BrandBriefForm(request.POST if request.method == "POST" else None, initial=initial)
    if request.method == "POST" and form.is_valid():
        if form.cleaned_data["website_confirmation"]:
            return redirect("hub:brief-received")
        # Replaying the same form submission never creates another enquiry.
        if BrandBrief.objects.filter(request_key=form.cleaned_data["request_key"]).exists():
            return redirect("hub:brief-received")
        if request.session.get("hub_last_brief", 0) > timezone.now().timestamp() - 45:
            form.add_error(None, "Your last brief was received. Please wait a moment before sending a new enquiry.")
        else:
            data = {name: form.cleaned_data[name] for name in form._meta.fields}
            with transaction.atomic():
                BrandBrief.objects.get_or_create(request_key=form.cleaned_data["request_key"], defaults={
                    **data, "submitted_by": request.user if request.user.is_authenticated else None, "consented_at": timezone.now()})
            request.session["hub_last_brief"] = timezone.now().timestamp()
            return redirect("hub:brief-received")
    return render(request, "hub/brands.html", {"form": form, "community": community_settings()},
                  status=400 if request.method == "POST" else 200)


@never_cache
@require_GET
def brief_received(request):
    return render(request, "hub/brief_received.html")


@require_GET
def support(request):
    return render(request, "hub/support.html", {"community": community_settings()})


@require_GET
def partners(request):
    return render(request, "hub/partners.html")

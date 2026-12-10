import json
import uuid
from pathlib import PurePath
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST, require_http_methods

from .forms import BrandBriefForm, CreatorProfileForm
from .discovery import CATEGORIES, DiscoveryUnavailable, search_people
from .models import ArtistOpportunity, BrandBrief, CreatorProfile, Industry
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


@login_required
@never_cache
@require_GET
def artist_opportunities(request):
    artists = ArtistOpportunity.objects.filter(is_published=True)
    query = " ".join(request.GET.get("q", "").split())[:100]
    category = request.GET.get("category", "all")
    if category not in CATEGORIES:
        category = "all"
    people, search_error = [], ""
    if query:
        if len(query) < 2:
            search_error = "Enter at least two characters to search."
        else:
            try:
                people = search_people(query, category)
            except DiscoveryUnavailable as exc:
                search_error = str(exc)
    return render(request, "hub/artist_opportunities.html", {
        "artists": artists,
        "people": people,
        "search_query": query,
        "search_category": category,
        "search_categories": [(key, value[0]) for key, value in CATEGORIES.items()],
        "search_error": search_error,
    })


@login_required
@never_cache
@require_GET
def partnership_agreement(request):
    return render(request, "hub/partnership_agreement.html")


@login_required
@never_cache
@require_GET
def download_partnership_agreement(request):
    from .agreement_document import build_agreement_docx
    response = HttpResponse(
        build_agreement_docx(),
        content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    response["Content-Disposition"] = 'attachment; filename="Kraftaa-Creator-Brand-Campaign-Agreement.docx"'
    response["Cache-Control"] = "private, no-store"
    return response


@login_required
@never_cache
@require_POST
def artist_image_upload_signature(request):
    if not request.user.is_active or not request.user.is_staff or not (
        request.user.has_perm("hub.add_artistopportunity") or request.user.has_perm("hub.change_artistopportunity")
    ):
        return JsonResponse({"error": "You do not have permission to upload artist images."}, status=403)
    try:
        payload = json.loads(request.body)
        filename, size = payload.get("filename"), payload.get("size")
        content_type = payload.get("content_type")
        if not isinstance(payload, dict):
            raise ValueError
        if not isinstance(filename, str) or not filename.strip() or len(filename) > 255:
            raise ValueError
        if type(size) is not int or size <= 0 or size > 8 * 1024 * 1024:
            return JsonResponse({"error": "Choose an image smaller than 8 MB."}, status=413)
        extension = PurePath(filename).suffix.lower()
        if extension not in {".jpg", ".jpeg", ".png", ".webp"} or content_type not in {"image/jpeg", "image/png", "image/webp"}:
            raise ValueError
    except (ValueError, UnicodeDecodeError, AttributeError):
        return JsonResponse({"error": "Choose a JPG, PNG or WebP image and try again."}, status=400)
    if not all((settings.CLOUDINARY_CLOUD_NAME, settings.CLOUDINARY_API_KEY, settings.CLOUDINARY_API_SECRET)):
        return JsonResponse({"error": "Cloudinary is not configured in this environment."}, status=503)
    try:
        import cloudinary.utils
        public_id = f"kraftaa/artist-opportunities/{uuid.uuid4().hex}"
        params = {"timestamp": __import__("time").time_ns() // 1_000_000_000, "public_id": public_id, "overwrite": "false"}
        signature = cloudinary.utils.api_sign_request(params, settings.CLOUDINARY_API_SECRET)
    except Exception:
        return JsonResponse({"error": "Could not prepare a secure Cloudinary upload. Please try again."}, status=503)
    return JsonResponse({
        "cloud_name": settings.CLOUDINARY_CLOUD_NAME,
        "api_key": settings.CLOUDINARY_API_KEY,
        "upload_url": f"https://api.cloudinary.com/v1_1/{settings.CLOUDINARY_CLOUD_NAME}/image/upload",
        "params": params,
        "signature": signature,
    })

import json
import logging
import time
import uuid
from pathlib import PurePath

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.decorators.cache import never_cache
from django.core import signing

from apps.processing.services.cloudinary_media import configured as cloudinary_configured
from .forms import DistributionBriefForm, DistributionPostForm
from .models import CreatorPartnershipMedia, DistributionBrief
from .partnership_upload import CHUNK_BYTES, PLAYBACK_TRANSFORMATION, VIDEO_EXTENSIONS
from .youtube import youtube_video_id

logger = logging.getLogger(__name__)

def home(request):
    from apps.hub.services import community_settings
    return render(request, "home.html", {"community": community_settings()})

def health(request):
    return JsonResponse({"status": "ok"})

def api_docs(request):
    return render(request, "core/api_docs.html")

def creator_partnerships(request):
    media = CreatorPartnershipMedia.objects.filter(pk=1).first()
    return render(request, "core/creator_partnerships.html", {"partnership_media": media, "youtube_id": youtube_video_id(media.youtube_url) if media else None})


@login_required
def clipper_marketplace(request):
    briefs = DistributionBrief.objects.filter(creator=request.user).select_related("clip", "clip__order").prefetch_related("posts").order_by("-created_at")
    form = DistributionBriefForm(request.POST or None, creator=request.user)
    if request.method == "POST":
        if form.is_valid():
            brief = form.save(commit=False)
            brief.creator = request.user
            brief.save()
            messages.success(request, "Your clip plan is saved. Check the rules, then approve them when you are ready.")
            return redirect("clipper-marketplace")
    return render(request, "core/clipper_marketplace.html", {
        "briefs": briefs,
        "form": form,
        "has_eligible_clips": form.fields["clip"].queryset.exists(),
    })


@login_required
def edit_distribution_brief(request, pk):
    brief = get_object_or_404(DistributionBrief, pk=pk, creator=request.user, status=DistributionBrief.Status.DRAFT)
    form = DistributionBriefForm(request.POST or None, instance=brief, creator=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Your clip plan has been updated.")
        return redirect("clipper-marketplace")
    return render(request, "core/edit_distribution_brief.html", {"brief": brief, "form": form})


@login_required
@require_POST
def approve_distribution_brief(request, pk):
    brief = get_object_or_404(DistributionBrief, pk=pk, creator=request.user, status=DistributionBrief.Status.DRAFT)
    brief.status = DistributionBrief.Status.APPROVED
    brief.approved_at = timezone.now()
    brief.save(update_fields=["status", "approved_at"])
    messages.success(request, "Clip plan approved. Share these rules with your clipper; you can add post links here later.")
    return redirect("clipper-marketplace")


@login_required
@require_POST
def revoke_distribution_brief(request, pk):
    brief = get_object_or_404(DistributionBrief, pk=pk, creator=request.user, status=DistributionBrief.Status.APPROVED)
    brief.status = DistributionBrief.Status.REVOKED
    brief.save(update_fields=["status"])
    messages.success(request, "Future posts stopped in this plan. Tell your clipper directly too; saved post links remain here.")
    return redirect("clipper-marketplace")


@login_required
def distribution_post(request, pk):
    brief = get_object_or_404(DistributionBrief.objects.select_related("clip"), pk=pk, creator=request.user, status=DistributionBrief.Status.APPROVED)
    form = DistributionPostForm(request.POST or None, brief=brief)
    if request.method == "POST" and form.is_valid():
        post = form.save(commit=False)
        post.brief = brief
        post.save()
        messages.success(request, "Post link saved.")
        return redirect("clipper-marketplace")
    return render(request, "core/distribution_post.html", {"brief": brief, "form": form})

@never_cache
def creator_partnership_upload_signature(request):
    # Return JSON rather than a login-page redirect when a session expires.
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Your session has expired. Sign in again and reload this page."}, status=401)
    if not request.user.is_active or not request.user.is_staff or not (
        request.user.has_perm("core.change_creatorpartnershipmedia")
        or (request.user.has_perm("core.add_creatorpartnershipmedia") and not CreatorPartnershipMedia.objects.exists())
    ):
        return JsonResponse({"error": "You do not have permission to replace the partnership video."}, status=403)
    if request.method != "POST":
        response = JsonResponse({"error": "Use POST to prepare a video upload."}, status=405)
        response["Allow"] = "POST"
        return response
    try:
        payload = json.loads(request.body)
        if not isinstance(payload, dict):
            raise ValueError
        filename, size = payload.get("filename"), payload.get("size")
        if not isinstance(filename, str) or not filename.strip() or len(filename) > 255:
            raise ValueError
        if type(size) is not int or size <= 0:
            raise ValueError
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({"error": "Choose a non-empty video file and try again."}, status=400)
    extension = PurePath(filename).suffix.lower().lstrip(".")
    if extension not in VIDEO_EXTENSIONS:
        return JsonResponse({"error": "Unsupported file extension. Export the video as MP4 (H.264 video and AAC audio), then try again."}, status=400)
    if size > settings.CREATOR_PARTNERSHIP_UPLOAD_MAX_BYTES:
        return JsonResponse({"error": "This video exceeds the upload size limit. Compress it or choose a smaller export."}, status=413)
    if not cloudinary_configured():
        return JsonResponse({"error": "Cloudinary is not configured on this environment."}, status=503)
    public_id = f"kraftaa/creator-partnerships/introduction-{uuid.uuid4().hex}"
    # Refresh signatures for slow/resumed uploads without changing the upload's identity.
    if payload.get("upload_token"):
        try:
            ticket = signing.loads(payload["upload_token"], salt="partnership-upload", max_age=24 * 60 * 60)
            if ticket["user"] != request.user.pk or ticket["filename"] != filename or ticket["size"] != size:
                raise ValueError
            public_id = ticket["public_id"]
        except (signing.BadSignature, ValueError, TypeError, KeyError):
            return JsonResponse({"error": "This upload session expired. Reload the page and select your video again."}, status=400)
    try:
        import cloudinary.utils
        timestamp = int(time.time())
        params = {
            "timestamp": timestamp,
            "public_id": public_id,
            "overwrite": "false",
            "eager": PLAYBACK_TRANSFORMATION,
            "eager_async": "false",
        }
        return JsonResponse({
            "params": params,
            "api_key": settings.CLOUDINARY_API_KEY,
            "signature": cloudinary.utils.api_sign_request(params, settings.CLOUDINARY_API_SECRET),
            "cloud_name": settings.CLOUDINARY_CLOUD_NAME,
            "upload_url": f"https://api.cloudinary.com/v1_1/{settings.CLOUDINARY_CLOUD_NAME}/video/upload",
            "chunk_bytes": CHUNK_BYTES,
            "max_bytes": settings.CREATOR_PARTNERSHIP_UPLOAD_MAX_BYTES,
            "upload_token": signing.dumps({"user": request.user.pk, "filename": filename, "size": size, "public_id": public_id}, salt="partnership-upload"),
        })
    except Exception:
        logger.exception("Could not sign a creator partnership video upload")
        return JsonResponse({"error": "Could not prepare the Cloudinary upload."}, status=503)

def robots_txt(request):
    sitemap_url = f"{settings.KRAFTAA_PUBLIC_BASE_URL}/sitemap.xml"
    private_paths = (
        "/admin/", "/accounts/profile/", "/orders/", "/credits/wallet/",
        "/credits/payment/", "/credits/buy/", "/music/", "/intelligence/",
        "/clipper-marketplace/",
        "/api/", "/api-auth/",
    )
    directives = []
    for user_agent in ("*", "OAI-SearchBot"):
        directives.extend((f"User-agent: {user_agent}", "Allow: /"))
        directives.extend(f"Disallow: {path}" for path in private_paths)
        directives.append("")
    directives.extend((f"Sitemap: {sitemap_url}", ""))
    body = "\n".join(directives)
    return HttpResponse(body, content_type="text/plain; charset=utf-8")

def sitemap_xml(request):
    urls = ("/", "/credits/", "/developers/api/", reverse("privacy-policy"), reverse("terms-of-service"),
            reverse("creator-partnerships"), reverse("referrals:home"),
            reverse("hub:home"), reverse("hub:creators"), reverse("hub:brands"), reverse("hub:partners"), reverse("hub:support"))
    entries = "".join(
        f"<url><loc>{settings.KRAFTAA_PUBLIC_BASE_URL}{path}</loc></url>"
        for path in urls
    )
    return HttpResponse(
        f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{entries}</urlset>',
        content_type="application/xml; charset=utf-8",
    )

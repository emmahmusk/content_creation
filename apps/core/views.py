import json
import time

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib import messages
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.processing.services.cloudinary_media import configured as cloudinary_configured
from .forms import DistributionBriefForm, DistributionPostForm
from .models import CreatorPartnershipMedia, DistributionBrief

def home(request):
    return render(request, "home.html")

def health(request):
    return JsonResponse({"status": "ok"})

def api_docs(request):
    return render(request, "core/api_docs.html")

def creator_partnerships(request):
    media = CreatorPartnershipMedia.objects.filter(pk=1).first()
    return render(request, "core/creator_partnerships.html", {"partnership_media": media})


@login_required
def clipper_marketplace(request):
    briefs = DistributionBrief.objects.filter(creator=request.user).select_related("clip", "clip__order").prefetch_related("posts").order_by("-created_at")
    form = DistributionBriefForm(request.POST or None, creator=request.user)
    if request.method == "POST":
        if form.is_valid():
            brief = form.save(commit=False)
            brief.creator = request.user
            brief.save()
            messages.success(request, "Distribution brief saved as a draft. Review it before approval.")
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
        messages.success(request, "Draft brief updated.")
        return redirect("clipper-marketplace")
    return render(request, "core/edit_distribution_brief.html", {"brief": brief, "form": form})


@login_required
@require_POST
def approve_distribution_brief(request, pk):
    brief = get_object_or_404(DistributionBrief, pk=pk, creator=request.user, status=DistributionBrief.Status.DRAFT)
    brief.status = DistributionBrief.Status.APPROVED
    brief.approved_at = timezone.now()
    brief.save(update_fields=["status", "approved_at"])
    messages.success(request, "Brief approved. You can now record published posts against it.")
    return redirect("clipper-marketplace")


@login_required
@require_POST
def revoke_distribution_brief(request, pk):
    brief = get_object_or_404(DistributionBrief, pk=pk, creator=request.user, status=DistributionBrief.Status.APPROVED)
    brief.status = DistributionBrief.Status.REVOKED
    brief.save(update_fields=["status"])
    messages.success(request, "Brief revoked. Tell any participating clippers to stop posting; existing posts remain in the log.")
    return redirect("clipper-marketplace")


@login_required
def distribution_post(request, pk):
    brief = get_object_or_404(DistributionBrief.objects.select_related("clip"), pk=pk, creator=request.user, status=DistributionBrief.Status.APPROVED)
    form = DistributionPostForm(request.POST or None, brief=brief)
    if request.method == "POST" and form.is_valid():
        post = form.save(commit=False)
        post.brief = brief
        post.save()
        messages.success(request, "Published post recorded.")
        return redirect("clipper-marketplace")
    return render(request, "core/distribution_post.html", {"brief": brief, "form": form})

@staff_member_required
@require_POST
def creator_partnership_upload_signature(request):
    if not cloudinary_configured():
        return JsonResponse({"error": "Cloudinary is not configured on this environment."}, status=503)
    try:
        import cloudinary.utils
        timestamp = int(time.time())
        params = {
            "timestamp": timestamp,
            "public_id": f"kraftaa/creator-partnerships/introduction-{timestamp}",
            "overwrite": "true",
            "resource_type": "video",
        }
        signature = cloudinary.utils.api_sign_request(
            {key: value for key, value in params.items() if key != "resource_type"},
            settings.CLOUDINARY_API_SECRET,
        )
        return JsonResponse({
            "timestamp": timestamp,
            "public_id": params["public_id"],
            "overwrite": "true",
            "api_key": settings.CLOUDINARY_API_KEY,
            "signature": signature,
            "cloud_name": settings.CLOUDINARY_CLOUD_NAME,
        })
    except Exception:
        return JsonResponse({"error": "Could not prepare the Cloudinary upload."}, status=503)

def robots_txt(request):
    sitemap_url = request.build_absolute_uri("/sitemap.xml")
    body = "\n".join((
        "User-agent: *",
        "Allow: /",
        "Disallow: /admin/",
        "Disallow: /accounts/profile/",
        "Disallow: /orders/",
        "Disallow: /credits/wallet/",
        "Disallow: /credits/payment/",
        "Disallow: /credits/buy/",
        "Disallow: /music/",
        "Disallow: /intelligence/",
        "Disallow: /api/",
        "Disallow: /api-auth/",
        f"Sitemap: {sitemap_url}",
        "",
    ))
    return HttpResponse(body, content_type="text/plain; charset=utf-8")

def sitemap_xml(request):
    urls = ("/", "/credits/", "/developers/api/", reverse("privacy-policy"), reverse("terms-of-service"))
    entries = "".join(
        f"<url><loc>{request.build_absolute_uri(path)}</loc></url>"
        for path in urls
    )
    return HttpResponse(
        f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{entries}</urlset>',
        content_type="application/xml; charset=utf-8",
    )

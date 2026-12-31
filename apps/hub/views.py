import json
import os
from hashlib import sha256
import re
import uuid
from pathlib import PurePath
from urllib.parse import quote, urlencode, urlparse
from django.conf import settings
from django.core.cache import cache
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count, OuterRef, Q, Subquery
from django.core.paginator import Paginator
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST, require_http_methods

from .forms import BrandBriefForm, BrandTalentInterestForm, CreatorProfileForm, CreatorSocialHandleFormSet
from .discovery import CATEGORIES, DiscoveryUnavailable, search_people, search_collaboration_entities, search_debate_places, wikidata_portrait
from .models import ArtistOpportunity, BrandBrief, BrandTalentInterest, CreatorProfile, Industry
from .services import community_settings
from .talent_images import TalentImageStorageError, store_wikimedia_portrait
from .regulatory_guide import catalog as regulatory_catalog, selection as regulatory_selection, ai_context as regulatory_ai_context, answer_question as regulatory_answer_question
from .regulatory_discovery import COUNTRIES as regulatory_countries, discovery_selection as regulatory_discovery_selection, wikidata_leads as regulatory_wikidata_leads, official_source_leads as regulatory_official_source_leads, discovery_orientation as regulatory_discovery_orientation
from apps.core.models import CollabMemberVote


@require_GET
def regulatory_guide(request):
    from .usage_metrics import increment
    increment("regulatory_guide")
    return render(request, "hub/regulatory_guide.html", {"regulatory_catalog": regulatory_catalog(),
                                                         "regulatory_countries": regulatory_countries})


@require_GET
def regulatory_guide_map(request):
    country = request.GET.get("country", "NG")
    try:
        select = regulatory_selection if country == "NG" else lambda business_type, **kwargs: regulatory_discovery_selection(country, business_type, **kwargs)
        result = select(request.GET.get("business_type", ""),
                        niche=request.GET.get("niche", ""),
                        advertises=request.GET.get("advertises") == "true",
                        processes_data=request.GET.get("processes_data") == "true")
    except ValueError as error:
        return JsonResponse({"error": str(error)}, status=400)
    response = JsonResponse(result)
    response["Cache-Control"] = "public, max-age=3600"
    return response


@require_POST
def regulatory_guide_insight(request):
    country = request.POST.get("country", "NG")
    business_type = request.POST.get("business_type", "")
    advertises = request.POST.get("advertises") == "true"
    processes_data = request.POST.get("processes_data") == "true"
    try:
        if country == "NG":
            result = regulatory_selection(business_type, niche=request.POST.get("niche", ""), advertises=advertises, processes_data=processes_data)
        else:
            result = regulatory_discovery_selection(country, business_type, niche=request.POST.get("niche", ""), advertises=advertises, processes_data=processes_data)
    except ValueError as error:
        return JsonResponse({"error": str(error)}, status=400)
    # Fixed choices only reach Groq; limit public requests to avoid spending on abuse.
    client_key = sha256(request.META.get("REMOTE_ADDR", "unknown").encode()).hexdigest()[:20]
    throttle_key = f"regulatory-insight-rate:v1:{client_key}"
    if cache.add(throttle_key, 1, 60 * 60):
        attempts = 1
    else:
        try:
            attempts = cache.incr(throttle_key)
        except ValueError:
            cache.set(throttle_key, 1, 60 * 60)
            attempts = 1
    if attempts > 8:
        return JsonResponse({"error": "The source-backed cards remain available. Please try the AI orientation later."}, status=429)
    if country == "NG":
        ai = regulatory_ai_context(business_type, result, advertises=advertises, processes_data=processes_data)
        response = JsonResponse({"overview": ai["overview"] if ai else "",
                                 "priority_ids": ai["priority_ids"] if ai else [], "enhanced": bool(ai)})
    else:
        leads = regulatory_official_source_leads(result) or regulatory_wikidata_leads(result)
        overview = regulatory_discovery_orientation(result, leads) if leads else ""
        response = JsonResponse({"overview": overview, "leads": leads, "enhanced": bool(overview)})
    response["Cache-Control"] = "private, no-store"
    return response


@require_POST
def regulatory_guide_ask(request):
    if request.POST.get("country", "NG") != "NG":
        return JsonResponse({"error": "Source-backed follow-up answers are available for Nigeria only. Check the official sources for your country."}, status=400)
    question = " ".join(request.POST.get("question", "").split())
    if not 8 <= len(question) <= 500:
        return JsonResponse({"error": "Enter a question between 8 and 500 characters."}, status=400)
    try:
        result = regulatory_selection(request.POST.get("business_type", ""),
                                      niche=request.POST.get("niche", ""),
                                      advertises=request.POST.get("advertises") == "true",
                                      processes_data=request.POST.get("processes_data") == "true")
    except ValueError as error:
        return JsonResponse({"error": str(error)}, status=400)
    client_key = sha256(request.META.get("REMOTE_ADDR", "unknown").encode()).hexdigest()[:20]
    throttle_key = f"regulatory-question-rate:v1:{client_key}"
    if not cache.add(throttle_key, 1, 60 * 60):
        try:
            if cache.incr(throttle_key) > 12:
                return JsonResponse({"error": "Question limit reached. Please try again later."}, status=429)
        except ValueError:
            cache.set(throttle_key, 1, 60 * 60)
    answer = regulatory_answer_question(question, result)
    if answer is None:
        return JsonResponse({"error": "AI answers are unavailable right now. The source-backed cards remain available."}, status=503)
    response = JsonResponse(answer)
    response["Cache-Control"] = "private, no-store"
    return response


@require_GET
def home(request):
    # Saved Fan Room picks are public community signals. Collaboration ideas
    # appear publicly only when the submitter opts in and staff approves them.
    latest_vote = CollabMemberVote.objects.filter(artist_id=OuterRef("artist_id")).order_by("-updated_at")
    fan_picks = (CollabMemberVote.objects.values("artist_id")
        .annotate(member_picks=Count("user_id", distinct=True),
                  name=Subquery(latest_vote.values("artist_name")[:1]),
                  image_url=Subquery(latest_vote.values("artist_image_url")[:1]),
                  sample=Subquery(latest_vote.values("sample_name")[:1]))
        .order_by("-member_picks", "artist_id")[:4])
    spotlights = [{"name": row["name"], "image_url": row["image_url"],
                   "label": f'{row["member_picks"]} member pick' + ("s" if row["member_picks"] != 1 else ""),
                   "href": reverse("collab-clash-lab") + f'?sample={row["sample"]}#matchups',
                   "source": "fan"} for row in fan_picks]
    seen_names = {person["name"].casefold() for person in spotlights}
    for artist in ArtistOpportunity.objects.filter(is_published=True).order_by("display_order", "name"):
        if len(spotlights) >= 4:
            break
        if artist.name.casefold() in seen_names:
            continue
        spotlights.append({"name": artist.name, "image_url": artist.image_url,
                           "label": artist.category or "Featured talent",
                           "href": reverse("hub:artist-opportunities") + "#curated-talent",
                           "source": "curated"})
        seen_names.add(artist.name.casefold())
    return render(request, "hub/home.html", {
        "community": community_settings(),
        "industries": Industry.choices,
        "spotlight_people": spotlights,
    })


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
    social_posted = request.method == "POST" and any(key.startswith("social-") for key in request.POST)
    social_formset = CreatorSocialHandleFormSet(
        request.POST if social_posted else None,
        queryset=request.user.social_handles.all(),
        prefix="social",
    )
    if request.method == "POST":
        profile_valid = form.is_valid()
        socials_valid = not social_posted or social_formset.is_valid()
        if profile_valid and socials_valid:
            active_socials = (
                [row for row in social_formset.forms if row.cleaned_data and not row.cleaned_data.get("DELETE")]
                if social_posted else list(request.user.social_handles.all())
            )
            if not form.cleaned_data["portfolio_url"] and not active_socials:
                form.add_error("portfolio_url", "Add a portfolio link or at least one public social profile.")
            else:
                with transaction.atomic():
                    profile = form.save(commit=False)
                    profile.user = request.user
                    profile.consented_at = timezone.now()
                    profile.status = CreatorProfile.Status.PENDING
                    profile.save()
                    if social_posted:
                        changed_handles = social_formset.save(commit=False)
                        for item in social_formset.deleted_objects:
                            item.delete()
                        for item in changed_handles:
                            item.user = request.user
                            if item.pk:
                                item.hub_verified = False
                                item.hub_verified_at = None
                                item.hub_verified_by = None
                            item.save()
                messages.success(request, "Your creator profile is saved for review. We’ll assess relevant brand opportunities against your interests and audience.")
                return redirect("hub:creators")
    social_handles = request.user.social_handles.all()
    return render(request, "hub/creator_profile.html", {
        "form": form,
        "social_formset": social_formset,
        "profile": profile,
        "social_handles": social_handles,
        "has_verified_social_profile": social_handles.filter(hub_verified=True).exists(),
    },
                  status=400 if request.method == "POST" else 200)


@never_cache
@require_http_methods(["GET", "POST"])
def brands(request):
    initial = {"request_key": uuid.uuid4(), "sprint_requested": request.GET.get("offer") == "creator-match-sprint",
               "fan_scout_talent": request.session.get("fan_scout_talent", "")}
    if request.user.is_authenticated:
        initial.update({"email": request.user.email, "contact_name": request.user.get_full_name() or request.user.get_username()})
    suggested_pair = ""
    key = request.GET.get("idea", "")
    if request.method == "GET" and not request.session.get("fan_scout_active") and re.fullmatch(r"[0-9a-f]{64}", key):
        from .public_collaborations import collaboration_board

        cards = collaboration_board(focus_key=key)
        if cards and cards[0]["kind"] != "fight":
            suggested_pair = f'{cards[0]["first_name"]} × {cards[0]["second_name"]}'
            initial["objective"] = f"We’d like to explore a campaign around the fan suggestion of {suggested_pair}. "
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
            data = {name: form.cleaned_data[name] for name in form._meta.fields if name != "fan_scout_talent"}
            data["fan_scout_talent"] = request.session.get("fan_scout_talent", "")[:160]
            partner_id = request.session.get("fan_scout_partner_id")
            if partner_id:
                from apps.referrals.models import ReferralPartner
                data["fan_scout_partner"] = ReferralPartner.objects.filter(pk=partner_id, is_active=True).first()
            with transaction.atomic():
                BrandBrief.objects.get_or_create(request_key=form.cleaned_data["request_key"], defaults={
                    **data, "submitted_by": request.user if request.user.is_authenticated else None, "consented_at": timezone.now()})
            request.session["hub_last_brief_type"] = "fan-scout" if request.session.get("fan_scout_active") else "creator-match-sprint"
            request.session.pop("fan_scout_partner_id", None)
            request.session.pop("fan_scout_talent", None)
            request.session.pop("fan_scout_active", None)
            request.session["hub_last_brief"] = timezone.now().timestamp()
            return redirect("hub:brief-received")
    return render(request, "hub/brands.html", {"form": form, "suggested_pair": suggested_pair, "community": community_settings()},
                  status=400 if request.method == "POST" else 200)


@never_cache
@require_GET
def brief_received(request):
    brief_type = request.session.pop("hub_last_brief_type", "creator-match-sprint")
    return render(request, "hub/brief_received.html", {"fan_scout_brief": brief_type == "fan-scout"})


@require_GET
def support(request):
    return render(request, "hub/support.html", {"community": community_settings()})


@require_GET
def partners(request):
    return render(request, "hub/partners.html")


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
@require_http_methods(["GET", "POST"])
def brand_talent_interests(request):
    if request.method == "POST":
        form = BrandTalentInterestForm(request.POST)
        if form.is_valid():
            values = {field: form.cleaned_data[field] for field in (
                "brand_name", "contact_email", "talent_name", "talent_category", "source_url")}
            portrait_error = False
            image_url = form.cleaned_data.get("talent_image_url")
            if image_url:
                try:
                    existing_portrait = BrandTalentInterest.objects.filter(
                        talent_key=form.cleaned_data["talent_key"], talent_image_url__startswith="https://res.cloudinary.com/"
                    ).exclude(talent_image_public_id="").first()
                    portrait = ({"secure_url": existing_portrait.talent_image_url,
                                 "public_id": existing_portrait.talent_image_public_id}
                                if existing_portrait else store_wikimedia_portrait(form.cleaned_data["talent_key"], image_url))
                    values.update({
                        "talent_image_url": portrait["secure_url"],
                        "talent_image_public_id": portrait["public_id"],
                        "talent_image_source_url": form.cleaned_data.get("talent_image_source_url", ""),
                        "talent_image_credit": form.cleaned_data.get("talent_image_credit", ""),
                        "talent_image_license": form.cleaned_data.get("talent_image_license", ""),
                    })
                except TalentImageStorageError:
                    portrait_error = True
            values["consented_at"] = timezone.now()
            interest, created = BrandTalentInterest.objects.get_or_create(
                submitted_by=request.user,
                brand_name=values["brand_name"],
                talent_key=form.cleaned_data["talent_key"],
                defaults=values,
            )
            if not created:
                was_inactive = not interest.is_active
                for field, value in values.items():
                    setattr(interest, field, value)
                interest.is_active = True
                if was_inactive:
                    interest.review_status = BrandTalentInterest.ReviewStatus.NEW
                interest.save()
            if portrait_error:
                messages.warning(request, "Interest saved. We could not copy the image to Cloudinary yet, so we will try again when you return to your shortlist.")
            else:
                messages.success(request, "Interest saved. Kraftaa’s team can now review it.")
            return redirect(f"{reverse('hub:brand-talent-interests')}#my-interests")
    else:
        last_interest = BrandTalentInterest.objects.filter(submitted_by=request.user).first()
        form = BrandTalentInterestForm(initial={
            "brand_name": request.GET.get("brand", "")[:160] or (last_interest.brand_name if last_interest else ""),
            "contact_email": request.GET.get("email", "")[:254] or (last_interest.contact_email if last_interest else request.user.email),
            "talent_key": request.GET.get("key", "")[:80],
            "talent_name": request.GET.get("name", "")[:160],
            "talent_category": request.GET.get("category", "")[:100],
            "source_url": request.GET.get("source", "")[:1000],
            "talent_image_url": request.GET.get("talent_image_url", "")[:1000],
            "talent_image_source_url": request.GET.get("talent_image_source_url", "")[:1000],
            "talent_image_credit": request.GET.get("talent_image_credit", "")[:240],
            "talent_image_license": request.GET.get("talent_image_license", "")[:80],
        })
    interests = list(BrandTalentInterest.objects.filter(submitted_by=request.user))
    # Older interests were saved before portraits were transferred to
    # Cloudinary. Fill them opportunistically, without blocking the shortlist
    # if either public source or Cloudinary is temporarily unavailable.
    for interest in interests:
        if interest.talent_image_url or not interest.talent_key.startswith("wikidata:"):
            continue
        qid = interest.talent_key.partition(":")[2]
        try:
            image = wikidata_portrait(qid)
            if not image:
                continue
            existing_portrait = BrandTalentInterest.objects.filter(
                talent_key=interest.talent_key, talent_image_url__startswith="https://res.cloudinary.com/"
            ).exclude(talent_image_public_id="").first()
            portrait = ({"secure_url": existing_portrait.talent_image_url,
                         "public_id": existing_portrait.talent_image_public_id}
                        if existing_portrait else store_wikimedia_portrait(interest.talent_key, image["url"]))
            interest.talent_image_url = portrait["secure_url"]
            interest.talent_image_public_id = portrait["public_id"]
            interest.talent_image_source_url = image["source_url"]
            interest.talent_image_credit = image["author"]
            interest.talent_image_license = image["license"]
            interest.save(update_fields=("talent_image_url", "talent_image_public_id", "talent_image_source_url",
                                         "talent_image_credit", "talent_image_license", "updated_at"))
        except (DiscoveryUnavailable, TalentImageStorageError):
            continue
    return render(request, "hub/brand_talent_interests.html", {
        "form": form,
        "interests": interests,
    }, status=400 if request.method == "POST" and form.errors else 200)


@login_required
@never_cache
@require_POST
def withdraw_brand_talent_interest(request, interest_id):
    interest = get_object_or_404(BrandTalentInterest, pk=interest_id, submitted_by=request.user)
    interest.is_active = False
    interest.save(update_fields=("is_active", "updated_at"))
    messages.success(request, f"Your interest in {interest.talent_name} has been withdrawn. The record remains in your history.")
    return redirect(f"{reverse('hub:brand-talent-interests')}#my-interests")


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


@never_cache
@require_http_methods(["GET", "POST"])
def collaboration_idea(request):
    from .forms import CollaborationIdeaForm
    from .idea_reasons import REASON_GROUPS
    from .debate_topics import TOPIC_GROUPS
    from .models import CollaborationIdea
    from .public_collaborations import existing_public_pairing_key
    from .usage_metrics import increment
    increment("collaboration_pitches")
    requested_kind = request.GET.get("kind")
    initial = {"request_key": uuid.uuid4(), "kind": requested_kind if requested_kind in CollaborationIdea.Kind.values else CollaborationIdea.Kind.ARTISTS}
    if request.user.is_authenticated:
        initial.update(email=request.user.email, contact_name=request.user.get_full_name() or request.user.get_username())
    form = CollaborationIdeaForm(request.POST if request.method == "POST" else None, initial=initial)
    duplicate_key = ""
    if request.method == "POST" and form.is_valid():
        key = form.cleaned_data["request_key"]
        if form.cleaned_data["website_confirmation"] or CollaborationIdea.objects.filter(request_key=key).exists():
            return redirect("hub:collaboration-idea-received")
        duplicate_key = existing_public_pairing_key(
            form.cleaned_data["kind"], form.cleaned_data["first_name"],
            form.cleaned_data["second_name"], form.cleaned_data["debate_platform"],
            form.cleaned_data["debate_topic"],
        )
        if not duplicate_key:
            now = timezone.now()
            if request.session.get("hub_last_idea", 0) > now.timestamp() - 60:
                form.add_error(None, "Your last idea was received. Please wait a minute before sharing another.")
            else:
                data = {name: form.cleaned_data[name] for name in form._meta.fields}
                data["first_profession"] = form.cleaned_data["first_profession"]
                data["second_profession"] = form.cleaned_data["second_profession"]
                data["first_portrait"] = form.cleaned_data["first_portrait"]
                data["second_portrait"] = form.cleaned_data["second_portrait"]
                from .collaboration_images import submission_portrait

                for side in ("first", "second"):
                    data[f"{side}_portrait"] = submission_portrait(data, side)
                data["reason_keys"] = form.cleaned_data["reasons"]
                data["idea_detail"] = form.cleaned_data["idea_detail"]
                idea, _ = CollaborationIdea.objects.get_or_create(request_key=key, defaults={**data,
                    "public_preview": data["share_publicly"],
                    "submitted_by": request.user if request.user.is_authenticated else None, "consented_at": now})
                request.session["hub_last_idea"] = now.timestamp()
                request.session["hub_last_idea_key"] = str(idea.request_key)
                return redirect("hub:collaboration-idea-received")
    return render(request, "hub/collaboration_idea.html", {
        "form": form,
        "youtube_search_enabled": bool(os.getenv("YOUTUBE_DATA_API_KEY", "").strip()),
        "reason_groups": REASON_GROUPS,
        "debate_topic_groups": TOPIC_GROUPS,
        "selected_reasons": request.POST.getlist("reasons") if request.method == "POST" else [],
        "duplicate_key": duplicate_key,
    }, status=409 if duplicate_key else 400 if request.method == "POST" else 200)


@login_required
@require_GET
def usage_stats(request):
    if not request.user.is_staff:
        raise Http404
    from django.contrib.auth import get_user_model
    from .usage_metrics import total
    return render(request, "hub/usage_stats.html", {
        "pitch_hits": total("collaboration_pitches"),
        "registrations": get_user_model().objects.count(),
        "guide_visits": total("regulatory_guide"),
        "community_visits": total("community_ideas_visits"),
    })


@login_required
@never_cache
@require_GET
def my_collaboration_ideas(request):
    from .models import CollaborationIdea
    from .debate_topics import CURATED_LABELS
    from .idea_reasons import REASON_DETAILS

    from .public_collaborations import pairing_vote_totals

    ideas = CollaborationIdea.objects.filter(submitted_by=request.user).annotate(
        visits=Count("share_visits")
    ).order_by("-created_at", "-pk")
    page = Paginator(ideas, 12).get_page(request.GET.get("page"))
    votes = pairing_vote_totals([idea.pairing_key for idea in page.object_list])
    cards = []
    for idea in page.object_list:
        visible_on_board = idea.share_publicly and (
            idea.public_approved or (
                idea.public_preview and (
                    idea.kind != CollaborationIdea.Kind.DEBATE or
                    not idea.debate_topic or idea.debate_topic in CURATED_LABELS
                )
            )
        )
        reason_options = REASON_DETAILS.get(idea.kind, {})
        reasons = [reason_options[key] for key in (idea.reason_keys or []) if key in reason_options][:2]
        cards.append({
            "kind": idea.kind, "first_name": idea.first_name, "second_name": idea.second_name,
            "first_profession": idea.first_profession, "second_profession": idea.second_profession,
            "first_image": idea.first_portrait or {}, "second_image": idea.second_portrait or {},
            "representative_images": not idea.first_portrait or not idea.second_portrait,
            "debate_platform": idea.debate_platform, "debate_topic": idea.debate_topic,
            "idea": idea.idea_detail or ("" if reasons else idea.idea), "reasons": reasons,
            "status": idea.get_status_display(), "created_at": idea.created_at,
            "visits": idea.visits,
            "upvotes": votes[idea.pairing_key][1],
            "downvotes": votes[idea.pairing_key][-1],
            "share_url": request.build_absolute_uri(
                reverse("hub:collaboration-share-visit", args=[idea.request_key])
            ) if visible_on_board else "",
            "visible_on_board": visible_on_board, "public_approved": idea.public_approved,
            "share_publicly": idea.share_publicly, "pairing_key": idea.pairing_key,
        })
    return render(request, "hub/my_collaboration_ideas.html", {"page": page, "cards": cards})


@require_GET
def existing_collaboration_idea(request):
    from .models import CollaborationIdea
    from .public_collaborations import existing_public_pairing_key

    kind = request.GET.get("kind", "")
    first = request.GET.get("first", "").strip()
    second = request.GET.get("second", "").strip()
    stage = request.GET.get("stage", "").strip()
    topic = request.GET.get("topic", "").strip()
    if kind not in CollaborationIdea.Kind.values or not (2 <= len(first) <= 160 and 2 <= len(second) <= 160) or len(stage) > 160 or len(topic) > 180:
        return JsonResponse({"exists": False})
    if kind == CollaborationIdea.Kind.DEBATE and not stage:
        return JsonResponse({"exists": False})
    key = existing_public_pairing_key(kind, first, second, stage, topic)
    return JsonResponse({"exists": bool(key), "url": f"{reverse('hub:public-collaboration-ideas')}?focus={key}" if key else ""})


@never_cache
@require_GET
def collaboration_idea_received(request):
    from .models import CollaborationIdea
    from .discovery import wikidata_portraits
    from .podcast_directory import lookup_podcast_artwork, search_podcasts
    from .spotify_directory import SpotifyUnavailable, search_spotify
    from .twitch_directory import TwitchUnavailable, lookup_twitch_channel_artwork
    from .youtube_directory import YouTubeUnavailable, lookup_youtube_channel_artwork
    try:
        idea_key = uuid.UUID(request.session["hub_last_idea_key"])
    except (KeyError, TypeError, ValueError):
        idea_key = None
    idea = CollaborationIdea.objects.filter(request_key=idea_key).first() if idea_key else None
    portraits = {}
    first_artwork = ""
    first_source_url = ""
    show_artwork = ""
    show_source_url = ""
    if idea:
        # Repair pitches saved before selected preview artwork was persisted.
        from .collaboration_images import CollaborationImageError, resolve_side_image
        fresh_submission = request.session.get("hub_last_idea") == idea.consented_at.timestamp()
        for side in ("first", "second"):
            if fresh_submission or getattr(idea, f"{side}_portrait"):
                continue
            try:
                saved_image = resolve_side_image(vars(idea), side)
            except CollaborationImageError:
                saved_image = {}
            if saved_image:
                setattr(idea, f"{side}_portrait", saved_image)
                idea.save(update_fields=[f"{side}_portrait"])
        first_artwork = idea.first_portrait.get("url", "") if isinstance(idea.first_portrait, dict) else ""
        show_artwork = idea.second_portrait.get("url", "") if isinstance(idea.second_portrait, dict) else ""
        if idea.first_source == "youtube" and idea.first_youtube_channel_id:
            first_source_url = f"https://www.youtube.com/channel/{idea.first_youtube_channel_id}"
        if idea.second_source == "youtube" and idea.second_youtube_channel_id:
            show_source_url = f"https://www.youtube.com/channel/{idea.second_youtube_channel_id}"
        if idea.first_portrait and idea.first_wikidata_id:
            portraits[idea.first_wikidata_id] = idea.first_portrait
        if idea.second_portrait and idea.second_wikidata_id:
            portraits[idea.second_wikidata_id] = idea.second_portrait
        try:
            missing = [qid for qid in (idea.first_wikidata_id, idea.second_wikidata_id) if qid and qid not in portraits]
            if missing:
                portraits.update(wikidata_portraits(missing))
        except DiscoveryUnavailable:
            pass
        if idea.first_wikidata_id in portraits and not idea.first_portrait:
            idea.first_portrait = portraits[idea.first_wikidata_id]
            idea.save(update_fields=["first_portrait"])
        if idea.second_wikidata_id in portraits and not idea.second_portrait:
            idea.second_portrait = portraits[idea.second_wikidata_id]
            idea.save(update_fields=["second_portrait"])
        if idea.first_source == "spotify" and not first_artwork:
            try:
                exact = next((row for row in search_spotify(idea.first_name, "artist")
                              if row["name"].casefold() == idea.first_name.casefold()), None)
                if exact:
                    first_artwork = (exact.get("image") or {}).get("url", "")
                    first_source_url = exact.get("url", "")
            except (OSError, ValueError, TimeoutError, SpotifyUnavailable):
                pass
        elif idea.first_source == "apple":
            first_source_url = f"https://music.apple.com/search?term={quote(idea.first_name)}"
        elif idea.first_source == "youtube" and idea.first_youtube_channel_id and not first_artwork:
            try:
                first_artwork = lookup_youtube_channel_artwork(idea.first_youtube_channel_id)
                first_source_url = f"https://www.youtube.com/channel/{idea.first_youtube_channel_id}"
            except YouTubeUnavailable:
                pass
        if idea.kind != CollaborationIdea.Kind.PODCAST:
            if idea.second_source == "spotify" and not show_artwork:
                try:
                    exact = next((row for row in search_spotify(idea.second_name, "artist")
                                  if row["name"].casefold() == idea.second_name.casefold()), None)
                    if exact:
                        show_artwork = (exact.get("image") or {}).get("url", "")
                        show_source_url = exact.get("url", "")
                except (OSError, ValueError, TimeoutError, SpotifyUnavailable):
                    pass
            elif idea.second_source == "youtube" and idea.second_youtube_channel_id and not show_artwork:
                try:
                    show_artwork = lookup_youtube_channel_artwork(idea.second_youtube_channel_id)
                    show_source_url = f"https://www.youtube.com/channel/{idea.second_youtube_channel_id}"
                except YouTubeUnavailable:
                    pass
        if idea.kind == CollaborationIdea.Kind.PODCAST:
            try:
                if not show_artwork and idea.is_twitch_stream and idea.twitch_channel_id:
                    show_artwork = lookup_twitch_channel_artwork(idea.twitch_channel_id)
                elif not show_artwork and idea.is_twitch_stream:
                    pass
                elif not show_artwork and idea.is_youtube_show and idea.youtube_channel_id:
                    show_artwork = lookup_youtube_channel_artwork(idea.youtube_channel_id)
                    show_source_url = f"https://www.youtube.com/channel/{idea.youtube_channel_id}"
                elif not show_artwork and idea.is_youtube_show:
                    pass
                elif not show_artwork and idea.show_source == "spotify":
                    exact = next((row for row in search_spotify(idea.second_name, "show")
                                  if row["name"].casefold() == idea.second_name.casefold()), None)
                    if exact:
                        show_artwork = exact.get("artwork", "")
                        show_source_url = exact.get("url", "")
                elif not show_artwork and idea.show_source == "wikidata" and idea.second_wikidata_id:
                    pass
                elif not show_artwork and idea.show_directory_id:
                    show_artwork = lookup_podcast_artwork(idea.show_directory_id)
                elif not show_artwork:
                    exact = next((row for row in search_podcasts(idea.second_name) if row["name"].casefold() == idea.second_name.casefold()), None)
                    show_artwork = exact["artwork"] if exact else ""
            except (OSError, ValueError, TimeoutError, TwitchUnavailable, YouTubeUnavailable, SpotifyUnavailable):
                pass
            if show_artwork and not idea.second_portrait and idea.show_source != "spotify":
                idea.second_portrait = {"url": show_artwork}
                idea.save(update_fields=["second_portrait"])
    share_url = request.build_absolute_uri(reverse("hub:collaboration-share-visit", args=[idea.request_key])) if idea and idea.share_publicly and (idea.public_preview or idea.public_approved) else ""
    from .idea_reasons import REASON_DETAILS
    reason_options = REASON_DETAILS.get(idea.kind, {}) if idea else {}
    reason_labels = [reason_options[key]["label"] for key in (idea.reason_keys or []) if key in reason_options][:2] if idea else []
    return render(request, "hub/collaboration_idea_received.html", {
        "idea": idea,
        "share_url": share_url,
        "first_portrait": (portraits.get(idea.first_wikidata_id) or idea.first_portrait) if idea else None,
        "first_artwork": first_artwork,
        "first_source_url": first_source_url,
        "second_portrait": (portraits.get(idea.second_wikidata_id) or idea.second_portrait) if idea else None,
        "show_artwork": show_artwork,
        "show_source_url": show_source_url,
        "reason_labels": reason_labels,
    })


@require_GET
def collaboration_share_portrait(request, idea_key, side):
    """Serve a saved public portrait to the receipt's canvas without cross-origin taint."""
    from io import BytesIO
    import requests
    from PIL import Image, UnidentifiedImageError
    from .models import CollaborationIdea

    if request.session.get("hub_last_idea_key") != str(idea_key):
        raise Http404
    if side not in {"first", "second"}:
        raise Http404
    idea = get_object_or_404(CollaborationIdea, request_key=idea_key, share_publicly=True)
    if not (idea.public_preview or idea.public_approved):
        raise Http404
    portrait = idea.first_portrait if side == "first" else idea.second_portrait
    url = portrait.get("url", "") if isinstance(portrait, dict) else ""
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    allowed = host in {"thumb.wikimedia.org", "upload.wikimedia.org", "res.cloudinary.com", "static-cdn.jtvnw.net"} or bool(re.fullmatch(r"is\d+-ssl\.mzstatic\.com", host))
    if parsed.scheme != "https" or not allowed:
        raise Http404
    try:
        remote = requests.get(url, headers={"User-Agent": "Kraftaa/1.0 (public collaboration portrait)"}, timeout=(4, 12), allow_redirects=False, stream=True)
        if remote.status_code != 200:
            raise Http404
        image_bytes = bytearray()
        for chunk in remote.iter_content(65536):
            image_bytes.extend(chunk)
            if len(image_bytes) > 4_000_000:
                raise Http404
        image = Image.open(BytesIO(image_bytes))
        if image.width * image.height > 16_000_000:
            raise Http404
        image.verify()
        if image.format not in {"JPEG", "PNG", "WEBP"}:
            raise Http404
    except (requests.RequestException, OSError, UnidentifiedImageError, ValueError):
        raise Http404
    finally:
        if "remote" in locals():
            remote.close()
    response = HttpResponse(bytes(image_bytes), content_type={"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}[image.format])
    response["Cache-Control"] = "private, max-age=3600"
    response["X-Content-Type-Options"] = "nosniff"
    return response


@require_GET
def collaboration_share_visit(request, idea_key):
    """Attribute a public share visit; the board remains anonymous."""
    from django.shortcuts import get_object_or_404
    from django.utils.crypto import salted_hmac
    from .models import CollaborationIdea, CollaborationShareVisit
    from .public_collaborations import pairing_key

    idea = get_object_or_404(CollaborationIdea, request_key=idea_key, share_publicly=True)
    if not (idea.public_preview or idea.public_approved):
        raise Http404
    preview_agents = ("facebookexternalhit", "twitterbot", "whatsapp", "linkedinbot", "slackbot", "discordbot", "telegrambot", "googlebot", "bingbot")
    if not any(agent in request.META.get("HTTP_USER_AGENT", "").lower() for agent in preview_agents):
        if not request.session.session_key:
            request.session.save()
        visitor_hash = salted_hmac("hub.collaboration.share", request.session.session_key).hexdigest()
        CollaborationShareVisit.objects.get_or_create(
            idea=idea, visitor_hash=visitor_hash, day=timezone.localdate(),
        )
    key = pairing_key(idea.kind, idea.first_name, idea.second_name, idea.debate_platform, idea.debate_topic)
    response = redirect(f"{reverse('hub:public-collaboration-ideas')}?focus={key}#pairing-{key}")
    response["Cache-Control"] = "private, no-store"
    return response


@never_cache
@require_GET
def public_collaboration_ideas(request):
    from django.core.paginator import Paginator
    from .models import CollaborationIdeaComment, CollaborationIdeaCommentReaction
    from .public_collaborations import collaboration_board
    from .usage_metrics import increment
    query = " ".join(request.GET.get("q", "").split())[:80]
    focus_key = request.GET.get("focus", "")
    if len(focus_key) != 64 or any(c not in "0123456789abcdef" for c in focus_key):
        focus_key = ""
    idea_page = None
    if focus_key:
        collaborations = collaboration_board(query=query, user=request.user, focus_key=focus_key)
    else:
        collaborations, idea_page = collaboration_board(
            query=query, user=request.user, page_number=request.GET.get("page") or "1"
        )
    comments = []
    comment_page = None
    own_comment = None
    if focus_key and collaborations:
        comment_page = Paginator(
            CollaborationIdeaComment.objects.filter(pairing_key=focus_key, parent__isnull=True, is_visible=True).select_related("user").order_by("-created_at"),
            30,
        ).get_page(request.GET.get("comments_page"))
        comments = list(comment_page.object_list)
        replies = list(CollaborationIdeaComment.objects.filter(
            pairing_key=focus_key, parent_id__in=[comment.id for comment in comments], is_visible=True
        ).select_related("user").order_by("created_at"))
        by_parent = {comment.id: [] for comment in comments}
        for reply in replies:
            by_parent[reply.parent_id].append(reply)
        all_comments = comments + replies
        reaction_totals = dict(CollaborationIdeaCommentReaction.objects.filter(
            comment_id__in=[comment.id for comment in all_comments]
        ).values("comment_id").annotate(total=Count("id")).values_list("comment_id", "total"))
        own_reactions = set()
        if request.user.is_authenticated:
            own_comment = CollaborationIdeaComment.objects.filter(pairing_key=focus_key, parent__isnull=True, user=request.user).first()
            own_reactions = set(CollaborationIdeaCommentReaction.objects.filter(
                comment_id__in=[comment.id for comment in all_comments], user=request.user
            ).values_list("comment_id", flat=True))
        for comment in all_comments:
            comment.display_name = "Kraftaan" if comment.user.is_superuser else comment.user.get_username()
            comment.display_initial = comment.display_name[:1].upper()
            comment.reaction_count = reaction_totals.get(comment.id, 0)
            comment.reacted = comment.id in own_reactions
            if comment.parent_id is None:
                comment.thread_replies = by_parent[comment.id]
    response = render(request, "hub/public_collaboration_ideas.html", {
        "collaborations": collaborations,
        "search_query": query,
        "focus_key": focus_key,
        "idea_page": idea_page,
        "idea_page_range": idea_page.paginator.get_elided_page_range(idea_page.number, on_each_side=1, on_ends=1) if idea_page else (),
        "page_ellipsis": Paginator.ELLIPSIS,
        "comments": comments,
        "comment_page": comment_page,
        "own_comment": own_comment,
    })
    increment("community_ideas_visits")
    return response


@login_required
@require_POST
def public_collaboration_comment(request):
    from django.template.loader import render_to_string
    from .models import CollaborationIdea, CollaborationIdeaComment, CollaborationIdeaCommentReaction

    key = request.POST.get("pairing_key", "")
    if len(key) != 64 or any(c not in "0123456789abcdef" for c in key):
        return HttpResponse(status=400)
    if not CollaborationIdea.objects.filter(pairing_key=key, share_publicly=True).filter(
        Q(public_approved=True) | Q(public_preview=True)
    ).exists():
        return HttpResponse(status=404)
    target = f"{reverse('hub:public-collaboration-ideas')}?{urlencode({'focus': key})}#community-comments"
    wants_json = "application/json" in request.headers.get("Accept", "")
    body = " ".join(request.POST.get("body", "").split())
    if not 3 <= len(body) <= 300:
        if wants_json:
            return JsonResponse({"error": "Write a comment between 3 and 300 characters."}, status=400)
        messages.error(request, "Write a comment between 3 and 300 characters.")
        return redirect(target)
    parent_id = request.POST.get("parent_id", "").strip()
    if parent_id:
        parent = CollaborationIdeaComment.objects.filter(
            id=parent_id, pairing_key=key, parent__isnull=True, is_visible=True
        ).first() if parent_id.isdecimal() else None
        if not parent:
            return HttpResponse(status=400)
        comment = CollaborationIdeaComment.objects.create(user=request.user, pairing_key=key, parent=parent, body=body)
        if not wants_json:
            messages.success(request, "Your reply is on the idea.")
    else:
        comment = CollaborationIdeaComment.objects.filter(user=request.user, pairing_key=key, parent__isnull=True).first()
        if comment and not comment.is_visible:
            if wants_json:
                return JsonResponse({"error": "This comment is hidden and cannot be edited."}, status=403)
            messages.error(request, "This comment is hidden and cannot be edited.")
            return redirect(target)
        if comment:
            comment.body = body
            comment.save(update_fields=["body", "updated_at"])
        else:
            comment = CollaborationIdeaComment.objects.create(user=request.user, pairing_key=key, body=body)
        if not wants_json:
            messages.success(request, "Your comment is on the idea.")
    if wants_json:
        comment.display_name = "Kraftaan" if request.user.is_superuser else request.user.get_username()
        comment.display_initial = comment.display_name[:1].upper()
        comment.reaction_count = CollaborationIdeaCommentReaction.objects.filter(comment=comment).count()
        comment.reacted = comment.reaction_count > 0 and CollaborationIdeaCommentReaction.objects.filter(
            comment=comment, user=request.user
        ).exists()
        return JsonResponse({
            "html": render_to_string("hub/includes/collaboration_comment.html", {
                "comment": comment, "is_reply": bool(comment.parent_id), "focus_key": key,
            }, request=request),
            "comment_id": comment.id,
            "parent_id": comment.parent_id,
            "comment_count": CollaborationIdeaComment.objects.filter(pairing_key=key, is_visible=True).count(),
            "body": comment.body,
        })
    return redirect(target)


@login_required
@require_POST
def public_collaboration_comment_reaction(request):
    from .models import CollaborationIdea, CollaborationIdeaComment, CollaborationIdeaCommentReaction

    key = request.POST.get("pairing_key", "")
    comment_id = request.POST.get("comment_id", "")
    if len(key) != 64 or any(c not in "0123456789abcdef" for c in key) or not comment_id.isdecimal():
        return HttpResponse(status=400)
    if not CollaborationIdea.objects.filter(pairing_key=key, share_publicly=True).filter(
        Q(public_approved=True) | Q(public_preview=True)
    ).exists():
        return HttpResponse(status=404)
    comment = CollaborationIdeaComment.objects.filter(id=comment_id, pairing_key=key, is_visible=True).first()
    if not comment or comment.parent_id and not comment.parent.is_visible:
        return HttpResponse(status=404)
    wants_json = "application/json" in request.headers.get("Accept", "")
    desired_reacted = request.POST.get("desired_reacted") if wants_json else None
    if desired_reacted is not None and desired_reacted not in ("0", "1"):
        return JsonResponse({"error": "Invalid reaction."}, status=400)
    with transaction.atomic():
        reaction = CollaborationIdeaCommentReaction.objects.select_for_update().filter(
            user=request.user, comment=comment
        ).first()
        target = desired_reacted == "1" if desired_reacted is not None else reaction is None
        if target and reaction is None:
            CollaborationIdeaCommentReaction.objects.get_or_create(user=request.user, comment=comment)
        elif not target and reaction is not None:
            reaction.delete()
    if wants_json:
        return JsonResponse({
            "reacted": CollaborationIdeaCommentReaction.objects.filter(user=request.user, comment=comment).exists(),
            "reaction_count": CollaborationIdeaCommentReaction.objects.filter(comment=comment).count(),
        })
    return redirect(f"{reverse('hub:public-collaboration-ideas')}?{urlencode({'focus': key})}#community-comments")


@login_required
@require_POST
def public_collaboration_vote(request):
    from .models import CollaborationIdea, CollaborationIdeaVote

    key = request.POST.get("pairing_key", "")
    choice = request.POST.get("choice", "")
    if choice not in ("up", "down") or len(key) != 64 or any(c not in "0123456789abcdef" for c in key):
        return HttpResponse(status=400)
    if not CollaborationIdea.objects.filter(pairing_key=key, share_publicly=True).filter(
        Q(public_approved=True) | Q(public_preview=True)
    ).exists():
        return HttpResponse(status=404)
    value = CollaborationIdeaVote.Choice.UP if choice == "up" else CollaborationIdeaVote.Choice.DOWN
    wants_json = "application/json" in request.headers.get("Accept", "")
    desired_vote = request.POST.get("desired_vote") if wants_json else None
    if desired_vote is not None and desired_vote not in ("-1", "0", "1"):
        return JsonResponse({"error": "Invalid vote."}, status=400)
    with transaction.atomic():
        vote = CollaborationIdeaVote.objects.select_for_update().filter(user=request.user, pairing_key=key).first()
        target = int(desired_vote) if desired_vote is not None else (0 if vote and vote.choice == value else value)
        if vote and target == 0:
            vote.delete()
        elif vote:
            if vote.choice != target:
                vote.choice = target
                vote.save(update_fields=["choice", "updated_at"])
        elif target:
            CollaborationIdeaVote.objects.create(user=request.user, pairing_key=key, choice=target)
    if wants_json:
        totals = dict(CollaborationIdeaVote.objects.filter(pairing_key=key).values_list("choice").annotate(total=Count("id")))
        member_vote = CollaborationIdeaVote.objects.filter(user=request.user, pairing_key=key).values_list("choice", flat=True).first() or 0
        return JsonResponse({"upvotes": totals.get(1, 0), "downvotes": totals.get(-1, 0), "member_vote": member_vote})
    query = " ".join(request.POST.get("q", "").split())[:80]
    page_number = request.POST.get("page", "")
    focus_key = request.POST.get("focus", "")
    target = reverse("hub:public-collaboration-ideas")
    if focus_key == key:
        return redirect(f"{target}?{urlencode({'focus': key})}")
    params = {}
    if query:
        params["q"] = query
    if page_number.isdecimal() and int(page_number) > 1:
        params["page"] = page_number
    return redirect(f"{target}?{urlencode(params)}#pairing-{key}" if params else f"{target}#pairing-{key}")


@require_GET
def podcast_search(request):
    from .collaboration_images import with_portrait_tokens
    from .podcast_directory import search_podcasts
    from .discovery import search_wikidata_shows
    from .spotify_directory import SpotifyUnavailable, configured, search_spotify
    query = " ".join(request.GET.get("q", "").split())[:80]
    if len(query) < 2:
        return JsonResponse({"results": []})
    source = request.GET.get("source") or "wikidata"
    if source == "spotify":
        if not configured():
            return JsonResponse({"results": [], "error": "Spotify search is being set up. You can enter the show name yourself."}, status=503)
        try:
            return JsonResponse({"results": with_portrait_tokens(search_spotify(query, "show"), "spotify")})
        except SpotifyUnavailable:
            return JsonResponse({"results": [], "error": "Spotify search is unavailable right now. You can enter the show name yourself."}, status=503)
    if source == "wikidata":
        try:
            results = search_wikidata_shows(query)
        except DiscoveryUnavailable:
            results = []
        if not results:
            try:
                results = search_spotify(query, "show")
            except SpotifyUnavailable:
                pass
        return JsonResponse({"results": with_portrait_tokens(results, "wikidata")})
    if source != "apple":
        return JsonResponse({"results": []}, status=400)
    try:
        results = search_podcasts(query)
    except (OSError, ValueError, TimeoutError):
        results = []
    if not results:
        try:
            results = search_spotify(query, "show")
        except SpotifyUnavailable:
            pass
    return JsonResponse({"results": with_portrait_tokens(results, "apple")})


@require_GET
def twitch_search(request):
    from .twitch_directory import TwitchUnavailable, search_twitch_channels
    from .collaboration_images import with_portrait_tokens
    query = " ".join(request.GET.get("q", "").split())[:80]
    if len(query) < 2:
        return JsonResponse({"results": []})
    try:
        return JsonResponse({"results": with_portrait_tokens(search_twitch_channels(query), "twitch")})
    except TwitchUnavailable as error:
        return JsonResponse({"results": [], "error": str(error)}, status=503)


@require_GET
def youtube_search(request):
    from .youtube_directory import YouTubeUnavailable, search_youtube_shows
    from .collaboration_images import with_portrait_tokens

    query = " ".join(request.GET.get("q", "").split())[:80]
    if len(query) < 2:
        return JsonResponse({"results": []})
    try:
        return JsonResponse({"results": with_portrait_tokens(search_youtube_shows(query), "youtube")})
    except YouTubeUnavailable as error:
        return JsonResponse({"results": [], "error": str(error)}, status=503)


@require_GET
def debate_place_search(request):
    query = " ".join(request.GET.get("q", "").split())[:80]
    if len(query) < 2:
        return JsonResponse({"results": []})
    try:
        return JsonResponse({"results": search_debate_places(query)})
    except DiscoveryUnavailable as error:
        return JsonResponse({"results": [], "error": str(error)}, status=503)


@require_GET
def collaboration_search(request):
    from django.core import signing
    from .debate_topics import profession_group
    from .apple_artist_directory import search_apple_artists
    from .spotify_directory import SpotifyUnavailable, search_spotify
    from .youtube_directory import YouTubeUnavailable, search_youtube_channels
    from .collaboration_images import with_portrait_tokens
    query = " ".join(request.GET.get("q", "").split())[:80]
    if len(query) < 2:
        return JsonResponse({"results": []})
    source = request.GET.get("source") or "wikidata"
    brand_search = request.GET.get("category") == "brand"
    if brand_search and source in {"spotify", "apple"}:
        return JsonResponse({"results": []}, status=400)
    if source == "apple":
        try:
            results = search_apple_artists(query)
        except (OSError, ValueError, TimeoutError):
            results = []
        for result in results:
            result["portrait_token"] = signing.dumps({"name": result["name"], "image": result["image"]},
                                                     salt="hub-apple-artist-portrait") if result.get("image") else ""
    elif source == "spotify":
        try:
            results = search_spotify(query, "artist")
        except SpotifyUnavailable:
            results = []
    elif source == "youtube":
        try:
            results = search_youtube_channels(query)
        except YouTubeUnavailable as error:
            return JsonResponse({"results": [], "error": str(error)}, status=503)
    elif source == "wikidata":
        try:
            results = search_collaboration_entities(query)
        except DiscoveryUnavailable:
            results = []
        if not results and not brand_search:
            try:
                results = search_spotify(query, "artist")
            except SpotifyUnavailable:
                pass
    else:
        return JsonResponse({"results": []}, status=400)
    for result in results:
        profession = result.get("profession") or ""
        result["profession_group"] = profession_group(profession)
        result["profession_token"] = signing.dumps({
            "id": result["id"], "name": result["name"], "profession": profession,
        }, salt="hub-collaboration-profession") if profession and result.get("id") else ""
    return JsonResponse({"results": with_portrait_tokens(results, source)})


@require_GET
def brief_talent_search(request):
    query = " ".join(request.GET.get("q", "").split())[:80]
    if len(query) < 2:
        return JsonResponse({"results": []})
    try:
        people = search_people(query, "all")
    except DiscoveryUnavailable as error:
        return JsonResponse({"results": [], "error": str(error)}, status=503)
    return JsonResponse({"results": [{"id": person["id"], "name": person["name"],
                                      "description": person["description"],
                                      "image_url": (person.get("image") or {}).get("url", "")}
                                     for person in people]})

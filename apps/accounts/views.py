import secrets
import requests
from datetime import timedelta
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth import login
from django.contrib.auth.views import LoginView
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.http import FileResponse, HttpResponse, StreamingHttpResponse
from django.core import signing
from django.db import transaction
from django.core.exceptions import ImproperlyConfigured
from django.contrib import messages
from django.shortcuts import redirect, render
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET
from apps.processing.models import Clip
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from apps.credits.models import CreditLedgerEntry
from .forms import MAX_REGISTRATION_SOCIAL_PROFILES, RegistrationForm, RegistrationSocialHandleFormSet
from .models import SocialHandle, TikTokAccount, YouTubeAccount
from .services.youtube import YOUTUBE_SCOPES, decrypt_token, encrypt_token, google_oauth_client_config
from .services import tiktok as tiktok_service


COMMUNITY_DESTINATIONS = {
    "fan": "collab-clash-lab",
    "creator": "hub:creator-profile",
    "brand": "hub:brands",
}


def account_home(user):
    role = getattr(getattr(user, "customer_profile", None), "audience_type", "")
    return reverse(COMMUNITY_DESTINATIONS.get(role, "orders:dashboard"))


class CommunityLoginView(LoginView):
    def get_default_redirect_url(self):
        return account_home(self.request.user)


def register(request):
    next_url = request.POST.get("next", request.GET.get("next", ""))
    if not url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        next_url = ""
    if request.user.is_authenticated:
        return redirect(next_url or account_home(request.user))
    from apps.referrals.services import COOKIE_NAME, attribute_signup, cookie_code
    invitation_code = cookie_code(request)
    registration_data = request.POST.copy() if request.method == "POST" else None
    if registration_data is not None and "referral_code" not in registration_data and invitation_code:
        registration_data["referral_code"] = invitation_code
    role = request.GET.get("role", "")
    initial = {"referral_code": invitation_code}
    if role in COMMUNITY_DESTINATIONS:
        initial["audience_type"] = role
    form = RegistrationForm(registration_data, initial=initial)
    social_formset = RegistrationSocialHandleFormSet(request.POST or None, prefix="social")
    referral_value = form["referral_code"].value()
    referral_invite_applied = bool(referral_value)
    referral_section_open = bool(form["referral_code"].errors)
    social_section_open = request.method == "POST" and (
        any(social_formset.errors)
        or bool(social_formset.non_form_errors())
        or any(social_form.has_changed() for social_form in social_formset.forms)
    )
    if request.method == "POST" and form.is_valid() and social_formset.is_valid():
        with transaction.atomic():
            user = form.save()
            handles = [
                SocialHandle(user=user, platform=item["platform"], handle=item["handle"])
                for item in social_formset.cleaned_data
                if item and not item.get("DELETE") and item.get("platform")
            ]
            SocialHandle.objects.bulk_create(handles)
            CreditLedgerEntry.objects.create(
                user=user,
                entry_type=CreditLedgerEntry.Type.WELCOME,
                amount=4,
                description="Welcome gift · 4 free clip credits",
            )
            if form.cleaned_data.get("referral_code"):
                attribute_signup(user, form.cleaned_data["referral_code"])
        login(request, user)
        request.session["welcome_credits_celebration"] = True
        response = redirect(next_url or account_home(user))
        response.delete_cookie(COOKIE_NAME, samesite="Lax")
        return response
    return render(request, "account/register.html", {
        "form": form,
        "social_formset": social_formset,
        "social_platform_limit": MAX_REGISTRATION_SOCIAL_PROFILES,
        "registration_next": next_url,
        "referral_invite_applied": referral_invite_applied,
        "referral_section_open": referral_section_open,
        "social_section_open": social_section_open,
    })

@login_required
def profile(request):
    return render(request, "account/profile.html", {"platforms": SocialHandle.Platform.choices, "social_handles": request.user.social_handles.all(), "youtube_account": YouTubeAccount.objects.filter(user=request.user).first(), "tiktok_account": TikTokAccount.objects.filter(user=request.user).first()})


@login_required
def tiktok_connect(request):
    try:
        client_key, _, redirect_uri = tiktok_service.credentials()
        tiktok_service.encrypt_token("configuration-check")
        state = secrets.token_urlsafe(32)
        request.session["tiktok_oauth_state"] = state
        next_url = request.GET.get("next", "")
        request.session["tiktok_oauth_next"] = next_url if url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()) else reverse("profile")
        query = urlencode({
            "client_key": client_key,
            "response_type": "code",
            "scope": ",".join(tiktok_service.configured_scopes()),
            "redirect_uri": redirect_uri,
            "state": state,
        })
        return redirect(f"{tiktok_service.AUTHORIZE_URL}?{query}")
    except ImproperlyConfigured as exc:
        messages.error(request, str(exc))
        return redirect("profile")


@login_required
def tiktok_callback(request):
    next_url = request.session.pop("tiktok_oauth_next", reverse("profile"))
    expected_state = request.session.pop("tiktok_oauth_state", "")
    if request.GET.get("error"):
        messages.error(request, "TikTok connection was cancelled or denied.")
        return redirect(next_url)
    if not expected_state or not secrets.compare_digest(expected_state, request.GET.get("state", "")):
        messages.error(request, "TikTok connection could not be verified. Please try connecting again.")
        return redirect(next_url)
    try:
        token_data = tiktok_service.exchange_code(request.GET.get("code", ""))
        token = token_data.get("access_token")
        if not token:
            raise ValueError("TikTok did not return an access token.")
        info = tiktok_service.user_info(token)
        open_id = info.get("open_id") or token_data.get("open_id")
        if not open_id:
            raise ValueError("TikTok did not return the connected account ID.")
        old_account = TikTokAccount.objects.filter(user=request.user).first()
        old_refresh = old_account and tiktok_service.decrypt_token(old_account.refresh_token_encrypted)
        refresh_token = token_data.get("refresh_token") or old_refresh
        if not refresh_token:
            raise ValueError("TikTok did not return a refresh token. Disconnect Kraftaa in TikTok settings, then connect again.")
        now = timezone.now()
        expires = token_data.get("expires_in")
        refresh_expires = token_data.get("refresh_expires_in")
        scopes = token_data.get("scope", "")
        scopes = scopes.split(",") if isinstance(scopes, str) else list(scopes or [])
        account, _ = TikTokAccount.objects.update_or_create(user=request.user, defaults={
            "open_id": open_id,
            "display_name": info.get("display_name", ""),
            "username": info.get("username", ""),
            "avatar_url": info.get("avatar_url", ""),
            "access_token_encrypted": tiktok_service.encrypt_token(token),
            "refresh_token_encrypted": tiktok_service.encrypt_token(refresh_token),
            "access_token_expires_at": now + timedelta(seconds=int(expires)) if expires else None,
            "refresh_token_expires_at": now + timedelta(seconds=int(refresh_expires)) if refresh_expires else None,
            "scopes": scopes or tiktok_service.configured_scopes(),
        })
        handle_value = f"@{info['username']}" if info.get("username") else (info.get("display_name") or open_id)
        SocialHandle.objects.update_or_create(user=request.user, platform=SocialHandle.Platform.TIKTOK, defaults={"handle": handle_value})
        messages.success(request, f"TikTok account {account.display_name or handle_value} connected.")
    except (requests.RequestException, ValueError, ImproperlyConfigured, KeyError) as exc:
        messages.error(request, f"Could not connect TikTok: {exc}")
    return redirect(next_url)


@login_required
def tiktok_disconnect(request):
    if request.method != "POST":
        return redirect("profile")
    account = TikTokAccount.objects.filter(user=request.user).first()
    if account:
        try:
            tiktok_service.revoke(account)
        except (requests.RequestException, ImproperlyConfigured):
            pass
        account.delete()
    messages.success(request, "TikTok was disconnected. Your saved TikTok destination remains available for drafts.")
    return redirect("profile")


@login_required
def tiktok_creator_info(request):
    account = TikTokAccount.objects.filter(user=request.user).first()
    if not account:
        return JsonResponse({"detail": "Connect your TikTok account first."}, status=409)
    try:
        return JsonResponse(tiktok_service.creator_info(account))
    except (requests.RequestException, ValueError, ImproperlyConfigured) as exc:
        return JsonResponse({"detail": str(exc)}, status=502)


@require_GET
def tiktok_media(request):
    """Short-lived public media endpoint so TikTok can pull clips from Kraftaa's verified domain."""
    token = request.GET.get("token", "")
    try:
        payload = signing.loads(token, salt="kraftaa-tiktok-media", max_age=7200)
        clip = get_object_or_404(Clip, pk=payload.get("clip_id"))
    except signing.SignatureExpired:
        return HttpResponse("This temporary video link has expired.", status=410)
    except (signing.BadSignature, TypeError, ValueError):
        return HttpResponse("This temporary video link is invalid.", status=404)

    remote_url = clip.cloudinary_video_url
    if not remote_url and clip.video and clip.video.name:
        try:
            asset = clip.video.open("rb")
        except (OSError, ValueError):
            return HttpResponse("Video is unavailable.", status=404)
        response = FileResponse(asset, content_type="video/mp4")
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response
    if not remote_url:
        return HttpResponse("Video is unavailable.", status=404)
    try:
        upstream = requests.get(remote_url, stream=True, timeout=(15, 120))
        upstream.raise_for_status()
    except requests.RequestException:
        return HttpResponse("Video storage could not be reached.", status=502)

    def content():
        try:
            yield from upstream.iter_content(chunk_size=1024 * 1024)
        finally:
            upstream.close()

    response = StreamingHttpResponse(content(), content_type="video/mp4")
    if upstream.headers.get("Content-Length"):
        response["Content-Length"] = upstream.headers["Content-Length"]
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response


@login_required
def youtube_connect(request):
    try:
        config = google_oauth_client_config()
        # A Fernet key is required before we let the user authorize storage of tokens.
        encrypt_token("configuration-check")
        flow = Flow.from_client_config(config, scopes=YOUTUBE_SCOPES, redirect_uri=settings.YOUTUBE_REDIRECT_URI)
        state = secrets.token_urlsafe(32)
        request.session["youtube_oauth_state"] = state
        next_url = request.GET.get("next", "")
        request.session["youtube_oauth_next"] = next_url if url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()) else reverse("profile")
        authorization_url, _ = flow.authorization_url(access_type="offline", include_granted_scopes="true", prompt="consent", state=state)
        return redirect(authorization_url)
    except ImproperlyConfigured as exc:
        messages.error(request, str(exc))
        return redirect("profile")


@login_required
def youtube_callback(request):
    next_url = request.session.pop("youtube_oauth_next", reverse("profile"))
    expected_state = request.session.pop("youtube_oauth_state", "")
    if request.GET.get("error"):
        messages.error(request, "YouTube connection was cancelled or denied.")
        return redirect(next_url)
    if not expected_state or not secrets.compare_digest(expected_state, request.GET.get("state", "")):
        messages.error(request, "YouTube connection could not be verified. Please try connecting again.")
        return redirect(next_url)
    try:
        flow = Flow.from_client_config(google_oauth_client_config(), scopes=YOUTUBE_SCOPES, state=expected_state, redirect_uri=settings.YOUTUBE_REDIRECT_URI)
        flow.fetch_token(authorization_response=request.build_absolute_uri())
        credentials = flow.credentials
        youtube = build("youtube", "v3", credentials=credentials, cache_discovery=False)
        channels = youtube.channels().list(part="snippet", mine=True).execute().get("items", [])
        if not channels:
            raise ValueError("The selected Google account does not have a YouTube channel.")
        channel = channels[0]
        snippet = channel.get("snippet", {})
        old_account = YouTubeAccount.objects.filter(user=request.user).first()
        refresh_token = credentials.refresh_token or (old_account and decrypt_token(old_account.refresh_token_encrypted))
        if not refresh_token:
            raise ValueError("Google did not return a refresh token. Disconnect this app from your Google Account and connect again.")
        YouTubeAccount.objects.update_or_create(user=request.user, defaults={
            "channel_id": channel["id"],
            "channel_title": snippet.get("title", ""),
            "access_token_encrypted": encrypt_token(credentials.token or ""),
            "refresh_token_encrypted": encrypt_token(refresh_token),
            "token_expiry": credentials.expiry,
            "scopes": list(credentials.scopes or YOUTUBE_SCOPES),
        })
        handle, _ = SocialHandle.objects.get_or_create(user=request.user, platform=SocialHandle.Platform.YOUTUBE, defaults={"handle": snippet.get("title") or channel["id"]})
        if handle.handle != (snippet.get("title") or channel["id"]):
            handle.handle = snippet.get("title") or channel["id"]
            handle.save(update_fields=["handle", "updated_at"])
        messages.success(request, f"YouTube channel {snippet.get('title', '')} connected.")
    except Exception as exc:
        messages.error(request, f"Could not connect YouTube: {exc}")
    return redirect(next_url)


@login_required
def youtube_disconnect(request):
    if request.method != "POST":
        return redirect("profile")
    account = YouTubeAccount.objects.filter(user=request.user).first()
    if account:
        try:
            requests.post("https://oauth2.googleapis.com/revoke", data={"token": decrypt_token(account.refresh_token_encrypted)}, timeout=10)
        except requests.RequestException:
            pass
        account.delete()
    messages.success(request, "YouTube was disconnected. Your saved YouTube destination remains available for drafts.")
    return redirect("profile")

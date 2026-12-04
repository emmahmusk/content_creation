import requests
from django.conf import settings
from django.core import signing
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from apps.accounts.models import TikTokAccount
from apps.accounts.services import tiktok as tiktok_service
from apps.processing.models import PublicationJob

TIKTOK_API = tiktok_service.TIKTOK_API


def _api_data(response):
    try:
        payload = response.json()
    except ValueError as exc:
        raise ValueError(f"TikTok returned an invalid response (HTTP {response.status_code}).") from exc
    error = payload.get("error") or {}
    if not response.ok or error.get("code", "ok") != "ok":
        message = error.get("message") or error.get("code") or f"HTTP {response.status_code}"
        raise ValueError(f"TikTok API error: {message}")
    return payload.get("data", {})


def _media_url(clip):
    base = getattr(settings, "TIKTOK_MEDIA_BASE_URL", "").rstrip("/")
    if not base.startswith("https://"):
        raise ValueError("Set TIKTOK_MEDIA_BASE_URL to Kraftaa's public HTTPS domain, and verify that domain in TikTok URL properties.")
    token = signing.dumps({"clip_id": clip.pk}, salt="kraftaa-tiktok-media", compress=True)
    return f"{base}/accounts/tiktok/media/?token={token}"


def _has_scope(account, scope):
    return scope in (account.scopes or [])


def _utf16_truncate(value, max_units=2200):
    raw = (value or "").encode("utf-16-le")[: max_units * 2]
    if len(raw) % 2:
        raw = raw[:-1]
    while raw:
        try:
            return raw.decode("utf-16-le")
        except UnicodeDecodeError:
            raw = raw[:-2]
    return ""


def _validate_direct_post(job, account, info, payload):
    if not _has_scope(account, "video.publish"):
        raise ValueError("This TikTok account has not granted video.publish. Reconnect after the scope is approved.")
    if payload.get("consent") is not True:
        raise ValueError("Confirm TikTok's posting declaration before publishing.")
    privacy = payload.get("privacy_level")
    if not privacy or privacy not in info.get("privacy_level_options", []):
        raise ValueError("Choose one of the current visibility options returned by TikTok.")
    max_duration = int(info.get("max_video_post_duration_sec") or 0)
    if max_duration and job.clip.duration_seconds > max_duration:
        raise ValueError(f"This clip is {job.clip.duration_seconds:g} seconds, but TikTok currently allows up to {max_duration} seconds for this account.")
    for key in ("allow_comments", "allow_duet", "allow_stitch"):
        if payload.get(key) not in (True, False):
            raise ValueError("Choose the comment, Duet and Stitch settings for this TikTok post.")
    for allow_key, disabled_key in (("allow_comments", "comment_disabled"), ("allow_duet", "duet_disabled"), ("allow_stitch", "stitch_disabled")):
        if info.get(disabled_key) and payload.get(allow_key):
            raise ValueError("This creator's TikTok privacy settings do not allow one of the selected interactions.")
    is_branded = bool(payload.get("brand_content_toggle"))
    is_own_brand = bool(payload.get("brand_organic_toggle"))
    if payload.get("commercial_content") and not (is_branded or is_own_brand):
        raise ValueError("Choose whether this commercial post promotes your own brand, a third party, or both.")
    if is_branded and privacy == "SELF_ONLY":
        raise ValueError("TikTok does not allow branded content to be posted with Only me visibility.")


def start_tiktok_job(job_id):
    """Start the requested TikTok inbox upload or Direct Post, leaving status polling to job retrieval."""
    from django.db import close_old_connections
    close_old_connections()
    job = None
    try:
        job = PublicationJob.objects.select_related("clip", "user", "social_handle").get(pk=job_id)
        account = TikTokAccount.objects.get(user=job.user)
        mode = "inbox" if job.action == PublicationJob.Action.TIKTOK_DRAFT else "direct"
        required_scope = "video.upload" if mode == "inbox" else "video.publish"
        if not _has_scope(account, required_scope):
            raise ValueError(f"This TikTok account has not granted {required_scope}. Reconnect after TikTok approves that scope.")
        token = tiktok_service.access_token(account)
        payload = job.platform_payload or {}
        if mode == "direct":
            info = tiktok_service.creator_info(account)
            _validate_direct_post(job, account, info, payload)
            post_info = {
                "title": _utf16_truncate(payload.get("caption") or payload.get("title") or job.clip.caption),
                "privacy_level": payload["privacy_level"],
                "disable_comment": not payload["allow_comments"],
                "disable_duet": not payload["allow_duet"],
                "disable_stitch": not payload["allow_stitch"],
                "brand_content_toggle": bool(payload.get("brand_content_toggle")),
                "brand_organic_toggle": bool(payload.get("brand_organic_toggle")),
                "is_aigc": bool(payload.get("is_aigc")),
            }
            endpoint = f"{TIKTOK_API}/v2/post/publish/video/init/"
        else:
            post_info = None
            endpoint = f"{TIKTOK_API}/v2/post/publish/inbox/video/init/"

        media_url = _media_url(job.clip)
        init_body = {"source_info": {"source": "PULL_FROM_URL", "video_url": media_url}}
        if post_info is not None:
            init_body["post_info"] = post_info
        response = requests.post(endpoint, json=init_body, headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8"}, timeout=30)
        data = _api_data(response)
        publish_id = data.get("publish_id")
        if not publish_id:
            raise ValueError("TikTok did not return a publish ID for this clip.")
        job.external_id = publish_id
        job.platform_payload = {**payload, "tiktok_mode": mode, "tiktok_publish_id": publish_id, "tiktok_status_checked_at": ""}
        job.save(update_fields=["external_id", "platform_payload", "updated_at"])
    except Exception as exc:
        if job:
            job.status = PublicationJob.Status.FAILED
            job.error = str(exc)[:2000]
            job.save(update_fields=["status", "error", "updated_at"])
    finally:
        close_old_connections()


def refresh_tiktok_job_status(job):
    """Poll TikTok status with a per-job cooldown, and map terminal TikTok states into Kraftaa."""
    if job.social_handle.platform != "tiktok" or job.status != PublicationJob.Status.PUBLISHING:
        return job
    payload = dict(job.platform_payload or {})
    publish_id = payload.get("tiktok_publish_id") or job.external_id
    if not publish_id:
        return job
    checked_at = payload.get("tiktok_status_checked_at")
    if checked_at:
        try:
            parsed_checked_at = parse_datetime(checked_at)
            if parsed_checked_at and (timezone.now() - parsed_checked_at).total_seconds() < 10:
                return job
        except (TypeError, ValueError):
            pass
    account = TikTokAccount.objects.filter(user=job.user).first()
    if not account:
        job.status = PublicationJob.Status.FAILED
        job.error = "TikTok was disconnected before the upload could be checked."
        job.save(update_fields=["status", "error", "updated_at"])
        return job
    try:
        token = tiktok_service.access_token(account)
        response = requests.post(
            f"{TIKTOK_API}/v2/post/publish/status/fetch/",
            json={"publish_id": publish_id},
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8"},
            timeout=20,
        )
        data = _api_data(response)
        payload["tiktok_status_checked_at"] = timezone.now().isoformat()
        payload["tiktok_status"] = data.get("status", "")
        job.platform_payload = payload
        state = data.get("status")
        if state == "FAILED":
            job.status = PublicationJob.Status.FAILED
            job.error = data.get("fail_reason") or "TikTok could not process this post."
        elif state == "SEND_TO_USER_INBOX":
            job.status = PublicationJob.Status.PUBLISHED
            job.error = ""
        elif state == "PUBLISH_COMPLETE":
            job.status = PublicationJob.Status.PUBLISHED
            post_ids = data.get("publicaly_available_post_id") or []
            if post_ids:
                job.external_id = str(post_ids[0])
            job.error = ""
        job.save(update_fields=["status", "error", "external_id", "platform_payload", "updated_at"])
    except (requests.RequestException, ValueError) as exc:
        payload["tiktok_status_checked_at"] = timezone.now().isoformat()
        job.platform_payload = payload
        job.error = str(exc)[:2000]
        job.save(update_fields=["error", "platform_payload", "updated_at"])
    return job

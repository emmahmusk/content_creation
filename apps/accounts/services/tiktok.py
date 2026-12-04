from datetime import timedelta

import requests
from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.utils import timezone

TIKTOK_API = "https://open.tiktokapis.com"
AUTHORIZE_URL = "https://www.tiktok.com/v2/auth/authorize/"
TOKEN_URL = f"{TIKTOK_API}/v2/oauth/token/"
REVOKE_URL = f"{TIKTOK_API}/v2/oauth/revoke/"
DEFAULT_SCOPES = ("user.info.basic", "video.publish", "video.upload")


def configured_scopes():
    values = getattr(settings, "TIKTOK_SCOPES", "")
    scopes = [scope.strip() for scope in values.split(",") if scope.strip()]
    return scopes or list(DEFAULT_SCOPES)


def credentials():
    client_key = getattr(settings, "TIKTOK_CLIENT_KEY", "")
    client_secret = getattr(settings, "TIKTOK_CLIENT_SECRET", "")
    redirect_uri = getattr(settings, "TIKTOK_REDIRECT_URI", "")
    if not all((client_key, client_secret, redirect_uri)):
        raise ImproperlyConfigured("Set TIKTOK_CLIENT_KEY, TIKTOK_CLIENT_SECRET, and TIKTOK_REDIRECT_URI.")
    return client_key, client_secret, redirect_uri


def _cipher():
    key = getattr(settings, "TIKTOK_TOKEN_ENCRYPTION_KEY", "")
    if not key:
        raise ImproperlyConfigured("Set TIKTOK_TOKEN_ENCRYPTION_KEY before connecting TikTok.")
    try:
        return Fernet(key.encode("ascii"))
    except (ValueError, UnicodeEncodeError) as exc:
        raise ImproperlyConfigured("TIKTOK_TOKEN_ENCRYPTION_KEY must be a valid Fernet key.") from exc


def encrypt_token(value):
    return _cipher().encrypt(value.encode("utf-8")).decode("ascii") if value else ""


def decrypt_token(value):
    if not value:
        return ""
    try:
        return _cipher().decrypt(value.encode("ascii")).decode("utf-8")
    except InvalidToken as exc:
        raise ImproperlyConfigured("The saved TikTok token cannot be decrypted. Check TIKTOK_TOKEN_ENCRYPTION_KEY.") from exc


def _response_json(response):
    try:
        body = response.json()
    except ValueError as exc:
        raise ValueError(f"TikTok returned an invalid response (HTTP {response.status_code}).") from exc
    error = body.get("error") or {}
    if not response.ok or error.get("code", "ok") != "ok":
        detail = error.get("message") or error.get("code") or f"HTTP {response.status_code}"
        raise ValueError(f"TikTok API error: {detail}")
    return body.get("data", body)


def exchange_code(code):
    client_key, client_secret, redirect_uri = credentials()
    response = requests.post(TOKEN_URL, data={
        "client_key": client_key,
        "client_secret": client_secret,
        "code": code,
        "grant_type": "authorization_code",
        "redirect_uri": redirect_uri,
    }, headers={"Content-Type": "application/x-www-form-urlencoded"}, timeout=20)
    return _response_json(response)


def _refresh(account):
    client_key, client_secret, _ = credentials()
    refresh_token = decrypt_token(account.refresh_token_encrypted)
    if not refresh_token:
        raise ValueError("TikTok authorization expired. Disconnect and reconnect the account.")
    response = requests.post(TOKEN_URL, data={
        "client_key": client_key,
        "client_secret": client_secret,
        "grant_type": "refresh_token",
        "refresh_token": refresh_token,
    }, headers={"Content-Type": "application/x-www-form-urlencoded"}, timeout=20)
    data = _response_json(response)
    now = timezone.now()
    account.access_token_encrypted = encrypt_token(data["access_token"])
    account.refresh_token_encrypted = encrypt_token(data.get("refresh_token") or refresh_token)
    account.access_token_expires_at = now + timedelta(seconds=int(data.get("expires_in", 86400)))
    if data.get("refresh_expires_in"):
        account.refresh_token_expires_at = now + timedelta(seconds=int(data["refresh_expires_in"]))
    account.scopes = [scope for scope in data.get("scope", "").split(",") if scope] or account.scopes
    account.save(update_fields=["access_token_encrypted", "refresh_token_encrypted", "access_token_expires_at", "refresh_token_expires_at", "scopes", "updated_at"])
    return data["access_token"]


def access_token(account):
    expiry = account.access_token_expires_at
    if expiry and expiry <= timezone.now() + timedelta(minutes=2):
        return _refresh(account)
    return decrypt_token(account.access_token_encrypted)


def user_info(token):
    # These fields are available with user.info.basic; avoid requiring the
    # separate user.info.profile permission just to identify the connection.
    response = requests.get(f"{TIKTOK_API}/v2/user/info/", params={"fields": "open_id,display_name,avatar_url"}, headers={"Authorization": f"Bearer {token}"}, timeout=20)
    return _response_json(response).get("user", {})


def creator_info(account):
    token = access_token(account)
    response = requests.post(
        f"{TIKTOK_API}/v2/post/publish/creator_info/query/",
        json={},
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8"},
        timeout=20,
    )
    return _response_json(response)


def revoke(account):
    client_key, client_secret, _ = credentials()
    token = decrypt_token(account.refresh_token_encrypted) or decrypt_token(account.access_token_encrypted)
    if token:
        requests.post(REVOKE_URL, data={"client_key": client_key, "client_secret": client_secret, "token": token}, headers={"Content-Type": "application/x-www-form-urlencoded"}, timeout=15)

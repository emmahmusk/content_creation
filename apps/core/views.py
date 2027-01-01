import json
import hashlib
import logging
import re
import time
import uuid
from datetime import date
from pathlib import Path, PurePath

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, OuterRef, Subquery
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import urlencode
from django.views.decorators.http import require_GET, require_POST
from django.views.decorators.cache import never_cache
from django.core import signing

from apps.processing.services.cloudinary_media import configured as cloudinary_configured
from .forms import DistributionBriefForm, DistributionPostForm
from .models import (
    CollabArtistSnapshot,
    CollabMemberVote,
    CreatorPartnershipMedia,
    DistributionBrief,
    FanCaptainCampaign,
    FanCaptainChallenge,
    FanCaptainReferral,
)
from .partnership_upload import CHUNK_BYTES, PLAYBACK_TRANSFORMATION, VIDEO_EXTENSIONS
from .youtube import youtube_video_id

logger = logging.getLogger(__name__)

def home(request):
    from apps.hub.public_collaborations import collaboration_board
    today = timezone.localdate()
    return render(request, "home.html", {
        "community_ideas": collaboration_board(user=request.user, preview_limit=3),
        "new_year_2027": date(2027, 1, 1) <= today <= date(2027, 1, 7),
    })


@require_GET
def fans(request):
    return render(request, "community/fans.html")


@require_GET
def video_clipping(request):
    return render(request, "core/video_clipping.html")


def health(request):
    return JsonResponse({"status": "ok"})

def api_docs(request):
    return render(request, "core/api_docs.html")


def _collab_snapshot(sample_dir, slug):
    row = CollabArtistSnapshot.objects.filter(slug=slug).first()
    if row:
        return row.data
    path = sample_dir / f"{slug}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def _artist_image_in_snapshot(snapshot, artist_id):
    if not snapshot:
        return None
    artists = [*(snapshot.get("sampled_artists") or [])]
    catalog_artist = (snapshot.get("catalog") or {}).get("artist")
    if catalog_artist:
        artists.append(catalog_artist)
    for pair in snapshot.get("pairs", []):
        artists.extend(pair.get("artists", []))
    for artist in artists:
        image = artist.get("image")
        image_url = image.get("url") if isinstance(image, dict) else ""
        if artist.get("id") == artist_id and image_url.startswith("https://"):
            return image
    return None


def _collab_artist_portrait(sample_dir, artist_id, portrait_cache, contact):
    """Return a known ID-matched portrait, retrying expired negative lookups."""
    portrait = portrait_cache.get(artist_id)
    if portrait:
        return portrait

    # Reuse a portrait already verified by MusicBrainz ID in the shared overview.
    shared_snapshots = [CollabArtistSnapshot.objects.filter(slug="2026").values_list("data", flat=True).first()]
    overview_path = sample_dir / "2026.json"
    if overview_path.exists():
        try:
            shared_snapshots.append(json.loads(overview_path.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass
    portrait = next((image for shared in shared_snapshots if (image := _artist_image_in_snapshot(shared, artist_id))), None)
    if portrait:
        portrait_cache[artist_id] = portrait
        _write_collab_json(sample_dir / "portrait-cache.json", portrait_cache)
        return portrait

    checked_path = sample_dir / "portrait-checks.json"
    try:
        checked = json.loads(checked_path.read_text(encoding="utf-8")) if checked_path.exists() else {}
    except (OSError, ValueError):
        checked = {}
    checked_at = checked.get(artist_id, 0)
    try:
        if checked_at and timezone.now().timestamp() - float(checked_at) < 7 * 24 * 60 * 60:
            return None
    except (TypeError, ValueError):
        pass

    from .artist_images import ArtistImageClient
    from .collab_lab import MUSICBRAINZ_CONTACT_EMAIL
    import requests
    try:
        portrait = ArtistImageClient(contact or MUSICBRAINZ_CONTACT_EMAIL).portrait(artist_id)
    except (requests.RequestException, ValueError, KeyError):
        portrait = None
    portrait_cache[artist_id] = portrait
    checked[artist_id] = timezone.now().timestamp()
    _write_collab_json(checked_path, checked)
    _write_collab_json(sample_dir / "portrait-cache.json", portrait_cache)
    return portrait


def _write_collab_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    pending = path.with_suffix(path.suffix + ".tmp")
    pending.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    pending.replace(path)


def _collab_poll_key(sample_name, songs):
    recording_ids = sorted(
        song.get("recording_url", "").rstrip("/").rsplit("/", 1)[-1]
        for song in songs
        if song.get("recording_url")
    )
    payload = f"{sample_name}|{'|'.join(recording_ids)}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest(), recording_ids


def _active_fan_captain_challenge():
    return FanCaptainChallenge.objects.filter(is_active=True).order_by("-created_at").first()


def _create_fan_captain_campaign(*, challenge, user, sample_name, snapshot):
    if not challenge or not challenge.is_open:
        return None, False
    catalog = (snapshot or {}).get("catalog") or {}
    artist = catalog.get("artist") or {}
    if not artist.get("id") or not artist.get("name"):
        return None, False
    campaign, created = FanCaptainCampaign.objects.get_or_create(
        challenge=challenge,
        captain=user,
        defaults={
            "artist_id": artist["id"],
            "artist_name": artist["name"][:160],
            "artist_image_url": ((artist.get("image") or {}).get("url") or "")[:1000],
            "sample_name": sample_name,
        },
    )
    return campaign, created


def _record_fan_captain_referral(*, token, user, artist_id):
    if not token or not getattr(user, "is_authenticated", False) or not user.is_active:
        return False
    challenge = _active_fan_captain_challenge()
    if not challenge or not challenge.is_open:
        return False
    try:
        campaign = FanCaptainCampaign.objects.get(token=token, challenge=challenge, artist_id=artist_id)
    except (FanCaptainCampaign.DoesNotExist, ValueError, TypeError):
        return False
    if campaign.captain_id == user.pk:
        return False
    _, created = FanCaptainReferral.objects.get_or_create(
        challenge=challenge,
        artist_id=campaign.artist_id,
        voter=user,
        defaults={"campaign": campaign},
    )
    return created


def _save_collab_favorite(sample_dir, *, user, sample_name, poll_key, recording_id, captain_token=""):
    from .collab_analysis import song_debate
    snapshot = _collab_snapshot(sample_dir, sample_name)
    debate = song_debate(snapshot) if snapshot else None
    songs = debate["spotlight"]["songs"] if debate and debate.get("spotlight") else []
    expected_key, recording_ids = _collab_poll_key(sample_name, songs)
    if poll_key != expected_key or recording_id not in recording_ids:
        return False
    song = next((item for item in songs if item.get("recording_url", "").rstrip("/").rsplit("/", 1)[-1] == recording_id), None)
    lead = debate["spotlight"].get("lead") or {}
    artist = (snapshot.get("catalog") or {}).get("artist") or lead
    if not song or not artist.get("id") or not artist.get("name"):
        return False
    image = artist.get("image") or {}
    collaborators = [item.get("name", "") for item in song.get("collaborators", []) if item.get("name")]
    CollabMemberVote.objects.update_or_create(
        poll_key=poll_key,
        user=user,
        defaults={
            "sample_name": sample_name,
            "artist_id": artist["id"],
            "artist_name": artist["name"][:160],
            "artist_image_url": image.get("url", ""),
            "recording_id": recording_id,
            "recording_title": song.get("title", "Untitled")[:300],
            "collaborator_names": collaborators,
        },
    )
    _record_fan_captain_referral(token=captain_token, user=user, artist_id=artist["id"])
    return True


def collab_clash_lab(request):
    """Serve shareable artist files and member-only Current favorite ballots."""
    from .collab_analysis import song_debate
    from .collab_catalog import catalog_summary
    from .collab_lab import MUSICBRAINZ_CONTACT_EMAIL, MusicBrainzClient
    import requests

    sample_dir = Path(settings.BASE_DIR) / "tmp" / "collab-clash"
    portrait_cache_path = sample_dir / "portrait-cache.json"
    artist_error = ""
    artist_results = []
    artist_query = ""
    try:
        portrait_cache = json.loads(portrait_cache_path.read_text(encoding="utf-8")) if portrait_cache_path.exists() else {}
    except (OSError, ValueError):
        portrait_cache = {}
    if request.method == "GET" and request.GET.get("continue_vote") == "1":
        pending = request.session.pop("pending_collab_favorite", None)
        if not request.user.is_authenticated:
            messages.info(request, "Log in or create a free Kraftaa profile to save your Current favorite.")
            return redirect(f"{reverse('login')}?{urlencode({'next': request.get_full_path()})}")
        if pending and _save_collab_favorite(
            sample_dir,
            user=request.user,
            sample_name=pending.get("sample_name", ""),
            poll_key=pending.get("poll_key", ""),
            recording_id=pending.get("recording_id", ""),
            captain_token=pending.get("captain_token", ""),
        ):
            messages.success(request, "Your Current favorite is saved. Change it any time.")
            params = {"sample": pending["sample_name"]}
            if pending.get("compare"):
                params["compare"] = pending["compare"]
            if pending.get("q"):
                params["q"] = pending["q"]
            if pending.get("captain_token"):
                params["captain"] = pending["captain_token"]
            if str(pending.get("page", "")).isdigit():
                params["page"] = pending["page"]
            return redirect(f"{reverse('collab-clash-lab')}?{urlencode(params)}#matchups")
        messages.warning(request, "That ballot has changed or expired. Please choose your Current favorite again.")
        if pending and re.fullmatch(r"[a-z0-9-]{1,50}", pending.get("sample_name", "")):
            return redirect(f"{reverse('collab-clash-lab')}?{urlencode({'sample': pending['sample_name']})}#matchups")
    if request.method == "POST" and request.POST.get("action") == "start_fan_captain":
        sample_name = request.POST.get("sample", "").strip()
        if not re.fullmatch(r"artist-[a-f0-9-]{36}", sample_name):
            messages.warning(request, "Open an artist file before starting a Fan Captain campaign.")
            return redirect(reverse("collab-clash-lab") + "#artist-catalog")
        if not request.user.is_authenticated:
            next_url = f"{reverse('collab-clash-lab')}?{urlencode({'sample': sample_name, 'start_fan_captain': '1'})}"
            messages.info(request, "Create or log in to a free Kraftaa profile to become a Fan Captain.")
            return redirect(f"{reverse('login')}?{urlencode({'next': next_url})}")
        challenge = _active_fan_captain_challenge()
        snapshot = _collab_snapshot(sample_dir, sample_name)
        if not challenge or not challenge.is_open:
            messages.warning(request, "The Fan Captain challenge is not open right now.")
            return redirect(f"{reverse('collab-clash-lab')}?{urlencode({'sample': sample_name})}#community-artist-leaderboard")
        campaign, _created = _create_fan_captain_campaign(
            challenge=challenge, user=request.user, sample_name=sample_name, snapshot=snapshot
        )
        if not campaign:
            messages.warning(request, "This artist file cannot start a Fan Captain campaign yet.")
            return redirect(f"{reverse('collab-clash-lab')}?{urlencode({'sample': sample_name})}#community-artist-leaderboard")
        if campaign.sample_name != sample_name:
            messages.info(request, f"You already have a Fan Captain link for {campaign.artist_name}; one artist per challenge.")
        else:
            messages.success(request, "Your Fan Captain link is ready. Share it and rally Kraftaa members to pick your artist.")
        return redirect(f"{reverse('collab-clash-lab')}?{urlencode({'sample': campaign.sample_name})}#community-artist-leaderboard")
    if request.method == "POST" and request.POST.get("action") == "vote":
        sample_name = request.POST.get("sample", "").strip()
        if not re.fullmatch(r"[a-z0-9-]{1,50}", sample_name):
            return HttpResponse(status=400)
        vote_snapshot = _collab_snapshot(sample_dir, sample_name)
        vote_debate = song_debate(vote_snapshot) if vote_snapshot else None
        vote_songs = vote_debate["spotlight"]["songs"] if vote_debate and vote_debate.get("spotlight") else []
        poll_key, recording_ids = _collab_poll_key(sample_name, vote_songs)
        recording_id = request.POST.get("recording_id", "").strip()
        if not vote_songs or request.POST.get("poll_key") != poll_key or recording_id not in recording_ids:
            return HttpResponse(status=400)
        params = {"sample": sample_name}
        ballot_query = request.POST.get("q", "").strip()[:80]
        page = request.POST.get("page", "").strip()
        if ballot_query:
            params["q"] = ballot_query
        if page.isdigit():
            params["page"] = page
        compare = request.POST.get("compare", "").strip()
        if re.fullmatch(r"artist-[a-f0-9-]{36}", compare):
            params["compare"] = compare
        captain_token = request.POST.get("captain_token", "").strip()
        if not re.fullmatch(r"[a-f0-9-]{36}", captain_token):
            captain_token = request.session.get("fan_captain_referral_token", "")
        if not request.user.is_authenticated:
            if getattr(request, "session", None) is None:
                return HttpResponse(status=400)
            request.session["pending_collab_favorite"] = {
                "sample_name": sample_name,
                "poll_key": poll_key,
                "recording_id": recording_id,
                "compare": params.get("compare", ""),
                "q": params.get("q", ""),
                "page": params.get("page", ""),
                "captain_token": captain_token,
            }
            messages.info(request, "Log in or create a free account to save your favourite. You’ll come back to this vote.")
            return_url = f"{reverse('collab-clash-lab')}?continue_vote=1"
            return redirect(f"{reverse('login')}?{urlencode({'next': return_url})}")
        if not _save_collab_favorite(
            sample_dir,
            user=request.user,
            sample_name=sample_name,
            poll_key=poll_key,
            recording_id=recording_id,
            captain_token=captain_token,
        ):
            return HttpResponse(status=400)
        messages.success(request, "Your Current favorite is saved. Change it any time.")
        response = redirect(f"{reverse('collab-clash-lab')}?{urlencode(params)}#matchups")
        response["Cache-Control"] = "no-store"
        return response
    if request.method == "POST":
        artist_name = request.POST.get("artist_name", "").strip()
        artist_query = artist_name
        if not 2 <= len(artist_name) <= 80 or any(ord(char) < 32 for char in artist_name):
            artist_error = "Enter an artist name between 2 and 80 characters."
        else:
            try:
                client = MusicBrainzClient(MUSICBRAINZ_CONTACT_EMAIL)
                selected_id = request.POST.get("artist_id", "").strip()
                if selected_id:
                    if not re.fullmatch(r"[a-f0-9-]{36}", selected_id):
                        artist_error = "That artist choice is invalid. Search again."
                        raise ValueError(artist_error)
                    artist_results = client.search_artists(artist_name)
                    candidate = next((item for item in artist_results if item.get("id") == selected_id), None)
                    if candidate is None:
                        artist_error = "That artist was not in the current search results. Search again and choose a listed match."
                        raise ValueError(artist_error)
                    artist = client.artist(selected_id)
                    _collab_artist_portrait(sample_dir, selected_id, portrait_cache, MUSICBRAINZ_CONTACT_EMAIL)
                else:
                    artist_results = client.search_artists(artist_name)
                    if not artist_results:
                        artist_error = f"No MusicBrainz match for “{artist_name}”. Try another spelling, an artist alias, or a shorter name."
                    artist = None
                for rank, candidate in enumerate(artist_results, start=1):
                    candidate["search_rank"] = rank
                    candidate["match_score"] = int(candidate.get("score", 0))
                    identity = [candidate.get("type"), (candidate.get("area") or {}).get("name")]
                    life_span = candidate.get("life-span") or {}
                    years = "–".join(part for part in (life_span.get("begin"), life_span.get("end")) if part)
                    if years:
                        identity.append(years)
                    candidate["identity_line"] = " · ".join(value for value in identity if value) or "Artist entry"
                    candidate["image"] = portrait_cache.get(candidate.get("id"))
                    candidate["image_lookup_checked"] = candidate.get("id") in portrait_cache
                if artist_results and not selected_id:
                    # Resolve only the first few ranked matches on demand. The
                    # persistent cache prevents repeat lookups on later searches.
                    for candidate in artist_results[:3]:
                        artist_id = candidate.get("id")
                        if not artist_id:
                            continue
                        candidate["image"] = _collab_artist_portrait(
                            sample_dir, artist_id, portrait_cache, MUSICBRAINZ_CONTACT_EMAIL
                        )
                        candidate["image_lookup_checked"] = True
                if artist is None:
                    raise StopIteration
                target_name = f"artist-{artist['id']}"
                target = sample_dir / f"{target_name}.json"
                today = timezone.localdate()
                cached = _collab_snapshot(sample_dir, target_name)
                if not cached or cached.get("catalog", {}).get("as_of") != today.isoformat() or cached.get("catalog", {}).get("schema_version") != 3:
                    recordings, recording_count = client.artist_recordings(artist["id"])
                    catalog = catalog_summary(artist, recordings, today, recording_count)
                    if portrait_cache.get(artist["id"]):
                        catalog["artist"]["image"] = portrait_cache[artist["id"]]
                    snapshot = {
                        "year": today.year,
                        "as_of": today.isoformat(),
                        "sampled_artists": [catalog["artist"]],
                        "focus_artist_id": artist["id"],
                        "catalog": catalog,
                    }
                    sample_dir.mkdir(parents=True, exist_ok=True)
                    pending = target.with_suffix(".json.tmp")
                    pending.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")
                    pending.replace(target)
                else:
                    snapshot = cached
                    portrait = portrait_cache.get(artist["id"])
                    if portrait and not snapshot["catalog"]["artist"].get("image"):
                        snapshot["catalog"]["artist"]["image"] = portrait
                        pending = target.with_suffix(".json.tmp")
                        pending.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")
                        pending.replace(target)
                CollabArtistSnapshot.objects.update_or_create(slug=target_name, defaults={"data": snapshot})
                return redirect(f"{reverse('collab-clash-lab')}?sample={target_name}#matchups")
            except StopIteration:
                pass
            except requests.RequestException:
                artist_error = "MusicBrainz did not respond. Try again or open a cached artist file."
            except ValueError as error:
                artist_error = str(error)
            except KeyError:
                artist_error = "MusicBrainz returned incomplete artist data. Try again later."
    sample_name = request.GET.get("sample", str(timezone.localdate().year))
    if not re.fullmatch(r"[a-z0-9-]{1,50}", sample_name):
        return HttpResponse(status=404)
    snapshot = _collab_snapshot(sample_dir, sample_name)
    fan_captain_challenge = _active_fan_captain_challenge()
    referral_token = request.GET.get("captain", "").strip()
    referral_campaign = None
    if fan_captain_challenge and re.fullmatch(r"[a-f0-9-]{36}", referral_token):
        referral_campaign = FanCaptainCampaign.objects.filter(token=referral_token, challenge=fan_captain_challenge).first()
        if referral_campaign:
            request.session["fan_captain_referral_token"] = referral_token
    elif not referral_token:
        referral_token = request.session.get("fan_captain_referral_token", "")
    if request.GET.get("start_fan_captain") == "1" and request.user.is_authenticated and fan_captain_challenge:
        if not fan_captain_challenge.is_open:
            messages.warning(request, "The Fan Captain challenge has closed.")
            return redirect(f"{reverse('collab-clash-lab')}?{urlencode({'sample': sample_name})}#community-artist-leaderboard")
        campaign, _created = _create_fan_captain_campaign(
            challenge=fan_captain_challenge, user=request.user, sample_name=sample_name, snapshot=snapshot
        )
        if campaign and campaign.sample_name != sample_name:
            messages.info(request, f"You already have a Fan Captain link for {campaign.artist_name}; one artist per challenge.")
            sample_name = campaign.sample_name
        elif campaign:
            messages.success(request, "Your Fan Captain link is ready. Share it and rally Kraftaa members to pick your artist.")
        return redirect(f"{reverse('collab-clash-lab')}?{urlencode({'sample': sample_name})}#community-artist-leaderboard")
    if snapshot and snapshot.get("catalog", {}).get("artist"):
        catalog_artist = snapshot["catalog"]["artist"]
        if not catalog_artist.get("image"):
            portrait = _collab_artist_portrait(
                sample_dir,
                catalog_artist.get("id", ""),
                portrait_cache,
                MUSICBRAINZ_CONTACT_EMAIL,
            )
            if portrait:
                catalog_artist["image"] = portrait
                CollabArtistSnapshot.objects.update_or_create(slug=sample_name, defaults={"data": snapshot})
                snapshot_path = sample_dir / f"{sample_name}.json"
                if snapshot_path.exists():
                    _write_collab_json(snapshot_path, snapshot)
    debate = song_debate(snapshot) if snapshot else None
    ballot_songs = debate["spotlight"]["songs"] if debate and debate["spotlight"] else []
    poll_key, _poll_recording_ids = _collab_poll_key(sample_name, ballot_songs)
    vote_totals = {
        row["recording_id"]: row["total"]
        for row in CollabMemberVote.objects.filter(poll_key=poll_key).values("recording_id").annotate(total=Count("id"))
    }
    total_votes = sum(vote_totals.values())
    user_vote = None
    if request.user.is_authenticated:
        user_vote = CollabMemberVote.objects.filter(poll_key=poll_key, user=request.user).values_list("recording_id", flat=True).first()
    ranked_songs = sorted(
        ballot_songs,
        key=lambda song: (-vote_totals.get(song.get("recording_url", "").rstrip("/").rsplit("/", 1)[-1], 0), song.get("title", "").casefold()),
    )
    rank_by_recording = {}
    current_rank = 0
    previous_votes = None
    for position, song in enumerate(ranked_songs, start=1):
        recording_id = song.get("recording_url", "").rstrip("/").rsplit("/", 1)[-1]
        count = vote_totals.get(recording_id, 0)
        if count != previous_votes:
            current_rank = position
            previous_votes = count
        rank_by_recording[recording_id] = current_rank
    pair_titles = {}
    lead = (debate or {}).get("spotlight", {}).get("lead", {})
    for song in ballot_songs:
        for collaborator in song.get("collaborators", []):
            pair_titles[collaborator.get("id")] = pair_titles.get(collaborator.get("id"), 0) + 1
    for song in ballot_songs:
        recording_id = song.get("recording_url", "").rstrip("/").rsplit("/", 1)[-1]
        song["vote_count"] = vote_totals.get(recording_id, 0)
        song["vote_rank"] = rank_by_recording.get(recording_id, 0)
        song["vote_share"] = round(song["vote_count"] * 100 / total_votes) if total_votes >= 10 else None
        song["voted_by_user"] = recording_id == user_vote
        song["recording_id"] = recording_id
        song["share_names"] = " · ".join([lead.get("name", "Artist"), *[artist["name"] for artist in song.get("collaborators", [])]])
        share_partner = sorted(
            song.get("collaborators") or [{}],
            key=lambda artist: (-pair_titles.get(artist.get("id"), 0), artist.get("name", "").casefold()),
        )[0]
        song["shared_title_count"] = pair_titles.get(share_partner.get("id"), 0)
        song["share_partner_name"] = share_partner.get("name", "this artist")
    leaderboard = [song for song in ranked_songs[:3] if song.get("vote_count", 0)]
    ballot_query = ""
    ballot_page = None
    if ballot_songs and debate["spotlight"]["kind"] == "catalog":
        ballot_query = request.GET.get("q", "").strip()[:80]
        matches = [song for song in ballot_songs if ballot_query.casefold() in f"{song['title']} {' '.join(artist['name'] for artist in song['collaborators'])}".casefold()]
        ballot_page = Paginator(matches, 12).get_page(request.GET.get("page", 1))
        ballot_songs = ballot_page.object_list
    compare_name = request.GET.get("compare", "")
    comparison = None
    if compare_name != sample_name and re.fullmatch(r"artist-[a-f0-9-]{36}", compare_name):
        compare_snapshot = _collab_snapshot(sample_dir, compare_name)
        if compare_snapshot:
            comparison = compare_snapshot.get("catalog")
    artist_profiles = []
    for profile_row in CollabArtistSnapshot.objects.filter(slug__startswith="artist-").only("slug", "data"):
        profile = (profile_row.data or {}).get("catalog", {})
        if profile.get("artist", {}).get("name"):
            artist_profiles.append({"sample": profile_row.slug, "name": profile["artist"]["name"]})
    known_samples = {profile["sample"] for profile in artist_profiles}
    for path in sample_dir.glob("artist-*.json") if sample_dir.exists() else ():
        if path.stem in known_samples:
            continue
        profile = json.loads(path.read_text(encoding="utf-8")).get("catalog", {})
        if profile.get("artist", {}).get("name"):
            artist_profiles.append({"sample": path.stem, "name": profile["artist"]["name"]})
    artist_profiles.sort(key=lambda item: item["name"].casefold())
    latest_artist_vote = CollabMemberVote.objects.filter(artist_id=OuterRef("artist_id")).order_by("-updated_at")
    community_artists = list(
        CollabMemberVote.objects.values("artist_id")
        .annotate(
            total_picks=Count("user_id", distinct=True),
            artist_name=Subquery(latest_artist_vote.values("artist_name")[:1]),
            artist_image_url=Subquery(latest_artist_vote.values("artist_image_url")[:1]),
            sample=Subquery(latest_artist_vote.values("sample_name")[:1]),
        )
        .order_by("-total_picks", "artist_id")[:20]
    )
    community_artist_ids = [row["artist_id"] for row in community_artists]
    track_rows = (
        CollabMemberVote.objects.filter(artist_id__in=community_artist_ids)
        .values("artist_id", "recording_id", "recording_title")
        .annotate(pick_count=Count("user_id", distinct=True))
        .order_by("artist_id", "-pick_count", "recording_title")
    )
    top_tracks_by_artist = {}
    top_recordings = set()
    for track in track_rows:
        tracks = top_tracks_by_artist.setdefault(track["artist_id"], [])
        if len(tracks) < 3:
            tracks.append(track)
            top_recordings.add((track["artist_id"], track["recording_id"]))
    collaborator_rows = (
        CollabMemberVote.objects.filter(artist_id__in=community_artist_ids, recording_id__in=[recording_id for _, recording_id in top_recordings])
        .order_by("-updated_at")
        .values("artist_id", "recording_id", "collaborator_names")
    )
    collaborators_by_track = {}
    for row in collaborator_rows:
        collaborators_by_track.setdefault((row["artist_id"], row["recording_id"]), row["collaborator_names"] or [])
    for artist in community_artists:
        artist["image"] = {"url": artist["artist_image_url"]} if artist["artist_image_url"] else None
        artist["top_tracks"] = top_tracks_by_artist.get(artist["artist_id"], [])
        for track in artist["top_tracks"]:
            track["collaborators"] = collaborators_by_track.get((artist["artist_id"], track["recording_id"]), [])
    community_member_picks = CollabMemberVote.objects.values("artist_id", "user_id").distinct().count()
    fan_captain_campaign = None
    fan_captain_leaders = []
    captain_share_url = ""
    if fan_captain_challenge:
        if request.user.is_authenticated:
            fan_captain_campaign = FanCaptainCampaign.objects.filter(
                challenge=fan_captain_challenge, captain=request.user
            ).first()
        captain_referrals = (
            FanCaptainReferral.objects.filter(challenge=fan_captain_challenge)
            .values("campaign_id", "campaign__artist_id", "campaign__artist_name", "campaign__artist_image_url", "campaign__token", "campaign__sample_name", "campaign__created_at")
            .annotate(mobilized=Count("voter_id", distinct=True))
            .order_by("-mobilized", "campaign__created_at", "campaign_id")
        )
        fan_captain_leaders = list(captain_referrals[:3])
        for leader in fan_captain_leaders:
            leader["public_label"] = f"Fan Captain {str(leader['campaign__token'])[:4].upper()}"
        if fan_captain_campaign:
            link_token = fan_captain_campaign.token
            captain_sample = fan_captain_campaign.sample_name
        elif referral_campaign:
            link_token = referral_campaign.token
            captain_sample = referral_campaign.sample_name
        else:
            link_token = referral_token
            captain_sample = sample_name
        if link_token:
            captain_share_url = request.build_absolute_uri(
                f"{reverse('collab-clash-lab')}?{urlencode({'sample': captain_sample, 'captain': link_token})}"
            )
    my_mobilized_count = fan_captain_campaign.referrals.values("voter_id").distinct().count() if fan_captain_campaign else 0
    starter_artists = ["Burna Boy", "Tems", "Black Coffee", "Sauti Sol", "Wizkid"]
    from apps.hub.public_collaborations import collaboration_board
    response = render(request, "core/collab_clash_lab.html", {
        "community_ideas": collaboration_board(user=request.user, preview_limit=3),
        "snapshot": snapshot,
        "debate": debate,
        "artist_error": artist_error,
        "artist_results": artist_results,
        "artist_query": artist_query,
        "artist_profiles": artist_profiles,
        "community_artists": community_artists,
        "community_member_picks": community_member_picks,
        "starter_artists": starter_artists,
        "is_authenticated": request.user.is_authenticated,
        "sample_name": sample_name,
        "comparison": comparison,
        "compare_name": compare_name if comparison else "",
        "ballot_query": ballot_query,
        "ballot_page": ballot_page,
        "ballot_songs": ballot_songs,
        "poll_key": poll_key,
        "total_votes": total_votes,
        "leaderboard": leaderboard,
        "poll_has_percentages": total_votes >= 10,
        "user_vote_id": user_vote or "",
        "fan_captain_challenge": fan_captain_challenge,
        "fan_captain_is_open": fan_captain_challenge.is_open if fan_captain_challenge else False,
        "fan_captain_campaign": fan_captain_campaign,
        "fan_captain_leaders": fan_captain_leaders,
        "captain_share_url": captain_share_url,
        "my_mobilized_count": my_mobilized_count,
        "captain_referral_token": referral_token,
    })
    if request.GET or request.user.is_authenticated or request.META.get("REMOTE_ADDR") in {"127.0.0.1", "::1"}:
        response["X-Robots-Tag"] = "noindex, nofollow"
    response["Cache-Control"] = "no-store"
    return response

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
        "/admin", "/creators-brands/admin/", "/accounts/profile/", "/orders/", "/credits/wallet/",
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


def llms_txt(request):
    """Describe Kraftaa's public pages for assistants that consume llms.txt."""
    body = f"""# Kraftaa

> Kraftaa brings fans, creators and brands together around ideas, introductions and video stories. Its motto is “Resonance over virality.”

Fans can propose artist pairings, show guests, debates, celebrity matchups and brand–creator ideas. Other members can view and back public proposals. These are suggestions, not confirmed collaborations or events. Kraftaa reviews promising pitches and may explore connecting the parties involved. Brands can submit campaign briefs; creators can present their work and discuss scope, fees, deliverables and usage rights. A separate AI-assisted clipping workflow helps people review candidate moments in long recordings and export chosen short clips. Kraftaa does not promise views, audience growth, or income.

## Public pages
- [Home]({settings.KRAFTAA_PUBLIC_BASE_URL}/): Overview of community ideas, creator–brand connections and video clipping.
- [Community pitches]({settings.KRAFTAA_PUBLIC_BASE_URL}{reverse('hub:public-collaboration-ideas')}): Public, member-suggested collaborations and matchups with member backing.
- [Suggest an idea]({settings.KRAFTAA_PUBLIC_BASE_URL}{reverse('hub:collaboration-idea')}): Propose an artist pairing, show guest, debate, celebrity fight or brand–creator idea.
- [For fans]({settings.KRAFTAA_PUBLIC_BASE_URL}{reverse('fans')}): Meet the Kraftaans and suggest what should happen next.
- [Video clipping]({settings.KRAFTAA_PUBLIC_BASE_URL}{reverse('video-clipping')}): Review and export short clips from recordings.
- [Fan Room]({settings.KRAFTAA_PUBLIC_BASE_URL}{reverse('collab-clash-lab')}): Explore artists and what members are backing.
- [Creator and Brand Hub]({settings.KRAFTAA_PUBLIC_BASE_URL}{reverse('hub:home')}): How introductions, briefs and agreed terms work.
- [For creators]({settings.KRAFTAA_PUBLIC_BASE_URL}{reverse('hub:creators')}): Creator profiles and brand opportunities.
- [For brands]({settings.KRAFTAA_PUBLIC_BASE_URL}{reverse('hub:brands')}): Campaign briefs and creator matching.
- [Explore talent]({settings.KRAFTAA_PUBLIC_BASE_URL}{reverse('hub:artist-opportunities')}): Search artists and creators.
- [Regulatory guide for Nigerian businesses]({settings.KRAFTAA_PUBLIC_BASE_URL}{reverse('hub:regulatory-guide')}): A source-linked starting map of regulators, rules and licensing routes; verify current requirements with regulators.
- [Referral partners and Fan Scouts]({settings.KRAFTAA_PUBLIC_BASE_URL}{reverse('referrals:home')}): Programme terms and eligibility.
- [Video clipping plans]({settings.KRAFTAA_PUBLIC_BASE_URL}{reverse('credits:pricing')}): Clip credit plans.
- [The mind behind Kraftaa]({settings.KRAFTAA_PUBLIC_BASE_URL}{reverse('about-kraftaa')}): Founder vision and the belief in clear commitments.
- [Creator partnerships]({settings.KRAFTAA_PUBLIC_BASE_URL}{reverse('creator-partnerships')}): Partnership routes for creators.
- [Privacy]({settings.KRAFTAA_PUBLIC_BASE_URL}{reverse('privacy-policy')}): Privacy practices.
- [Terms]({settings.KRAFTAA_PUBLIC_BASE_URL}{reverse('terms-of-service')}): Service terms.
- [Sitemap]({settings.KRAFTAA_PUBLIC_BASE_URL}/sitemap.xml): Indexable public pages.

## Contact
For support or business enquiries, email {settings.KRAFTAA_SUPPORT_EMAIL}.
"""
    return HttpResponse(body, content_type="text/plain; charset=utf-8")


def sitemap_xml(request):
    urls = (
        "/",
        reverse("fans"),
        reverse("video-clipping"),
        reverse("credits:pricing"),
        reverse("api-docs"),
        reverse("about-kraftaa"),
        reverse("privacy-policy"),
        reverse("terms-of-service"),
        reverse("creator-partnerships"),
        reverse("referrals:home"),
        reverse("hub:public-collaboration-ideas"),
        reverse("hub:collaboration-idea"),
        reverse("collab-clash-lab"),
        reverse("hub:home"),
        reverse("hub:creators"),
        reverse("hub:brands"),
        reverse("hub:artist-opportunities"),
        reverse("hub:regulatory-guide"),
        reverse("hub:partnership-agreement"),
        reverse("hub:partners"),
    )
    if settings.KRAFTAA_SUPPORT_VISIBLE:
        urls += (reverse("hub:support"),)
    entries = "".join(
        f"<url><loc>{settings.KRAFTAA_PUBLIC_BASE_URL}{path}</loc></url>"
        for path in urls
    )
    return HttpResponse(
        f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{entries}</urlset>',
        content_type="application/xml; charset=utf-8",
    )

"""Public, consented collaboration suggestions grouped by pairing."""
import re
from urllib.parse import urlsplit, urlunsplit

from django.db.models import Case, CharField, Count, Max, Q, Value, When
from django.db.models.functions import Cast, Concat, Lower, Trim
from django.core.cache import caches

from .idea_reasons import REASON_DETAILS
from .debate_topics import CURATED_LABELS
from .models import CollaborationIdea, CollaborationIdeaComment, CollaborationIdeaVote
from .pairing_keys import pairing_key
from .discovery import wikidata_portraits  # retained for existing tests; never called on board requests


def portrait_display_url(image):
    """Request a card-sized image from known image CDNs; keep the saved URL intact."""
    original = image.get("url", "") if isinstance(image, dict) else ""
    if not original:
        return ""
    parsed = urlsplit(original)
    host = (parsed.hostname or "").lower()
    path = parsed.path
    if host.endswith(".cloudinary.com") and re.search(r"/image/upload/v\d+/", path):
        path = path.replace("/image/upload/", "/image/upload/f_auto,q_auto,w_240,h_240,c_limit/", 1)
    elif host == "thumb.wikimedia.org":
        path = re.sub(r"/\d+px-([^/]+\.(?:jpe?g|png|webp))$", r"/240px-\1", path, flags=re.IGNORECASE)
    elif host == "upload.wikimedia.org":
        match = re.fullmatch(r"/wikipedia/commons/([0-9a-f])/([0-9a-f]{2})/([^/]+\.(?:jpe?g|png|webp))", path, re.IGNORECASE)
        if match:
            path = f"/wikipedia/commons/thumb/{match.group(1)}/{match.group(2)}/{match.group(3)}/240px-{match.group(3)}"
            parsed = parsed._replace(netloc="thumb.wikimedia.org")
    elif host.endswith(".mzstatic.com"):
        path = re.sub(r"/\d+x\d+bb\.(jpe?g|png|webp)$", r"/240x240bb.\1", path, flags=re.IGNORECASE)
    return urlunsplit(parsed._replace(path=path))


def existing_public_pairing_key(kind, first_name, second_name, debate_platform="", debate_topic=""):
    """Find a board-visible pairing without exposing private suggestions."""
    wanted = pairing_key(kind, first_name, second_name, debate_platform, debate_topic)
    suggestions = CollaborationIdea.objects.filter(kind=kind, share_publicly=True).filter(
        Q(public_approved=True) | Q(public_preview=True)
    )
    if kind == CollaborationIdea.Kind.DEBATE:
        suggestions = suggestions.filter(Q(public_approved=True) | Q(debate_topic="") | Q(debate_topic__in=CURATED_LABELS))
    return wanted if suggestions.filter(pairing_key=wanted).exists() else ""


def _public_cards(limit=None, focus_key=""):
    groups = {}
    suggestions = CollaborationIdea.objects.filter(share_publicly=True).filter(
        Q(public_approved=True) | Q(public_preview=True)
    )
    if focus_key:
        suggestions = suggestions.filter(pairing_key=focus_key)
    elif limit is not None:
        supporter = Case(
            When(submitted_by_id__isnull=False, then=Concat(Value("u:"), Cast("submitted_by_id", CharField()))),
            default=Concat(Value("e:"), Lower(Trim("email"))),
            output_field=CharField(),
        )
        top_keys = list(suggestions.values("pairing_key").annotate(
            supporter_count=Count(supporter, distinct=True), latest_at=Max("created_at")
        ).order_by("-supporter_count", "-latest_at").values_list("pairing_key", flat=True)[:limit])
        suggestions = suggestions.filter(pairing_key__in=top_keys)
    suggestions = suggestions.order_by("-created_at").values(
        "kind", "first_name", "second_name", "first_wikidata_id", "second_wikidata_id", "first_profession", "second_profession", "first_portrait", "second_portrait", "first_source", "second_source", "show_source", "show_directory_id", "debate_platform", "debate_topic",
        "idea", "idea_detail", "reason_keys", "public_approved", "submitted_by_id", "email", "created_at", "pairing_key",
    )
    for suggestion in suggestions.iterator():
        first = " ".join(suggestion["first_name"].split())
        second = " ".join(suggestion["second_name"].split())
        sides = [(first, suggestion["first_wikidata_id"], suggestion["first_portrait"], suggestion["first_profession"], suggestion["first_source"]),
                 (second, suggestion["second_wikidata_id"], suggestion["second_portrait"], suggestion["second_profession"], suggestion["show_source"] if suggestion["kind"] == CollaborationIdea.Kind.PODCAST else suggestion["second_source"])]
        if suggestion["kind"] not in (CollaborationIdea.Kind.BRAND, CollaborationIdea.Kind.PODCAST):
            sides.sort(key=lambda side: side[0].casefold())
        venue = " ".join(suggestion["debate_platform"].split()) if suggestion["kind"] == CollaborationIdea.Kind.DEBATE else ""
        topic = " ".join(suggestion["debate_topic"].split()) if suggestion["kind"] == CollaborationIdea.Kind.DEBATE else ""
        key = (suggestion["kind"], sides[0][0].casefold(), sides[1][0].casefold(), venue.casefold(), topic.casefold())
        if key not in groups:
            groups[key] = {
                "kind": suggestion["kind"], "first_name": sides[0][0], "second_name": sides[1][0],
                "first_id": sides[0][1], "second_id": sides[1][1], "debate_platform": venue,
                "first_profession": sides[0][3], "second_profession": sides[1][3],
                "debate_topic": topic if suggestion["public_approved"] or topic in CURATED_LABELS else "",
                "key": suggestion["pairing_key"],
                "topic_pending": bool(topic and topic not in CURATED_LABELS and not suggestion["public_approved"]),
                "first_image": sides[0][2], "second_image": sides[1][2],
                "first_source": sides[0][4], "second_source": sides[1][4],
                "show_directory_id": suggestion["show_directory_id"],
                "idea": "", "reasons": [], "has_pending_detail": False, "approved": False,
                "latest": suggestion["created_at"], "supporters": set(),
            }
        group = groups[key]
        if suggestion["public_approved"] and topic:
            group["debate_topic"] = topic
            group["topic_pending"] = False
        if not group["first_id"] and sides[0][1]:
            group["first_id"] = sides[0][1]
        if not group["second_id"] and sides[1][1]:
            group["second_id"] = sides[1][1]
        if not group["first_image"] and sides[0][2]:
            group["first_image"] = sides[0][2]
        if not group["second_image"] and sides[1][2]:
            group["second_image"] = sides[1][2]
        if not group["first_source"] and sides[0][4]:
            group["first_source"] = sides[0][4]
        if not group["second_source"] and sides[1][4]:
            group["second_source"] = sides[1][4]
        if not group["first_profession"] and sides[0][3]:
            group["first_profession"] = sides[0][3]
        if not group["second_profession"] and sides[1][3]:
            group["second_profession"] = sides[1][3]
        if not group["show_directory_id"] and suggestion["show_directory_id"]:
            group["show_directory_id"] = suggestion["show_directory_id"]
        reason_keys = suggestion["reason_keys"] if isinstance(suggestion["reason_keys"], list) else []
        reason_options = REASON_DETAILS.get(suggestion["kind"], {})
        reasons = [reason_options[key] for key in reason_keys if key in reason_options][:2]
        if reasons and not group["reasons"]:
            group["reasons"] = reasons
        if suggestion["idea_detail"] and not suggestion["public_approved"]:
            group["has_pending_detail"] = True
        if suggestion["public_approved"] and not group["approved"]:
            group["idea"] = suggestion["idea_detail"] if reasons else suggestion["idea"]
            if reasons:
                group["reasons"] = reasons
            group["approved"] = True
        supporter = ("user", suggestion["submitted_by_id"]) if suggestion["submitted_by_id"] else ("email", suggestion["email"].strip().casefold())
        group["supporters"].add(supporter)
    cards = sorted(groups.values(), key=lambda group: (len(group["supporters"]), group["latest"]), reverse=True)
    for card in cards:
        card["count"] = len(card.pop("supporters"))
    return cards[:limit] if limit is not None else cards


def pairing_vote_totals(keys):
    totals = {key: {1: 0, -1: 0} for key in keys}
    for row in CollaborationIdeaVote.objects.filter(pairing_key__in=keys).values("pairing_key", "choice").annotate(total=Count("id")):
        totals[row["pairing_key"]][row["choice"]] = row["total"]
    return totals


def pairing_comment_totals(keys):
    return dict(CollaborationIdeaComment.objects.filter(pairing_key__in=keys, is_visible=True)
                .values("pairing_key").annotate(total=Count("id")).values_list("pairing_key", "total"))


def collaboration_board(limit=24, query="", user=None, include_portraits=True, focus_key="", preview_limit=None, page_number=None, page_size=12):
    query = " ".join(query.split()).casefold()
    if not query and not focus_key and (limit == 24 or page_number is not None):
        cache_key = "cards-v3-all" if page_number is not None else "cards-v3"
        cards = caches["public_board"].get(cache_key)
        if cards is None:
            cards = _public_cards(limit=None if page_number is not None else 24)
            caches["public_board"].set(cache_key, cards, 300)
    else:
        cards = _public_cards(limit=None if query or page_number is not None else limit, focus_key=focus_key)
    if query:
        cards = [card for card in cards if query in " ".join((
            card["first_name"], card["second_name"], card["first_profession"], card["second_profession"], card["debate_platform"], card["debate_topic"], CollaborationIdea.Kind(card["kind"]).label,
            card["idea"] if card["approved"] else "",
            *(reason["label"] for reason in card["reasons"]),
        )).casefold()]
    page = None
    if page_number is not None:
        from django.core.paginator import Paginator
        page = Paginator(cards, page_size).get_page(page_number)
        cards = list(page.object_list)
    elif limit is not None:
        cards = cards[:limit]
    if preview_limit is not None:
        cards = cards[:preview_limit]
    cards = [dict(card) for card in cards]
    keys = [card["key"] for card in cards]
    totals = pairing_vote_totals(keys)
    comment_totals = pairing_comment_totals(keys)
    own_votes = {}
    if user is not None and user.is_authenticated:
        own_votes = dict(CollaborationIdeaVote.objects.filter(user=user, pairing_key__in=keys).values_list("pairing_key", "choice"))
    for card in cards:
        card["upvotes"] = totals[card["key"]][1]
        card["downvotes"] = totals[card["key"]][-1]
        card["member_vote"] = own_votes.get(card["key"], 0)
        card["comment_count"] = comment_totals.get(card["key"], 0)
        card["representative_images"] = not card["first_image"] or not card["second_image"]
        card["first_display_url"] = portrait_display_url(card["first_image"])
        card["second_display_url"] = portrait_display_url(card["second_image"])
    return (cards, page) if page_number is not None else cards

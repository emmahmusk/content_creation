"""Public, consented collaboration suggestions grouped by pairing."""
from hashlib import sha256
from django.db.models import Count, Q

from .discovery import DiscoveryUnavailable, wikidata_portraits
from .idea_reasons import REASON_DETAILS
from .debate_topics import CURATED_LABELS
from .models import CollaborationIdea, CollaborationIdeaVote
from .podcast_directory import lookup_podcast_artwork


def pairing_key(kind, first_name, second_name, debate_platform="", debate_topic=""):
    sides = [" ".join(name.split()).casefold() for name in (first_name, second_name)]
    if kind not in (CollaborationIdea.Kind.BRAND, CollaborationIdea.Kind.PODCAST):
        sides.sort()
    parts = (kind, *sides)
    if kind == CollaborationIdea.Kind.DEBATE and debate_platform:
        parts = (*parts, " ".join(debate_platform.split()).casefold())
    if kind == CollaborationIdea.Kind.DEBATE and debate_topic:
        parts = (*parts, " ".join(debate_topic.split()).casefold())
    return sha256("\x1f".join(parts).encode("utf-8")).hexdigest()


def existing_public_pairing_key(kind, first_name, second_name, debate_platform="", debate_topic=""):
    """Find a board-visible pairing without exposing private suggestions."""
    wanted = pairing_key(kind, first_name, second_name, debate_platform, debate_topic)
    suggestions = CollaborationIdea.objects.filter(kind=kind, share_publicly=True).filter(
        Q(public_approved=True) | Q(public_preview=True)
    )
    if kind == CollaborationIdea.Kind.DEBATE:
        suggestions = suggestions.filter(Q(public_approved=True) | Q(debate_topic="") | Q(debate_topic__in=CURATED_LABELS))
    suggestions = suggestions.values_list("first_name", "second_name", "debate_platform", "debate_topic")
    for first, second, stage, topic in suggestions.iterator():
        if pairing_key(kind, first, second, stage, topic) == wanted:
            return wanted
    return ""


def collaboration_board(limit=24, query="", user=None, include_portraits=True, focus_key=""):
    groups = {}
    suggestions = CollaborationIdea.objects.filter(share_publicly=True).filter(
        Q(public_approved=True) | Q(public_preview=True)
    ).order_by("-created_at").values(
        "kind", "first_name", "second_name", "first_wikidata_id", "second_wikidata_id", "first_profession", "second_profession", "first_portrait", "second_portrait", "show_directory_id", "debate_platform", "debate_topic",
        "idea", "idea_detail", "reason_keys", "public_approved", "submitted_by_id", "email", "created_at",
    )
    for suggestion in suggestions.iterator():
        first = " ".join(suggestion["first_name"].split())
        second = " ".join(suggestion["second_name"].split())
        sides = [(first, suggestion["first_wikidata_id"], suggestion["first_portrait"], suggestion["first_profession"]),
                 (second, suggestion["second_wikidata_id"], suggestion["second_portrait"], suggestion["second_profession"])]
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
                "topic_key": topic,
                "topic_pending": bool(topic and topic not in CURATED_LABELS and not suggestion["public_approved"]),
                "first_image": sides[0][2], "second_image": sides[1][2],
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
    if focus_key:
        cards = [card for card in cards if pairing_key(card["kind"], card["first_name"], card["second_name"], card["debate_platform"], card["topic_key"]) == focus_key]
    query = " ".join(query.split()).casefold()
    if query:
        cards = [card for card in cards if query in " ".join((
            card["first_name"], card["second_name"], card["first_profession"], card["second_profession"], card["debate_platform"], card["debate_topic"], CollaborationIdea.Kind(card["kind"]).label,
            card["idea"] if card["approved"] else "",
            *(reason["label"] for reason in card["reasons"]),
        )).casefold()]
    if limit is not None:
        cards = cards[:limit]
    portraits = {}
    if include_portraits:
        missing_ids = [qid for card in cards for qid, image in ((card["first_id"], card["first_image"]),
                       (card["second_id"], card["second_image"])) if qid and not image]
        try:
            if missing_ids:
                portraits = wikidata_portraits(missing_ids)
        except DiscoveryUnavailable:
            pass
        for qid, image in portraits.items():
            CollaborationIdea.objects.filter(first_wikidata_id=qid, first_portrait={}).update(first_portrait=image)
            CollaborationIdea.objects.filter(second_wikidata_id=qid, second_portrait={}).update(second_portrait=image)
        for card in cards:
            if card["kind"] == CollaborationIdea.Kind.PODCAST and not card["second_image"] and card["show_directory_id"]:
                try:
                    artwork = lookup_podcast_artwork(card["show_directory_id"])
                except (OSError, ValueError, TimeoutError):
                    artwork = ""
                if artwork:
                    card["second_image"] = {"url": artwork}
                    CollaborationIdea.objects.filter(show_directory_id=card["show_directory_id"], second_portrait={}).update(second_portrait=card["second_image"])
    keys = [pairing_key(card["kind"], card["first_name"], card["second_name"], card["debate_platform"], card["topic_key"]) for card in cards]
    totals = {key: {1: 0, -1: 0} for key in keys}
    for row in CollaborationIdeaVote.objects.filter(pairing_key__in=keys).values("pairing_key", "choice").annotate(total=Count("id")):
        totals[row["pairing_key"]][row["choice"]] = row["total"]
    own_votes = {}
    if user is not None and user.is_authenticated:
        own_votes = dict(CollaborationIdeaVote.objects.filter(user=user, pairing_key__in=keys).values_list("pairing_key", "choice"))
    for card in cards:
        card["key"] = pairing_key(card["kind"], card["first_name"], card["second_name"], card["debate_platform"], card["topic_key"])
        card.pop("topic_key", None)
        card["count"] = len(card.pop("supporters"))
        card["upvotes"] = totals[card["key"]][1]
        card["downvotes"] = totals[card["key"]][-1]
        card["member_vote"] = own_votes.get(card["key"], 0)
        card["first_image"] = card["first_image"] or portraits.get(card["first_id"])
        card["second_image"] = card["second_image"] or portraits.get(card["second_id"])
        card["representative_images"] = not card["first_image"] or not card["second_image"]
    return cards

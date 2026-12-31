import uuid
from datetime import date
from urllib.parse import urlsplit

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from .pairing_keys import pairing_key as make_pairing_key


class Industry(models.TextChoices):
    AUTOMOBILE = "automobile", "Automobile & mobility"
    FMCG = "fmcg", "FMCG & household goods"
    BEAUTY = "beauty", "Beauty & personal care"
    FASHION = "fashion", "Fashion & lifestyle"
    FOOD = "food", "Food & beverage"
    TECHNOLOGY = "technology", "Technology & gadgets"
    FINANCE = "finance", "Finance & business"
    ENTERTAINMENT = "entertainment", "Entertainment & music"
    EDUCATION = "education", "Education & learning"
    HEALTH = "health", "Health & fitness"
    TRAVEL = "travel", "Travel & hospitality"
    PROPERTY = "property", "Property & home"
    GAMING = "gaming", "Gaming & esports"
    SOCIAL = "social", "Community & social impact"


def validate_interests(value):
    if not isinstance(value, list) or not value or any(item not in Industry.values for item in value) or len(value) != len(set(value)):
        raise ValidationError("Choose one or more distinct interests from the available categories.")


def launch_snapshot_date():
    return date(2026, 12, 6)


class HubSettings(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    brands_onboarded = models.PositiveIntegerField(default=70)
    creators_onboarded = models.PositiveIntegerField(default=150)
    users_count = models.PositiveIntegerField(default=220)
    brand_goal = models.PositiveIntegerField(default=10000)
    creator_goal = models.PositiveIntegerField(default=200)
    snapshot_date = models.DateField(default=launch_snapshot_date, help_text="Date of the supplied onboarding figures; update when these figures are reviewed.")
    donation_url = models.URLField(
        max_length=500,
        default="https://www.oncrowdr.com/explore/c/help-kraftaa-setup-the-best-technology-for-creators",
    )

    class Meta:
        verbose_name = "Hub community and support settings"
        verbose_name_plural = "Hub community and support settings"

    def clean(self):
        parsed = urlsplit(self.donation_url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            raise ValidationError({"donation_url": "Use a secure HTTPS checkout URL without embedded credentials."})

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    def __str__(self):
        return "Community figures and supporter checkout"


class ArtistOpportunity(models.Model):
    """An admin-curated artist prospect for creator and brand conversations."""
    name = models.CharField(max_length=160)
    image_url = models.URLField(max_length=1000, blank=True, help_text="HTTPS image URL. Use the direct Cloudinary upload control for uploads. Only use images you have permission to publish.")
    profile_url = models.URLField(max_length=1000, blank=True, help_text="Optional official artist or Spotify profile link.")
    category = models.CharField(max_length=100, blank=True, help_text="For example: Afrobeats, film, gaming, fashion.")
    summary = models.CharField(max_length=240, blank=True, help_text="A short audience or collaboration note for brands.")
    is_published = models.BooleanField(default=True)
    display_order = models.PositiveSmallIntegerField(default=100)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["display_order", "name"]
        verbose_name = "Artist opportunity"
        verbose_name_plural = "Artist opportunities"

    def clean(self):
        from urllib.parse import urlsplit
        from django.core.exceptions import ValidationError
        for field in ("image_url", "profile_url"):
            value = getattr(self, field).strip()
            if value:
                parsed = urlsplit(value)
                if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
                    raise ValidationError({field: "Use a secure HTTPS URL without embedded credentials."})
                setattr(self, field, value)

    def __str__(self):
        return self.name


class BrandTalentInterest(models.Model):
    class ReviewStatus(models.TextChoices):
        NEW = "new", "New interest"
        REVIEWING = "reviewing", "Reviewing"
        CONTACTED = "contacted", "Brand contacted"
        CLOSED = "closed", "Closed"

    submitted_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="brand_talent_interests")
    brand_name = models.CharField(max_length=160)
    contact_email = models.EmailField()
    talent_key = models.CharField(max_length=80)
    talent_name = models.CharField(max_length=160)
    talent_category = models.CharField(max_length=100, blank=True)
    source_url = models.URLField(max_length=1000, blank=True)
    # Public portraits are copied to Cloudinary at save time. Keep only the
    # durable Cloudinary URL/ID plus attribution; never persist a local file.
    talent_image_url = models.URLField(max_length=1000, blank=True)
    talent_image_public_id = models.CharField(max_length=255, blank=True)
    talent_image_source_url = models.URLField(max_length=1000, blank=True)
    talent_image_credit = models.CharField(max_length=240, blank=True)
    talent_image_license = models.CharField(max_length=80, blank=True)
    consented_at = models.DateTimeField()
    is_active = models.BooleanField(default=True, help_text="Brands can withdraw an interest without deleting its history.")
    review_status = models.CharField(max_length=12, choices=ReviewStatus.choices, default=ReviewStatus.NEW)
    internal_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        constraints = [
            models.UniqueConstraint(fields=("submitted_by", "brand_name", "talent_key"), name="hub_unique_brand_talent_interest"),
        ]
        verbose_name = "Brand talent interest"
        verbose_name_plural = "Brand talent interests"

    def __str__(self):
        return f"{self.brand_name}: {self.talent_name}"


class CreatorProfile(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Awaiting review"
        APPROVED = "approved", "Approved for matching"
        PAUSED = "paused", "Paused"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="brand_hub_profile")
    display_name = models.CharField(max_length=120)
    portfolio_url = models.URLField(max_length=500, blank=True)
    interests = models.JSONField(default=list, validators=[validate_interests])
    audience = models.CharField(max_length=300, blank=True, help_text="Who you reach, including relevant locations and languages.")
    about = models.TextField(max_length=1500)
    accepting_briefs = models.BooleanField(default=True)
    consented_at = models.DateTimeField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.display_name


class BrandBrief(models.Model):
    class Status(models.TextChoices):
        NEW = "new", "New enquiry"
        REVIEWING = "reviewing", "Reviewing fit"
        SHORTLISTED = "shortlisted", "Shortlist in progress"
        CLOSED = "closed", "Closed"

    class Talent(models.TextChoices):
        OPEN = "open", "Recommend the right fit"
        EMERGING = "emerging", "Emerging creators"
        ESTABLISHED = "established", "Established creators"
        CELEBRITY = "celebrity", "Celebrity / public figure introduction"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    request_key = models.UUIDField(unique=True, editable=False)
    submitted_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    brand_name = models.CharField(max_length=160)
    contact_name = models.CharField(max_length=120)
    email = models.EmailField()
    interests = models.JSONField(default=list, validators=[validate_interests])
    objective = models.TextField(max_length=2500)
    audience = models.CharField(max_length=300)
    budget = models.CharField(max_length=200, blank=True)
    talent = models.CharField(max_length=16, choices=Talent.choices, default=Talent.OPEN)
    requested_talent = models.CharField(max_length=200, blank=True)
    sprint_requested = models.BooleanField(default=False)
    fan_scout_partner = models.ForeignKey("referrals.ReferralPartner", null=True, blank=True, on_delete=models.SET_NULL, related_name="fan_scout_briefs")
    fan_scout_talent = models.CharField(max_length=160, blank=True)
    fan_scout_fee_currency = models.CharField(max_length=3, choices=[("NGN", "NGN"), ("USD", "USD")], blank=True, help_text="Finance record only. Set the currency of Kraftaa's connection fee.")
    fan_scout_connection_fee = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True, help_text="Finance record only. Excludes talent, travel and production fees.")
    fan_scout_fee_received_at = models.DateTimeField(null=True, blank=True, help_text="Set only after the agreed Kraftaa connection fee is confirmed received.")
    fan_scout_introduction_completed_at = models.DateTimeField(null=True, blank=True, help_text="When the introduction is completed, a 25% Referral Partner reward enters the 30-day review hold.")
    fan_scout_fee_refunded_at = models.DateTimeField(null=True, blank=True, help_text="Record a full connection-fee refund. Any Referral Partner reward from this brief is reversed.")
    consented_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.NEW)
    internal_notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.brand_name


class CollaborationIdea(models.Model):
    class Kind(models.TextChoices):
        ARTISTS = "artists", "Artist + artist"
        BRAND = "brand", "Brand + artist, celebrity or creator"
        BRANDS = "brands", "Brand + brand"
        FIGHT = "fight", "Celebrity fight in the ring"
        PODCAST = "podcast", "Podcast, show or stream"
        DEBATE = "debate", "Intellectual debate"

    class Status(models.TextChoices):
        NEW = "new", "New suggestion"
        REVIEWING = "reviewing", "Reviewing the fit"
        EXPLORING = "exploring", "Exploring an introduction"
        CONNECTED = "connected", "Introduction made"
        CLOSED = "closed", "Closed"

    request_key = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    pairing_key = models.CharField(max_length=64, blank=True, db_index=True, editable=False)
    submitted_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    contact_name = models.CharField(max_length=120)
    email = models.EmailField()
    kind = models.CharField(max_length=16, choices=Kind.choices)
    first_name = models.CharField(max_length=160)
    second_name = models.CharField(max_length=160)
    first_wikidata_id = models.CharField(max_length=24, blank=True)
    first_source = models.CharField(max_length=16, blank=True)
    first_youtube_channel_id = models.CharField(max_length=32, blank=True)
    second_wikidata_id = models.CharField(max_length=24, blank=True)
    second_source = models.CharField(max_length=16, blank=True)
    second_youtube_channel_id = models.CharField(max_length=32, blank=True)
    first_profession = models.CharField(max_length=80, blank=True)
    second_profession = models.CharField(max_length=80, blank=True)
    first_portrait = models.JSONField(default=dict, blank=True)
    second_portrait = models.JSONField(default=dict, blank=True)
    show_directory_id = models.CharField(max_length=32, blank=True)
    show_source = models.CharField(max_length=16, blank=True)
    is_twitch_stream = models.BooleanField(default=False)
    twitch_channel_id = models.CharField(max_length=32, blank=True)
    is_youtube_show = models.BooleanField(default=False)
    youtube_channel_id = models.CharField(max_length=32, blank=True)
    debate_platform = models.CharField(max_length=160, blank=True)
    debate_topic = models.CharField(max_length=180, blank=True, help_text="Fan-proposed debate topic; custom wording is shown after review.")
    debate_platform_directory_id = models.CharField(max_length=32, blank=True)
    debate_platform_wikidata_id = models.CharField(max_length=24, blank=True)
    idea = models.TextField(max_length=3000)
    reason_keys = models.JSONField(default=list, blank=True, help_text="Selected category prompts shown on the public board.")
    idea_detail = models.TextField(max_length=3000, blank=True, help_text="The submitter's own words, shown only after review.")
    share_publicly = models.BooleanField(default=False, help_text="The submitter agreed to show this pairing and idea publicly.")
    public_preview = models.BooleanField(default=False, help_text="The submitter agreed to show the pairing and support count before the written idea is reviewed.")
    public_approved = models.BooleanField(default=False, help_text="Show this suggestion on the public collaboration board after review.")
    consented_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.NEW)
    internal_notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.first_name} + {self.second_name}"

    def save(self, *args, **kwargs):
        self.pairing_key = make_pairing_key(self.kind, self.first_name, self.second_name, self.debate_platform, self.debate_topic)
        if kwargs.get("update_fields") is not None:
            kwargs["update_fields"] = set(kwargs["update_fields"]) | {"pairing_key"}
        return super().save(*args, **kwargs)


class CollaborationIdeaVote(models.Model):
    class Choice(models.IntegerChoices):
        UP = 1, "Upvote"
        DOWN = -1, "Downvote"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    pairing_key = models.CharField(max_length=64, db_index=True)
    choice = models.SmallIntegerField(choices=Choice.choices)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "pairing_key"], name="unique_collaboration_vote_per_user")]


class CollaborationIdeaComment(models.Model):
    """A member's short, public take on a board-visible pairing."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    pairing_key = models.CharField(max_length=64)
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.CASCADE, related_name="replies")
    body = models.TextField(max_length=300)
    is_visible = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["pairing_key", "-created_at"], name="hub_comment_pair_created_idx"),
            models.Index(fields=["pairing_key", "parent", "is_visible", "-created_at"], name="hub_comment_thread_idx"),
        ]


class CollaborationIdeaCommentReaction(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    comment = models.ForeignKey(CollaborationIdeaComment, on_delete=models.CASCADE, related_name="reactions")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "comment"], name="unique_collaboration_comment_reaction")]


class PublicBoardCacheEntry(models.Model):
    """Storage used by Django's shared cache for public pairing summaries."""

    cache_key = models.CharField(max_length=255, primary_key=True)
    value = models.TextField()
    expires = models.DateTimeField(db_index=True)

    class Meta:
        db_table = "hub_public_board_cache"


class HubUsageMetric(models.Model):
    """Durable aggregate counters for the first internal usage dashboard."""

    key = models.SlugField(max_length=48, unique=True)
    count = models.PositiveBigIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("key",)

    def __str__(self):
        return f"{self.key}: {self.count}"


class CollaborationShareVisit(models.Model):
    """One visit per browser and day from a public idea share link."""

    idea = models.ForeignKey(CollaborationIdea, on_delete=models.CASCADE, related_name="share_visits")
    visitor_hash = models.CharField(max_length=64)
    day = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["idea", "visitor_hash", "day"], name="unique_idea_share_visit_daily")]
        indexes = [models.Index(fields=["idea", "day"], name="hub_share_visit_day_idx")]

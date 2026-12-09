from django.conf import settings
from django.db import models
from django.core.exceptions import ValidationError
from django.utils import timezone
import uuid

from .youtube import youtube_video_id


class CreatorPartnershipMedia(models.Model):
    """The currently published creator partnership introduction."""
    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    title = models.CharField(max_length=160, default="Creator Partnership Introduction")
    cloudinary_public_id = models.CharField(max_length=255, blank=True)
    video_url = models.URLField(max_length=1000, blank=True)
    youtube_url = models.URLField(max_length=1000, blank=True, help_text="Optional HTTPS YouTube video link. When set, it appears on the page instead of the uploaded video. Clear it to use Cloudinary again.")
    poster_url = models.URLField(max_length=1000, blank=True)
    captions_url = models.URLField(max_length=1000, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Creator partnership video"
        verbose_name_plural = "Creator partnership video"

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    def clean(self):
        super().clean()
        if self.youtube_url and not youtube_video_id(self.youtube_url):
            raise ValidationError({"youtube_url": "Enter a direct HTTPS YouTube video link (watch, share, Shorts or live)."})


class DistributionBrief(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        APPROVED = "approved", "Approved"
        REVOKED = "revoked", "Revoked"

    creator = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="distribution_briefs")
    clip = models.ForeignKey("processing.Clip", on_delete=models.CASCADE, related_name="distribution_briefs")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    allowed_accounts = models.TextField(help_text="Accounts permitted to publish this clip.")
    platforms = models.CharField(max_length=160)
    credit_line = models.CharField(max_length=240)
    destination_url = models.URLField(blank=True)
    caption_rules = models.TextField(blank=True)
    posting_window = models.CharField(max_length=160, blank=True)
    editing_rules = models.TextField(blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.clip.title} distribution brief"


class DistributionPost(models.Model):
    brief = models.ForeignKey(DistributionBrief, on_delete=models.CASCADE, related_name="posts")
    clipper_name = models.CharField(max_length=160)
    account = models.CharField(max_length=160)
    platform = models.CharField(max_length=80)
    post_url = models.URLField()
    posted_at = models.DateTimeField()
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.post_url


class DistributionAgreementAcceptance(models.Model):
    brief = models.ForeignKey(DistributionBrief, on_delete=models.CASCADE, related_name="agreement_acceptances")
    clipper = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="distribution_agreement_acceptances")
    agreement_version = models.CharField(max_length=32, default="pilot-1")
    accepted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["brief", "clipper"], name="unique_distribution_agreement_acceptance")]


class CollabArtistSnapshot(models.Model):
    """Persist a shareable MusicBrainz artist file across web workers."""
    slug = models.SlugField(max_length=50, unique=True)
    data = models.JSONField()
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Collab Clash artist file"
        verbose_name_plural = "Collab Clash artist files"


class CollabVote(models.Model):
    """Legacy anonymous prototype votes retained for historical records."""
    poll_key = models.CharField(max_length=64, db_index=True)
    voter_key = models.CharField(max_length=64)
    recording_id = models.CharField(max_length=36)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["poll_key", "voter_key"], name="unique_collab_vote_per_session")]
        indexes = [models.Index(fields=["poll_key", "recording_id"], name="collab_vote_tally_idx")]


class CollabMemberVote(models.Model):
    """One replaceable Current favorite per Kraftaa member and ballot."""
    poll_key = models.CharField(max_length=64, db_index=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="collab_current_favorites")
    sample_name = models.SlugField(max_length=50)
    artist_id = models.CharField(max_length=36, db_index=True)
    artist_name = models.CharField(max_length=160)
    artist_image_url = models.URLField(max_length=1000, blank=True)
    recording_id = models.CharField(max_length=36)
    recording_title = models.CharField(max_length=300)
    collaborator_names = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["poll_key", "user"], name="unique_collab_member_favorite")]
        indexes = [models.Index(fields=["artist_id", "recording_id"], name="collab_member_artist_track_idx")]

    def __str__(self):
        return f"{self.user_id}: {self.recording_title}"


class FanCaptainChallenge(models.Model):
    """Admin-managed window and public terms for a Fan Captain leaderboard."""
    slug = models.SlugField(max_length=64, unique=True)
    title = models.CharField(max_length=120, default="Detty December Fan Captain")
    starts_at = models.DateTimeField(null=True, blank=True)
    closes_at = models.DateTimeField(null=True, blank=True)
    prize_details = models.TextField(blank=True, help_text="Publish only confirmed prize details and eligibility terms.")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    @property
    def is_open(self):
        now = timezone.now()
        return self.is_active and (not self.starts_at or self.starts_at <= now) and (not self.closes_at or now < self.closes_at)

    def __str__(self):
        return self.title


class FanCaptainCampaign(models.Model):
    """One Fan Captain invite link for one artist during a challenge."""
    challenge = models.ForeignKey(FanCaptainChallenge, on_delete=models.CASCADE, related_name="campaigns")
    captain = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="fan_captain_campaigns")
    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    artist_id = models.CharField(max_length=36, db_index=True)
    artist_name = models.CharField(max_length=160)
    artist_image_url = models.URLField(max_length=1000, blank=True)
    sample_name = models.SlugField(max_length=50)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["challenge", "captain"], name="unique_fan_captain_per_challenge")]
        indexes = [models.Index(fields=["challenge", "artist_id"], name="fan_captain_artist_idx")]

    @property
    def public_label(self):
        return f"Fan Captain {str(self.token)[:4].upper()}"

    def __str__(self):
        return f"{self.captain_id}: {self.artist_name} ({self.challenge.slug})"


class FanCaptainReferral(models.Model):
    """A unique signed-in member attributed to one captain for one artist."""
    challenge = models.ForeignKey(FanCaptainChallenge, on_delete=models.CASCADE, related_name="mobilized_voters")
    campaign = models.ForeignKey(FanCaptainCampaign, on_delete=models.CASCADE, related_name="referrals")
    voter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="fan_captain_attributions")
    artist_id = models.CharField(max_length=36)
    attributed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["challenge", "artist_id", "voter"], name="unique_fan_vote_attribution")]
        indexes = [models.Index(fields=["challenge", "campaign"], name="fan_referral_campaign_idx")]

    def clean(self):
        super().clean()
        if self.campaign_id and self.challenge_id and self.campaign.challenge_id != self.challenge_id:
            raise ValidationError("The referral and campaign must belong to the same challenge.")
        if self.campaign_id and self.artist_id and self.campaign.artist_id != self.artist_id:
            raise ValidationError({"artist_id": "The referral must be for the captain's artist."})
        if self.campaign_id and self.voter_id and self.campaign.captain_id == self.voter_id:
            raise ValidationError({"voter": "Captains cannot mobilize their own vote."})

    def __str__(self):
        return f"{self.artist_id}: {self.voter_id} via {self.campaign_id}"

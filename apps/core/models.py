from django.conf import settings
from django.db import models
from django.core.exceptions import ValidationError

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
